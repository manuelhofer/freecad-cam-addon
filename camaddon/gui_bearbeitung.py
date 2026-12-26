# SPDX-License-Identifier: LGPL-2.1-or-later
"""Befehl und Assistent „Bearbeitung (Fräsen)“ für ein Teil im Quader (W-006 S3c, E4).

Der Weg: eine Fläche des Teils anklicken – der Job mit dem Rohteil (ein Quader mit Aufmaß je
Seite, wie FreeCADs Job) entsteht sofort –, die Flächen (ebene nach oben fürs Planfräsen,
ohne Wahl die Oberseite; Wände für die Kontur), Werkstoff, dann je Bearbeitung ein Block mit
Haken: Fräser und Einsatz aus der Werkzeugverwaltung, die Werte mit den Vorschlägen grau,
darunter „→ 3 Lagen, 30 Zeilen, etwa 2 min“ – und „Anlegen“ legt Werkzeug-Controller und die
angehakten Operationen an („Planfräsen“, planfraesen; „Kontur“, kontur). Ein Doppelklick auf
eine Operation öffnet den Assistenten zum Ändern mit ihrem Block (gui_vierachs_operation).

Der Assistent „4-Achs-Bearbeitung“ (gui_vierachs) ist das Vorbild; was dort allgemein ist
(Reihen, Befehl mit Transaktion, Zeit in Worten), kommt von dort. Jede Strategie ist eine
_Strategie (was sie braucht, wie sie rechnet), ihr Block im Fenster ein _Block; weitere
(Tasche adaptiv, Bohren) kommen so dazu (S3f, S3g).
"""

import contextlib
import dataclasses
import functools
import html
import math
import os
import re
import traceback
import types
from collections import OrderedDict

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import (
    PARAMETER_PFAD,
    einheiten,
    gui_zeigen,
    shape_caches,
    spannung,
    stl_anzeige,
    symbol,
    uhren,
)
from . import aufloesung as au
from . import bahn as bn
from . import bleistift as bst
from . import bohren as bh
from . import bohrung as bo
from . import bohrung_bahn as bb
from . import entgrat_bahn as eb
from . import entgraten as eg
from . import entgraten3d as e3op
from . import fase as fa
from . import fase_bahn as fb
from . import flanke as flop
from . import flanke_bahn as flb
from . import formteile as ft
from . import fraeserform as ff
from . import gewinde as gw
from . import gewinde_bahn as gfb
from . import gewindefraesen as gf
from . import gleiche_flaechen as glf
from . import hinterschnitt_bahn as hsb
from . import hobeln as hop
from . import hobeln_bahn as hbn
from . import hoehenfeld as hf
from . import job_schnittwerte as js
from . import kontur as ko
from . import kontur_bahn as kb
from . import kuehlung as kl
from . import magazin as mg
from . import maschinenspeicher as msp
from . import materialstand as mst
from . import messstopp as ms
from . import modellstand as mds
from . import nut as nu
from . import nut_bahn as nb
from . import planfraesen as pf
from . import planfraesen_bahn as pfb
from . import postprozessor as pp
from . import raeumen as ra
from . import raeumen_bahn as rb
from . import reiben as rbn
from . import reichweite as rw
from . import ringnut as rnop
from . import ringnut_bahn as rnb
from . import rundung_bahn as rdb
from . import schlichten3d as s3op
from . import schlichten3d_bahn as s3b
from . import schraege_bohrung as sbop
from . import schraege_bohrung_bahn as sbb
from . import schruppen3d as r3op
from . import schruppen3d_bahn as r3b
from . import senken as sk
from . import tauchfraesen as tfr
from . import uebergabe_werkzeuge as ue
from . import vierachs_bahn as vb
from . import vierachs_huelle as vh
from . import vierachs_plan as vplan
from . import vierachs_planbahn as vp
from . import vierachs_rohteil as vr
from . import werkzeuge as wz
from . import werkzeugform as wf
from . import zielzeit as zz
from . import zugang as zg
from .gui_hilfe import dialog_schliessen, kopfzeile
from .gui_kollision import GELB
from .gui_maschine import _EnterBleibtImDialog
from .gui_teile import (
    ROT,
    VERWEIS_AUFKLAPPEN,
    Aufklapptext,
    UmbruchHaken,
    begruendung,
    ganzer_text,
    karte_stil,
    knopf,
    knopfleiste_beschriften,
    mit_einheit,
    primaer_knopf_stil,
    ruhiges_mausrad,
)
from .gui_teile import verweis as _verweis
from .gui_vierachs import (
    GRAU_TEXT,
    GRUEN,
    _entlang,
    _fehler_im_modell,
    _globale_transaktionen,
    _im_befehl,
    _Reihen,
    _zeit_text,
    gewaehlte_flaeche,
    job_von,
)
from .gui_zahlen import (
    Zahlenpruefer,
    dezimal,
    groesse_fest,
    groesse_lesen,
    groesse_zeigen,
    zahl_lesen,
    zahl_zeigen,
)
from .sprache import tr

AUFMASS_ROHTEIL = 1.0  # mm je Seite, wie FreeCADs Job
# Auf diesen Maschinen dreht eine Rundachse das Teil: Das Rohteil ist eine Stange (W-011 S3).
STANGE_ARTEN = (msp.DREHMASCHINE, msp.FRAESE_4)
GEMERKT_FRAESER = "BaFraeser"  # Kennung des zuletzt gewählten Fräsers (Planfräsen)
GEMERKT_KONTURFRAESER = "BaKonturFraeser"  # … für die Kontur
GEMERKT_RAEUMFRAESER = "BaRaeumFraeser"  # … fürs Räumen
GEMERKT_RESTRAEUMFRAESER = "BaRestRaeumFraeser"  # … fürs Rest räumen
GEMERKT_SCHLICHTFRAESER = "BaSchlichtFraeser"  # … fürs Schlichten danach
GEMERKT_NUTFRAESER = "BaNutFraeser"  # … für die Nut
GEMERKT_BOHRFRAESER = "BaBohrFraeser"  # … fürs Bohrungsfräsen
GEMERKT_BOHRER = "BaBohrer"  # … fürs Bohren
GEMERKT_FLANKENFRAESER = "BaFlankenFraeser"  # … für die Flanke (5 Achsen simultan)
GEMERKT_REIBAHLE = "BaReibahle"  # … fürs Reiben
GEMERKT_RINGNUTFRAESER = "BaRingnutFraeser"  # … für die Ringnut
GEMERKT_SCHRAEG_BOHRER = "BaSchraegBohrer"  # … fürs Vorbohren der schrägen Bohrung
GEMERKT_SCHRAEG_FRAESER = "BaSchraegFraeser"  # … für ihr Vorarbeiten
GEMERKT_SCHRAEG_SCHEIBE = "BaSchraegScheibe"  # … für ihr Fertigfräsen (unter den Rand)
# mm – so groß ist der Bohrer höchstens, den „Bohrer Ø … anlegen“ an der schrägen Bohrung anbietet:
# Spiralbohrer gibt es üblich bis Ø 20 lang genug; größer bohrt man mit Wendeplatten auf.
SCHRAEG_BOHRER_HOECHSTENS = 20
GEMERKT_STOSSWERKZEUG = "BaStosswerkzeug"  # … fürs Hobeln der Dichtnut
GEMERKT_GEWINDEBOHRER = "BaGewindebohrer"  # … fürs Gewinde
GEMERKT_GEWINDEFRAESER = "BaGewindefraeser"  # … fürs Gewindefräsen
GEMERKT_FASENFRAESER = "BaFasenfraeser"  # … fürs Entgraten
GEMERKT_FASE = "BaFase"  # … für die Fase (W-037)
GEMERKT_ENTGRATEN3D = "BaEntgraten3D"  # … fürs Entgraten 3D
GEMERKT_ANBOHRER = "BaAnbohrer"  # … fürs Zentrieren
GEMERKT_SENKER = "BaSenker"  # … fürs Senken
GEMERKT_RESTFRAESER = "BaRestFraeser"  # … fürs Restmaterial
GEMERKT_FRAESER_3D = "BaFraeser3D"  # … fürs 3D-Schlichten
GEMERKT_RESTFRAESER_3D = "BaRestFraeser3D"  # … fürs Restschlichten
GEMERKT_RESTSCHRUPPFRAESER = "BaRestSchruppFraeser"  # … fürs Restschruppen
# Der zuletzt gewählte Nullpunkt: „modell“ oder „sx,sy,sz“ (nullpunkte()); ohne Eintrag die
# Mitte oben des Rohteils (Manuel, 2026-10-02: „als Auswahl für den Nullpunkt ist Standard
# erstmal oben mittig bitte ausgewählt“).
GEMERKT_NULLPUNKT = "BaNullpunkt"
NULLPUNKT_VORGABE = (0, 0, 1)
# Passt der Fräser des Planfräsens oder Räumens in eine gewählte ebene Fläche (eine Nut enger als
# er)? Erreicht er weniger als ZU_ENG von ihr, kommt er nicht hinein; der Ersatz muss PASST
# erreichen, mit PASST_SPIEL mm Luft je Seite (Manuel, 2026-10-16: Ø 12 in 10 mm breiten Nuten).
ZU_ENG = 0.5
PASST = 0.9
PASST_SPIEL = 0.5
REST_BREITE = 0.01  # mm – „Material neben der Wand“ beim Restmaterial: eine Bahn bei Radius
VORSCHAU_MS = 400  # nach der letzten Eingabe so lange warten, dann die Bahn rechnen
UHR_SCHRITT_MS = 30  # ein Schritt der Vorschau mitten in einer Rechnung: so viel später
KATALOG_NACHSEHEN_MS = 200  # Katalog im Faden (_im_katalog_zeile): so oft nachsehen
# × Bohrungs-Ø: kleiner bohrt „Passung“ nicht vor (_passung_vorbohren) – ein Ø 3 in einer Ø 50
# nähme der Wendel kaum etwas ab und kostete einen Werkzeugwechsel.
VORBOHREN_AB = 0.3
NACHZIEHEN_MS = 250  # das Rohteil nach einer Eingabe nachziehen
VORSCHAU_MERK = 60  # so viele Vorschauen merkt sich der Assistent (_Block.vorschau_rechnen)
GENAU_JE_BLOCK = 4  # so viele genaue Bahnen des Räumens rechnen je Block vorab (_genau_starten)
ROHTEIL_FELDER = ("oben", "seite", "unten")
# Quader mit Maßen (W-028; Manuel, 2026-10-18: „wo ich einfach die werte des rohteils reinpacke …
# unterm nullpunkt is das teil direkt wenn oben aufmass 0 ist .. wenn oben aufmass 1 ist liegts 1mm
# drunter ... und unten aufmass brauchts dann ja eigentlich nicht ... auser man will es eingeben dann
# ergibt sich aber das obere aufmass durch die höhe .. also ein switch wäre gut ... wenn das teil dann
# nicht ins rohteil past muss es eine warnung geben“): Länge, Breite, Höhe; das Teil in X und Y
# mittig, in der Höhe das Aufmaß oben – oder unten, dann ergibt sich das obere.
MASSE_FELDER = ("x", "y", "z", "aufmass")
ROHTEIL_MASSE = "CamAddonRohteilMasse"  # am Job: „x;y;z;oben|unten;Aufmaß“ (mm)
VERSATZ_FELDER = ("x", "y", "z")  # der Nullpunkt, vom gewählten Punkt aus verschoben


def _parameter():
    return FreeCAD.ParamGet(PARAMETER_PFAD)


def _mal_so_lang(prozent):
    """Ab 100 % langsamer liest sich das Vielfache besser („bräuchte 14-mal so lang“ statt „wäre
    1341 % langsamer“): das Vielfache als Text – unter 10 mit einer Nachkommastelle („2,5“),
    darüber ganz –, darunter None (es bleibt bei Prozent)."""
    if prozent < 100:
        return None
    faktor = prozent / 100.0 + 1.0
    return f"{faktor:.0f}" if faktor >= 9.95 else zahl_zeigen(round(faktor, 1))


def _mm(wert):
    """Eine Länge des Rohteils (Quantity oder Zahl) in mm."""
    try:
        return float(wert.getValueAs("mm"))
    except AttributeError:
        return float(wert)


def _ziel_minuten(minuten):
    """„0,4 min“, „7,4 min“ unter 10 Minuten, darüber wie _zeit_text („31 min“, „2 h 5 min“)."""
    if minuten < 10.0:
        return tr("ba.ziel.minuten", min=dezimal(f"{minuten:.1f}"))
    return _zeit_text(minuten)


def _ziel_werkzeug(werkzeug):
    """„T2 Messerkopf Ø 50“."""
    d = groesse_zeigen(werkzeug.durchmesser, einheiten.LAENGE) or "0"
    return tr(
        "ba.ziel.werkzeug", nummer=wz.nummer_text(werkzeug), art=wz.art_text(werkzeug.art), d=d
    )


def _grau(text=""):
    """Ein grauer Satz – Erklärungen und gerechnete Werte (wie in gui_vierachs). Trägt sein Text
    eine Begründung (gui_teile.NAHT_AUF), steht sie erst auf „Warum?“ da."""
    return Aufklapptext(text, GRAU_TEXT)


_FLAECHE = re.compile(r"\b(?:Face|Edge)\d+\b")
_MARKE = re.compile(r"(<[^>]+>)")
FLAECHE_VERWEIS = "flaeche:"


def mit_flaechen(text, farbe):
    """`text` so, dass jede genannte Fläche oder Kante („Face27“) ein Verweis „flaeche:Face27“
    ist – steht die Maus darüber, leuchtet sie im Teil auf (BearbeitungPanel.flaeche_hervorheben).
    Zeigen statt beschreiben (Manuel, 2026-11-11): „Face27“ sagt niemandem, welche Fläche das
    ist. Ohne solche Namen unverändert; nichts innerhalb von Marken oder vorhandenen Verweisen."""
    if not text or not _FLAECHE.search(text):
        return text
    if not re.search(r"<(?:a|b|i|br|span|font)\b", text):
        text = html.escape(text, quote=False).replace("\n", "<br>")
    teile, im_verweis = [], False
    for stueck in _MARKE.split(text):
        if stueck.startswith("<"):
            if stueck.lower().startswith("<a"):
                im_verweis = True
            elif stueck.lower().startswith("</a"):
                im_verweis = False
        elif not im_verweis:
            stueck = _FLAECHE.sub(
                lambda m: _verweis(FLAECHE_VERWEIS + m.group(0), m.group(0), farbe),
                stueck,
            )
        teile.append(stueck)
    return "".join(teile)


class _Spiegel(Aufklapptext):
    """Der Spiegel eines _Satz bei den Einstellungen: text() ist, wie bisher am einfachen Etikett,
    der gezeigte Text – mit den Verweisen auf Flächen."""

    def text(self):
        return QtGui.QLabel.text(self)


class _Satz(Aufklapptext):
    """Ein Satz, der an zwei Stellen steht – im Überblick (Schritt 2) und bei den Einstellungen
    (Schritt 3): setText schreibt auch in den Spiegel. Nennt er Flächen („Face27“), sind sie
    Verweise: Die Maus darüber lässt sie im Teil aufleuchten (`zeige`); text() bleibt der Satz,
    wie er gesetzt wurde. Eine Begründung darin (gui_teile.NAHT_AUF) steht an beiden Stellen erst
    auf „Warum?“ da – so sehen alle Sätze „tritt nicht an, weil …“ gleich aus."""

    def __init__(self, farbe):
        super().__init__("", farbe)
        self.spiegel = _Spiegel("", farbe)
        self._erlaubt = True
        self._eingeklappt = False
        self.zeige = None  # Funktion(name): die Fläche im Teil aufleuchten lassen, „“ nimmt es weg
        for etikett in (self, self.spiegel):
            etikett.aufbereiten = self._mit_flaechen
            etikett.linkHovered.connect(self._ueber_verweis)
        self._sichtbarkeit()

    def _mit_flaechen(self, text):
        return mit_flaechen(text, self._farbe)

    def setText(self, text):  # noqa: N802 – Qt-Name
        super().setText(text)
        if getattr(self, "spiegel", None) is not None:  # setText läuft schon im Aufbau
            self.spiegel.setText(text)
            self._sichtbarkeit()

    def farbe_setzen(self, farbe):
        """Eine andere Farbe für den Satz (und seinen Spiegel)."""
        if farbe == self._farbe:
            return
        for etikett in (self, self.spiegel):
            etikett.setStyleSheet(f"color: {farbe};")

    def _ueber_verweis(self, ziel):
        if self.zeige is not None:
            ziel = str(ziel or "")
            ist = ziel.startswith(FLAECHE_VERWEIS)
            self.zeige(ziel[len(FLAECHE_VERWEIS) :] if ist else "")

    def erlauben(self, an):
        """Im Überblick nur, wenn die Strategie zur Wahl passt."""
        self._erlaubt = bool(an)
        self._sichtbarkeit()

    def einklappen(self, an):
        """In den Schritten: Der Satz steht nur noch bei den Werten („Werte ändern“, der Spiegel)
        und als Tooltip am Zeitbalken – im Überblick bleibt er nur, wenn er einen Verweis zum
        Anklicken trägt („T1 auf 51 mm ausspannen“)."""
        self._eingeklappt = bool(an)
        self._sichtbarkeit()

    def _sichtbarkeit(self):
        # Leer nimmt der Satz keinen Platz (ein leeres Etikett ist eine Zeile hoch).
        leer = not self.text()
        zu = self._eingeklappt and "<a " not in self.text()
        oben = self._erlaubt and not leer and not zu
        self.setVisible(oben)
        # In den Schritten nicht zweimal: Steht der Satz wegen seines Verweises schon im Überblick,
        # fehlt er bei den Werten (am 3D-Schlichten stand „→ 41 Kurven … Kugel Ø 3 anlegen“ sonst
        # über und unter den aufgeklappten Werten).
        self.spiegel.setVisible(not leer and not (self._eingeklappt and oben))


def _bibliothek_der_pruefung():
    """Die Werkzeugverwaltung, mit der eine Vorschau Halter und Schaft prüft: die des offenen
    Assistenten mit dem Magazin seiner Maschine (Bibliothek.magazin_fuer_pruefung – der Halter und
    wie weit das Werkzeug an seinem Platz herausschaut). Manuel, 2026-10-25, an seiner tiefen
    Tasche: „T1 auf 54 mm ausspannen“ und „So einrichten“ schrieben in den Platz, die Vorschau
    las frisch die Werkzeugliste – „läst sich bei mir immer noch nicht klicken“. Ohne Fenster
    frisch geladen."""
    panel = BearbeitungPanel.offen
    bibliothek = getattr(panel, "bibliothek", None) if panel is not None else None
    if bibliothek is not None:
        panel.magazin()  # hängt das Magazin an (magazin.des_jobs)
        return bibliothek
    try:
        return wz.Bibliothek.laden()
    except (wz.BeschaedigteDatei, OSError):
        return None


class _Frage:
    """Eine Frage im Überblick (W-039; Manuel, 2026-10-25: „mehr abfragen wie der benutzer das
    teil bearbeiten wollen würde … aber wirklich als frage ;) … "weg 1 ist so und so [vorschau
    button] weg 2 ist so und so [vorschau button]"“): ihr Satz, je Weg ein Auswahlknopf mit
    kurzem Titel, darunter grau sein Satz, rechts seine Zeit und „Vorschau“ (die Werkzeugwege im
    3D). `wege`: [(Kennung, Titel, Satz)]; `gewechselt(kennung)` beim Wählen, `vorschau(kennung)`
    beim Klick auf „Vorschau“ (None: kein Knopf). Versteckt, solange sie nicht passt.

    `bilder`: {Kennung: Bild aus resources/icons} – mit Bild steht unter dem Titel nur das Kurze
    (satz_setzen mit `kurz`), der ganze Satz ist der Tooltip: Was „schraubend eintauchen“ ist,
    sieht man schneller, als man es liest (Manuel, 2026-11-11: „gibts vll einfach ne andere
    möglichkeit das gesagte … zu zeigen“; Arbeitsregeln, Abschnitt 8)."""

    BILD = (48, 36)  # Breite, Höhe der Bilder

    def __init__(self, titel, wege, gewaehlt, gewechselt, vorschau, bilder=None):
        self.widget = QtGui.QFrame()
        self.widget.setObjectName("baFrageCard")
        self.widget.setStyleSheet(karte_stil("baFrageCard"))
        aufbau = QtGui.QVBoxLayout(self.widget)
        aufbau.setContentsMargins(10, 8, 10, 8)
        aufbau.setSpacing(6)
        kopf = QtGui.QLabel(f"<b>{html.escape(titel)}</b>")
        kopf.setWordWrap(True)
        aufbau.addWidget(kopf)
        self.gruppe = QtGui.QButtonGroup(self.widget)
        self.knoepfe, self.zeiten, self.vorschau_knoepfe, self.saetze = {}, {}, {}, {}
        self.bilder, self.voll = {}, {}  # das Bild je Weg; sein ganzer Satz (satz())
        for kennung, kurz, satz in wege:
            ziel = aufbau
            bild = self._bild((bilder or {}).get(kennung))
            if bild is not None:
                # Links das Bild, rechts daneben der Weg mit seiner Zeile.
                reihe = QtGui.QHBoxLayout()
                reihe.setContentsMargins(0, 2, 0, 2)
                reihe.addWidget(bild, 0, QtCore.Qt.AlignTop)
                ziel = QtGui.QVBoxLayout()
                ziel.setContentsMargins(0, 0, 0, 0)
                ziel.setSpacing(0)
                reihe.addLayout(ziel, 1)
                aufbau.addLayout(reihe)
                self.bilder[kennung] = bild
            zeile = QtGui.QHBoxLayout()
            zeile.setContentsMargins(0, 0, 0, 0)
            auswahl = QtGui.QRadioButton(kurz)
            # Ein Weg, der hier nicht geht, bleibt lesbar: das Grau der Nebensätze statt des
            # blassen „gesperrt“ des Themes (auf #5a5a5a nur 2,9 : 1).
            auswahl.setStyleSheet(f"QRadioButton:disabled {{ color: {GRAU_TEXT}; }}")
            auswahl.setChecked(kennung == gewaehlt)
            auswahl.toggled.connect(lambda an, k=kennung: an and gewechselt(k))
            self.gruppe.addButton(auswahl)
            zeile.addWidget(auswahl, 1)
            zeit = _grau()
            zeit.setToolTip(tr("ba.frage.zeit.tooltip"))
            zeile.addWidget(zeit)
            zeile.addSpacing(6)  # „geht hier nicht“ klebte sonst am Knopf „Vorschau“
            if vorschau is not None:  # ohne: die Wege sind dieselben (die Reihenfolge)
                zeigen = knopf(
                    tr("ba.frage.vorschau"),
                    tr("ba.frage.vorschau.tooltip"),
                    lambda k=kennung: vorschau(k),
                )
                zeigen.setCheckable(True)
                zeile.addWidget(zeigen)
                self.vorschau_knoepfe[kennung] = zeigen
            ziel.addLayout(zeile)
            erklaerung = _grau(satz)
            erklaerung.setWordWrap(True)
            erklaerung.setContentsMargins(22, 0, 0, 2)
            ziel.addWidget(erklaerung)
            self.knoepfe[kennung] = auswahl
            self.zeiten[kennung] = zeit
            self.saetze[kennung] = erklaerung
            self.voll[kennung] = satz

    @classmethod
    def _bild(cls, name):
        """Das Bild eines Wegs als Etikett – None ohne Namen oder ohne Datei."""
        if not name:
            return None
        from . import symbol

        pfad = symbol(name)
        if not os.path.exists(pfad):
            return None
        etikett = QtGui.QLabel()
        etikett.setPixmap(QtGui.QIcon(pfad).pixmap(*cls.BILD))
        etikett.setFixedSize(*cls.BILD)
        return etikett

    def weg_zeigen(self, kennung, sichtbar):
        """Zeigt den Weg `kennung` – oder blendet ihn aus, wo es ihn nicht gibt (Tauchfräsen ohne
        passendes Werkzeug)."""
        widgets = [self.knoepfe[kennung], self.zeiten[kennung], self.saetze[kennung]]
        if kennung in self.vorschau_knoepfe:
            widgets.append(self.vorschau_knoepfe[kennung])
        if kennung in self.bilder:
            widgets.append(self.bilder[kennung])
        for widget in widgets:
            widget.setVisible(bool(sichtbar))

    def satz_setzen(self, kennung, satz, kurz=None):
        """Der Satz des Wegs. Hat der Weg ein Bild und gibt es `kurz`, steht nur das Kurze da –
        der ganze Satz ist der Tooltip von Bild, Titel und Zeile (satz() gibt ihn)."""
        self.voll[kennung] = satz
        if kurz and kennung in self.bilder:
            self.saetze[kennung].setText(kurz)
            for widget in (self.bilder[kennung], self.knoepfe[kennung], self.saetze[kennung]):
                widget.setToolTip(satz)
        else:
            self.saetze[kennung].setText(satz)

    def satz(self, kennung):
        """Der ganze Satz des Wegs – auch wenn nur das Kurze zu sehen ist."""
        return self.voll[kennung]

    def waehlen(self, kennung):
        """Zeigt den Weg `kennung` gewählt, ohne `gewechselt` zu rufen – er ist es schon (ein
        Haken bei den Einstellungen sagt dasselbe)."""
        for auswahl in self.knoepfe.values():
            auswahl.blockSignals(True)
        self.knoepfe[kennung].setChecked(True)
        for auswahl in self.knoepfe.values():
            auswahl.blockSignals(False)

    def zeit_setzen(self, kennung, minuten):
        """„etwa 12 min“ – None: „rechnet …“, False: „geht hier nicht“."""
        if minuten is None:
            text = tr("ba.frage.rechnet")
        elif minuten is False:
            text = tr("ba.frage.geht_nicht")
        else:
            text = _zeit_text(minuten)
        self.zeiten[kennung].setText(text)

    def gezeigt(self, kennung):
        """Der Knopf „Vorschau“ des Wegs `kennung` gedrückt, die anderen nicht (None: keiner)."""
        for k, zeigen in self.vorschau_knoepfe.items():
            zeigen.blockSignals(True)
            zeigen.setChecked(k == kennung)
            zeigen.blockSignals(False)


def _keine_empfehlung():
    """empfehlung.KEINE – „auch mit anderen Haltern geht es nicht“."""
    from . import empfehlung as em

    return em.KEINE


def _bohrer_von(gebohrt):
    """Die Bohrer eines Vorbohrens (raeumen.Vorbohren) – ihre Kennungen in ihrer Folge; leer
    ohne."""
    if gebohrt is None:
        return []
    return list(dict.fromkeys(str(lo[4]) for lo in gebohrt.je_loch()))


def _wechsel_zahl(folge):
    """Wie oft in der Folge der Werkzeuge (Kennungen) das Werkzeug wechselt."""
    return sum(1 for a, b in zip(folge, folge[1:], strict=False) if a != b)


class _Bohrlinien:
    """Die Löcher des Vorbohrens (raeumen.Vorbohren) als Bahn für die Vorschau im 3D: je Loch aus
    5 mm über dem Rohteil senkrecht hinab und wieder hinauf. `block`: für wen sie vorbohren."""

    def __init__(self, gebohrt, block=None):
        self.gebohrt = gebohrt
        self.block = block
        loecher = gebohrt.je_loch()
        oben = gebohrt.tiefe + min(float(lo[2]) for lo in loecher) + 5.0
        self.punkte = []
        for x, y, z, *_bohrer in loecher:
            self.punkte += [
                bn.Punkt(True, x, y, oben),
                bn.Punkt(False, x, y, z),
                bn.Punkt(True, x, y, oben),
            ]


class _Angebot:
    """Ein Satz mit Knöpfen (höchstens KNOEPFE), der etwas anbietet – wie _Satz an zwei Stellen:
    im Überblick (nur, wenn die Strategie zur Wahl passt) und bei den Einstellungen. Leer nimmt
    er keinen Platz."""

    KNOEPFE = 2

    def __init__(self):
        self._aktionen = []
        self._erlaubt = True
        self.zeilen = []  # [(Zeile, Satz, [Knopf])] – Überblick, Einstellungen
        for _stelle in range(2):
            zeile = QtGui.QWidget()
            aufbau = QtGui.QVBoxLayout(zeile)
            aufbau.setContentsMargins(0, 0, 0, 0)
            satz = QtGui.QLabel()
            satz.setWordWrap(True)
            aufbau.addWidget(satz)
            reihe = QtGui.QHBoxLayout()
            reihe.setContentsMargins(0, 0, 0, 0)
            knoepfe = []
            for i in range(self.KNOEPFE):
                k = knopf("", "", lambda i=i: self._geklickt(i))
                reihe.addWidget(k)
                knoepfe.append(k)
            reihe.addStretch(1)
            aufbau.addLayout(reihe)
            zeile.hide()
            self.zeilen.append((zeile, satz, knoepfe))

    def zeigen(self, text, knoepfe):
        """`knoepfe`: [(Beschriftung, Aktion)]."""
        self._aktionen = [aktion for _text, aktion in knoepfe[: self.KNOEPFE]]
        for _zeile, satz, eigene in self.zeilen:
            satz.setText(text)
            for i, k in enumerate(eigene):
                k.setVisible(i < len(self._aktionen))
                k.setText(knoepfe[i][0] if i < len(self._aktionen) else "")
        self._sichtbarkeit()

    def leeren(self):
        self._aktionen = []
        for _zeile, satz, _knoepfe in self.zeilen:
            satz.setText("")
        self._sichtbarkeit()

    def text(self):
        return self.zeilen[0][1].text()

    def knoepfe(self):
        """Die sichtbaren Knöpfe im Überblick."""
        return self.zeilen[0][2][: len(self._aktionen)]

    def erlauben(self, an):
        self._erlaubt = bool(an)
        self._sichtbarkeit()

    def _sichtbarkeit(self):
        da = bool(self.text())
        self.zeilen[0][0].setVisible(da and self._erlaubt)
        self.zeilen[1][0].setVisible(da)

    def _geklickt(self, i):
        if i < len(self._aktionen):
            self._aktionen[i]()


def _eintauchwinkel(werkzeug):
    """Der Eintauchwinkel (Grad) für Helix und Rampe: der am Fräser, sonst die Vorgabe – in der
    Vorschau und in der angelegten Operation derselbe (bis P-2026-10-02-65 legte „Anlegen“ Nut
    und Bohrung mit 5° an, die Vorschau rechnete mit den 3° des Standardfräsers)."""
    return float(getattr(werkzeug, "eintauchwinkel", 0.0) or 0.0) or vb.EINTAUCHWINKEL


def _bohrer_lang_genug(werkzeug, b):
    """Reicht die Schneide des Bohrers `werkzeug` durch die Bohrung `b` (ihre Wand und seine
    Spitze)? Ohne Angabe der Schneidenlänge: ja, wie bisher. Sonst fräst „Bohrung fräsen“ sie
    (Manuel, 2026-11-28: gebohrt wird, wofür ein Bohrer da ist – einer, der hinkommt)."""
    laenge = float(getattr(werkzeug, "schneidenlaenge", 0.0) or 0.0)
    if laenge <= 0:
        return True
    winkel = float(werkzeug.spitzenwinkel or bh.SPITZENWINKEL)
    return laenge + 1e-6 >= b.z_oben - b.z_unten + bh.spitze(werkzeug.durchmesser, winkel)


def _material_text(bahn):
    """„noch 5,6 cm³ – 11,1 cm³ hat „Räumen T1“ schon weggenommen“ – für eine Bahn mit
    Materialstand (W-012), wenn die Operationen davor dort etwas weggenommen haben; dazu beim
    3D-Schruppen, was rings um die gewählten Flächen noch steht (_drumherum_text); sonst ""."""
    saetze = [s for s in (_stand_text(bahn), _drumherum_text(bahn)) if s]
    return "\n".join(saetze)


def _drumherum_text(bahn):
    """Steht rings um die gewählten Flächen laut Rohteil noch Material (schruppen3d_bahn,
    `drumherum`)? Manuel, 2026-10-17, Frage 6: „hey schau mal du das rohteil ist dort noch
    komplett voll mit material .. wir müssen erst die schräge fläche wegplanen und dann können
    wir die tasche fräsen oder ist rohteil schon fertig so das nurnoch die tasche zu fräsen ist“ –
    ohne den Haken „Nur über den gewählten Flächen“, dass es mit weggeht, und wann der Haken
    passt; mit ihm, dass er es als gefräst nimmt. Sonst ""."""
    drumherum = float(getattr(bahn, "drumherum", 0.0) or 0.0)
    if drumherum <= r3b.DRUMHERUM_AB:
        return ""
    volumen = groesse_fest(drumherum / 1000.0, einheiten.VOLUMEN, 1)
    volumen = f"{volumen} {einheiten.einheit(einheiten.VOLUMEN)}"
    if getattr(bahn, "nur_ueber", False):
        return tr("ba.r3.drumherum_nur", volumen=volumen)
    return tr("ba.r3.drumherum", volumen=volumen)


def _stand_text(bahn):
    """Der Satz zum Materialstand aus _material_text."""
    weg, davor = getattr(bahn, "weg", 0.0), getattr(bahn, "davor", None)
    if not davor or weg <= 0:
        return ""
    einheit = einheiten.einheit(einheiten.VOLUMEN)
    noch = f"{groesse_fest(bahn.noch / 1000.0, einheiten.VOLUMEN, 1)} {einheit}"
    weg = f"{groesse_fest(weg / 1000.0, einheiten.VOLUMEN, 1)} {einheit}"
    wer = mst.wer_text(davor)
    if len(davor) == 1:
        return tr("ba.material.einer", noch=noch, weg=weg, wer=wer)
    return tr("ba.material.mehrere", noch=noch, weg=weg, wer=wer)


def _durch_gebiete(form, waende, nur_offen=False):
    """Die Wände unter `waende` (die durch das Teil gehen), unter denen das Räumen bis durch räumen
    kann (raeumen.durch_gebiete – ein Gebiet nur von gewählten Wänden begrenzt). Nicht ein Gebiet
    nur aus Bohrungen: Ein Loch fräst „Bohrung fräsen“ (Frage 5), dort tritt das Räumen nicht
    an; am C-Ring gehört die Bohrung über den Schlitz zum Gebiet draußen und kommt mit. Je Form
    gemerkt; das Rohteil zählt nicht – sein Rand begrenzt nie."""
    box = form.BoundBox
    try:
        schluessel = (shape_caches.number(form), waende, nur_offen)
    except Exception:  # noqa: BLE001 – keine Form, die sich merken lässt: rechnen
        schluessel = None
    if schluessel is not None and schluessel in _DURCH_MERK:
        return list(_DURCH_MERK[schluessel])
    rand = 10.0
    gebiete = ra.durch_gebiete(
        form,
        list(waende),
        (box.XMin - rand, box.XMax + rand, box.YMin - rand, box.YMax + rand),
        nur_offen=nur_offen,
    )
    ergebnis = []
    for _ebene, _schleifen, namen in gebiete:
        if all(bb.ist_bohrung(form, n) for n in namen):
            continue
        ergebnis.extend(n for n in namen if n not in ergebnis)
    if schluessel is not None:
        _DURCH_MERK[schluessel] = list(ergebnis)
    while len(_DURCH_MERK) > 64:
        _DURCH_MERK.pop(next(iter(_DURCH_MERK)))
    return ergebnis


_DURCH_MERK = {}
shape_caches.register(_DURCH_MERK)


def _offene_tasche(form, gewaehlte):
    """Sind nur Wände gewählt, die durch das Teil gehen, und schließen sie eine offene Tasche ein
    (raeumen._offene_taschen)?"""
    if not gewaehlte or not all(kb.waende(form, [n]) for n in gewaehlte):
        return False
    durch = tuple(n for n in gewaehlte if ra.durchgehend(form, n))
    return len(durch) == len(gewaehlte) and bool(_durch_gebiete(form, durch, nur_offen=True))


def _waende_um(form, boeden):
    """Die Wände des Teils, die unten an die Böden `boeden` stoßen – Zapfen und Inseln auf ihnen,
    Absätze davor: die nach dem Räumen das Aufmaß tragen (kontur_bahn.boeden_vor)."""
    boeden = set(boeden)
    return [name for name, vor in _boeden_vor_je_wand(form) if vor & boeden]


_BOEDEN_VOR = {}  # Kennung der Form → [(Wand, frozenset der Böden vor ihr)]
shape_caches.register(_BOEDEN_VOR)


def _boeden_vor_je_wand(form):
    """Je Wand des Teils die Böden vor ihr (kontur_bahn.boeden_vor) – je Form einmal gerechnet:
    Der Assistent fragt je Vorschau mehrmals (am Testteil 0,7 s je Mal). Ein Körper aus einem
    STL hat keine Wände mit Böden davor – nur Dreiecke (sonst 2,6 s je Vorschau am Geist)."""
    from . import stl_teil

    if stl_teil.daten(form) is not None:
        return []
    try:
        schluessel = ft.kennung(form)
    except Exception:  # eine Form ohne Prüfsumme: rechnen
        schluessel = None
    if schluessel is not None and schluessel in _BOEDEN_VOR:
        return _BOEDEN_VOR[schluessel]
    ergebnis = []
    for i, flaeche in enumerate(form.Faces):
        name = f"Face{i + 1}"
        if not kb.ist_wand(flaeche):
            continue
        vor = kb.boeden_vor(form, [name])
        if vor:
            ergebnis.append((name, frozenset(vor)))
    if schluessel is not None:
        if len(_BOEDEN_VOR) > 16:
            _BOEDEN_VOR.clear()
        _BOEDEN_VOR[schluessel] = ergebnis
    return ergebnis


def _namen_kurz(namen, hoechstens=8):
    """„Face3, Face4, …“ – mehr als `hoechstens` Namen gekürzt auf die ersten und wie viele noch
    (ein STL hat Zehntausende)."""
    namen = list(namen)
    if len(namen) <= hoechstens:
        return ", ".join(namen)
    rest = f"{len(namen) - hoechstens:,}".replace(",", "\u202f")
    return tr("ba.namen.weitere", namen=", ".join(namen[:hoechstens]), anzahl=rest)


def _aussennormale(form, name):
    """Die Normale der ebenen Fläche `name` („Face6“) von `form` aus dem Material heraus – None,
    wenn es sie nicht gibt oder sie nicht eben ist."""
    nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
    if not 0 <= nummer < ft.anzahl(form) or not vr.ist_eben(ft.flaeche(form, nummer)):
        return None
    return vr.aussennormale(ft.flaeche(form, nummer))


# Strategien für Freiform – sie nehmen auch eine ebene oder kegelige Fläche, die zu etwas anderem
# gehört (die Spitze einer Bohrung): bei „Alles aus dieser Aufspannung“ nicht für solche.
FREIFORM_STRATEGIEN = {
    "schruppen3d",
    "restschruppen",
    "schlichten3d",
    "restschlichten",
    "bleistift",
}
ANALYTISCH = {"Plane", "Cylinder", "Cone"}
# So viel des äußeren Rands einer Fläche darf eine Wand über sich haben, und sie gilt noch als
# offen fürs Planfräsen (hoehenfeld.wand_anteil; eine Ecke, Rundungen am Rand).
OFFEN_HOECHSTENS = 0.05

# Die nächsten Ebenen aus „Alles aus dieser Aufspannung“: [(Job der Ebene, [Flächen], Satz)].
_FOLGE = []
# Welches Fenster die nächste Ebene der Kette öffnet: das, aus dem „Anlegen“ kam (die Beta öffnet
# wieder die Beta).
_FOLGE_FENSTER = {"klasse": None}


def _ebenen_der_aufspannung(grundjob, richtungen, werkzeug=None, einsatz=None, waagerecht=False):
    """Nach „Anlegen“ mit „Alles aus dieser Aufspannung“ (Frage 14, Schritt 4) oder mit schrägen
    Flächen an einer 5-Achs-Fräse: je weitere Richtung die Ebene (schwenken.lege_an – ein Schritt
    Rückgängig für alle), dann der Assistent für die erste, ihre Flächen gewählt; nach seinem
    „Anlegen“ die nächste (_folge_weiter). Die Maschine des Jobs mit dem ersten Werkzeug rechnet
    die Rundachsen; hat der Grundjob noch keins (nur schräge Flächen gewählt), mit `werkzeug`
    (wz.Werkzeug, übergeben) und `einsatz` – sein Controller nur dafür, danach wieder weg. Ohne
    Maschine keine Ebene. `waagerecht` (die Spindel der Maschine): Mit der Ebene „von oben“
    kommt der Grundjob – dann nur noch die Flanke – nach den Ebenen (schwenken.nach_den_ebenen)."""
    from . import schwenken as sw
    from .gui_schwenken import maschine_fuer

    dokument = grundjob.Document
    dokument.openTransaction(tr("ba.folge.titel"))
    controller = next(iter(js.werkzeug_controller(grundjob)), None)
    hilfe = None
    if controller is None and werkzeug is not None and einsatz is not None:
        try:
            hilfe = controller = js.controller_ohne_transaktion(
                dokument, grundjob, werkzeug, einsatz
            )
        except Exception as fehler:  # noqa: BLE001 – dann ohne Maschine (die Meldung unten)
            FreeCAD.Console.PrintLog(f"CAM-Addon: Ebenen: {fehler}\n")
    maschine, _name = maschine_fuer(grundjob, controller) if controller is not None else (None, "")
    if hilfe is not None:
        js.controller_weg(dokument, [hilfe])
    if maschine is None:
        dokument.abortTransaction()
        QtGui.QMessageBox.information(
            FreeCADGui.getMainWindow(), tr("ba.folge.titel"), tr("ba.folge.ohne_maschine")
        )
        _folge_weiter()  # eine Kette, die schon lief (N-Eck, Ebenen), geht weiter
        return
    angelegt, fehler = [], []
    for r in richtungen:
        vorhanden = _vorhandene_lage(grundjob, r, sw.ebenen_von(grundjob))
        if vorhanden is not None:
            angelegt.append((vorhanden, r))  # dieselbe Ebene gibt es schon: dort weiter
            continue
        try:
            if r.stirn:
                job = sw.lege_an(grundjob, r.stirn, maschine)
            else:
                x, y, z = r.achse
                winkel = (
                    math.degrees(math.acos(max(-1.0, min(1.0, z)))),
                    math.degrees(math.atan2(y, x)),
                )
                job = sw.lege_an(grundjob, "", maschine, winkel=winkel)
        except ValueError as grund:
            fehler.append(str(grund))
            continue
        angelegt.append((job, r))
    if waagerecht and any(abs(float(r.achse[2]) - 1.0) < 1e-9 for _job, r in angelegt):
        sw.grundjob_zuletzt(grundjob)
    dokument.commitTransaction()
    with uhren.still():
        dokument.recompute()
    if fehler:
        QtGui.QMessageBox.information(
            FreeCADGui.getMainWindow(),
            tr("ba.folge.titel"),
            tr("ba.folge.fehler", fehler="\n".join(fehler)),
        )
    # Vorn in die Kette: lief schon eine (die Aufspannungen der N-Eck-Stange, die Ebenen), geht
    # sie danach weiter.
    _FOLGE[:0] = [
        (
            job,
            list(r.flaechen),
            (
                tr("ba.folge.text", nummer=i + 1, anzahl=len(angelegt), winkel=f"{r.neigung:.0f}")
                if r.neigung >= 0.5
                else tr("ba.folge.text_oben", nummer=i + 1, anzahl=len(angelegt))
            ),
        )
        for i, (job, r) in enumerate(angelegt)
    ]
    _folge_weiter()


def _gekippt_anlegen(grundjob, richtungen):
    """Nach „Anlegen“ mit schrägen Flächen an einer 3-Achs-Fräse, „Bahnen dafür anlegen und im
    Einrichtblatt notieren“ angehakt (Manuel, 2026-10-16: „dann muss ich das ding schräg
    einspannen in den schraubstock … sollen wir dafür die werkzeugwege erstellen und das im
    einstellblatt notieren ?“): je
    Richtung eine Aufspannung, das Teil so gekippt, dass ihre Fläche nach oben zeigt
    (schwenken.lege_an, von Hand umgespannt wie die N-Eck-Stange – ein Schritt Rückgängig für
    alle); dann der Assistent für die erste, ihre Flächen gewählt, nach seinem „Anlegen“ die
    nächste (_folge_weiter). Das Einrichtblatt nennt Winkel und Achse."""
    from . import schwenken as sw

    dokument = grundjob.Document
    dokument.openTransaction(tr("ba.gekippt.titel"))
    angelegt, fehler = [], []
    for r in richtungen:
        job = _vorhandene_lage(grundjob, r, sw.aufspannungen_von(grundjob))
        if job is None:
            try:
                job = sw.lege_an(grundjob, r.stirn, None)
            except ValueError as grund:
                fehler.append(str(grund))
                continue
            sw.umspannen_setzen(job)
            neigung, _achse = sw.kippung(sw.normale_der(FreeCAD.Placement(job.Ebene)))
            job.Label = tr(
                "ba.gekippt.job", job=grundjob.Label, flaeche=r.stirn, winkel=f"{neigung:.0f}"
            )
        neigung, achse = sw.kippung(sw.normale_der(FreeCAD.Placement(job.Ebene)))
        angelegt.append((job, r, neigung, achse))
    dokument.commitTransaction()
    with uhren.still():
        dokument.recompute()
    if fehler:
        QtGui.QMessageBox.information(
            FreeCADGui.getMainWindow(),
            tr("ba.gekippt.titel"),
            tr("ba.folge.fehler", fehler="\n".join(fehler)),
        )
    _FOLGE[:0] = [  # vorn in die Kette (wie _ebenen_der_aufspannung)
        (
            job,
            list(r.flaechen),
            tr(
                "ba.gekippt.folge",
                nummer=i + 1,
                anzahl=len(angelegt),
                winkel=f"{neigung:.0f}",
                achse=_achse_text(achse),
            ),
        )
        for i, (job, r, neigung, achse) in enumerate(angelegt)
    ]
    _folge_weiter()


# Datei → Spindel quer? – für Maschinen, deren Eintrag das nicht hat und deren Datei sich nicht
# lesen ließ: nur einmal versuchen.
_SPINDEL = {}


def _spindel_nachrechnen(eintrag):
    """Ein Eintrag aus einer Liste von vorher, ohne „Spindel quer“: die Datei der Maschine einmal
    öffnen (unsichtbar, wenn sie zu ist) und den Eintrag neu schreiben
    (maschinenspeicher.merken_dokument). Gibt den neuen Eintrag zurück; ließ sie sich nicht
    lesen, den alten mit False."""
    if eintrag.datei in _SPINDEL:
        return dataclasses.replace(eintrag, spindel_quer=_SPINDEL[eintrag.datei])
    offen = next(
        (
            d
            for d in FreeCAD.listDocuments().values()
            if msp.gleiche_datei(d.FileName, eintrag.datei)
        ),
        None,
    )
    aktiv = FreeCAD.ActiveDocument
    dokument = offen
    try:
        if dokument is None:
            dokument = FreeCAD.openDocument(eintrag.datei, hidden=True)
        msp.merken_dokument(dokument)
    except Exception as fehler:  # noqa: BLE001 – dann wie eine Maschine mit stehender Spindel
        FreeCAD.Console.PrintLog(f"CAM-Addon: Spindel von {eintrag.name}: {fehler}\n")
    finally:
        if offen is None and dokument is not None:
            with contextlib.suppress(Exception):
                FreeCAD.closeDocument(dokument.Name)
        if aktiv is not None and FreeCAD.ActiveDocument is not aktiv:
            with contextlib.suppress(Exception):
                FreeCAD.setActiveDocument(aktiv.Name)
    neu = msp.finde(msp.laden(), eintrag.datei)
    if neu is None or neu.spindel_quer is None:
        neu = dataclasses.replace(eintrag, spindel_quer=False)
    _SPINDEL[eintrag.datei] = neu.spindel_quer
    return neu


def _vorhandene_lage(grundjob, richtung, jobs):
    """Der Job aus `jobs` (Ebenen oder Aufspannungen von `grundjob`), dessen Werkzeugachse die der
    Richtung ist (zugang.Richtung; ihre Stirn am Modell des Grundjobs, sonst ihre Achse) – eine
    parallele Fläche liegt in derselben Ebene: kein zweiter Job (wie „Ebene schwenken“). None,
    wenn es keinen gibt."""
    from . import schwenken as sw

    try:
        if richtung.stirn:
            lage = sw.ebene_aus_flaeche(vr.modell(grundjob).Shape, richtung.stirn)
            normale = sw.normale_der(lage)
        else:
            normale = FreeCAD.Vector(*richtung.achse)
    except ValueError:
        return None
    return next(
        (j for j in jobs if sw.normale_der(FreeCAD.Placement(j.Ebene)).dot(normale) > 1.0 - 1e-9),
        None,
    )


# mm – so hoch ist eine gezeichnete Fase höchstens, die das Entgraten macht; eine höhere Schräge
# zwischen Oberseite und Wand wird geschwenkt bzw. gekippt gespannt gefräst (_schraege).
FASE_HOECHSTENS = 5.0


_volumen = ft.volumen  # gemerkt, am Geist aus dem Netz (0,8 s → 2 ms je Aufruf)


def _lage_von(form):
    """Woran ein Merker des Fensters die Form in ihrer Lage wiedererkennt: ihre Nummer. Verschoben,
    gedreht oder neu berechnet ist sie eine andere – ihre Lage allein bliebe gleich, wenn sich das
    Teil ändert, während das Fenster offen ist."""
    try:
        return shape_caches.number(form)
    except Exception:  # noqa: BLE001 – keine Form, die sich merken lässt
        return None


def _kleine_fase(form, name):
    """Ist die Fläche eine gezeichnete Fase, klein genug fürs Entgraten – oder eine Fase für den
    Block „Fase“ (auch eine, die vom Grund einer Nut aufsteigt)?"""
    if fb.ist_fase(form, name):
        return True
    if not eb.ist_fase(form, name):
        return False
    return ft.flaeche(form, int(name[4:]) - 1).BoundBox.ZLength <= FASE_HOECHSTENS


# mm – so hoch dürfen die Stufen sein, die ein Fräser mit scharfer Ecke (Schaftfräser) beim
# Abzeilen einer geneigten oder gewölbten Fläche stehen lässt: der Vorschlag für seine Grathöhe im
# 3D-Schlichten. Mit 0,01 mm wie bei der Kugel wären es an Manuels „testteil schräge“ 2 689 Zeilen
# und knapp 7 Stunden (schlichten3d_bahn._abstand_scharfe_ecke: Zeilenabstand = Stufe / sin der
# Neigung); wer es feiner will, trägt es ein oder nimmt die Kugel.
SCHAFT_STUFE = 0.1


def _scharfe_ecke(werkzeug):
    """Ein Schaftfräser ohne Eckradius: Auf geneigten Flächen schneidet nur seine Ecke."""
    return (
        werkzeug is not None
        and getattr(werkzeug, "art", None) == wz.SCHAFTFRAESER
        and not float(getattr(werkzeug, "eckradius", 0.0) or 0.0) > 0
    )


def _schraeg_nach_oben(flaeche):
    """Eine ebene Fläche, deren Normale schräg nach oben zeigt (weder waagerecht noch senkrecht)."""
    try:
        if flaeche.Surface.__class__.__name__ != "Plane":
            return False
        z = vr.aussennormale(flaeche).z
    except Exception:  # noqa: BLE001 – keine Fläche mit Normale
        return False
    return 1e-6 < z < 1.0 - 1e-6


def _schraeg_offen(form, name):
    """Eine schräge ebene Fläche nach oben, die von oben offen ist – um sie geht die Frage „Wie
    soll die Schräge werden?“ an der 3-Achs-Fräse (die Flanken einer V-Nut, eine große Schräge;
    keine Fase fürs Entgraten, keine Senkung)."""
    if _schraeg(form, name) is None or _kleine_fase(form, name):
        return False
    nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
    if not 0 <= nummer < ft.anzahl(form):
        return False
    return _schraeg_nach_oben(ft.flaeche(form, nummer)) and s3b.ist_freiform(form, name)


# mm – so weit über die Schräge hinaus muss der Kegel des Fasenfräsers reichen („schnell“): das
# Rohteil steht meist noch etwas darüber, wenn er kommt.
SCHRAEG_FASE_LUFT = 1.0
# Ø (mm) der Fasenfräser, die „Fasenfräser … anlegen“ unter „Schnell“ anbietet: die üblichen und
# die großen mit Wendeplatten – der kleinste, dessen Kegel reicht.
SCHRAEG_FASENFRAESER_REIHE = (6.0, 10.0, 12.0, 16.0, 20.0, 25.0, 32.0, 40.0, 50.0, 63.0)
# Ø (mm) der Kugeln, die „Kugel Ø … anlegen“ unter „Schön“ anbietet: die größte, die nicht größer
# ist als der Schaftfräser, der vorfräst (Manuel, 2026-11-28: „mit dem 12er fräser vorfräsen …
# und dann mit der kugel … abzeilen“) – ohne ihn Ø 10. Eine große Kugel zeilt eine ebene Schräge
# bei derselben Grathöhe mit weniger Bahnen ab; was sie nicht erreicht, misst das 3D-Schlichten.
SCHRAEG_KUGEL_REIHE = (12.0, 10.0, 8.0, 6.0)
# Ø (mm) der Kugeln, die „Kugel Ø … anlegen“ unter „Von oben abzeilen“ einer Kehlnut anbietet:
# die größte bis RINNE_KUGEL_ANTEIL × Radius der Rinne (Manuel, 2026-11-28: Rinne R 10 „mit
# einerm runden fräser der nen radius von 4 hat abzeilen“ – Ø 8 bei 0,8 × 10).
RINNE_KUGEL_REIHE = (12.0, 10.0, 8.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0)
RINNE_KUGEL_ANTEIL = 0.8
# mm – größer als dieser Radius ist die Rinne für die Kugeln von oben (höchstens Ø 12, oben) zu
# groß: Ohne Kugel im Magazin ist dann „Auf die Seite legen“ vorbelegt (Manuel: „je nachdem was
# es für ein radius ist diese nut“). Bei R 25 zeilte die Kugel Ø 12 gut 4× ihren Radius tief.
RINNE_SEITE_AB = 25.0
# So breit wie die Rinne oben darf der Schaftfräser fürs Vorfräsen höchstens sein (× Breite) –
# er soll Platz haben und nicht die ganze Breite auf einmal nehmen (an der Rinne R 10: Ø 12).
RINNE_VOR_ANTEIL = 0.75
# Ø (mm) der Schaftfräser, die „Fräser Ø … anlegen“ unter „Kleinerer Fräser, mit Aufmaß“
# anbietet: der größte, der die Nut mit dem Aufmaß in Bögen fräst (nut_bahn.verfahren) – am Hals
# der T-Nut 12 breit der Ø 8 (Manuel, 2026-11-28: „mit kleinem Fräser und hin und herfahren“).
NUT_KLEIN_REIHE = (20.0, 16.0, 12.0, 10.0, 8.0, 6.0, 5.0, 4.0, 3.0, 2.0)


def _treffen_sich_unten(form, namen):
    """Grenzt eine der Schrägen `namen` unten an eine andere schräge Fläche, die von dort aufsteigt
    (eine V-Nut)? Dann ginge der Kegel des Fasenfräsers an der einen in die andere – die Hüllfläche
    der Fase lässt die Fasen selbst aus (fase_bahn)."""
    import Part

    index = ft.nummern(form)
    for name in namen:
        nummer = int(name[4:]) - 1
        flaeche = ft.flaeche(form, nummer)
        unten = flaeche.BoundBox.ZMin
        for kante in flaeche.Edges:
            kbb = kante.BoundBox
            if kbb.ZMax - kbb.ZMin > 1e-6 or abs(kbb.ZMax - unten) > 1e-6:
                continue
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                i = index.get(nachbar.hashCode())
                if i is None or i == nummer:
                    continue
                andere = ft.flaeche(form, i)
                if _schraeg_nach_oben(andere) and andere.BoundBox.ZMin >= unten - 1e-6:
                    return True
    return False


def _fase_fuer_block(form, name):
    """Fräst der Block „Fase“ die Fläche – eine Fase (fase_bahn.ist_fase), keine Senkung über
    einer Bohrung (die senkt „Senken“)?"""
    return fb.ist_fase(form, name) and not sk.ist_senkung(form, name)


def _achse_text(achse):
    """„ um Y“, „ um X“ – oder nichts, wenn die Achse schräg liegt (schwenken.kippung)."""
    return tr("ba.gekippt.um", achse=achse) if achse else ""


def _folge_weiter():
    """Der Assistent für die nächste Ebene der Kette – oder nichts mehr. Eine Aufspannung der
    N-Eck-Stange (W-018) kommt ohne gewählte Flächen („Alles aus dieser Aufspannung“ wählt sie)
    und nimmt die Maschine ihres Grundjobs."""
    while _FOLGE:
        job, flaechen, text = _FOLGE.pop(0)
        try:
            if job.Document is not None and job.Document.getObject(job.Name) is not None:
                break
        except Exception:  # noqa: BLE001 – gelöscht oder das Dokument zu: das nächste Glied
            pass
    else:
        return
    klon = vr.modell(job)
    grund = getattr(job, "Grundjob", None)
    datei = getattr(grund, rw.EIGENSCHAFT_MASCHINE, "") if grund is not None else ""
    if datei and not getattr(job, rw.EIGENSCHAFT_MASCHINE, ""):
        rw.merke_maschine(job, datei)
    FreeCADGui.Selection.clearSelection()
    if FreeCAD.ActiveDocument is not job.Document:  # in 26.3 kommt das Fenster ins aktive
        FreeCAD.setActiveDocument(job.Document.Name)
    fenster = _FOLGE_FENSTER.get("klasse") or BearbeitungPanel
    FreeCADGui.Control.showDialog(
        fenster(
            job.Document,
            (vr.original(klon), flaechen[0] if flaechen else None),
            angeklickt=klon,
            flaechen=flaechen or None,
            folge=text,
        )
    )


def _n_eck_anlegen(dokument, teil, wahl):
    """Das Teil aus einer N-Eck-Stange im Schraubstock (W-018): Grundjob und Aufspannungen 2 … N
    (n_eck) – ein Schritt Rückgängig –, dann der Assistent für die erste; nach seinem „Anlegen“
    die nächste (_folge_weiter), jede mit dem Satz fürs Einrichten."""
    _FOLGE_FENSTER["klasse"] = None
    import numpy as np

    from . import n_eck as ne
    from . import stl_teil

    gefunden = stl_teil.netz_fuer(teil.Shape)
    if gefunden is not None:
        punkte = gefunden[0]
    else:
        punkte = np.array([(v.X, v.Y, v.Z) for v in teil.Shape.Vertexes], dtype=float)
    dokument.openTransaction(tr("ne.titel"))
    # Acht Jobs mit je einem Klon des Teils (am Geist 3 s): die Sanduhr dazu.
    QtGui.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    fehler = None
    try:
        try:
            job, _stange = ne.richte_ein(
                dokument, teil, punkte, wahl["n"], wahl["achse"], wahl["umgedreht"],
                spannlaenge=wahl["spannlaenge"],
            )  # fmt: skip
            jobs = ne.aufspannungen_anlegen(job)
        except ValueError as grund:
            dokument.abortTransaction()
            fehler = str(grund)
        else:
            dokument.commitTransaction()
            with uhren.still():
                dokument.recompute()
    finally:
        QtGui.QApplication.restoreOverrideCursor()
    if fehler is not None:
        QtGui.QMessageBox.warning(FreeCADGui.getMainWindow(), tr("ne.titel"), fehler)
        return
    # Zu sehen: das Teil in der Stange, nicht das Original daneben.
    for objekt, sichtbar in ((teil, False), (vr.modell(job), True), (job.Stock, True)):
        if getattr(objekt, "ViewObject", None) is not None:
            stl_anzeige.zeigen(objekt, sichtbar)  # ein Teil aus einem STL als Netz
    _FOLGE[:] = [(j, [], f"{ne.einrichten_text(j)} {tr('ne.folge')}") for j in jobs]
    FreeCADGui.Selection.clearSelection()
    FreeCADGui.Control.showDialog(
        BearbeitungPanel(
            dokument,
            (teil, None),
            angeklickt=vr.modell(job),
            folge=f"{ne.einrichten_text(job)} {tr('ne.folge')}",
        )
    )


# Die Farben der weiteren Richtungen (aus_der_aufspannung) – weder Grün (gewählt) noch Rot.
RICHTUNG_FARBEN = ("#e8962d", "#9b59b6", "#1f9e8f", "#b5651d", "#2e86c1")


def _schraeg(form, name):
    """Wie weit die ebene Fläche `name` gegen die Waagerechte geneigt ist (Grad) – None, wenn sie
    nicht eben ist, gerade nach oben oder gerade nach unten zeigt (das fräst der Job ohne
    Schwenken bzw. eine andere Seite unten) oder eine senkrechte Wand ist. Auch schräg nach unten
    (ein Hinterschnitt, über 90°): Dann geht sie geschwenkt bzw. gekippt gespannt."""
    normale = _aussennormale(form, name)
    if normale is None:
        return None
    winkel = math.degrees(math.acos(max(-1.0, min(1.0, normale.z))))
    if winkel < 0.5 or abs(winkel - 90.0) < 0.5 or winkel > 179.5:
        return None
    return winkel


def _bohrachse(form, name):
    """Die Achse (nach oben) der schrägen Bohrung, deren Wand `name` ist – sonst None
    (schraege_bohrung_bahn)."""
    try:
        gefunden = sbb.schraege_bohrungen(form, [name])
    except Exception:  # noqa: BLE001 – keine Form mit Flächen
        return None
    return FreeCAD.Vector(*gefunden[0].achse) if gefunden else None


def _schwenkachse(form, name):
    """Wohin die Maschine für `name` schwenkt: die Außennormale einer schrägen ebenen Fläche oder
    die Achse einer schrägen Bohrung (Manuel, 2026-11-27: „auf der 5 achs ... da geht das mit dem
    schrägen loch ja eh mit schrägstellen des tisches“)."""
    return _aussennormale(form, name) or _bohrachse(form, name)


def _schwenkwinkel(form, name):
    """_schraeg() – für die Wand einer schrägen Bohrung die Neigung ihrer Achse."""
    winkel = _schraeg(form, name)
    if winkel is None:
        achse = _bohrachse(form, name)
        if achse is not None:
            winkel = math.degrees(math.acos(max(-1.0, min(1.0, achse.z))))
    return winkel


def _klappknopf(text, tooltip):
    """Ein fetter Knopf mit Pfeil, der einen Bereich auf- und zuklappt."""
    knopf = QtGui.QToolButton()
    knopf.setArrowType(QtCore.Qt.RightArrow)
    knopf.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
    knopf.setText(text)
    knopf.setToolTip(tooltip)
    knopf.setAutoRaise(True)
    knopf.setCheckable(True)
    schrift = knopf.font()
    schrift.setBold(True)
    knopf.setFont(schrift)
    return knopf


def nullpunkte():
    """[(Text, (sx, sy, sz))] – die 22 Punkte des Rohteil-Quaders zur Wahl als Nullpunkt
    (Manuel, 2026-10-01): die 8 Ecken, die 12 Kantenmitten, die Mitte oben und unten;
    sx, sy, sz je −1, 0 oder 1 – links/rechts ist X, vorne/hinten Y, unten/oben Z."""
    x_namen = {-1: tr("np.links"), 1: tr("np.rechts")}
    y_namen = {-1: tr("np.vorne"), 1: tr("np.hinten")}
    z_namen = {-1: tr("np.unten"), 1: tr("np.oben")}
    punkte = []
    for sz in (1, -1):
        for sy in (-1, 1):
            for sx in (-1, 1):
                text = tr("np.ecke", x=x_namen[sx], y=y_namen[sy], z=z_namen[sz])
                punkte.append((text, (sx, sy, sz)))
    for sz in (1, -1):
        for sy in (-1, 1):  # Kanten längs X
            punkte.append((tr("np.kante", a=y_namen[sy], b=z_namen[sz]), (0, sy, sz)))
        for sx in (-1, 1):  # Kanten längs Y
            punkte.append((tr("np.kante", a=x_namen[sx], b=z_namen[sz]), (sx, 0, sz)))
    for sy in (-1, 1):  # die senkrechten Kanten
        for sx in (-1, 1):
            punkte.append((tr("np.kante", a=x_namen[sx], b=y_namen[sy]), (sx, sy, 0)))
    for sz in (1, -1):
        punkte.append((tr("np.mitte", a=z_namen[sz]), (0, 0, sz)))
    return punkte


def nullpunkt_vorgeben(lage):
    """Merkt `lage` ((sx, sy, sz) aus nullpunkte(), None: wie im Modell) als Nullpunkt für den
    nächsten Job – wie nach „Anlegen“ mit dieser Wahl."""
    text = "modell" if lage is None else ",".join(str(int(s)) for s in lage)
    _parameter().SetString(GEMERKT_NULLPUNKT, text)


def _gemerkter_nullpunkt():
    """Der gemerkte Nullpunkt (sx, sy, sz) – None: wie im Modell; ohne Eintrag die Vorgabe."""
    text = _parameter().GetString(GEMERKT_NULLPUNKT, "").strip()
    if text == "modell":
        return None
    try:
        lage = tuple(int(s) for s in text.split(","))
    except ValueError:
        return NULLPUNKT_VORGABE
    return lage if len(lage) == 3 else NULLPUNKT_VORGABE


def ist_bearbeitung(op):
    """Eine Operation dieses Assistenten – „Planfräsen“, „Räumen“, „Nut“, „Bohrung fräsen“,
    „Kontur“, „Entgraten“, „Gewinde fräsen“, „3D-Schruppen“, „3D-Schlichten“, „Bleistift“ oder
    „Ringnut fräsen“?"""
    return (
        s3op.ist_schlichten3d(op)
        or flop.ist_flanke(op)
        or r3op.ist_schruppen3d(op)
        or bst.ist_bleistift(op)
        or pf.ist_planfraesen(op)
        or ra.ist_raeumen(op)
        or nu.ist_nut(op)
        or bo.ist_bohrungsfraesen(op)
        or ko.ist_kontur(op)
        or eg.ist_entgraten(op)
        or e3op.ist_entgraten3d(op)
        or fa.ist_fase_op(op)
        or gf.ist_gewindefraesen(op)
        or rnop.ist_ringnut(op)
        or sbop.ist_schraege_bohrung(op)
        # Fehlten bis 0.437: ein Doppelklick öffnete den 4-Achs-Assistenten, der kein
        # Stoßwerkzeug kennt (Manuel, 01.12.: „ich kann in der Operation keine neuen Werkzeuge
        # anlegen“).
        or hop.ist_hobeln(op)
        or tfr.ist_tauchfraesen(op)
    )


class BefehlBearbeitung:
    """Befehl in der Werkzeugleiste: öffnet den Assistenten für die gewählte Fläche – oder
    zum Ändern, wenn „Planfräsen“ oder „Kontur“ gewählt ist."""

    def GetResources(self):
        return {
            "Pixmap": symbol("bearbeitung.svg"),
            "MenuText": tr("befehl.bearbeitung.titel"),
            "ToolTip": tr("befehl.bearbeitung.tooltip"),
        }

    def IsActive(self):
        return not FreeCADGui.Control.activeDialog()

    def panel(self, *args, **kwargs):
        """Das Fenster, das der Befehl öffnet: die Schritte (gui_bearbeitung_beta) – das alte Fenster
        auf einer Seite nur mit dem Haken „Altes Fenster“ in den Einstellungen (Manuel, 2026-11-07:
        „definitiv“ die Schritte als Standard, das alte als Option)."""
        from . import gui_bearbeitung_beta as beta

        if not beta.altes_fenster():
            return beta.BefehlBearbeitungBeta().panel(*args, **kwargs)
        return BearbeitungPanel(*args, **kwargs)

    def Activated(self):
        from .gui_hilfe import arbeitsdokument

        dokument = arbeitsdokument()  # das der Auswahl – nicht die Maschine, die gerade aktiv ist
        if dokument is None:
            QtGui.QMessageBox.information(
                FreeCADGui.getMainWindow(), tr("ba.titel"), tr("ba.kein_dokument")
            )
            return
        operation = gewaehlte_operation(dokument)
        if operation is not None:
            bearbeiten(operation)
            return
        from . import gui_stl

        netz = gui_stl.gewaehltes_netz(dokument)
        if netz is None:  # nichts gewählt, aber ein STL im Dokument: fragen, ob es das sein soll
            angebot = gui_stl.stl_angebot(dokument, tr("ba.titel"))
            if angebot is not None and gui_stl.stl_teil.ist_netz(angebot):
                netz = angebot
            elif angebot is not None:
                FreeCADGui.Control.showDialog(
                    self.panel(dokument, (angebot, None), angeklickt=angebot)
                )
                return
        if netz is not None:
            # Ein STL (W-017): erst der Körper aus seinen Dreiecken – Maßstab im Fenster davor, dazu
            # das Rohteil: wie bisher oder eine N-Eck-Stange im Schraubstock (W-018).
            teil = gui_stl.teil_aus_netz(dokument, netz, n_eck=True)
            if teil is None:
                return
            if gui_stl.teil_aus_netz.n_eck is not None:
                _n_eck_anlegen(dokument, teil, gui_stl.teil_aus_netz.n_eck)
                return
            FreeCADGui.Control.showDialog(self.panel(dokument, (teil, None), angeklickt=teil))
            return
        skizze = gewaehlte_skizze(dokument)
        if skizze is not None:
            # Eine Skizze auf der Fertigfläche: „Fläche hobeln“ steht schon da (hobeln_flaeche).
            objekt, teil, flaeche = skizze
            if teil is None:
                QtGui.QMessageBox.information(
                    FreeCADGui.getMainWindow(), tr("ba.titel"), str(flaeche)
                )
                return
            FreeCADGui.Control.showDialog(
                self.panel(
                    dokument, (teil, flaeche.name), angeklickt=teil,
                    skizze=(objekt.Name, flaeche.name),
                )  # fmt: skip
            )
            return
        wahl, angeklickt = gewaehlte_flaeche(dokument), angeklicktes_teil(dokument)
        if wahl is not None:
            teil = teil_hinter_link(wahl[0])
            if teil is not wahl[0]:  # ein Link in der Maschine (B-020): im Dokument des Teils
                wahl, angeklickt, dokument = (teil, wahl[1]), None, teil.Document
                _aktivieren(dokument)
        FreeCADGui.Control.showDialog(self.panel(dokument, wahl, angeklickt=angeklickt))


def teil_hinter_link(teil):
    """Das Teil hinter einem Link in ein anderes Dokument – etwa in die Baugruppe einer Maschine
    eingelegt (B-020; Manuel, 2026-10-12: „Konnte nicht anlegen: PropertyLink does not support
    external object“, im Baum der neuen 3-Achs-Fräse ein halber Job und ein loses „TC: 5mm
    Endmill“). Der Job gehört ins Dokument des Teils. Sonst `teil` selbst."""
    ziel = teil
    for _ in range(10):  # ein Link auf einen Link …
        weiter = getattr(ziel, "LinkedObject", None) if ziel.TypeId == "App::Link" else None
        if weiter is None:
            break
        ziel = weiter
    if ziel is not teil and getattr(ziel, "Document", None) is not teil.Document:
        return ziel
    return teil


def _aktivieren(dokument):
    """Macht `dokument` aktiv – auch in der Oberfläche: Dort öffnet sich das Aufgabenfenster."""
    FreeCAD.setActiveDocument(dokument.Name)
    if FreeCADGui.getDocument(dokument.Name) is not None:
        FreeCADGui.setActiveDocument(dokument.Name)


def gewaehlte_operation(dokument):
    """Das gewählte „Planfräsen“ oder „Kontur“ – oder, ist ein Job oder sein Ordner
    „Operations“ gewählt, seine erste solche Operation; sonst None."""
    jobs = js.jobs(dokument)
    for objekt in FreeCADGui.Selection.getSelection(dokument.Name):
        if ist_bearbeitung(objekt):
            return objekt
        job = next(
            (j for j in jobs if objekt is j or objekt is getattr(j, "Operations", None)), None
        )
        if job is not None:
            gefunden = [o for o in js.operationen(job) if ist_bearbeitung(o)]
            if gefunden:
                return gefunden[0]
    return None


def gewaehlte_skizze(dokument):
    """(Skizze, Teil, Hobelfläche) für eine gewählte Skizze, die auf einer waagrechten Fläche
    eines Teils liegt (hobeln_flaeche.aus_skizze) – (Skizze, None, Grund), wenn sie auf keiner
    liegt; None ohne gewählte Skizze. Gesucht wird zuerst am Teil, an dem sie hängt, dann an allen
    Körpern des Dokuments; ein Körper in einem Body zählt als der Body."""
    import Part

    from . import hobeln_flaeche as hf

    for objekt in FreeCADGui.Selection.getSelection(dokument.Name):
        if not objekt.isDerivedFrom("Part::Part2DObject"):
            continue
        kandidaten = []
        for eigenschaft in ("AttachmentSupport", "Support"):
            for eintrag in getattr(objekt, eigenschaft, None) or ():
                kandidaten.append(eintrag[0] if isinstance(eintrag, tuple) else eintrag)
        kandidaten += [
            o for o in dokument.Objects
            if o is not objekt and not o.isDerivedFrom("Part::Part2DObject")
            and getattr(o, "Shape", None) is not None and not o.Shape.isNull()
            and o.Shape.Solids and not hasattr(o, "Path")
        ]  # fmt: skip
        form_skizze = Part.getShape(objekt)
        grund = None
        gesehen = set()
        for kandidat in kandidaten:
            teil = vr.original(kandidat)
            koerper = (
                teil.getParentGeoFeatureGroup()
                if hasattr(teil, "getParentGeoFeatureGroup")
                else None
            )
            if koerper is not None and koerper.isDerivedFrom("PartDesign::Body"):
                teil = koerper
            if teil.Name in gesehen:
                continue
            gesehen.add(teil.Name)
            try:
                return objekt, teil, hf.aus_skizze(Part.getShape(teil), form_skizze, objekt.Label)
            except ValueError as fehler:
                grund = grund or fehler
            except Exception:  # noqa: BLE001 – ein Objekt ohne brauchbare Form
                continue
        return (
            objekt,
            None,
            grund or ValueError(tr("hf.grund.keine_flaeche", skizze=objekt.Label, z="?")),
        )
    return None


def angeklicktes_teil(dokument):
    """Das angeklickte Objekt mit Form – ein Modell-Klon eines Jobs bleibt der Klon (so weiß
    man, in welchem Job man geklickt hat); None ohne Auswahl."""
    for auswahl in FreeCADGui.Selection.getSelectionEx(dokument.Name, 0):
        for unterelement in auswahl.SubElementNames or [""]:
            teil, _flaeche = _entlang(dokument, auswahl.Object, unterelement)
            if teil is not None:
                return teil
    return None


def drehmaschine_stirn(job):
    """Ist die Maschine des Jobs eine Drehmaschine mit Y- oder C-Achse? Dann fräst „Bearbeitung“
    an der Stirnseite der Stange mit axialem Werkzeug (W-025; stirnseite: Y bis zum eingestellten
    Anteil, dann hilft C – ohne Y polar mit X und C; Manuel, 2026-10-17: „alle Variationen … nur
    Y … C und X … oder eine Kombi“)."""
    datei = mg.maschine_des_jobs(job)
    try:
        if datei:
            eintraege = [msp.finde(msp.laden(), datei)]
        else:
            # Eine offene, noch ungespeicherte Maschine (die Beispiel-Drehmaschine): wie sie ist.
            from .gui_reichweite import offene_maschinen

            eintraege = [msp.beschreibe(a, m) for a, m in offene_maschinen(job.Document)]
    except Exception:  # noqa: BLE001 – ohne Maschinenspeicher: wie ohne Maschine
        return False
    return any(
        e is not None and e.art == msp.DREHMASCHINE and bool({"Y", "C"} & set(e.achsen))
        for e in eintraege
    )


def _drehmaschine_text(eintrag, kurz=False):
    """Der Satz zur Drehmaschine ohne Stangen-Job: gefräst wird im 4-Achs-Assistenten – mit Y oder
    C dazu, wie die Stirnseite von vorn geht (W-025: Stange dort einrichten, die Stirnfläche, der
    Verweis bringt zurück). `kurz`: für den Satz unter der Maschine – vorn ein Satz, was zu tun
    ist, alles andere als Begründung zum Aufklappen (zehn rote Zeilen waren es sonst)."""
    teile = [tr("ba.maschine.drehmaschine")]
    if eintrag is not None and {"Y", "C"} & set(getattr(eintrag, "achsen", ())):
        teile.append(tr("ba.maschine.drehmaschine_von_vorn"))
    if kurz:  # je Teil ein eigener Absatz der Begründung
        return tr("ba.maschine.drehmaschine.kurz") + "".join(begruendung(" " + t) for t in teile)
    return " ".join(teile)


def wand_ohne_rohteil(form, name, rohteil, abstand=0.5):
    """Steht vor der Wand `name` von `form` kein Rohteil – `abstand` mm vor 16 Punkten auf ihr,
    in Richtung aus dem Teil heraus, liegt keiner in `rohteil` (einer Form)? Dann ist die Wand
    schon fertig, „Schlichten danach“ fährt sie nicht ab: am C-Ring aus Rundmaterial Ø 60 der
    Mantel (Manuel, 2026-10-18, W-034: „wenn rt welle d60 ist muss man ausen nix machen“).
    `form` gibt nur die Fläche – das Teil liegt im Rohteil."""
    nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
    if rohteil is None or rohteil.isNull() or not 0 <= nummer < len(form.Faces):
        return False
    flaeche = form.Faces[nummer]
    u0, u1, v0, v1 = flaeche.ParameterRange
    proben = 0
    for i in range(4):
        for j in range(4):
            u, v = u0 + (u1 - u0) * (i + 0.5) / 4, v0 + (v1 - v0) * (j + 0.5) / 4
            punkt = flaeche.valueAt(u, v)
            if not flaeche.isInside(punkt, 1e-6, True):
                continue
            normale = flaeche.normalAt(u, v)
            # Beide Seiten im Rohteil: Die Seite des Teils liegt immer darin (das Rohteil umfasst
            # das Teil), also auch die freie – dann steht vor der Wand Rohteil. Liegt nur eine
            # darin, ist es die des Teils. So braucht es kein isInside am Teil, um zu wissen,
            # wohin die Wand zeigt: An der Gravurplatte (132 Flächen, Schrift aus B-Splines)
            # stand das Fenster bei „Alles vorschlagen“ dafür bis 28,7 s am Stück (je Probe
            # isInside am Teil; Alltagsteile Runde 2, 2026-11-28).
            proben += 1
            if rohteil.isInside(punkt + normale * abstand, 1e-6, True) and rohteil.isInside(
                punkt - normale * abstand, 1e-6, True
            ):
                return False
    return proben > 0


_VOLUMEN = []  # [(Form, Volumen)] – die zuletzt gefragten (_volumen)
shape_caches.register(_VOLUMEN)


def _volumen(form):
    """form.Volume, je Form (isSame) gemerkt: _ohne_rohteil fragt es je Wand für den Schlüssel –
    an der Gravurplatte (Schrift aus B-Splines) kostete das bei „Alles vorschlagen“ zusammen
    über 30 s im Fenster (Alltagsteile Runde 2, 2026-11-28)."""
    for gemerkt, wert in _VOLUMEN:
        if gemerkt.isSame(form):
            return wert
    wert = float(form.Volume)
    _VOLUMEN[:] = [(form, wert), *_VOLUMEN[:3]]
    return wert


def von_vorn_moeglich(job, bibliothek, werkzeug):
    """Kann `werkzeug` im Job von vorn fräsen? An der Stange der Drehmaschine (W-025) nur im
    geraden (axialen) Halter – im gewinkelten (radialen) zeigt es auf die Achse der Stange, nicht
    auf ihre Stirn (Manuel, 2026-10-18, am Ring: „das bearbeitet man doch von vorne“). Ohne
    bekannten Halter: ja."""
    if job is None or not stangen_job(job):
        return True
    halter = bibliothek.halter_fuer_pruefung(werkzeug) if bibliothek is not None else None
    return halter is None or not halter.gewinkelt


def stangen_job(job):
    """Hat der Job eine Stange als Rohteil, eingerichtet vom 4-Achs-Assistenten
    (vierachs_rohteil.ist_stange)? Ein „Zylinder mit Aufmaß“ auf der Fräse hat auch einen Radius,
    aber keine gemerkte Spannlänge (bis P-2026-10-18-62 hieß er „Stange … im Futter“)."""
    return vr.ist_stange(job)


def vorhandener_job(dokument, teil, angeklickt=None):
    """Der Job, in den ein weiterer Lauf am Teil `teil` geht (W-012 M2; Manuel, 2026-10-02:
    „Frage 1. A“): der, dessen Teil man angeklickt hat (`angeklickt`: sein Modell-Klon), sonst
    der zuletzt angelegte mit diesem Teil. Jobs im Quader – einer mit Stange gehört dem
    4-Achs-Assistenten, außer auf einer Drehmaschine mit Y oder C: Dort fräst „Bearbeitung“ an der
    Stirnseite der Stange (W-025; Manuel, 2026-10-17: die Nut im C-Ring „wie auf der 3-achsigen
    auch“). None, wenn das Teil noch keinen hat."""
    passende = []
    for job in js.jobs(dokument):
        try:
            klon = vr.modell(job)
        except (AttributeError, IndexError):
            continue
        if vr.original(klon) is not teil:
            continue
        if stangen_job(job) and not drehmaschine_stirn(job):
            continue
        if angeklickt is not None and angeklickt is klon:
            return job
        passende.append(job)
    return passende[-1] if passende else None


def bearbeiten(operation):
    """Öffnet den Assistenten zum Ändern von `operation` – mit ihren Werten. Nichts, solange
    ein anderes Aufgabenfenster offen ist."""
    if FreeCADGui.Control.activeDialog():
        return
    FreeCADGui.Control.showDialog(BearbeitungPanel(operation.Document, operation=operation))


class _Beobachter:
    """Meldet dem Assistenten jede angeklickte Fläche."""

    def __init__(self, panel):
        self.panel = panel

    def addSelection(self, _dokument, objekt, unterelement, punkt):
        from .gui_hilfe import lebt

        if not lebt(self.panel):  # das Fenster ist weg: abmelden statt ins Leere zu rufen
            with contextlib.suppress(Exception):
                FreeCADGui.Selection.removeObserver(self)
            return
        if not unterelement:
            return
        # Erst wenn FreeCAD mit der Auswahl fertig ist – der Assistent ändert das Dokument.
        uhren.gleich(lambda: self.panel.angeklickt(objekt, unterelement, punkt, _dokument))


class _NurFlaechen:
    """Anklicken lassen sich Flächen – mit Job nur die des Teils darin, und dort auch Kanten (für
    „Entgraten 3D“; Manuel, 2026-10-05: „Kanten anklicken muss sein“)."""

    def __init__(self, panel):
        self.panel = panel

    def allow(self, _dokument, objekt, unterelement):
        from .gui_hilfe import lebt

        if not lebt(self.panel):  # das Fenster ist weg: die Sperre auch
            with contextlib.suppress(Exception):
                FreeCADGui.Selection.removeSelectionGate()
            return True
        weg = unterelement.split(".") if unterelement else []
        if not weg or not weg[-1].startswith(("Face", "Edge")):
            return False
        job = self.panel.job
        if job is None:
            return weg[-1].startswith("Face")  # ohne Job beginnt ein Klick auf eine Fläche
        klon = vr.modell(job).Name
        return getattr(objekt, "Name", "") == klon or klon in weg


# --- Die Strategien ---------------------------------------------------------------------------


# Was passt(form, name) ergab, je Variante, Form und Fläche (_gemerkt_passt) – höchstens so viele.
_PASST = OrderedDict()
shape_caches.register(_PASST)
PASST_HOECHSTENS = 20000


_FORMEN = OrderedDict()  # id(Form) -> (Form, vierachs_huelle.form_kennung) – die Form festgehalten
shape_caches.register(_FORMEN)


def _form_kennung(form):
    """vierachs_huelle.form_kennung, je Formobjekt einmal: Sie zählt Flächen und Kanten, und der
    Assistent fragt bei einem Klick tausendfach mit derselben Form."""
    eintrag = _FORMEN.get(id(form))
    if eintrag is not None and eintrag[0] is form:
        return eintrag[1]
    kennung = vh.form_kennung(form)
    _FORMEN[id(form)] = (form, kennung)
    while len(_FORMEN) > 8:
        _FORMEN.popitem(last=False)
    return kennung


def _gemerkt_passt(passt):
    """passt(form, name) einer Strategie, gemerkt: Es hängt nur an der Form und der Fläche, und
    der Assistent fragt bei jedem Klick auf eine Fläche alle Strategien nach allen gewählten
    Flächen – am 3-Achs-Testteil stand er für acht Flächen 7 s (Bohrungen, Nuten, Wände je Klick
    neu; P-2026-10-11-66)."""

    @functools.wraps(passt)
    def gemerkt(self, form, name):
        try:
            # Mit dem, was die Frage „Wie soll die Schräge werden?“ dem Block gibt oder nimmt
            # (_Fase.gross, ohne bei den 3D-Blöcken) – sonst gälte die erste Antwort weiter.
            schluessel = (
                id(passt),
                _form_kennung(form),
                name,
                getattr(self, "gross", None),
                getattr(self, "ohne", None),
                getattr(self, "entlang", None),
                getattr(self, "rinne_vor", None),  # die Frage „Wie soll die Rinne werden?“
            )
        except Exception:  # noqa: BLE001 – keine Form: ungemerkt
            return passt(self, form, name)
        if schluessel in _PASST:
            _PASST.move_to_end(schluessel)
            return _PASST[schluessel]
        if self.kennung != "ringnut" and _ringnut_flaeche(form, name):
            # Unter dem Rand: Von oben käme kein Werkzeug hin – „Bohrung fräsen“ fräste den Rand
            # über der Sicherungsringnut auf Ø 65 auf, Räumen und Kontur ebenso (bis 0.371.2).
            _PASST[schluessel] = False
            return False
        ergebnis = passt(self, form, name)
        _PASST[schluessel] = ergebnis
        while len(_PASST) > PASST_HOECHSTENS:
            _PASST.popitem(last=False)
        return ergebnis

    return gemerkt


def _ringnut_namen(form):
    """Die Flächen aller Ringnuten der Form (ringnut_bahn, auch der nicht erreichbaren) – leer bei
    einem STL (keine Zylinder) und bei allem, was keine Form mit Flächen ist."""
    from . import stl_teil

    try:
        if stl_teil.daten(form) is not None:
            return frozenset()
        return frozenset(f for n in rnb.alle_ringnuten(form) for f in n.flaechen)
    except Exception:  # noqa: BLE001
        return frozenset()


def _ringnut_flaeche(form, name):
    """Gehört die Fläche zu einer Ringnut?"""
    return name in _ringnut_namen(form)


def _ohne_ringnuten(form, namen):
    """`namen` ohne die Flächen der Ringnuten."""
    weg = _ringnut_namen(form) if namen else frozenset()
    return [n for n in namen if n not in weg] if weg else list(namen)


def _flaechen_ohne_ringnuten(flaechen_fuer):
    """flaechen_fuer einer Strategie, die keine Ringnut fräst: ohne die Flächen der Ringnuten –
    rein wie heraus (Räumen fände sonst ihren Boden über die Taschenböden einer Wand)."""

    @functools.wraps(flaechen_fuer)
    def ohne(self, form, gewaehlte):
        if self.kennung == "ringnut" or not gewaehlte:
            return flaechen_fuer(self, form, gewaehlte)
        return _ohne_ringnuten(form, flaechen_fuer(self, form, _ohne_ringnuten(form, gewaehlte)))

    return ohne


class _Strategie:
    """Eine 2,5D-Strategie im Assistenten: ihre Texte, Felder, Vorschläge, Vorschau, Anlegen
    und Ändern. Die Schlüssel stehen wörtlich in tr(…) – so findet sie die Sprachprüfung."""

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "passt" in cls.__dict__:
            cls.passt = _gemerkt_passt(cls.__dict__["passt"])
        if "flaechen_fuer" in cls.__dict__:
            cls.flaechen_fuer = _flaechen_ohne_ringnuten(cls.__dict__["flaechen_fuer"])

    kennung = ""
    gemerkt = ""  # Parameter: der zuletzt gewählte Fräser
    nimmt_kanten = False  # bekommt auch angeklickte Kanten („Edge12“) – nur Entgraten 3D
    einsatz_reihenfolge = ()  # welcher Einsatz vorgewählt ist
    bevorzugt = wz.SCHAFTFRAESER  # diese Art vorgewählt, wenn sonst nichts entscheidet
    # mm – das Raster, in dem die Operation ihre Bahn rechnet (aufloesung.py); None: hat keins.
    aufloesung = None
    zaehler = ()  # Felder, die eine Anzahl sind (ohne Einheit) – die Leerumläufe beim Hobeln

    def aufloesung_erklaerung(self, vorschlag):
        """Die Erklärung zum Feld „Auflösung“ – Kanten haben eine eigene."""
        return tr("ba.aufloesung.tooltip", vorschlag=vorschlag)

    def titel(self):
        return ""

    def text(self):
        return ""

    def fraeser_tooltip(self):
        return ""

    def einsatz_tooltip(self):
        return ""

    def felder(self):
        """((Name, Beschriftung, Tooltip) …) der Zahlenfelder."""
        return ()

    def haken(self):
        """((Name, Beschriftung, Tooltip, Vorgabe) …) der Ja/Nein-Felder."""
        return ()

    def haken_gesperrt(self, feld, block):
        """Warum der Haken `feld` hier nicht geht (ein kurzer Satz) – None, wenn er geht."""
        return None

    def haken_gesperrt_warum(self, feld, block):
        """Warum der Haken `feld` gesperrt ist, ausführlich – für den Tooltip; None: kein Satz."""
        return None

    def haken_verborgen(self, feld, block):
        """Fehlt der Haken `feld` hier ganz (er hätte an dieser Maschine nie Sinn)?"""
        return False

    def zeit(self, bahn, vorschub, eintauchen):
        """Minuten der Vorschau (bahn.zeit über ihre Punkte, mm/min)."""
        return bn.zeit(bahn.punkte, vorschub, eintauchen)

    def passt(self, form, name):
        """Kann die Strategie etwas mit der Fläche `name` von `form` anfangen?"""
        return False

    def werkzeug_passt(self, werkzeug):
        """Arbeitet die Strategie mit diesem Werkzeug? Vorgabe: ein Fräser mit ebener Stirn."""
        form = ff.von_werkzeug(werkzeug)
        return form is not None and vp.ebener_radius(form) > 0

    def flaechen_fuer(self, form, gewaehlte):
        if self.kennung in FREIFORM_STRATEGIEN and len(gewaehlte) > 64:
            from . import stl_teil

            if stl_teil.daten(form) is not None:  # ein STL: alle Dreiecke auf einmal (W-017)
                return s3b.freiformflaechen(form, gewaehlte)
        return [name for name in gewaehlte if self.passt(form, name)]

    def vorgeschlagen(self, form, gewaehlte):
        """Ist der Haken von sich aus gesetzt?"""
        return bool(self.flaechen_fuer(form, gewaehlte))

    def moeglich(self, form, gewaehlte):
        """Geht die Strategie mit dieser Wahl überhaupt?"""
        return bool(self.flaechen_fuer(form, gewaehlte))

    def unmoeglich_text(self):
        return ""

    def vorschlag(self, feld, werkzeug, einsatz):
        return 0.0

    def platzhalter(self, feld, werkzeug, einsatz):
        if feld == "aufloesung":
            return groesse_zeigen(self.aufloesung, einheiten.LAENGE)
        return groesse_zeigen(self.vorschlag(feld, werkzeug, einsatz), einheiten.LAENGE) or "0"

    def vorschau(self, job, werkzeug, werte, flaechen):
        raise NotImplementedError

    def ergebnis_text(self, bahn, zeit):
        return ""

    def lege_an(self, job, tc, werte, flaechen):
        raise NotImplementedError

    def aendere(self, op, tc, werte, flaechen):
        raise NotImplementedError

    def ist(self, op):
        return False

    def werte_von(self, op):
        """{Feld: Wert} der Operation – zum Ändern."""
        return {}


class _Planfraesen(_Strategie):
    kennung = "planfraesen"
    aufloesung = pf.pb.SCHRITT
    gemerkt = GEMERKT_FRAESER
    tief = False  # mit „Schruppen“ schneller als mit „Planen“ (Panel, _planeinsatz_waehlen)
    # Ein Planfräser (Messerkopf) zuerst, wenn einer da ist – der Schaftfräser bleibt wählbar
    # (Manuel, 2026-11-28: „es muss beides auswöhlbar sein .. aber ja planfräser ist erstmal
    # sinnvoller“; am Gehäuse 140 × 100 plante sonst der VHM Ø 12 in 110 Zeilen, 11,6 m).
    bevorzugt = wz.PLANFRAESER

    @property
    def einsatz_reihenfolge(self):
        if self.tief:
            return (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN)
        return (wz.PLANEN, wz.SCHRUPPEN, wz.SCHLICHTEN)

    def titel(self):
        return tr("ba.planfraesen")

    def text(self):
        return tr("ba.planfraesen.text")

    def fraeser_tooltip(self):
        return tr("ba.planfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.planeinsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.aufmass"), tr("ba.aufmass.tooltip")),
        )

    def haken(self):
        return (
            (
                "von_beiden",
                tr("ba.von_beiden"),
                tr("ba.von_beiden.tooltip"),
                True,  # Manuel, 2026-11-13 (Frage 2): angehakt – „hin und her“ bleibt wählbar
            ),
            (
                "nur_gleichlauf",
                tr("ba.nur_gleichlauf"),
                tr("ba.nur_gleichlauf.tooltip"),
                False,
            ),
        )

    def passt(self, form, name):
        # Nur die Oberseite – die ebenen Flächen ganz oben am Teil (Manuel, 2026-10-17:
        # „planfräsen ... ist für mich wenn ich ein bauteil habe das in z 4 mm aufmass hat .. dann
        # kann ich das planfräsen“; eine Kontur herausarbeiten ist Konturfräsen). Den Boden einer
        # Tasche, einer Nut oder eines Absatzes räumt das Räumen (2026-10-16: „das gehört schon
        # eher zum raeumen“).
        if not hf.ebenen_oben(form, [name]):
            return False
        # Rundum offen: an ihrem äußeren Rand steht nirgends eine Wand über ihr – die Oberseite,
        # auch mit einem Zapfen darauf (eine Insel); ein Absatz hat an einer Seite eine Wand.
        return hf.wand_anteil(form, name) <= OFFEN_HOECHSTENS

    def vorgeschlagen(self, form, gewaehlte):
        return not gewaehlte or bool(self.flaechen_fuer(form, gewaehlte))

    def moeglich(self, form, gewaehlte):
        # Ohne ebene Fläche die Oberseite; sind nur Böden von Taschen und Nuten gewählt, nicht.
        ebene = [n for n in gewaehlte if hf.ebenen_oben(form, [n])]
        return not ebene or bool(self.flaechen_fuer(form, gewaehlte))

    def unmoeglich_text(self):
        return tr("ba.planfraesen.eingeschlossen")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            return einsatz.ap if einsatz is not None and einsatz.ap > 0 else pf.ZUSTELLUNG
        if feld == "zeilenabstand":
            if werkzeug is None:
                return 0.0
            return vplan.zeilenabstand_vorschlag(werkzeug, einsatz, ff.von_werkzeug(werkzeug))
        return pf.AUFMASS

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für planfraesen.vorschau nach Job und Modell."""
        return (
            ff.von_werkzeug(werkzeug),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            list(flaechen),
        ), {
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "eintauchwinkel": _eintauchwinkel(werkzeug),
            "nur_gleichlauf": werte.get("nur_gleichlauf", False),
            "beidseitig": werte.get("von_beiden", True),
            "stand": werte.get("materialstand"),
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return pf.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie)."""
        return "strategie", ("planfraesen", *self._argumente(werkzeug, werte, flaechen))

    def ergebnis_text(self, bahn, zeit):
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        zeilen = tr("ba.zahl.zeile") if bahn.zeilen == 1 else tr("ba.zahl.zeilen", n=bahn.zeilen)
        if bahn.flaechen > 1:
            flaechen = tr("ba.zahl.flaechen", n=bahn.flaechen)
            text = tr(
                "ba.ergebnis_flaechen", flaechen=flaechen, lagen=lagen, zeilen=zeilen, zeit=zeit
            )
        else:
            text = tr("ba.ergebnis", lagen=lagen, zeilen=zeilen, zeit=zeit)
        # Die Zeilenrichtung ist gerechnet, nicht geraten: beide Richtungen, die schnellere –
        # und wie viel langsamer die andere wäre (Grundsatz 0: die Zeit entscheidet).
        richtungen = set(bahn.richtungen)
        if bahn.zeit_andere is None or len(richtungen) != 1 or bahn.zeit <= 0:
            return text
        laengs_x = richtungen.pop()
        richtung, andere = ("X", "Y") if laengs_x else ("Y", "X")
        prozent = int(round((bahn.zeit_andere / bahn.zeit - 1.0) * 100.0))
        if prozent < 1:
            return tr("ba.richtung.gleich", text=text, richtung=richtung, andere=andere)
        mal = _mal_so_lang(prozent)
        if mal:
            return tr(
                "ba.richtung.langsamer.mal", text=text, richtung=richtung, andere=andere, mal=mal
            )
        return tr(
            "ba.richtung.langsamer", text=text, richtung=richtung, andere=andere, prozent=prozent
        )

    def lege_an(self, job, tc, werte, flaechen):
        return pf.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            flaechen=flaechen,
            nur_gleichlauf=werte.get("nur_gleichlauf", False),
            beidseitig=werte.get("von_beiden", True),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        pf.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            flaechen=flaechen,
            nur_gleichlauf=werte.get("nur_gleichlauf", False),
            beidseitig=werte.get("von_beiden", True),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return pf.ist_planfraesen(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "nur_gleichlauf": bool(getattr(op, "NurGleichlauf", False)),
            "von_beiden": bool(getattr(op, "VonBeidenSeiten", False)),
        }


class _Raeumen(_Strategie):
    kennung = "raeumen"
    aufloesung = ra.rb.SCHRITT
    gemerkt = GEMERKT_RAEUMFRAESER
    einsatz_reihenfolge = (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN)

    def titel(self):
        return tr("ba.raeumen")

    def text(self):
        return tr("ba.raeumen.text")

    def fraeser_tooltip(self):
        return tr("ba.raeumfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.raeumeinsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.raeumen.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.aufmass_wand"), tr("ba.aufmass_wand.tooltip")),
            ("aufmass_boden", tr("ba.aufmass_boden"), tr("ba.aufmass_boden.tooltip")),
        )

    def haken(self):
        # Schlichten und Messstopp danach hat der eigene Block „Schlichten danach“
        # (_SchlichtenDanach; bis 0.126.0 zwei Haken hier). Vorbohren: Manuel, 2026-10-25,
        # Frage 4: „wenn in dem magazin ein passender bohrer vorhanden ist kann man doch vorbohren
        # ... kein problem .. zumidnest sollte man es erfragen“ – vorbelegt an, nur mit Bohrer.
        return (
            ("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),
            ("vorbohren", tr("ba.raeumen.vorbohren"), tr("ba.raeumen.vorbohren.tooltip"), True),
        )

    def haken_gesperrt(self, feld, block):
        if feld != "vorbohren":
            return None
        fraeser = block.fraeser()
        if fraeser is None or block.panel._vorbohrer(fraeser) is not None:
            return None
        return tr(
            "ba.raeumen.vorbohren.kein_bohrer",
            von=groesse_zeigen(fraeser.durchmesser, einheiten.LAENGE, 1) or "0",
            bis=groesse_zeigen(
                fraeser.durchmesser * VORBOHRER_HOECHSTENS, einheiten.LAENGE, 1
            ) or "0",
        )  # fmt: skip

    def passt(self, form, name):
        return bool(hf.ebenen_oben(form, [name])) or bool(kb.waende(form, [name]))

    def flaechen_fuer(self, form, gewaehlte):
        """Die ebenen Flächen nach oben – und die Böden der Taschen, deren Wände gewählt sind.
        Nicht den Boden einer Bohrung: Den fräst „Bohrung fräsen“. Dazu die Wände, die durch das
        Teil gehen, wenn nur Wände gewählt sind: Unter ihnen räumt es bis an die Unterkante
        (raeumen.durch_ebenen; Manuel, 2026-10-17, Frage 4: „Ja, Räumen tritt an“ – gegen die
        Kontur, die Zeit entscheidet)."""
        ebenen = [
            name
            for name in gewaehlte
            if hf.ebenen_oben(form, [name]) and bb.bohrung_ueber_boden(form, name) is None
        ]
        waende = [name for name in gewaehlte if name not in ebenen and kb.waende(form, [name])]
        for boden in rb.taschenboeden(form, waende):
            if boden not in ebenen and bb.bohrung_ueber_boden(form, boden) is None:
                ebenen.append(boden)
        # Wände bis zur Unterkante: Darunter räumt es bis durch – auch neben Böden („Alles aus
        # dieser Aufspannung“, ein Deckel mit Oberseite und Außenwänden). Manuel, 2026-10-18
        # (W-033/W-034, Grundsatz 5): von außen über alles, keine Luft – die Kontur schruppt
        # diese Wände nicht noch einmal (_flaechen), „Schlichten danach“ macht sie fertig.
        durch = [name for name in waende if ra.durchgehend(form, name)]
        if durch:
            ebenen.extend(f for f in _durch_gebiete(form, tuple(durch)) if f not in ebenen)
        return ebenen

    def vorgeschlagen(self, form, gewaehlte):
        # Von sich aus nur für ebene Flächen (die Oberseite ohne Wahl); für gewählte
        # Taschenwände bleibt die Kontur der Vorschlag – Räumen lässt sich dazu anhaken. Nicht
        # für den Boden eines Lochs: Den fräst „Bohrung fräsen“, und das Räumen nähme ohne
        # eigene Fläche die Oberseite – am Loch in der Schräge räumte es die ganze Schräge mit.
        # Auch für Wände durch das Teil, die eine offene Tasche einschließen (raeumen.
        # _offene_taschen): Die Kehlnut auf der Seite liegend räumt der Schaftfräser in Lagen,
        # „Schlichten danach“ macht die Rundung – die Kontur fuhr dort 36 % Luft und 57 mm doppelt.
        return (
            not gewaehlte
            or any(
                hf.ebenen_oben(form, [name]) and bb.bohrung_ueber_boden(form, name) is None
                for name in gewaehlte
            )
            or _offene_tasche(form, gewaehlte)
        )

    def moeglich(self, form, gewaehlte):
        return True  # ohne ebene Fläche die Oberseite

    def unmoeglich_text(self):
        return tr("ba.raeumen.keine_flaeche")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            return einsatz.ap if einsatz is not None and einsatz.ap > 0 else ra.ZUSTELLUNG
        if feld == "zeilenabstand":
            if werkzeug is None or werkzeug.durchmesser <= 0:
                return 0.0
            r = werkzeug.durchmesser / 2
            ae = einsatz.ae if einsatz is not None and einsatz.ae > 0 else r / 4
            return min(ae, r)
        if feld == "aufmass":
            return ra.AUFMASS
        return 0.0  # Aufmaß am Boden: die Fläche ist fertig

    def _argumente(self, werkzeug, werte, flaechen):
        """(Form, Zustellung, Zeilenabstand, Aufmaß, Flächen, Schlüsselwörter) für
        raeumen.vorschau_fuer_assistent."""
        weiter = {
            "aufmass_boden": werte["aufmass_boden"],
            "gleichlauf": werte["gleichlauf"],
            "schneidenlaenge": float(werkzeug.schneidenlaenge or 0.0),
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "eintauchwinkel": _eintauchwinkel(werkzeug),
            "stand": werte.get("materialstand"),
            "variante": werte.get("variante"),
            "freivorschub": werte.get("freivorschub", ra.FREIVORSCHUB),
            "eng_lassen": bool(werte.get("eng_lassen", False)),
            "nur_eng": float(werte.get("nur_eng", 0.0)),
        }
        if werte.get("voll_ap"):  # das ap der Vollnut (nut_bahn.voll_ap)
            weiter["voll_ap"] = float(werte["voll_ap"])
        if werte.get("boden_rest"):  # der Grund der Dichtnut fürs Hobeln (BearbeitungPanel._zusatz)
            weiter["boden_rest"] = tuple(werte["boden_rest"])
        if werte.get("vorbohren") and werte.get("vorbohrer"):
            weiter["vorbohren"] = werte["vorbohrer"]  # raeumen.vorschau_fuer_assistent
        return (
            ff.von_werkzeug(werkzeug),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            list(flaechen),
            weiter,
        )

    def vorschau(self, job, werkzeug, werte, flaechen):
        *argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return ra.vorschau_fuer_assistent(job, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """(Funktion in bearbeitung_vorschau, ihre Argumente nach Dokument und Job und vor der
        Zeit) – die Vorschau in einem Nebenrechner (P-2026-10-11-23)."""
        return "raeumen", self._argumente(werkzeug, werte, flaechen)

    def ergebnis_text(self, bahn, zeit):
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        if bahn.variante == "adaptiv":
            ringe = tr("ba.zahl.adaptiv")  # die Zahl seiner Bahnen sagt nichts
        elif bahn.variante == rb.STICHE:
            ringe = tr("ba.zahl.stiche", n=bahn.laeufe)  # Manuels Räumen: Stiche und Ringe
        else:
            ringe = tr("ba.zahl.ring") if bahn.ringe == 1 else tr("ba.zahl.ringe", n=bahn.ringe)
        if bahn.flaechen > 1:
            flaechen = tr("ba.zahl.flaechen", n=bahn.flaechen)
            text = tr(
                "ba.ergebnis_raeumen_flaechen",
                flaechen=flaechen,
                lagen=lagen,
                ringe=ringe,
                zeit=zeit,
            )
        else:
            text = tr("ba.ergebnis_raeumen", lagen=lagen, ringe=ringe, zeit=zeit)
        # Ringe wären schneller gewesen, halten die Last aber nicht (Manuel, 2026-10-02: die
        # schnellste gewinnt nur, wenn der ae im Rahmen bleibt) – das Fenster sagt es.
        ueberlastet = getattr(bahn, "ueberlastet", None) or {}
        schneller = [v for v in ueberlastet if 0 < bahn.zeiten.get(v, 0.0) < bahn.zeit]
        if not getattr(bahn, "haelt", True):
            last = dezimal(f"{ueberlastet.get(bahn.variante, 0.0):.1f}")
            text = tr("ba.raeumen.haelt_nicht", text=text, last=last)
        elif schneller:
            variante = min(schneller, key=lambda v: bahn.zeiten[v])
            prozent = int(round((1.0 - bahn.zeiten[variante] / bahn.zeit) * 100.0))
            last = dezimal(f"{ueberlastet[variante]:.1f}")
            text = tr("ba.raeumen.ueberlastet", text=text, prozent=prozent, last=last)
        if getattr(bahn, "gebremst", 0):
            langsam = min(p.anteil for p in bahn.punkte if not p.eilgang)
            text = tr(
                "ba.raeumen.gebremst",
                text=text,
                saetze=bahn.gebremst,
                prozent=int(round(langsam * 100.0)),
            )
        vorbohren = getattr(bahn, "vorbohren", None)
        if vorbohren is not None:
            werte = {
                "n": len(vorbohren.stellen),
                "d": groesse_zeigen(vorbohren.durchmesser, einheiten.LAENGE, 1) or "0",
                "tiefe": groesse_zeigen(vorbohren.tiefe, einheiten.LAENGE, 0) or "0",
                "zeit": dezimal(f"{vorbohren.zeit:.1f}"),
            }
            if len(vorbohren.stellen) == 1:
                text += ". " + tr("ba.raeumen.vorbohren.ein_loch", **werte)
            else:
                text += ". " + tr("ba.raeumen.vorbohren.loecher", **werte)
            # Adaptiv braucht seinen Kreis für die Helix (1,8 R) frei und fährt sie trotzdem – das
            # Loch nimmt ihr nur die Mitte ab; die Ringe tauchen ins Loch senkrecht ein.
            if vorbohren.geholfen > 0:
                text += " " + tr("ba.raeumen.vorbohren.senkrecht")
            else:
                text += " " + tr("ba.raeumen.vorbohren.helix")
            if vorbohren.zu_kurz:
                text += " " + tr("ba.raeumen.vorbohren.zu_kurz")
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return ra.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["aufmass_boden"],
            werte["gleichlauf"],
            flaechen=flaechen,
            variante=werte.get("variante", "automatisch"),
            freivorschub=werte.get("freivorschub", ra.FREIVORSCHUB),
            eng_lassen=bool(werte.get("eng_lassen", False)),
            nur_eng=float(werte.get("nur_eng", 0.0)),
            boden_rest=tuple(werte.get("boden_rest") or ()),
            voll_ap=float(werte.get("voll_ap", 0.0) or 0.0),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        ra.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["aufmass_boden"],
            werte["gleichlauf"],
            flaechen=flaechen,
            variante=werte.get("variante"),
            freivorschub=werte.get("freivorschub"),
            eng_lassen=werte.get("eng_lassen"),
            nur_eng=werte.get("nur_eng"),
            voll_ap=float(werte.get("voll_ap", 0.0) or 0.0),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return ra.ist_raeumen(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "aufmass_boden": float(op.AufmassBoden),
            "gleichlauf": bool(op.Gleichlauf),
        }


class _Tauchfraesen(_Strategie):
    """Tauchfräsen (tauchfraesen.py; Plan C2, Manuel, 2026-10-31, zum Bild: „ja.. so ists ok“):
    senkrecht Stelle an Stelle ins Volle, von der Mitte nach außen. Ein anderer Weg als Räumen
    für dieselben Böden (das Panel hakt das eine ab, wenn das andere angehakt wird) – von sich aus
    bleibt es beim Räumen (Gedächtnis „Strategiewahl erst besprechen“). Was an den Wänden
    zwischen den Stellen stehen bleibt, nimmt die Kontur (sie rechnet mit dem Materialstand)."""

    kennung = "tauchfraesen"
    # Manuel, 2026-10-31: „kann man das so machen das man die auch nutzen kann .. aber erst wenn man
    # einen hacken gesetzt hat vonwegen "werkzeuge nehmen die dafür nciht geeignet sind"“ – dann
    # jeder Wendeplattenbohrer, mit BRILLE_UNGEPRUEFT Vorschub an den überlappenden Stellen.
    auch_ungeeignete = False
    _anteil = 1.0  # der Vorschubanteil der letzten Vorschau (für ihren Satz)
    # Ein Wendeplattenbohrer (Brillenbohrung) bringt nur den Einsatz „Bohren“ mit.
    einsatz_reihenfolge = (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN, wz.BOHREN)

    def titel(self):
        return tr("ba.tauchfraesen")

    def text(self):
        return tr("ba.tauchfraesen.text")

    def fraeser_tooltip(self):
        return tr("ba.tauchfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.raeumeinsatz.tooltip")

    def felder(self):
        return (
            ("schritt", tr("ba.tauchfraesen.schritt"), tr("ba.tauchfraesen.schritt.tooltip")),
            ("aufmass", tr("ba.aufmass_wand"), tr("ba.aufmass_wand.tooltip")),
            ("aufmass_boden", tr("ba.aufmass_boden"), tr("ba.aufmass_boden.tooltip")),
        )

    def haken_umgeschaltet(self, block, feld, an):
        """„Auch nicht freigegebene Werkzeuge“: die Auswahl des Werkzeugs neu."""
        if feld == "ungeeignete":
            self.auch_ungeeignete = bool(an)
            block.fraeser_fuellen(block.panel.bibliothek, block.panel.werkstoff())

    def werkzeug_passt(self, werkzeug):
        """Ein Fräser mit ebener Stirn, der ins Volle tauchen darf: nicht ausdrücklich „nicht
        mittenschneidend“ (Werkzeug.faehigkeiten; unbekannt zählt als ja) – oder ein Bohrer, für
        den der Hersteller die Brillenbohrung nennt (Manuel, 2026-10-31: „ja wenn das vom
        hersteller die genannte methode ist“)."""
        faehig = getattr(werkzeug, "faehigkeiten", None) or {}
        if werkzeug.art == wz.BOHRER:
            return brillenbohrer(werkzeug) or (
                self.auch_ungeeignete and wendeplattenbohrer(werkzeug)
            )
        if faehig.get("mittenschneidend") is False and not faehig.get("tauchfraesen"):
            return False
        return super().werkzeug_passt(werkzeug)

    def passt(self, form, name):
        return bool(hf.ebenen_oben(form, [name])) or bool(kb.waende(form, [name]))

    def flaechen_fuer(self, form, gewaehlte):
        """Die ebenen Flächen nach oben – und die Böden der Taschen, deren Wände gewählt sind;
        nicht den Boden einer Bohrung."""
        ebenen = [
            name
            for name in gewaehlte
            if hf.ebenen_oben(form, [name]) and bb.bohrung_ueber_boden(form, name) is None
        ]
        waende = [name for name in gewaehlte if name not in ebenen and kb.waende(form, [name])]
        for boden in rb.taschenboeden(form, waende):
            if boden not in ebenen and bb.bohrung_ueber_boden(form, boden) is None:
                ebenen.append(boden)
        return ebenen

    def haken(self):
        # Manuel, 2026-10-31, zum Bild: „Stelle 1 in der Mitte (dort vorgebohrt)“ – vorbelegt an,
        # nur mit einem Bohrer im Magazin.
        return (
            (
                "vorbohren",
                tr("ba.tauchfraesen.vorbohren"),
                tr("ba.tauchfraesen.vorbohren.tooltip"),
                True,
            ),
            (
                "ungeeignete",
                tr("ba.tauchfraesen.ungeeignete"),
                tr("ba.tauchfraesen.ungeeignete.tooltip"),
                False,
            ),
        )

    def haken_gesperrt(self, feld, block):
        if feld != "vorbohren":
            return None
        fraeser = block.fraeser()
        if fraeser is not None and fraeser.art == wz.BOHRER:
            return tr("ba.tauchfraesen.vorbohren.selbst")
        if fraeser is None or block.panel._tauch_vorbohrer(fraeser) is not None:
            return None
        return tr(
            "ba.tauchfraesen.vorbohren.kein_bohrer",
            d=groesse_zeigen(fraeser.durchmesser, einheiten.LAENGE, 1) or "0",
        )

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ein Weg zum Anhaken, nicht der Vorschlag

    def unmoeglich_text(self):
        return tr("ba.raeumen.keine_flaeche")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "schritt":
            if werkzeug is None or werkzeug.durchmesser <= 0:
                return 0.0
            return round(tfr.SCHRITT_ANTEIL * werkzeug.durchmesser, 1)
        if feld == "aufmass":
            return tfr.AUFMASS
        return 0.0

    def vorschau(self, job, werkzeug, werte, flaechen):
        self._anteil = float(werte.get("anteil", 1.0))  # vom Panel (_zusatz)
        if werkzeug.art == wz.BOHRER:
            radius = float(werkzeug.durchmesser) / 2.0
        else:
            form = ff.von_werkzeug(werkzeug)
            if form is None or vp.ebener_radius(form) <= 0:
                raise ValueError(tr("nt.fehler.form"))
            radius = float(form.radius)
        return tfr.bahn_fuer(
            job,
            job.Model.Group,
            radius,
            list(flaechen),
            aufmass=werte["aufmass"],
            aufmass_boden=werte["aufmass_boden"],
            schritt=werte["schritt"] or None,
            schneidenlaenge=float(werkzeug.schneidenlaenge or 0.0),
            vorbohren=werte.get("vorbohrer") if werte.get("vorbohren") else None,
            anteil_ueberlappt=self._anteil,
        )

    def ergebnis_text(self, bahn, zeit):
        text = (
            tr("ba.ergebnis_tauchfraesen.eins", stellen=bahn.stellen, lagen=1, zeit=zeit)
            if bahn.lagen == 1
            else tr("ba.ergebnis_tauchfraesen", stellen=bahn.stellen, lagen=bahn.lagen, zeit=zeit)
        )
        if self._anteil == tfr.BRILLE_UNGEPRUEFT:
            text += ". " + tr(
                "ba.tauchfraesen.ungeprueft", anteil=f"{tfr.BRILLE_UNGEPRUEFT * 100:.0f}"
            )
        vorbohren = getattr(bahn, "vorbohren", None)
        if vorbohren is not None:
            werte = {
                "n": len(vorbohren.stellen),
                "d": groesse_zeigen(vorbohren.durchmesser, einheiten.LAENGE, 1) or "0",
                "tiefe": groesse_zeigen(vorbohren.tiefe, einheiten.LAENGE, 0) or "0",
                "zeit": dezimal(f"{vorbohren.zeit:.1f}"),
            }
            if len(vorbohren.stellen) == 1:
                text += ". " + tr("ba.raeumen.vorbohren.ein_loch", **werte)
            else:
                text += ". " + tr("ba.raeumen.vorbohren.loecher", **werte)
            if vorbohren.zu_kurz:
                text += " " + tr("ba.raeumen.vorbohren.zu_kurz")
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return tfr.lege_an(
            job,
            tc,
            flaechen,
            werte["aufmass"],
            werte["aufmass_boden"],
            werte["schritt"],
            anteil=float(werte.get("anteil", 1.0)),
        )

    def aendere(self, op, tc, werte, flaechen):
        tfr.aendere(
            op,
            tc,
            flaechen,
            werte["aufmass"],
            werte["aufmass_boden"],
            werte["schritt"],
            anteil=float(werte.get("anteil", 1.0)),
        )

    def ist(self, op):
        return tfr.ist_tauchfraesen(op)

    def werte_von(self, op):
        return {
            "schritt": float(op.Schritt),
            "aufmass": float(op.Aufmass),
            "aufmass_boden": float(op.AufmassBoden),
        }


def brillenbohrer(werkzeug):
    """Nennt der Hersteller für den Bohrer die Brillenbohrung (Werkzeug.faehigkeiten
    „bohrverwendung“)?"""
    faehig = getattr(werkzeug, "faehigkeiten", None) or {}
    return "brillenbohrung" in (faehig.get("bohrverwendung") or [])


def wendeplattenbohrer(werkzeug):
    """Ein Bohrer mit Wendeplatten (Fähigkeit „wendeplatten“ oder Schneidstoff WSP)?"""
    faehig = getattr(werkzeug, "faehigkeiten", None) or {}
    return werkzeug.art == wz.BOHRER and (
        bool(faehig.get("wendeplatten")) or werkzeug.schneidstoff == wz.WSP
    )


class _RestRaeumen(_Raeumen):
    """Rest räumen (W-013 T3, B-007): räumt mit einem kleineren Fräser die Taschen, in die der
    Fräser des Räumens nicht passt – ein zweites „Räumen“, nur dort, gleich nach dem ersten.
    Welche Taschen das sind, sagt die Vorschau des Räumens (Raeumbahn.ausgelassen); Haken und
    Fräser setzt das Fenster (BearbeitungPanel._restraeumen_einrichten)."""

    kennung = "restraeumen"
    gemerkt = GEMERKT_RESTRAEUMFRAESER

    def titel(self):
        return tr("ba.restraeumen")

    def text(self):
        return tr("ba.restraeumen.text")

    def haken(self):
        return (("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),)

    def vorgeschlagen(self, form, gewaehlte):
        return False  # nach der Vorschau des Räumens: _restraeumen_einrichten

    def moeglich(self, form, gewaehlte):
        return False  # erst, wenn das Räumen eine Tasche auslässt

    def unmoeglich_text(self):
        return tr("ba.restraeumen.nicht")

    def ist(self, op):
        return False  # zum Ändern ist es ein Räumen wie jedes


def _wand_vorfraesen_breite(job, aufmass_wand):
    """„Passung – erst vorfräsen“ (Schlichten danach): so breit kann neben einer Wand höchstens
    Rohteil stehen – das Aufmaß dazu, wie weit das Rohteil seitlich über das Teil steht. 0, wenn es
    nicht weiter steht als das Aufmaß (dann gibt es nichts vorzufräsen)."""
    rohteil = getattr(getattr(job, "Stock", None), "Shape", None)
    try:
        teil = _teil_im_job(job)
    except Exception:  # noqa: BLE001 – ohne Teil: nichts vorzufräsen
        return 0.0
    if rohteil is None or rohteil.isNull() or teil is None or teil.isNull():
        return 0.0
    r, t = rohteil.BoundBox, teil.BoundBox
    ueber = max(t.XMin - r.XMin, r.XMax - t.XMax, t.YMin - r.YMin, r.YMax - t.YMax, 0.0)
    if ueber <= 1e-3:
        return 0.0
    return float(aufmass_wand) + ueber


class _Schlichtbahn:
    """Die Vorschau von „Schlichten danach“: der Boden (raeumen_bahn.Raeumbahn oder None) und die
    Wände (kontur_bahn-Bahn oder None) hintereinander – `punkte` für Zeit und Materialstand."""

    def __init__(
        self,
        boden,
        wand,
        waende,
        aufmass_boden,
        aufmass_wand,
        messstopp,
        ring=None,
        ringe=(),
        eng=None,
        enge=(),
    ):
        self.boden = boden
        self.wand = wand
        self.kontur_waende = list(waende) if wand is not None else []  # die fährt die Kontur
        self.waende = list(self.kontur_waende)  # alle, die auf Maß kommen (für den Satz)
        # Die Ringnuten: ihre Wände macht eine Nut „nur schlichten“ (nut_bahn.Nutwerte) auf Maß –
        # die Kontur führe nur die senkrechten (an Manuels Messspitzenhalter nicht die Fase).
        self.ring = ring
        self.ringe = list(ringe) if ring is not None else []
        # Die Nuten, in die der Fräser des Schlichtens nicht passt (am C-Ring Ø 12 in der 10 mm
        # breiten Nut – die Kontur führe an der einen Wand durch die andere, W-029): ihre Wände
        # schlichtet eine Nut „nur schlichten“ mit dem Fräser der Nut.
        self.eng = eng
        self.enge = list(enge) if eng is not None else []
        self.aufmass_boden = aufmass_boden
        self.aufmass_wand = aufmass_wand
        self.messstopp = messstopp
        self.punkte = (
            list(getattr(boden, "punkte", []))
            + list(getattr(wand, "punkte", []))
            + list(getattr(ring, "punkte", []))
            + list(getattr(eng, "punkte", []))
        )


class _SchlichtenDanach(_Strategie):
    """Schlichten danach (Spezifikation Strategien 12.4, Option A – Manuel, 2026-10-02: „genau
    so“): nach dem Räumen mit eigenem Fräser und Einsatz erst der Boden, dann die Wände, davor
    auf Wunsch ein Messstopp. Der Boden: ein Räumen ohne Aufmaß am Boden auf dem Material, das
    das Räumen ließ – eine Lage, die Ringe des Räumens oder adaptiv, mit dem Zeilenabstand des
    Felds (leer: der halbe Fräserdurchmesser); es lässt das Aufmaß an den Wänden stehen. Die
    Wände: eine Kontur mit Breite = Aufmaß (nur der Zug an der Wand) bis auf den fertigen Boden,
    in Lagen mit der Zustellung des Einsatzes – unten bleibt keine Stufe. Welche Flächen, gibt
    das Fenster vor (BearbeitungPanel._schlichten_danach_zusatz): die Böden, die das Räumen räumt,
    die Wände um sie – ohne die, die die Kontur fährt. Möglich ist der Block, sobald das Räumen
    angehakt ist (BearbeitungPanel._schlichten_danach_einrichten)."""

    kennung = "schlichtendanach"
    gemerkt = GEMERKT_SCHLICHTFRAESER
    einsatz_reihenfolge = (wz.SCHLICHTEN, wz.SCHRUPPEN, wz.PLANEN)

    def titel(self):
        return tr("ba.schlichten_danach")

    def text(self):
        return tr("ba.schlichten_danach.text")

    def fraeser_tooltip(self):
        return tr("ba.schlichten_danach.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.schlichten_danach.einsatz.tooltip")

    def felder(self):
        return (
            (
                "zustellung",
                tr("ba.schlichten_danach.zustellung"),
                tr("ba.schlichten_danach.zustellung.tooltip"),
            ),
            (
                "zeilenabstand",
                tr("ba.schlichten_danach.zeilenabstand"),
                tr("ba.schlichten_danach.zeilenabstand.tooltip"),
            ),
            # Der Rest nach diesem Gang – „Weiter bearbeiten“ trägt ihn ein (aufmass_setzen):
            # zwei gleiche Schnitte mit Messen dazwischen (Manuel, 2026-11-14).
            (
                "aufmass",
                tr("ba.schlichten_danach.rest"),
                tr("ba.schlichten_danach.rest.tooltip"),
            ),
        )

    def haken(self):
        return (
            ("boden", tr("ba.schlichten_danach.boden_haken"), tr("ba.schlichten_danach.boden_haken.tooltip"), True),
            ("waende", tr("ba.schlichten_danach.waende_haken"), tr("ba.schlichten_danach.waende_haken.tooltip"), True),
            ("messstopp", tr("ba.schlichten_danach.messstopp"), tr("ba.schlichten_danach.messstopp.tooltip"), False),
            # Manuel, 2026-11-28: „Wichtig bei sowas ist finde ich immer das man einen auf maximal
            # schneiden tiefe eine Leergang fahren kann bei dem Mass was man messen will“ – vor
            # dem Messstopp einmal auf voller Schneidentiefe am Aufmaß entlang (die Wand hat nach
            # den Zustellungen Stufen, der Fräser drückt weg). Neu als Haken, angehakt.
            (
                "leergang", tr("ba.schlichten_danach.leergang"),
                tr("ba.schlichten_danach.leergang.tooltip"), True,
            ),
            ("korrektur", tr("ba.kontur.korrektur"), tr("ba.kontur.korrektur.tooltip"), False),
            # Manuel, 2026-11-28, zur Außenwand, an der das Räumen nichts nahm und der Schlichtzug
            # das ganze Rohteil-Aufmaß in einem nahm: „wenn es eine passung ist nicht in ordnung
            # wenn es keine passung ist ist das ok so ... muss auswählbar sein“. Aus wie bisher.
            (
                "passung", tr("ba.schlichten_danach.passung"),
                tr("ba.schlichten_danach.passung.tooltip"), False,
            ),
        )  # fmt: skip

    def haken_umgeschaltet(self, block, feld, an):
        """„Passung“ an/aus: Ohne eigene Wahl richtet sich „Wie soll die Nut werden?“ danach
        (BearbeitungPanel._nut_vorbelegt) – Fräser und Aufmaß der Nut neu."""
        panel = block.panel
        if feld != "passung" or panel.job is None or panel._fuellt:
            return
        if panel._weg.get("nut") is None:
            panel._nut_werkzeuge(vr.modell(panel.job).Shape)

    def vorgeschlagen(self, form, gewaehlte):
        return False  # von Hand, wenn das Räumen Aufmaß lässt

    def moeglich(self, form, gewaehlte):
        return False  # erst mit dem Räumen: _schlichten_danach_einrichten

    def unmoeglich_text(self):
        return tr("ba.schlichten_danach.nicht")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            if einsatz is not None and einsatz.ap > 0:
                return einsatz.ap
            return float(getattr(werkzeug, "schneidenlaenge", 0.0) or 0.0) or ra.ZUSTELLUNG
        if feld == "zeilenabstand":
            if werkzeug is None or werkzeug.durchmesser <= 0:
                return 0.0
            return werkzeug.durchmesser / 2  # der Boden: breit, er ist dünn
        return 0.0

    def vorschau(self, job, werkzeug, werte, flaechen):
        form = ff.von_werkzeug(werkzeug)
        stand = werte.get("materialstand")
        schneide = float(werkzeug.schneidenlaenge or 0.0)
        winkel = _eintauchwinkel(werkzeug)  # _schlichten_danach_anlegen nimmt denselben
        aufmass_boden = float(werte.get("aufmass_boden", 0.0))
        aufmass_wand = float(werte.get("aufmass_wand", 0.0))
        gang_rest = max(float(werte.get("aufmass", 0.0) or 0.0), 0.0)  # bleibt nach diesem Gang
        boeden = list(werte.get("boden_flaechen") or [])
        waende = list(werte.get("wand_flaechen") or [])
        boden = wand = vor = None
        breite = _wand_vorfraesen_breite(job, aufmass_wand) if werte.get("passung") else 0.0
        if werte["waende"] and waende and breite > 0:
            # Passung: erst auf das Aufmaß vorfräsen – so viele Versätze, wie Rohteil neben der
            # Wand steht (wo das Räumen es schon nahm, fährt die Kontur dort nicht: Materialstand),
            # dann der Schlichtzug mit gleichbleibendem Span.
            try:
                vor = ko.vorschau(
                    job, job.Model.Group, form, werte["zustellung"],
                    werte["zeilenabstand"] or float(form.radius), aufmass_wand, False, waende,
                    breite=breite, schneidenlaenge=schneide, stand=stand, eintauchwinkel=winkel,
                )  # fmt: skip
            except ValueError:  # mst.SchonWeg: nichts mehr da – dann wie ohne Haken
                vor = None
            if vor is not None and stand is not None:
                stand = mst.mit_bahn(stand, self.titel(), vor.punkte, form)
        leer = None
        if (
            werte.get("leergang")
            and werte.get("messstopp")
            and werte["waende"]
            and waende
            and aufmass_wand > 0
        ):
            # Der Leergang vor dem Messstopp: ein Schlichtzug der Kontur genau beim Aufmaß (Rest =
            # Aufmaß, keine Schruppbahn: Breite = Aufmaß) – in einem Zug über die ganze Höhe,
            # höchstens die Schneidenlänge je Zug, nie tiefer als die Wand. Er nimmt nur, was
            # Stufen und Wegdrücken stehen ließen; gemessen wird danach genau dieses Maß. Auch
            # nach „Passung – erst vorfräsen“: An der Außenwand, an der das Räumen nichts nahm,
            # fährt dessen Kontur nur ihre Lagen (ihr Zug über die ganze Höhe kommt erst mit
            # einem Materialstand, der dort schon etwas fehlen sieht, kontur_bahn._mit_stand).
            # Nur, wo gemessen wird: die Nut, wenn „Schlichten danach“ auch anderes fertig macht
            # (_schlichten_danach_zusatz); sonst alle Wände.
            leer_waende = [w for w in werte.get("leergang_waende") or () if w in waende] or waende
            try:
                leer = ko.vorschau(
                    job, job.Model.Group, form, werte["zustellung"], aufmass_wand, aufmass_wand,
                    True, leer_waende, breite=aufmass_wand, schneidenlaenge=schneide, stand=stand,
                    rest=aufmass_wand, eintauchwinkel=winkel,
                )  # fmt: skip
            except ValueError:  # mst.SchonWeg: an den Wänden steht nichts mehr
                leer = None
            if leer is not None and stand is not None:
                stand = mst.mit_bahn(stand, self.titel(), leer.punkte, form)
        if werte["boden"] and boeden and aufmass_boden > 0:
            try:
                boden = ra.vorschau(
                    job, job.Model.Group, form, werte["zustellung"], werte["zeilenabstand"],
                    aufmass_wand, boeden, aufmass_boden=gang_rest, gleichlauf=werte["gleichlauf"],
                    schneidenlaenge=schneide, vorschub=werte.get("vorschub", 0.0),
                    eintauchen=werte.get("eintauchen", 0.0), stand=stand,
                    boden_rest=tuple(werte.get("boden_rest") or ()), eintauchwinkel=winkel,
                )  # fmt: skip
            except mst.SchonWeg:
                boden = None
        if werte["waende"] and waende and aufmass_wand > 0:
            try:
                wand = ko.vorschau(
                    job, job.Model.Group, form, werte["zustellung"], aufmass_wand, aufmass_wand,
                    True, waende, breite=aufmass_wand, schneidenlaenge=schneide, stand=stand,
                    rest=gang_rest, waende_rest=tuple(werte.get("waende_rest") or ()),
                    eintauchwinkel=winkel,
                )  # fmt: skip
            except mst.SchonWeg:
                wand = None
        ringe = list(werte.get("nut_ringe") or [])
        ring = None
        if werte["waende"] and ringe and aufmass_wand > 0:
            try:
                ring = nu.vorschau(
                    job, job.Model.Group, float(form.radius), werte["zustellung"],
                    werte["zeilenabstand"] or float(form.radius), 0.0, ringe, schlichten=True,
                    nur_schlichten=True, gleichlauf=werte["gleichlauf"], schneidenlaenge=schneide,
                    vorschub=werte.get("vorschub", 0.0), eintauchen=werte.get("eintauchen", 0.0),
                    stand=stand, schlichtrest=gang_rest, eintauchwinkel=winkel,
                )  # fmt: skip
            except mst.SchonWeg:
                ring = None
        enge = list(werte.get("nut_eng") or [])
        eng = None
        if werte["waende"] and enge and aufmass_wand > 0:
            r_eng = float(werte.get("nut_eng_radius") or 0.0)
            try:
                eng = nu.vorschau(
                    job, job.Model.Group, r_eng, werte["zustellung"], r_eng, 0.0, enge,
                    schlichten=True, nur_schlichten=True, gleichlauf=werte["gleichlauf"],
                    schneidenlaenge=float(werte.get("nut_eng_schneide") or 0.0),
                    vorschub=werte.get("vorschub", 0.0), stand=stand, schlichtrest=gang_rest,
                    eintauchwinkel=float(werte.get("nut_eng_winkel") or vb.EINTAUCHWINKEL),
                )  # fmt: skip
            except mst.SchonWeg:
                eng = None
        if boden is None and wand is None and ring is None and eng is None:
            raise ValueError(tr("ba.schlichten_danach.nichts"))
        bahn = _Schlichtbahn(
            boden, wand, waende, aufmass_boden, aufmass_wand, bool(werte["messstopp"]), ring, ringe,
            eng, enge,
        )  # fmt: skip
        if vor is not None and wand is not None:
            bahn.vor = vor
            bahn.vor_breite = breite
            bahn.punkte = list(vor.punkte) + bahn.punkte
        if leer is not None and wand is not None:
            bahn.leergang = leer
            bahn.leergang_waende = leer_waende
            bahn.punkte = list(leer.punkte) + bahn.punkte
        for da, schluessel in ((ring, "nut_ring_waende"), (eng, "nut_eng_waende")):
            if da is not None:
                dazu = list(werte.get(schluessel) or [])
                bahn.waende += [w for w in dazu if w not in bahn.waende]
        return bahn

    def ergebnis_text(self, bahn, zeit):
        einheit = einheiten.einheit(einheiten.LAENGE)

        def mm(wert):
            return f"{groesse_zeigen(wert, einheiten.LAENGE) or '0'} {einheit}"

        teile = []
        if bahn.boden is not None:
            teile.append(tr("ba.schlichten_danach.boden", aufmass=mm(bahn.aufmass_boden)))
        if bahn.waende:
            n = len(bahn.waende)
            waende = tr("ba.zahl.wand") if n == 1 else tr("ba.zahl.waende", n=n)
            teile.append(
                tr("ba.schlichten_danach.waende", waende=waende, aufmass=mm(bahn.aufmass_wand))
            )
        if len(teile) == 2:
            was = tr("ba.schlichten_danach.beides", boden=teile[0], waende=teile[1])
        else:
            was = teile[0] if teile else ""
        text = tr("ba.schlichten_danach.ergebnis", was=was, zeit=zeit)
        if getattr(bahn, "vor", None) is not None:
            text = tr("ba.schlichten_danach.vorgefraest", text=text)
        if getattr(bahn, "leergang", None) is not None:
            text = tr("ba.schlichten_danach.mit_leergang", text=text)
        if bahn.messstopp:
            text = tr("ba.schlichten_danach.stopp", text=text)
        return text

    def ist(self, op):
        return False  # es legt ein Räumen und eine Kontur an – die ändert man je für sich


def _ohne_grund(form, name):
    """Gehört die Wand `name` zu einer offenen Nut ohne eigenen Grund (nut_bahn._hals)?"""
    try:
        return any(n.durch and n.offen and not n.ring for n in nb.nuten(form, [name]))
    except Exception:  # noqa: BLE001 – OCC: dann keine
        return False


class _Nut(_Strategie):
    """Langlöcher in Bögen oder mit der Zickzack-Rampe (nut_bahn) – tritt auf dem Grund gegen
    Räumen und Planfräsen an, an den Wänden gegen die Kontur."""

    kennung = "nut"
    gemerkt = GEMERKT_NUTFRAESER
    vollnut = False  # der gewählte Fräser fräst die gewählten Nuten in voller Breite (Panel)
    # „Wie soll die Nut werden?“ – „Passender Fräser, in Zustellungen“
    # (BearbeitungPanel._nut_werkzeuge): Er fräst die Nut auf ihre Breite, kein Aufmaß bleibt
    # (ein Aufmaß nähme die volle Breite ohnehin mit; Schlichten danach hätte nichts zu tun).
    passend = False

    @property
    def einsatz_reihenfolge(self):
        if self.vollnut:
            return (wz.VOLLNUT, wz.SCHRUPPEN, wz.DYNAMISCH)
        return (wz.DYNAMISCH, wz.SCHRUPPEN, wz.VOLLNUT)

    def titel(self):
        return tr("ba.nut")

    def text(self):
        return tr("ba.nut.text")

    def fraeser_tooltip(self):
        return tr("ba.nutfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.nuteinsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.nut.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.nut.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.aufmass_schlichten"), tr("ba.aufmass_schlichten.tooltip")),
        )

    def haken(self):
        return (
            # Aus vorbelegt: Das Aufmaß bleibt stehen, „Schlichten danach“ (eigene Operation, mit
            # Messstopp) macht die Wand fertig (Manuel, 2026-10-17: „schruppen, messen, schlichten
            # … ist meist der Ablauf“).
            (
                "schlichten",
                tr("ba.nut.wand_schlichten"),
                tr("ba.nut.wand_schlichten.tooltip"),
                False,
            ),
            ("gleichlauf", tr("ba.nut.gleichlauf"), tr("ba.nut.gleichlauf.tooltip"), True),
            # Neu als Haken, angehakt (Manuel, 2026-10-16: „gleich und gegenlauf … kaum
            # schnellvorschub … meist schneidet“).
            ("wellen", tr("ba.nut.wellen"), tr("ba.nut.wellen.tooltip"), True),
            # Manuel, 2026-10-25: „immer wenn man eintauchen muss ists gut wenn vorgebohrt ist“.
            ("vorbohren", tr("ba.nut.vorbohren"), tr("ba.nut.vorbohren.tooltip"), True),
        )

    def haken_gesperrt(self, feld, block):
        if feld != "vorbohren":
            return None
        fraeser = block.fraeser()
        if fraeser is None or block.panel._vorbohrer_liste(fraeser):
            return None
        return tr(
            "ba.nut.vorbohren.kein_bohrer",
            d=groesse_zeigen(fraeser.durchmesser, einheiten.LAENGE, 1) or "0",
        )

    def passt(self, form, name):
        # Eine Fase an der Nut (am Messspitzenhalter außen am Ringgrund) fräst der Block „Fase“ –
        # angeklickt allein holte sie sonst die ganze Ringnut (W-037).
        return nb.ist_nut(form, name) and not _fase_fuer_block(form, name)

    def flaechen_fuer(self, form, gewaehlte):
        """Der Grund, wie gewählt – eine Wand aber meint die ganze Nut: alle ihre Wände (so
        auch bei der Kontur, die gegen sie antritt)."""
        return nb.ganze_nuten(form, [n for n in gewaehlte if self.passt(form, n)])

    def vorgeschlagen(self, form, gewaehlte):
        """Von sich aus, wenn alle gewählten Flächen zu Nuten gehören – nur Gründe oder nur
        Wände; beides zusammen ist die Folge Räumen und Kontur. Steht neben dem Grund einer Nut
        auch anderes in der Wahl („Alles aus dieser Aufspannung“), fräst die Nut ihren Grund –
        sonst blieb sie liegen, wenn der Fräser des Räumens nicht hineinpasst (W-034: die
        Ringnut des C-Rings mit Ø 12 in 10 mm)."""
        if not gewaehlte:
            return False
        if not all(self.passt(form, n) for n in gewaehlte):
            # Ebenso die Wand einer Nut ohne eigenen Grund (der Hals einer T-Nut, nut_bahn._hals):
            # Ihre Wände fuhr sonst die Kontur, 14 mm in einer Rampe in voller Breite (Bahn-
            # Durchsicht 2026-11-28). Andere Wände bleiben bei der Kontur, wie gewählt.
            return any(
                self.passt(form, n) and (nb.ist_grund(form, n) or _ohne_grund(form, n))
                for n in gewaehlte
            )
        gruende = [n for n in gewaehlte if nb.ist_grund(form, n)]
        return not gruende or len(gruende) == len(gewaehlte)

    def unmoeglich_text(self):
        return tr("ba.nut.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            return einsatz.ap if einsatz is not None and einsatz.ap > 0 else nu.ZUSTELLUNG
        if feld == "zeilenabstand":
            if werkzeug is None or werkzeug.durchmesser <= 0:
                return 0.0
            r = werkzeug.durchmesser / 2
            ae = einsatz.ae if einsatz is not None and einsatz.ae > 0 else r / 4
            return min(ae, r)
        return 0.0 if self.passend else nu.AUFMASS

    def vorschau(self, job, werkzeug, werte, flaechen):
        form = ff.von_werkzeug(werkzeug)
        if form is None or vp.ebener_radius(form) <= 0:
            raise ValueError(tr("nt.fehler.form"))
        return nu.vorschau(
            job,
            job.Model.Group,
            float(form.radius),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            flaechen,
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            wellen=werte.get("wellen", False),
            schneidenlaenge=float(werkzeug.schneidenlaenge or 0.0),
            eintauchwinkel=_eintauchwinkel(werkzeug),
            vorschub=werte.get("vorschub", 0.0),
            eintauchen=werte.get("eintauchen", 0.0),
            stand=werte.get("materialstand"),
            eintauchen_bei=werte.get("eintauchen_bei"),
            vorbohren=werte.get("vorbohrer_liste") if werte.get("vorbohren") else None,
        )

    def ergebnis_text(self, bahn, zeit):
        nuten = tr("ba.zahl.nut") if bahn.nuten == 1 else tr("ba.zahl.nuten", n=bahn.nuten)
        if bahn.vollnut == bahn.nuten:
            text = tr("ba.ergebnis_vollnut", nuten=nuten, zeit=zeit)
        else:
            lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
            boegen = (
                tr("ba.zahl.bogen") if bahn.boegen == 1 else tr("ba.zahl.boegen", n=bahn.boegen)
            )
            text = tr("ba.ergebnis_nut", nuten=nuten, lagen=lagen, boegen=boegen, zeit=zeit)
        vorbohren = getattr(bahn, "vorbohren", None)
        if vorbohren is not None:
            loecher = vorbohren.je_loch()
            d = " / ".join(
                groesse_zeigen(x, einheiten.LAENGE, 1) or "0"
                for x in sorted({lo[3] for lo in loecher})
            )
            werte = {
                "n": len(loecher),
                "d": d,
                "tiefe": groesse_zeigen(vorbohren.tiefe, einheiten.LAENGE, 0) or "0",
                "zeit": dezimal(f"{vorbohren.zeit:.1f}"),
            }
            if len(loecher) == 1:
                text += ". " + tr("ba.raeumen.vorbohren.ein_loch", **werte)
            else:
                text += ". " + tr("ba.raeumen.vorbohren.loecher", **werte)
            text += " " + tr("ba.nut.vorbohren.senkrecht")
            if vorbohren.zu_kurz:
                text += " " + tr("ba.raeumen.vorbohren.zu_kurz")
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return nu.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
            eintauchwinkel=werte.get("eintauchwinkel"),
            eintauchstellen=werte.get("eintauchen_bei"),
            wellen=werte.get("wellen", False),
        )

    def aendere(self, op, tc, werte, flaechen):
        nu.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
            eintauchwinkel=werte.get("eintauchwinkel"),
            eintauchstellen=werte.get("eintauchen_bei"),
            wellen=werte.get("wellen", False),
        )

    def ist(self, op):
        return nu.ist_nut(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "schlichten": bool(op.Schlichten),
            "gleichlauf": bool(op.Gleichlauf),
            "wellen": bool(getattr(op, "Wellen", False)),
            "eintauchen_bei": nu.eintauchstellen(op),
        }


class _Kontur(_Strategie):
    kennung = "kontur"
    aufloesung = ko.kb.SCHRITT
    gemerkt = GEMERKT_KONTURFRAESER
    einsatz_reihenfolge = (wz.SCHRUPPEN, wz.SCHLICHTEN, wz.PLANEN)

    def titel(self):
        return tr("ba.kontur")

    def text(self):
        return tr("ba.kontur.text")

    def fraeser_tooltip(self):
        return tr("ba.konturfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.kontureinsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.kontur.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.kontur.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.aufmass_schlichten"), tr("ba.aufmass_schlichten.tooltip")),
            ("breite", tr("ba.breite"), tr("ba.breite.tooltip")),
        )

    def haken(self):
        return (
            ("schlichten", tr("ba.schlichten"), tr("ba.schlichten.tooltip"), True),
            # Plan C3b Stufe 2 (Manuel, 2026-10-31: „1.b“): Konturprogrammierung – aus vorbelegt,
            # sie verlangt den richtigen Radius in der Werkzeugtabelle der Maschine.
            ("korrektur", tr("ba.kontur.korrektur"), tr("ba.kontur.korrektur.tooltip"), False),
        )

    def passt(self, form, name):
        return bool(kb.waende(form, [name]))

    def flaechen_fuer(self, form, gewaehlte):
        """Die gewählten Wände – die Wand einer Nut mit allen Wänden der Nut, wie bei der Nut,
        gegen die die Kontur dort antritt (eine Wand meint die Nut)."""
        return nb.ganze_nuten(form, [n for n in gewaehlte if self.passt(form, n)])

    def unmoeglich_text(self):
        return tr("ba.kontur.keine_wand")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            return einsatz.ap if einsatz is not None and einsatz.ap > 0 else ko.ZUSTELLUNG
        if feld == "zeilenabstand":
            if werkzeug is None:
                return 0.0
            return vplan.zeilenabstand_vorschlag(werkzeug, einsatz, ff.von_werkzeug(werkzeug))
        if feld == "aufmass":
            return ko.AUFMASS
        return 0.0  # Breite: so viel, wie das Rohteil sagt

    def platzhalter(self, feld, werkzeug, einsatz):
        if feld == "breite":
            return tr("ba.breite.leer")
        return super().platzhalter(feld, werkzeug, einsatz)

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für kontur.vorschau nach Job und Modell."""
        return (
            ff.von_werkzeug(werkzeug),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["schlichten"],
            list(flaechen),
            werte["breite"],
        ), {
            "schneidenlaenge": float(werkzeug.schneidenlaenge or 0.0),
            "stand": werte.get("materialstand"),
            "voll_ap": float(werte.get("voll_ap", 0.0) or 0.0),
            "eintauchwinkel": _eintauchwinkel(werkzeug),
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return ko.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie)."""
        return "strategie", ("kontur", *self._argumente(werkzeug, werte, flaechen))

    def ergebnis_text(self, bahn, zeit):
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        bahnen = tr("ba.zahl.bahn") if bahn.bahnen == 1 else tr("ba.zahl.bahnen", n=bahn.bahnen)
        if bahn.konturen > 1:
            konturen = tr("ba.zahl.konturen", n=bahn.konturen)
            return tr(
                "ba.ergebnis_konturen", konturen=konturen, lagen=lagen, bahnen=bahnen, zeit=zeit
            )
        return tr("ba.ergebnis_kontur", lagen=lagen, bahnen=bahnen, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        return ko.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["schlichten"],
            werte["breite"],
            flaechen=flaechen,
            korrektur=bool(werte.get("korrektur")),
            voll_ap=float(werte.get("voll_ap", 0.0) or 0.0),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        ko.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["schlichten"],
            werte["breite"],
            flaechen=flaechen,
            korrektur=bool(werte.get("korrektur")),
            voll_ap=float(werte.get("voll_ap", 0.0) or 0.0),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return ko.ist_kontur(op) and not ko.ist_rest(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "breite": float(op.Breite),
            "schlichten": bool(op.Schlichten),
            "korrektur": bool(getattr(op, "Radiuskorrektur", False)),
        }


class _Bohren(_Strategie):
    """FreeCADs Bohren mit einem Bohrer aus der Werkzeugverwaltung (bohren)."""

    kennung = "bohren"
    gemerkt = GEMERKT_BOHRER
    einsatz_reihenfolge = (wz.BOHREN,)

    def titel(self):
        return tr("ba.bohren")

    def text(self):
        return tr("ba.bohren.text")

    def fraeser_tooltip(self):
        return tr("ba.bohrer.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.bohren_einsatz.tooltip")

    def felder(self):
        return (("hub", tr("ba.bohren.hub"), tr("ba.bohren.hub.tooltip")),)

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.BOHRER

    def passt(self, form, name):
        return any(b.durch or b.spitze > 0 for b in bb.bohrungen(form, [name]))

    def unmoeglich_text(self):
        return tr("ba.bohren.nicht")

    def vorschlag(self, feld, werkzeug, einsatz):
        return 0.0  # Hub: automatisch

    def platzhalter(self, feld, werkzeug, einsatz):
        return tr("ba.bohren.hub.leer")

    def vorschau(self, job, werkzeug, werte, flaechen):
        """Die Bohrungen seines Bohrers – und die der weiteren Bohrer (`nebenbohrer`,
        _nebenbohrer) dazu: eine Bahn, die Zeiten zusammen, `dazu` [(T-Nummer, Bohrungen)]."""
        neben = werte.get("nebenbohrer") or []
        andere = {n for gruppe in neben for n in gruppe["flaechen"]}
        bahn = bh.vorschau(
            job,
            werkzeug,
            [f for f in flaechen if f not in andere],
            werte.get("vorschub", 0.0),
            werte["hub"],
            reiben=werte.get("reiben", False),
        )
        dazu = []
        for gruppe in neben:
            weitere = bh.vorschau(
                job, gruppe["werkzeug"], gruppe["flaechen"], gruppe["vorschub"], werte["hub"]
            )
            bahn = bh.Bohrbahn(
                punkte=bahn.punkte + weitere.punkte,
                bohrungen=bahn.bohrungen + weitere.bohrungen,
                hube=bahn.hube + weitere.hube,
                z_min=min(bahn.z_min, weitere.z_min),
                zeit=bahn.zeit + weitere.zeit,
            )
            dazu.append((wz.nummer_text(gruppe["werkzeug"]), weitere.bohrungen))
        bahn.dazu = dazu
        return bahn

    def ergebnis_text(self, bahn, zeit):
        bohrungen = (
            tr("ba.zahl.bohrung")
            if bahn.bohrungen == 1
            else tr("ba.zahl.bohrungen", n=bahn.bohrungen)
        )
        hube = tr("ba.zahl.hub") if bahn.hube == 1 else tr("ba.zahl.hube", n=bahn.hube)
        text = tr("ba.ergebnis_bohren", bohrungen=bohrungen, hube=hube, zeit=zeit)
        dazu = getattr(bahn, "dazu", None)
        if dazu:
            liste = ", ".join(
                f"{nummer}: {tr('ba.zahl.bohrung') if n == 1 else tr('ba.zahl.bohrungen', n=n)}"
                for nummer, n in dazu
            )
            text = tr("ba.bohren.dazu", text=text, liste=liste)
        return text

    def lege_an(self, job, tc, werte, flaechen):
        """Die Bohrungen seines Bohrers; die der weiteren Bohrer legt
        BearbeitungPanel._nebenbohrer_anlegen danach an."""
        andere = {n for gruppe in werte.get("nebenbohrer") or [] for n in gruppe["flaechen"]}
        return bh.lege_an(job, tc, [f for f in flaechen if f not in andere], werte["hub"])

    def ist(self, op):
        return False  # FreeCADs eigene Operation – sie ändert FreeCADs Fenster


def _teil_im_job(job):
    """Die Form des Teils im Job (vierachs_schlichten._teil)."""
    from . import vierachs_schlichten as vs

    return vs._teil(job.Model.Group)


def _vorbohr_punkte(stellen, spitze, oben):
    """Die Bewegungen des Vorbohrens an `stellen` [(x, y, z)] (z mit vollem Ø, die Spitze
    `spitze` darunter) – für Zeit und Materialstand der Vorschau, wie bohren.planen ohne Hübe."""
    sicher = oben + 5.0
    r_ebene = oben + bh.UEBER_R
    punkte = []
    for x, y, z in stellen:
        punkte.append(bn.Punkt(True, x, y, sicher))
        punkte.append(bn.Punkt(True, x, y, r_ebene))
        punkte.append(bn.Punkt(False, x, y, z - spitze, True))
        punkte.append(bn.Punkt(True, x, y, sicher))
    return punkte


class _Bohrung(_Strategie):
    kennung = "bohrung"
    gemerkt = GEMERKT_BOHRFRAESER
    einsatz_reihenfolge = (wz.SCHRUPPEN, wz.SCHLICHTEN, wz.PLANEN)

    def titel(self):
        return tr("ba.bohrung")

    def text(self):
        return tr("ba.bohrung.text")

    def fraeser_tooltip(self):
        return tr("ba.bohrfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.bohreinsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.bohrung.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.bohrung.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.aufmass_schlichten"), tr("ba.aufmass_schlichten.tooltip")),
        )

    def haken(self):
        return (
            ("schlichten", tr("ba.wand_schlichten"), tr("ba.wand_schlichten.tooltip"), True),
            ("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),
            # Manuel, 2026-11-28: „wenns es passungen sein müssen ... würde ich … vorbohren und
            # mit nem 8er oder 10er fräser machen“ – an: vorbohren, dann fräsen, auch, wo ein
            # Bohrer mit ihrem Ø da wäre. Aus wie bisher: gebohrt wird, wofür ein Bohrer da ist.
            ("passung", tr("ba.bohrung.passung"), tr("ba.bohrung.passung.tooltip"), False),
        )

    def haken_umgeschaltet(self, block, feld, an):
        """Passung an/aus: „Bohren“ gibt die Bohrungen ab oder bekommt sie wieder – Haken neu."""
        panel = block.panel
        if feld == "passung" and panel.job is not None and not panel._fuellt:
            panel._haken_vorschlagen(vr.modell(panel.job).Shape)

    def passt(self, form, name):
        return bb.ist_bohrung(form, name) or bb.bohrung_ueber_boden(form, name) is not None

    def flaechen_fuer(self, form, gewaehlte):
        """Die gewählten Bohrungen – ein gewählter Boden meint die Bohrung über ihm (seit
        P-2026-10-16-13 nimmt das Planfräsen ihn nicht mehr, und das Räumen passt in ein Loch
        wenig größer als der Fräser nicht hinein: am Loch Ø 16 in der Schräge mit Ø 12)."""
        namen = []
        for name in gewaehlte:
            wand = name if bb.ist_bohrung(form, name) else bb.bohrung_ueber_boden(form, name)
            if wand is not None and wand not in namen:
                namen.append(wand)
        return namen

    def unmoeglich_text(self):
        return tr("ba.bohrung.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            return einsatz.ap if einsatz is not None and einsatz.ap > 0 else bo.ZUSTELLUNG
        if feld == "zeilenabstand":
            if werkzeug is None or werkzeug.durchmesser <= 0:
                return 0.0
            r = werkzeug.durchmesser / 2
            ae = einsatz.ae if einsatz is not None and einsatz.ae > 0 else r / 4
            return min(ae, r)
        return bo.AUFMASS

    def _eine(self, job, werkzeug, werte, flaechen, stand):
        """Die Bahn mit einem Fräser über `flaechen` (bohrung.vorschau)."""
        form = ff.von_werkzeug(werkzeug)
        if form is None or vp.ebener_radius(form) <= 0:
            raise ValueError(tr("bo.fehler.form"))
        return bo.vorschau(
            job,
            job.Model.Group,
            float(form.radius),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            flaechen,
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            schneidenlaenge=float(werkzeug.schneidenlaenge or 0.0),
            eintauchwinkel=_eintauchwinkel(werkzeug),
            vorschub=werte.get("vorschub", 0.0),
            eintauchen=werte.get("eintauchen", 0.0),
            stand=stand,
            form=form,
        )

    def vorschau(self, job, werkzeug, werte, flaechen):
        """Ein Fräser für alle – oder, mit `bohrteile` (BearbeitungPanel._bohrteile), je
        Bohrungsgröße der passende, der Reihe nach; mit `passung_vorbohren` davor das Vorbohren.
        Jeder Teil rechnet mit dem Material, das die davor lassen (mit dem Vorloch beginnt die
        Wendel erst, wo Material ist). Die Bahn sagt in `dazu`, was mit welchem Werkzeug geschieht
        ([(T-Nummer, Bohrungen, Minuten, vorgebohrt)]), in `teile` [(Punkte, Werkzeug)] (für den
        Materialstand danach) und in `vorbohren_passung` [(Bohrer, [(x, y, z)])] (für
        „Anlegen“)."""
        stand = werte.get("materialstand")
        teile = werte.get("bohrteile") or []
        vorbohren = werte.get("passung_vorbohren") or []
        if not teile and not vorbohren:
            return self._eine(job, werkzeug, werte, flaechen, stand)
        *_rohteil, oben = pf.rohteil_von_oben(job)
        punkte, dazu, bahn_teile, vor = [], [], [], []
        zeit = laenge = umlaeufe = 0.0
        bohrungen = lagen = 0
        z_min = math.inf
        zu_klein, zu_klein_d = [], []
        for gruppe in vorbohren:
            bohrer = gruppe["werkzeug"]
            d = float(bohrer.durchmesser)
            # Nur, wo das Vorloch noch Material nimmt („Weiter bearbeiten“ nach dem Schruppen:
            # die Bohrung ist schon offen – dort wäre es Luft).
            stellen = [
                (x, y, z)
                for x, y, z in gruppe["stellen"]
                if stand is None or stand.hoechste_bei(x, y, d / 2.0) > z + mst.MATERIAL
            ]
            if not stellen:
                continue
            spitze = bh.spitze(d, float(bohrer.spitzenwinkel or bh.SPITZENWINKEL))
            bahn = _vorbohr_punkte(stellen, spitze, oben)
            punkte += bahn
            minuten = bn.zeit(bahn, gruppe["vorschub"], gruppe["vorschub"])
            zeit += minuten
            dazu.append((wz.nummer_text(bohrer), len(stellen), minuten, True))
            bahn_teile.append((bahn, bohrer))
            vor.append((bohrer, stellen))
            if stand is not None:
                stand = ra.loecher_im_stand(stand, stellen, d, oben)
        if not teile:
            teile = [{"werkzeug": None, "flaechen": list(flaechen)}]
        erster_fehler = None
        for teil in teile:
            fraeser = teil["werkzeug"] or werkzeug
            eigene = dict(werte)
            if teil["werkzeug"] is not None:
                for feld in ("zustellung", "zeilenabstand", "vorschub", "eintauchen"):
                    eigene[feld] = teil[feld]
            try:
                bahn = self._eine(job, fraeser, eigene, teil["flaechen"], stand)
            except ValueError as fehler:
                # Ein Teil ohne Bahn (keine seiner Bohrungen passt): Sie bleiben dem Bohrer wie
                # bisher – die anderen Teile trotzdem.
                erster_fehler = erster_fehler or fehler
                if isinstance(fehler, mst.SchonWeg):
                    continue
                for b in bb.bohrungen(_teil_im_job(job), teil["flaechen"]):
                    zu_klein += [b.name, *b.teile]
                    zu_klein_d.append(round(2 * b.radius, 3))
                continue
            punkte += bahn.punkte
            zeit += bahn.zeit
            laenge += bahn.laenge
            umlaeufe += bahn.umlaeufe
            bohrungen += bahn.bohrungen
            lagen += bahn.lagen
            z_min = min(z_min, bahn.z_min)
            zu_klein += list(bahn.zu_klein)
            zu_klein_d += list(bahn.zu_klein_durchmesser)
            dazu.append((wz.nummer_text(fraeser), bahn.bohrungen, bahn.zeit, False))
            bahn_teile.append((bahn.punkte, fraeser))
            form = ff.von_werkzeug(fraeser)
            if stand is not None and form is not None and len(teile) > 1:
                stand = mst.mit_bahn(stand, self.titel(), bahn.punkte, form)
        if not bohrungen:
            raise erster_fehler or ValueError(tr("bo.fehler.nichts"))
        ergebnis = bb.Bohrbahn(
            punkte, bohrungen, lagen, umlaeufe, z_min, laenge, zeit, tuple(zu_klein),
            tuple(zu_klein_d),
        )  # fmt: skip
        ergebnis.dazu = dazu
        ergebnis.teile = bahn_teile
        ergebnis.vorbohren_passung = vor
        return ergebnis

    def zeit(self, bahn, vorschub, eintauchen):
        if getattr(bahn, "teile", None):
            return bahn.zeit  # je Teil mit dem Vorschub seines Werkzeugs
        return super().zeit(bahn, vorschub, eintauchen)

    def ergebnis_text(self, bahn, zeit):
        bohrungen = (
            tr("ba.zahl.bohrung")
            if bahn.bohrungen == 1
            else tr("ba.zahl.bohrungen", n=bahn.bohrungen)
        )
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        text = tr(
            "ba.ergebnis_bohrung",
            bohrungen=bohrungen,
            lagen=lagen,
            umlaeufe=f"{bahn.umlaeufe:.0f}",
            zeit=zeit,
        )
        dazu = getattr(bahn, "dazu", None) or []
        if len(dazu) > 1 or any(teil[3] for teil in dazu):
            # Was mit welchem Werkzeug geschieht, je eine kurze Angabe: „T4 1× 3 min“.
            teile = []
            for nummer, n, minuten, vorgebohrt in dazu:
                werte = {"werkzeug": nummer, "n": n, "zeit": _zeit_text(minuten)}
                if vorgebohrt:
                    teile.append(tr("ba.bohrung.teil_vorbohren", **werte))
                else:
                    teile.append(tr("ba.bohrung.teil", **werte))
            liste = " · ".join(teile)
            text = tr("ba.bohrung.teile", text=text, liste=liste)
        zu_klein = list(getattr(bahn, "zu_klein", ()) or ())
        if zu_klein:
            # Die kleineren bleiben dem Bohrer – der Satz sagt, welche (sie zählen nicht als fertig).
            namen = ", ".join(zu_klein[:4]) + (" …" if len(zu_klein) > 4 else "")
            text = tr("ba.bohrung.zu_klein", text=text, flaechen=namen)
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return bo.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        bo.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return bo.ist_bohrungsfraesen(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "schlichten": bool(op.Schlichten),
            "gleichlauf": bool(op.Gleichlauf),
        }


def _schraege_bohrungen(form, flaechen):
    """Alle schrägen Bohrungen (schraege_bohrung_bahn) unter `flaechen` – ValueError ohne. Alle:
    mit nur der ersten blieben die anderen stehen und galten doch als fertig (Zweifler
    2026-11-27)."""
    liste = sbb.schraege_bohrungen(form, list(flaechen) or None)
    if not liste:
        raise ValueError(tr("sb.fehler.keine"))
    return liste


class _SchraegeBohrung(_Strategie):
    """Gemeinsam für die drei Schritte an der schrägen Bohrung (schraege_bohrung_bahn; Manuel,
    2026-11-27): Sie passen auf die Wand einer Bohrung, deren Achse gegen Z geneigt ist – an der
    3-Achs-Fräse. An der 5-Achs-Maschine stellt man an (zugang: Die Wand steht dann in einer
    geschwenkten Richtung, nicht hier)."""

    def passt(self, form, name):
        return sbb.ist_schraege_bohrung(form, name)

    def flaechen_fuer(self, form, gewaehlte):
        return [n for n in gewaehlte if sbb.ist_schraege_bohrung(form, n)]

    def unmoeglich_text(self):
        return tr("ba.sb.keine")


class _SchraegVorbohren(_SchraegeBohrung):
    """Schritt 1: so groß vorbohren, wie es geht, ohne die Wand zu berühren
    (schraege_bohrung_bahn.vorbohr_zylinder) – der größte Bohrer, der passt
    (BearbeitungPanel._schraeg_werkzeuge_waehlen). FreeCADs Bohren an der Stelle."""

    kennung = "schraeg_vorbohren"
    gemerkt = GEMERKT_SCHRAEG_BOHRER
    einsatz_reihenfolge = (wz.BOHREN,)
    bevorzugt = wz.BOHRER

    def titel(self):
        return tr("ba.sb.vorbohren")

    def text(self):
        return tr("ba.sb.vorbohren.text")

    def fraeser_tooltip(self):
        return tr("ba.bohrer.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.bohren_einsatz.tooltip")

    def felder(self):
        return (("aufmass", tr("ba.sb.aufmass"), tr("ba.sb.aufmass.tooltip")),)

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.BOHRER

    def vorschlag(self, feld, werkzeug, einsatz):
        return sbb.AUFMASS_VOR

    def vorschau(self, job, werkzeug, werte, flaechen):
        liste = _schraege_bohrungen(vr.modell(job).Shape, flaechen)
        *_rohteil, oben = pf.rohteil_von_oben(job)
        return sbb.vorbohr_bahn(liste, werkzeug, oben, werte.get("vorschub", 0.0), werte["aufmass"])

    def ergebnis_text(self, bahn, zeit):
        hube = tr("ba.zahl.hub") if bahn.hube == 1 else tr("ba.zahl.hube", n=bahn.hube)
        return tr("ba.sb.vorbohren.ergebnis", hube=hube, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        from . import werkzeuge_aus_cam as wac

        liste = _schraege_bohrungen(vr.modell(job).Shape, flaechen)
        werkzeug = wac.vom_controller(tc)
        stellen = sbb.vorbohr_stellen(liste, werkzeug, werte["aufmass"])
        name = tr("ba.sb.vorbohren.name", werkzeug=f"T{tc.ToolNumber}")
        return bh.an_stellen_anlegen(job, tc, stellen, name)[0]

    def ist(self, op):
        return False  # FreeCADs eigene Operation – sie ändert FreeCADs Fenster


class _SchraegVorarbeiten(_SchraegeBohrung):
    """Schritt 2: steht nach dem Bohren noch viel, räumt der Schaftfräser den senkrechten
    Zylinder aus wie „Bohrung fräsen“ – nie näher als das Aufmaß an die Wand."""

    kennung = "schraeg_vorarbeiten"
    gemerkt = GEMERKT_SCHRAEG_FRAESER
    einsatz_reihenfolge = (wz.SCHRUPPEN, wz.DYNAMISCH, wz.SCHLICHTEN)

    def titel(self):
        return tr("ba.sb.vorarbeiten")

    def text(self):
        return tr("ba.sb.vorarbeiten.text")

    def fraeser_tooltip(self):
        return tr("ba.bohrfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.bohreinsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.bohrung.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.bohrung.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.sb.aufmass"), tr("ba.sb.aufmass.tooltip")),
        )

    def haken(self):
        return (("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),)

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            ap = float(getattr(einsatz, "ap", 0.0) or 0.0)
            lc = float(wz.mass(werkzeug, "schneidenlaenge")) if werkzeug is not None else 0.0
            return min(ap, lc) if ap > 0 and lc > 0 else (ap or lc or bo.ZUSTELLUNG)
        if feld == "zeilenabstand":
            if werkzeug is None or werkzeug.durchmesser <= 0:
                return 0.0
            r = werkzeug.durchmesser / 2
            ae = float(getattr(einsatz, "ae", 0.0) or 0.0) or r / 4
            return min(ae, r)
        return sbb.AUFMASS_VOR

    def vorschau(self, job, werkzeug, werte, flaechen):
        b = _schraege_bohrungen(vr.modell(job).Shape, flaechen)
        vorgebohrt = float(werte.get("vorgebohrt", 0.0) or 0.0)
        if not sbb.vorarbeiten_noetig(b, vorgebohrt, werte["aufmass"], werte.get("ueberstand")):
            raise ValueError(tr("ba.sb.vorarbeiten.unnoetig"))
        *_rohteil, oben = pf.rohteil_von_oben(job)
        return sbop.vorarbeit_bahn(
            b, werkzeug, werte["zustellung"], werte["zeilenabstand"], oben, oben + 5.0,
            werte["aufmass"], werte["gleichlauf"], werte.get("vorschub", 0.0),
            werte.get("eintauchen", 0.0), werte.get("materialstand"),
        )  # fmt: skip

    def ergebnis_text(self, bahn, zeit):
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        return tr("ba.sb.vorarbeiten.ergebnis", lagen=lagen, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        return sbop.lege_an(
            job, tc, sbop.SCHRITT_VORARBEITEN, flaechen, aufmass=werte["aufmass"],
            zustellung=werte["zustellung"], zeilenabstand=werte["zeilenabstand"],
            gleichlauf=werte["gleichlauf"],
        )  # fmt: skip

    def aendere(self, op, tc, werte, flaechen):
        sbop.aendere(
            op, tc, flaechen, aufmass=werte["aufmass"], zustellung=werte["zustellung"],
            zeilenabstand=werte["zeilenabstand"], gleichlauf=werte["gleichlauf"],
        )  # fmt: skip

    def ist(self, op):
        return sbop.ist_schraege_bohrung(op, sbop.SCHRITT_VORARBEITEN)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "gleichlauf": bool(op.Gleichlauf),
        }


class _SchraegFertig(_SchraegeBohrung):
    """Schritt 3: die ganze Wand in Höhenlinien mit einem Werkzeug, dessen Schneide unter den Rand
    reicht (fraeserform.hinterschneidend – Vollradius-, Scheiben-, Lollipop-,
    Schwalbenschwanzfräser); vorgewählt das mit der kürzesten Zeit bei der Kammhöhe
    (BearbeitungPanel._schraeg_werkzeuge_waehlen). Reicht es nicht unter den Überhang, steht rot,
    wie weit es reicht und was fehlt. Die Vorschau rechnet ein Nebenrechner (hintergrund)."""

    kennung = "schraeg_fertig"
    gemerkt = GEMERKT_SCHRAEG_SCHEIBE
    einsatz_reihenfolge = (wz.SCHLICHTEN, wz.VOLLNUT, wz.SCHRUPPEN)
    bevorzugt = wz.NUTENFRAESER

    def titel(self):
        return tr("ba.sb.fertig")

    def text(self):
        return tr("ba.sb.fertig.text")

    def fraeser_tooltip(self):
        return tr("ba.sb.fertig.werkzeug.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.sb.fertig.einsatz.tooltip")

    def felder(self):
        return (("kammhoehe", tr("ba.sb.kammhoehe"), tr("ba.sb.kammhoehe.tooltip")),)

    def haken(self):
        return (("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),)

    def werkzeug_passt(self, werkzeug):
        # Auch ohne eingetragene Halslänge, wenn ein dünner Hals eingetragen ist (die Simtek-
        # Platte aus der Herstellerliste): Die Länge schätzt die Bahn und sagt es.
        return sbb.kann(werkzeug)

    def vorschlag(self, feld, werkzeug, einsatz):
        return sbb.KAMMHOEHE

    def _weiter(self, werte):
        """Die Schlüsselwörter für schraege_bohrung.vorschau_fertig – reine Daten."""
        return {
            "kammhoehe": werte["kammhoehe"],
            "gleichlauf": werte["gleichlauf"],
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "halter": werte.get("halter"),
            "laenge": werte.get("laenge", 0.0),
            # Was davor frei wird – sonst führe es ins Volle (schraege_bohrung_bahn.
            # vorarbeit_grund).
            "vorgebohrt": werte.get("vorgebohrt", 0.0),
            "vorarbeit_aufmass": werte.get("vorarbeit_aufmass"),
            "geraeumt_pruefen": "vorgebohrt" in werte,
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        return sbop.vorschau_fertig(job, werkzeug, flaechen, **self._weiter(werte))

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.schraege_bohrung): an Manuels
        Testteil mit der Simtek-Platte 109 Höhen, im Fenster wären es 0,6 s je Eingabe."""
        return "schraege_bohrung", (werkzeug, list(flaechen), self._weiter(werte))

    def ergebnis_text(self, bahn, zeit):
        text = tr(
            "ba.sb.fertig.ergebnis",
            hoehen=bahn.hoehen,
            abstand=groesse_zeigen(bahn.abstand, einheiten.LAENGE, 2) or "0",
            hals=groesse_zeigen(bahn.hals, einheiten.LAENGE, 1) or "0",
            zeit=zeit,
        )
        lang = float(getattr(bahn, "hals_geschaetzt", 0.0) or 0.0)
        if lang > 0:
            text += " " + tr(
                "ba.sb.hals_geschaetzt", lang=groesse_zeigen(lang, einheiten.LAENGE, 0)
            )
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return sbop.lege_an(
            job, tc, sbop.SCHRITT_FERTIG, flaechen, kammhoehe=werte["kammhoehe"],
            gleichlauf=werte["gleichlauf"],
        )  # fmt: skip

    def aendere(self, op, tc, werte, flaechen):
        sbop.aendere(op, tc, flaechen, kammhoehe=werte["kammhoehe"], gleichlauf=werte["gleichlauf"])

    def ist(self, op):
        return sbop.ist_schraege_bohrung(op, sbop.SCHRITT_FERTIG)

    def werte_von(self, op):
        return {"kammhoehe": float(op.Kammhoehe), "gleichlauf": bool(op.Gleichlauf)}


class _Gewinde(_Strategie):
    """FreeCADs Gewinde mit einem Gewindebohrer aus der Werkzeugverwaltung (gewinde) – nach
    dem Kernloch, gegen keine Strategie im Wettbewerb; den Haken setzt man selbst."""

    kennung = "gewinde"
    gemerkt = GEMERKT_GEWINDEBOHRER
    einsatz_reihenfolge = (wz.GEWINDEBOHREN,)

    def titel(self):
        return tr("ba.gewinde")

    def text(self):
        return tr("ba.gewinde.text")

    def fraeser_tooltip(self):
        return tr("ba.gewindebohrer.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.gewinde_einsatz.tooltip")

    def werkzeug_passt(self, werkzeug):
        return wz.gewindebohrer(werkzeug.art) and werkzeug.steigung > 0

    def passt(self, form, name):
        return bb.ist_bohrung(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob eine Bohrung ein Gewinde bekommt, sagt das Modell nicht

    def unmoeglich_text(self):
        return tr("ba.gewinde.nicht")

    def vorschau(self, job, werkzeug, werte, flaechen):
        steigung = float(werkzeug.steigung or 0.0)
        drehzahl = werte.get("vorschub", 0.0) / steigung if steigung > 0 else 0.0
        return gw.vorschau(job, werkzeug, flaechen, drehzahl)

    def ergebnis_text(self, bahn, zeit):
        gewinde = tr("ba.zahl.gewinde", n=bahn.gewinde, name=bahn.name)
        return tr("ba.ergebnis_gewinde", gewinde=gewinde, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        return gw.lege_an(job, tc, flaechen)

    def ist(self, op):
        return False  # FreeCADs eigene Operation – sie ändert FreeCADs Fenster


def _keins_reicht(tiefe, ohne_tiefe):
    """Nothing in the catalogue reaches `tiefe`: the sentence saying so, if there would be something
    without the depth (`ohne_tiefe`) – otherwise ""."""
    if not ohne_tiefe:
        return ""
    return tr("ba.katalog.zu_kurz", tiefe=einheiten.text(tiefe, einheiten.LAENGE, 1))


def _gewinde_text(w):
    """„EMUGE C0803001.0008 (M8 × 1,25)“ mit Link – das Gewinde statt nur des Ø."""
    d, p = float(w.durchmesser), float(w.steigung)
    if round(d, 1) == d and round(p, 2) == p:  # metrisch: „M8 × 1,25“
        name = html.escape(dezimal(f"M{d:g} × {p:g}"))
    else:  # Zoll, Rohr: „Ø 7,94 × 1,155“
        name = html.escape(dezimal(f"Ø {d:.2f} × {p:.3f}"))
    if w.formt:
        name += f", {html.escape(wz.formt_text(True))}"
    if getattr(w, "name", ""):
        name = f"{html.escape(w.name)} ({name})"
    hersteller = getattr(w, "hersteller", "")
    if (
        hersteller
        and hersteller.split()[0].lower() not in name.lower()
        and wz.mit_hersteller(hersteller, name) != name  # „EMUGE-FRANKEN FRANKEN …“
    ):
        name = f"{html.escape(hersteller)} {name}"
    if getattr(w, "link", ""):
        name = _verweis(w.link, name)
    return name


class _Gewindefraesen(_Strategie):
    """„Gewinde fräsen“ mit einem Gewindefräser aus der Werkzeugverwaltung (gewindefraesen) –
    nach dem Kernloch, statt „Gewinde bohren“; den Haken setzt man selbst."""

    kennung = "gewindefraesen"
    gemerkt = GEMERKT_GEWINDEFRAESER
    einsatz_reihenfolge = (wz.GEWINDEFRAESEN,)

    def titel(self):
        return tr("ba.gewindefraesen")

    def text(self):
        return tr("ba.gewindefraesen.text")

    def fraeser_tooltip(self):
        return tr("ba.gewindefraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.gewindefraesen_einsatz.tooltip")

    def haken(self):
        return (("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),)

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.GEWINDEFRAESER and (werkzeug.steigung or 0.0) > 0

    def passt(self, form, name):
        return bb.ist_bohrung(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob eine Bohrung ein Gewinde bekommt, sagt das Modell nicht

    def unmoeglich_text(self):
        return tr("ba.gewindefraesen.nicht")

    def vorschau(self, job, werkzeug, werte, flaechen):
        return gf.vorschau(
            job,
            werkzeug,
            flaechen,
            gleichlauf=werte["gleichlauf"],
            vorschub=werte.get("vorschub", 0.0),
        )

    def ergebnis_text(self, bahn, zeit):
        gewinde = bahn.gewinde_text()
        if abs(bahn.umlaeufe - 1.0) < 0.05:
            return tr("ba.ergebnis_gewindefraesen.einer", gewinde=gewinde, zeit=zeit)
        umlaeufe = f"{bahn.umlaeufe:.1f}".rstrip("0").rstrip(".")
        return tr(
            "ba.ergebnis_gewindefraesen",
            gewinde=gewinde,
            umlaeufe=dezimal(umlaeufe),
            zeit=zeit,
        )

    def lege_an(self, job, tc, werte, flaechen):
        werkzeug = werte["werkzeug"]
        return gf.lege_an(
            job,
            tc,
            float(werkzeug.steigung),
            gf.zaehne_von(werkzeug),
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
        )

    def aendere(self, op, tc, werte, flaechen):
        werkzeug = werte["werkzeug"]
        gf.aendere(
            op,
            tc,
            float(werkzeug.steigung),
            gf.zaehne_von(werkzeug),
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
        )

    def ist(self, op):
        return gf.ist_gewindefraesen(op)

    def werte_von(self, op):
        return {"gleichlauf": bool(op.Gleichlauf)}


class _Fase(_Strategie):
    """Angeklickte Fasen (fase, W-037): der Schaftfräser in Stufen, ein Fasenfräser ihres Winkels
    in einer Runde – gegen keine Strategie im Wettbewerb, vor dem Entgraten. Den Haken setzt eine
    angeklickte Fase; „Alles aus dieser Aufspannung“ nimmt sie nicht mit (Manuel, 2026-10-24: „genau
    wenn sie angeklickt ist und man nur einen schaftfräser hat dann muss der das in stufen machen
    ... wenn nicht wird sie nicht gemacht“)."""

    kennung = "fase"
    aufloesung = fb.SCHRITT
    gemerkt = GEMERKT_FASE
    einsatz_reihenfolge = (wz.SCHLICHTEN, wz.SCHRUPPEN, wz.FASEN)

    def titel(self):
        return tr("ba.fase")

    def text(self):
        return tr("ba.fase.text")

    def fraeser_tooltip(self):
        return tr("ba.fase.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.fase.einsatz.tooltip")

    def felder(self):
        return (
            ("stufe", tr("ba.fase.stufe"), tr("ba.fase.stufe.tooltip")),
            ("zustellung", tr("ba.fase.zustellung"), tr("ba.fase.zustellung.tooltip")),
        )

    # Die großen Schrägen, die „Schnell – Fasenfräser“ (Frage „Wie soll die Schräge werden?“)
    # diesem Block gibt – das Fenster setzt sie (BearbeitungPanel._schraege_verteilen).
    gross = frozenset()

    def werkzeug_passt(self, werkzeug):
        return fa.werkzeug_passt(werkzeug)

    def passt(self, form, name):
        return name in self.gross or _fase_fuer_block(form, name)

    def unmoeglich_text(self):
        return tr("ba.fase.nicht")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "stufe":
            return fb.STUFE
        if feld == "zustellung":
            return einsatz.ap if einsatz is not None and einsatz.ap > 0 else fb.ZUSTELLUNG
        return 0.0

    def vorschau(self, job, werkzeug, werte, flaechen):
        return fa.vorschau(
            job,
            werkzeug,
            werte["stufe"],
            werte["zustellung"],
            flaechen,
            stand=werte.get("materialstand"),
            gross=tuple(n for n in flaechen if n in (werte.get("gross") or ())),
        )

    def ergebnis_text(self, bahn, zeit):
        def fasen(n):
            return tr("ba.zahl.fase") if n == 1 else tr("ba.zahl.fasen", n=n)

        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        if bahn.ausgelassen:
            text = tr(
                "ba.ergebnis_fase_ausgelassen",
                fasen=fasen(bahn.fasen),
                lagen=lagen,
                zeit=zeit,
                ausgelassen=fasen(bahn.ausgelassen),
            )
        else:
            text = tr("ba.ergebnis_fase", fasen=fasen(bahn.fasen), lagen=lagen, zeit=zeit)
        return "; ".join(t for t in (text, fa.teilweise_text(bahn)) if t)

    def lege_an(self, job, tc, werte, flaechen):
        gross = [n for n in flaechen if n in (werte.get("gross") or ())]
        return fa.lege_an(
            job, tc, werte["stufe"], werte["zustellung"], flaechen=flaechen, gross=gross
        )

    def aendere(self, op, tc, werte, flaechen):
        fa.aendere(op, tc, werte["stufe"], werte["zustellung"], flaechen=flaechen)

    def ist(self, op):
        return fa.ist_fase_op(op)

    def werte_von(self, op):
        return {"stufe": float(op.Stufe), "zustellung": float(op.Zustellung)}


class _Entgraten(_Strategie):
    """Ein Fasenfräser bricht die Oberkanten der gewählten Wände (entgraten) – zuletzt, gegen
    keine Strategie im Wettbewerb; den Haken setzt man selbst."""

    kennung = "entgraten"
    aufloesung = eg.eb.SCHRITT
    gemerkt = GEMERKT_FASENFRAESER
    einsatz_reihenfolge = (wz.FASEN, wz.VERRUNDEN)

    def titel(self):
        return tr("ba.entgraten")

    def text(self):
        return tr("ba.entgraten.text")

    def fraeser_tooltip(self):
        return tr("ba.fasenfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.fasen_einsatz.tooltip")

    def felder(self):
        return (
            ("breite", tr("ba.entgraten.breite"), tr("ba.entgraten.breite.tooltip")),
            ("tiefer", tr("ba.entgraten.tiefer"), tr("ba.entgraten.tiefer.tooltip")),
        )

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art in (*wz.FASEND, wz.RADIENFRAESER)

    def passt(self, form, name):
        return eb.hat_oberkanten(form, name) or eb.hat_fasen(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        # Eine scharfe Kante: ob sie eine Fase bekommt, sagt die Zeichnung. Eine gezeichnete
        # Rundung sagt das Modell – außer einer Senkung über einer Bohrung (die senkt „Senken“).
        # Gezeichnete Fasen fräst der Block „Fase“, und nur angeklickt (Manuel, 2026-10-24: „wenn
        # sie angeklickt ist … wenn nicht wird sie nicht gemacht“); den Haken hier setzt man selbst.
        return any(
            not sk.ist_senkung(form, f"Face{f.nummer + 1}")
            and not fb.ist_fase(form, f"Face{f.nummer + 1}")
            for f in eb._gewaehlte_fasen(form, gewaehlte)
        )

    def unmoeglich_text(self):
        return tr("ba.entgraten.nicht")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "breite":
            return eb.BREITE
        if feld == "tiefer":
            return eb.TIEFER
        return 0.0

    def vorschau(self, job, werkzeug, werte, flaechen):
        return eg.vorschau(job, werkzeug, werte["breite"], werte["tiefer"], flaechen)

    def ergebnis_text(self, bahn, zeit):
        def zuege(n):
            return tr("ba.zahl.kantenzug") if n == 1 else tr("ba.zahl.kantenzuege", n=n)

        if bahn.ausgelassen:
            text = tr(
                "ba.ergebnis_entgraten_ausgelassen",
                zuege=zuege(bahn.ketten),
                zeit=zeit,
                ausgelassen=zuege(bahn.ausgelassen),
            )
        else:
            text = tr("ba.ergebnis_entgraten", zuege=zuege(bahn.ketten), zeit=zeit)
        text = "; ".join(t for t in (text, eg.teilweise_text(bahn)) if t)
        modell = getattr(bahn, "modell", ())
        einheit = einheiten.einheit(einheiten.LAENGE)
        fasen_ = [groesse_zeigen(b, einheiten.LAENGE, 2) or "0" for a, b in modell if a == "fase"]
        rund = [groesse_zeigen(r, einheiten.LAENGE, 2) or "0" for a, r in modell if a != "fase"]
        if fasen_:
            text += tr("ba.entgraten.aus_modell", breite=f"{', '.join(fasen_)} {einheit}")
        if rund:
            text += tr("ba.entgraten.rundung_modell", radius=", ".join(rund))
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return eg.lege_an(job, tc, werte["breite"], werte["tiefer"], flaechen=flaechen)

    def aendere(self, op, tc, werte, flaechen):
        eg.aendere(op, tc, werte["breite"], werte["tiefer"], flaechen=flaechen)

    def ist(self, op):
        return eg.ist_entgraten(op)

    def werte_von(self, op):
        return {"breite": float(op.Breite), "tiefer": float(op.Tiefer)}


class _Entgraten3D(_Strategie):
    """Fasen an Kanten im Raum (W-015 S5; Manuel, 2026-10-04: „nicht das Werkstück beschädigen“,
    „nicht nur auf den 45-Grad-Fräser“, „auch auf einer Dreiachs-Maschine“): an einer 5-Achs-Maschine
    angestellt (Fasenfräser oder ebene Stirn), sonst der Fasenfräser senkrecht – den Haken setzt
    man selbst."""

    kennung = "entgraten3d"
    gemerkt = GEMERKT_ENTGRATEN3D
    nimmt_kanten = True
    einsatz_reihenfolge = (wz.FASEN, wz.SCHLICHTEN)
    bevorzugt = wz.FASENFRAESER
    aufloesung = e3op.e3.SCHRITT  # der Schritt auf der Kante

    def aufloesung_erklaerung(self, vorschlag):
        return tr("ba.aufloesung.kante.tooltip", vorschlag=vorschlag)

    def titel(self):
        return tr("ba.e3")

    def text(self):
        return tr("ba.e3.text")

    def fraeser_tooltip(self):
        return tr("ba.e3.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.fasen_einsatz.tooltip")

    def felder(self):
        return (("breite", tr("ba.e3.breite"), tr("ba.e3.breite.tooltip")),)

    def haken(self):
        return (("fuenf", tr("ba.e3.fuenf"), tr("ba.e3.fuenf.tooltip"), True),)

    def haken_verborgen(self, feld, block):
        return feld == "fuenf" and not block.panel._fuenfachs()

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art in wz.FASEND or werkzeug.art in e3op.FLACH

    def passt(self, form, name):
        return e3op.passt(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        # Welche Kante eine Fase bekommt, sagt die Zeichnung – hat man Kanten angeklickt, dann
        # dafür (Manuel, 2026-10-05: „Kanten anklicken muss sein“).
        return any(str(n).startswith("Edge") and self.passt(form, n) for n in gewaehlte)

    def unmoeglich_text(self):
        return tr("ba.e3.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        return e3op.BREITE if feld == "breite" else 0.0

    def _fuenf(self, werte):
        return bool(werte.get("fuenf", False))

    def vorschau(self, job, werkzeug, werte, flaechen):
        return e3op.vorschau(
            job,
            werkzeug,
            werte["breite"],
            flaechen,
            fuenf=self._fuenf(werte),
            vorschub=werte.get("vorschub", 0.0),
        )

    def zeit(self, bahn, vorschub, eintauchen):
        return bahn.laenge / vorschub if vorschub > 0 else bahn.zeit

    def ergebnis_text(self, bahn, zeit):
        kanten_ = tr("ba.e3.kante") if bahn.kanten == 1 else tr("ba.e3.kanten", n=bahn.kanten)
        text = tr("ba.ergebnis_e3", kanten=kanten_, zeit=zeit)
        if bahn.schenkel[1] - bahn.schenkel[0] > 0.01:
            von = groesse_zeigen(bahn.schenkel[0], einheiten.LAENGE, 2) or "0"
            bis = groesse_zeigen(bahn.schenkel[1], einheiten.LAENGE, 2) or "0"
            text += tr("ba.e3.schenkel", von=von, bis=bis)
        if bahn.ausgelassen >= 0.5:
            text += " " + e3op.ausgelassen_text(bahn)
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return e3op.lege_an(job, tc, werte["breite"], self._fuenf(werte), flaechen=flaechen)

    def aendere(self, op, tc, werte, flaechen):
        e3op.aendere(op, tc, werte["breite"], self._fuenf(werte), flaechen=flaechen)

    def ist(self, op):
        return e3op.ist_entgraten3d(op)

    def werte_von(self, op):
        return {"breite": float(op.Fasenbreite), "fuenf": bool(op.FuenfAchsen)}


def _kegel_ergebnis(bahn, zeit):
    stellen = tr("ba.zahl.stelle") if bahn.stellen == 1 else tr("ba.zahl.stellen", n=bahn.stellen)
    tiefe = groesse_zeigen(bahn.tiefe, einheiten.LAENGE, 2) or "0"
    return tr(
        "ba.ergebnis_kegel",
        stellen=stellen,
        tiefe=f"{tiefe} {einheiten.einheit(einheiten.LAENGE)}",
        zeit=zeit,
    )


class _Zentrieren(_Strategie):
    """FreeCADs Bohren mit einem NC-Anbohrer über den Bohrungen (senken) – vor dem Bohren, gegen
    keine Strategie im Wettbewerb; den Haken setzt man selbst."""

    kennung = "zentrieren"
    gemerkt = GEMERKT_ANBOHRER
    einsatz_reihenfolge = (wz.ZENTRIEREN,)

    def titel(self):
        return tr("ba.zentrieren")

    def text(self):
        return tr("ba.zentrieren.text")

    def fraeser_tooltip(self):
        return tr("ba.anbohrer.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.zentrieren_einsatz.tooltip")

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.NC_ANBOHRER

    def passt(self, form, name):
        return bb.ist_bohrung(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob angebohrt wird, hängt am Bohrer, nicht am Modell

    def unmoeglich_text(self):
        return tr("ba.zentrieren.nicht")

    def vorschau(self, job, werkzeug, werte, flaechen):
        return sk.vorschau_zentrieren(
            job,
            werkzeug,
            flaechen,
            werte.get("vorschub", 0.0),
            stand=werte.get("materialstand"),
            danach=werte.get("danach", ()),
        )

    def ergebnis_text(self, bahn, zeit):
        return _kegel_ergebnis(bahn, zeit)

    def lege_an(self, job, tc, werte, flaechen):
        return sk.zentrieren_anlegen(job, tc, flaechen, danach=werte.get("danach", ()))

    def ist(self, op):
        return False  # FreeCADs eigene Operation – sie ändert FreeCADs Fenster


class _Rest(_Strategie):
    """Restmaterial: eine Kontur mit einem kleineren Fräser nur dort, wo der große davor nicht
    hinkam (kontur, RadiusDavor) – nach der Kontur, den Haken setzt man selbst."""

    kennung = "rest"
    gemerkt = GEMERKT_RESTFRAESER
    einsatz_reihenfolge = (wz.SCHLICHTEN, wz.SCHRUPPEN)

    def titel(self):
        return tr("ba.rest")

    def text(self):
        return tr("ba.rest.text")

    def fraeser_tooltip(self):
        return tr("ba.restfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.resteinsatz.tooltip")

    def felder(self):
        return (
            ("davor", tr("ba.rest.davor"), tr("ba.rest.davor.tooltip")),
            ("zustellung", tr("ba.zustellung"), tr("ba.rest.zustellung.tooltip")),
        )

    def passt(self, form, name):
        return bool(kb.waende(form, [name]))

    def vorgeschlagen(self, form, gewaehlte):
        return False  # nach den Rundungen und den Fräsern: BearbeitungPanel._rest_vorschlagen

    def unmoeglich_text(self):
        return tr("ba.rest.nicht")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            if einsatz is not None and einsatz.ap > 0:
                return einsatz.ap
            return float(werkzeug.durchmesser) if werkzeug is not None else ko.ZUSTELLUNG
        return 0.0  # davor: vom Fenster (_zusatz)

    def platzhalter(self, feld, werkzeug, einsatz):
        if feld == "davor":
            return tr("ba.rest.davor.leer")
        return super().platzhalter(feld, werkzeug, einsatz)

    def vorschau(self, job, werkzeug, werte, flaechen):
        davor = float(werte.get("davor", 0.0))
        if davor <= 0:
            raise ValueError(tr("ba.rest.davor.fehlt"))
        form = ff.von_werkzeug(werkzeug)
        return ko.vorschau(
            job,
            job.Model.Group,
            form,
            werte["zustellung"],
            float(form.radius),
            0.0,
            False,
            flaechen,
            REST_BREITE,
            schneidenlaenge=float(werkzeug.schneidenlaenge or 0.0),
            radius_davor=davor / 2,
            eintauchwinkel=_eintauchwinkel(werkzeug),
            stand_davor=werte.get("materialstand"),
        )

    def ergebnis_text(self, bahn, zeit):
        stellen_n = max(1, round(bahn.bahnen / max(bahn.lagen, 1)))
        stellen = tr("ba.zahl.stelle") if stellen_n == 1 else tr("ba.zahl.stellen", n=stellen_n)
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        return tr("ba.ergebnis_rest", stellen=stellen, lagen=lagen, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        r = float(tc.Tool.Diameter) / 2
        return ko.lege_an(
            job,
            tc,
            werte["zustellung"],
            r,
            0.0,
            False,
            REST_BREITE,
            flaechen=flaechen,
            radius_davor=float(werte["davor"]) / 2,
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        r = float(tc.Tool.Diameter) / 2
        ko.aendere(
            op,
            tc,
            werte["zustellung"],
            r,
            0.0,
            False,
            REST_BREITE,
            flaechen=flaechen,
            radius_davor=float(werte["davor"]) / 2,
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return ko.ist_rest(op)

    def werte_von(self, op):
        return {"davor": 2 * float(op.RadiusDavor), "zustellung": float(op.Zustellung)}


class _Schruppen3D(_Strategie):
    """Das Rohteil über Freiformflächen in Lagen wegräumen, Zwischenlagen für die Treppe
    (schruppen3d_bahn) – mit dem Fräser fürs Räumen; gegen keine Strategie im Wettbewerb."""

    kennung = "schruppen3d"
    aufloesung = r3op.sr.SCHRITT
    gemerkt = GEMERKT_RAEUMFRAESER
    einsatz_reihenfolge = (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN)

    def titel(self):
        return tr("ba.r3")

    def text(self):
        return tr("ba.r3.text")

    def fraeser_tooltip(self):
        return tr("ba.r3.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.r3.einsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.zustellung"), tr("ba.zustellung.tooltip")),
            ("zeilenabstand", tr("ba.zeilenabstand"), tr("ba.raeumen.zeilenabstand.tooltip")),
            ("aufmass", tr("ba.aufmass"), tr("ba.r3.aufmass.tooltip")),
            ("zwischen", tr("ba.zwischenlagen"), tr("ba.zwischenlagen.tooltip")),
        )

    def haken(self):
        return (
            ("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),
            # Nicht angehakt: Ob das Rohteil drumherum schon weg ist, weiß nur der Anwender –
            # angehakt führe der Fräser dort sonst ins Volle; der Satz darunter fragt danach
            # (_material_text, Frage 6).
            ("nur_ueber", tr("ba.r3.nur_ueber"), tr("ba.r3.nur_ueber.tooltip"), False),
            # Angehakt (Frage 4, Manuel am 2026-11-13): je Zwischenlage ein Streifen an der Wand
            # mit voller Schneide statt einer dünnen Scheibe – abgehakt die alte Reihenfolge.
            ("von_unten", tr("ba.r3.von_unten"), tr("ba.r3.von_unten.tooltip"), r3b.VON_UNTEN),
        )

    # Die großen Schrägen, die „Schnell – Fasenfräser“ dem Block „Fase“ gibt – hier nicht
    # (BearbeitungPanel._schraege_verteilen).
    ohne = frozenset()
    # Was das 3D-Schlichten entlang fährt, in Zustellungen (BearbeitungPanel._entlang_verteilen):
    # dort braucht es kein Schruppen in Höhenlagen.
    entlang = frozenset()
    # Die Kehlnut, die dieser Block für „Mit dem Radius der Rinne durchfahren“ vorfräst
    # (BearbeitungPanel._rinne_verteilen): mit dem Schaftfräser in Stufen längs der Rinne
    # (schlichten3d_bahn._in_lagen), nicht in Höhenlagen mit Bögen um die Enden – die Durchsicht
    # maß an der Rinne R 10 mit Ø 6 so 12 % Luft im Vorschub und Schleifen neben dem Rohteil.
    rinne_vor = frozenset()

    def passt(self, form, name):
        return name not in self.ohne and name not in self.entlang and s3b.ist_freiform(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        # Sobald eine Freiformfläche gewählt ist – auch neben Oberseite und Bohrungen (eine
        # Formplatte, P-2026-10-02-14); gefräst werden nur die Freiformflächen (flaechen_fuer).
        return any(self.passt(form, n) for n in gewaehlte)

    def unmoeglich_text(self):
        return tr("ba.r3.keine")

    def _rinne(self, werte, flaechen):
        """Fräst der Block die Kehlnut vor (rinne_vor, oder `werte` sagt es)?"""
        if werte.get("rinne_vor"):
            return True
        return bool(self.rinne_vor) and bool(flaechen) and set(flaechen) <= set(self.rinne_vor)

    @staticmethod
    def _rinne_argumente(werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für schlichten3d.vorschau: der Schaftfräser in Stufen
        längs der Rinne, so tief je Stufe wie die Zustellung (höchstens ein Viertel Ø), das
        Aufmaß des 3D-Schruppens bleibt für die Kugel."""
        form = ff.von_werkzeug(werkzeug)
        if form is None:
            raise ValueError(tr("s3.fehler.form"))
        d = float(werkzeug.durchmesser)
        stufe = min(float(werte["zustellung"] or d / 4), d / 4) if d > 0 else 1.0
        return (form, s3b.STUFEN_GRAT, list(flaechen)), {
            "aufmass": werte["aufmass"],
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "stufen": stufe,
        }

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zwischen":
            return r3b.ZWISCHEN
        if feld == "aufmass":
            return r3op.AUFMASS
        return _Raeumen().vorschlag(feld, werkzeug, einsatz)

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für schruppen3d.vorschau nach Job und Modell."""
        return (
            ff.von_werkzeug(werkzeug),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            list(flaechen),
        ), {
            "zwischen": werte["zwischen"],
            "gleichlauf": werte["gleichlauf"],
            "schneidenlaenge": float(werkzeug.schneidenlaenge or 0.0),
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "eintauchwinkel": _eintauchwinkel(werkzeug),
            "stand": werte.get("materialstand"),
            "nur_ueber": bool(werte.get("nur_ueber", False)),
            "von_unten": bool(werte.get("von_unten", r3b.VON_UNTEN)),
            "strategie": werte.get("strategie") or r3op.STRATEGIEN[0],
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        if self._rinne(werte, flaechen):
            argumente, weiter = self._rinne_argumente(werkzeug, werte, flaechen)
            return s3op.vorschau(job, job.Model.Group, *argumente, **weiter)
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return r3op.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie)."""
        if self._rinne(werte, flaechen):
            return "strategie", ("schlichten3d", *self._rinne_argumente(werkzeug, werte, flaechen))
        return "strategie", ("schruppen3d", *self._argumente(werkzeug, werte, flaechen))

    def ergebnis_text(self, bahn, zeit):
        if isinstance(bahn, s3b.Schlichtbahn):  # die Kehlnut vorgefräst (rinne_vor)
            return tr("ba.r3.rinne.ergebnis", n=bahn.stufen + 1, zeit=zeit)
        lagen = tr("ba.zahl.lage") if bahn.lagen == 1 else tr("ba.zahl.lagen", n=bahn.lagen)
        # In der N-Eck-Stange (n_eck_schruppen) und „Entlang“: Zeilen statt Ringe.
        if bahn.variante in ("zeilen", r3b.ENTLANG):
            zeilen = tr("ba.zahl.zeile") if bahn.ringe == 1 else tr("ba.zahl.zeilen", n=bahn.ringe)
            return tr("ba.ergebnis_raeumen", lagen=lagen, ringe=zeilen, zeit=zeit)
        ringe = tr("ba.zahl.ring") if bahn.ringe == 1 else tr("ba.zahl.ringe", n=bahn.ringe)
        if not bahn.zwischenlagen:
            return tr("ba.ergebnis_raeumen", lagen=lagen, ringe=ringe, zeit=zeit)
        zwischen = (
            tr("ba.zahl.zwischenlage")
            if bahn.zwischenlagen == 1
            else tr("ba.zahl.zwischenlagen", n=bahn.zwischenlagen)
        )
        if not bahn.lagen:  # eine Höhlung: die volle Lage findet nichts, nur die Zwischenlagen
            return tr("ba.ergebnis_raeumen", lagen=zwischen, ringe=ringe, zeit=zeit)
        return tr("ba.ergebnis_r3", lagen=lagen, zwischen=zwischen, ringe=ringe, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        if self._rinne(werte, flaechen):
            # Ein 3D-Schlichten mit dem Schaftfräser in Stufen längs der Rinne (_rinne_argumente).
            werkzeug = getattr(tc, "Tool", None)
            d = float(getattr(werkzeug, "Diameter", 0.0) or 0.0)
            op = s3op.lege_an(
                job,
                tc,
                s3b.STUFEN_GRAT,
                werte["aufmass"],
                flaechen=flaechen,
                name=tr("ba.r3.rinne.name", werkzeug=f"T{tc.ToolNumber}"),
            )
            stufe = min(float(werte["zustellung"] or d / 4), d / 4) if d > 0 else 1.0
            if "Stufen" in op.PropertiesList:
                op.Stufen = stufe
            return op
        return r3op.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["zwischen"],
            werte["gleichlauf"],
            flaechen=flaechen,
            nur_ueber=bool(werte.get("nur_ueber", False)),
            von_unten=bool(werte.get("von_unten", r3b.VON_UNTEN)),
            strategie=werte.get("strategie"),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        r3op.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["zwischen"],
            werte["gleichlauf"],
            flaechen=flaechen,
            nur_ueber=bool(werte.get("nur_ueber", False)),
            von_unten=bool(werte.get("von_unten", r3b.VON_UNTEN)),
            strategie=werte.get("strategie"),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return r3op.ist_schruppen3d(op) and not r3op.ist_restschruppen(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "zeilenabstand": float(op.Zeilenabstand),
            "aufmass": float(op.Aufmass),
            "zwischen": float(op.Zwischenlagen),
            "gleichlauf": bool(op.Gleichlauf),
            "nur_ueber": bool(getattr(op, "NurUeber", False)),
            "von_unten": bool(getattr(op, "ZwischenlagenVonUnten", False)),
        }

    # Die Auswahl „Strategie“ im Schritt Schruppen (_Block.wahl_strategie): je Weg der Name in der
    # Liste, ein Satz, was er tut, und der kurze Name für „Automatisch: … – 1,6 min“.
    @staticmethod
    def strategie_wahl():
        """[(Wert der Eigenschaft „Strategie“, Name in der Liste, Satz)]."""
        return (
            ("Automatisch", tr("r3.strategie.auto"), tr("ba.r3.strategie.auto.satz")),
            ("Entlang", tr("r3.strategie.entlang"), tr("ba.r3.strategie.entlang.satz")),
            ("Raeumen", tr("r3.strategie.raeumen"), tr("ba.r3.strategie.raeumen.satz")),
            ("Kontur", tr("r3.strategie.kontur"), tr("ba.r3.strategie.kontur.satz")),
        )

    @staticmethod
    def strategie_name(bahn):
        """„Entlang“, „Räumen“ oder „Kontur“ – was die Bahn `bahn` fährt; "" ohne Namen (die
        vorgefräste Rinne, die N-Eck-Stange)."""
        variante = getattr(bahn, "variante", None)
        if isinstance(bahn, s3b.Schlichtbahn) or variante in (None, "zeilen"):
            return ""
        if variante == r3b.ENTLANG:
            return tr("ba.r3.strategie.name.entlang")
        if variante == r3b.KONTUR:
            return tr("ba.r3.strategie.name.kontur")
        return tr("ba.r3.strategie.name.raeumen")


class _Restschruppen(_Schruppen3D):
    """Restschruppen: das 3D-Schruppen mit einem kleineren Fräser nur dort, wo der größere
    davor Material stehen ließ (schruppen3d mit DurchmesserDavor) – nach dem 3D-Schruppen, den
    Haken setzt man selbst."""

    kennung = "restschruppen"
    gemerkt = GEMERKT_RESTSCHRUPPFRAESER

    def titel(self):
        return tr("ba.rr")

    def text(self):
        return tr("ba.rr.text")

    def fraeser_tooltip(self):
        return tr("ba.rr.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.rr.einsatz.tooltip")

    def felder(self):
        return (("davor", tr("ba.rr.davor"), tr("ba.rr.davor.tooltip")),) + super().felder()

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob der kleine Fräser nachkommt, entscheidet man selbst

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "davor":
            return 0.0  # vom Fenster (_zusatz)
        return super().vorschlag(feld, werkzeug, einsatz)

    def platzhalter(self, feld, werkzeug, einsatz):
        if feld == "davor":
            return tr("ba.rr.davor.leer")
        return super().platzhalter(feld, werkzeug, einsatz)

    @staticmethod
    def davor(werte):
        """(Ø, Eckenradius) des Fräsers davor aus den Werten – von Hand eingetragen ein
        Schaftfräser. ValueError mit einem Satz, wenn keiner da ist."""
        durchmesser = float(werte.get("davor", 0.0) or 0.0)
        if durchmesser <= 0:
            raise ValueError(tr("ba.rr.davor.fehlt"))
        return durchmesser, float(werte.get("davor_eck") or 0.0)

    def haken(self):
        # Der Rest ist ohnehin nur, wo der größere Fräser davor stehen ließ.
        return (("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),)

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für schruppen3d.vorschau – mit dem Fräser davor, ohne
        Materialstand (die Zeit im Freien rechnet mit ihm)."""
        durchmesser, eckenradius = self.davor(werte)
        return (
            ff.von_werkzeug(werkzeug),
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            list(flaechen),
        ), {
            "zwischen": werte["zwischen"],
            "gleichlauf": werte["gleichlauf"],
            "schneidenlaenge": float(werkzeug.schneidenlaenge or 0.0),
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "eintauchwinkel": _eintauchwinkel(werkzeug),
            "davor": ff.torus(durchmesser / 2, min(eckenradius, durchmesser / 2)),
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return r3op.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie)."""
        return "strategie", ("schruppen3d", *self._argumente(werkzeug, werte, flaechen))

    def lege_an(self, job, tc, werte, flaechen):
        return r3op.lege_an(
            job,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["zwischen"],
            werte["gleichlauf"],
            flaechen=flaechen,
            davor=self.davor(werte),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def aendere(self, op, tc, werte, flaechen):
        r3op.aendere(
            op,
            tc,
            werte["zustellung"],
            werte["zeilenabstand"],
            werte["aufmass"],
            werte["zwischen"],
            werte["gleichlauf"],
            flaechen=flaechen,
            davor=self.davor(werte),
            eintauchwinkel=werte.get("eintauchwinkel"),
        )

    def ist(self, op):
        return r3op.ist_restschruppen(op)

    def werte_von(self, op):
        werte = dict(super().werte_von(op), davor=float(op.DurchmesserDavor))
        werte.pop("nur_ueber", None)  # die Haken hat das Restschruppen nicht
        werte.pop("von_unten", None)
        return werte


def _kippachse(job):
    """„X“ oder „Y“: um welche Achse des Jobs ein angestellter Kugelfräser kippt – die der ersten
    schwenkenden Rundachse der Maschine des Jobs (A um X, B um Y), sonst „X“."""
    datei = rw.gemerkte_maschine(job) if job is not None else ""
    eintrag = msp.finde(msp.laden(), datei) if datei else None
    for buchstabe in getattr(eintrag, "rundachsen", ()) or ():
        if buchstabe in ("A", "B"):
            return "X" if buchstabe == "A" else "Y"
    return "X"


def _wegkippen_bedarf(job, werkzeug, bahn, form):
    """wegkippen.Bedarf für die Vorschau (wegkippen.bedarf_fuer_bahn)."""
    from . import wegkippen as wk

    return wk.bedarf_fuer_bahn(job, werkzeug, bahn, form)


def _job_der(op):
    """Der Job der Operation – None, wenn sie in keinem steht."""
    return next((j for j in js.jobs(op.Document) if op in js.operationen(j)), None)


# 3D-Schlichten: 5 Achsen
KIPPHAKEN = ("anstellen", "wegkippen", "hinterschnitt", "spirale", "vorschlichten")
# Vorbohren fürs Räumen: der Bohrer zwischen dem Fräser und so viel mal ihm – größer passte er
# nicht mehr in den Kreis, den das Räumen für die Helix braucht (raeumen_bahn.ADAPTIV_HELIX).
VORBOHRER_HOECHSTENS = 1.6
VORBOHRER_LUFT = 0.5  # mm – am liebsten so viel größer als der Fräser, damit er frei hineinfällt
# mm – so viel lässt die Flanke an Wänden unter dem Rand, die danach die Spirale des 3D-Schlichtens
# fertig macht (Manuel, 2026-10-25, Frage 7: „Flanke grob, Spirale fertig“ – in der unteren Lage
# lag der Schaft von T1 sonst an der schon fertigen Wand an).
FLANKE_VOR_SPIRALE = 0.3
# Kegelsenker nach DIN 335 C (Ø, Ø der Spitze, Schaft-Ø; übliche Katalogmaße): „Kegelsenker …
# anlegen“ nimmt den kleinsten, der die Senkung abdeckt und dessen Spitze in die Bohrung passt.
# Ø (mm) – die Fasenfräser, die „Fasenfräser … anlegen“ anbietet (_fasenfraeser_vorschlag): der
# kleinste, dessen Kegel die Fase mit 1 mm Luft überdeckt; die Spitze (Ø, mm) wie üblich.
FASENFRAESER_REIHE = (6.0, 10.0, 12.0, 16.0, 20.0)
FASENFRAESER_SPITZE = 0.5

KEGELSENKER_REIHE = (
    (6.3, 1.5, 5.0),
    (8.3, 2.0, 6.0),
    (10.4, 2.5, 6.0),
    (12.4, 2.8, 8.0),
    (16.5, 3.2, 10.0),
    (20.5, 3.5, 10.0),
    (25.0, 3.8, 10.0),
    (31.0, 4.2, 12.0),
)
# Was im Grundjob einer Maschine mit waagerechter Spindel bleibt: die Strategien mit Achse je Satz.
SIMULTAN_IM_GRUNDJOB = ("flanke", "schlichten3d", "restschlichten", "entgraten3d")


def _vorschlichten_bis(werte):
    """z, bis zu der das 3D-Schlichten unter dem Rand vorschlichtet (Haken „Vorschlichten“ und
    eine Höhe aus der Flanke davor, BearbeitungPanel._vorschlichten_zusatz) – sonst None."""
    if not (werte.get("hinterschnitt") and werte.get("vorschlichten", True)):
        return None
    return werte.get("vorschlichten_bis")


class _Schlichten3D(_Strategie):
    """Freiformflächen in parallelen Zeilen auf der Hüllfläche des ganzen Teils
    (schlichten3d_bahn) – am liebsten mit dem Kugelfräser; gegen keine Strategie im Wettbewerb."""

    kennung = "schlichten3d"
    aufloesung = s3op.sb.SCHRITT
    gemerkt = GEMERKT_FRAESER_3D
    # Die Kugel mit dem Radius der Kehlnut, die die Vollnut darf, fährt mit diesen Werten
    # (BearbeitungPanel._rinne_werkzeuge).
    vollnut = False

    @property
    def einsatz_reihenfolge(self):
        if self.vollnut:
            return (wz.VOLLNUT, wz.SCHLICHTEN, wz.SCHRUPPEN)
        return (wz.SCHLICHTEN, wz.SCHRUPPEN)

    bevorzugt = wz.KUGELFRAESER
    ARTEN = (wz.KUGELFRAESER, wz.TORUSFRAESER, wz.SCHAFTFRAESER, wz.KONIKFRAESER)

    def titel(self):
        return tr("ba.s3")

    def text(self):
        return tr("ba.s3.text")

    def fraeser_tooltip(self):
        return tr("ba.s3.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.s3.einsatz.tooltip")

    def felder(self):
        return (
            ("grathoehe", tr("ba.grathoehe"), tr("ba.grathoehe.tooltip")),
            ("aufmass", tr("ba.aufmass"), tr("ba.s3.aufmass.tooltip")),
        )

    def haken(self):
        # 5 Achsen simultan S2 (angestellt.py; Manuel, 2026-10-04: „Ja, so bauen“) – ohne Vorgabe.
        # Unter dem Rand (hinterschnitt_bahn; Manuel, 2026-10-25: „und dann muss mit einem
        # kurgelfräser die wand geschlichtet werden“) – vorbelegt an, wirkt nur auf überdeckte
        # Flächen.
        return (
            ("anstellen", tr("ba.s3.anstellen"), tr("ba.s3.anstellen.tooltip"), False),
            ("wegkippen", tr("ba.s3.wegkippen"), tr("ba.s3.wegkippen.tooltip"), False),
            ("hinterschnitt", tr("ba.s3.unter"), tr("ba.s3.unter.tooltip"), True),
            # Manuel, 2026-10-25: „sozusagen abzeilen mit halt einer spirale nach unten“.
            ("spirale", tr("ba.s3.spirale"), tr("ba.s3.spirale.tooltip"), True),
            # Manuel, 2026-10-30, Frage 1: „vorschlichten“ – wo die Flanke davor einen Keil ließ.
            (
                "vorschlichten",
                tr("ba.s3.vorschlichten"),
                tr(
                    "ba.s3.vorschlichten.tooltip",
                    ab=groesse_zeigen(s3op.VORSCHLICHTEN_AB, einheiten.LAENGE, 1),
                    aufmass=groesse_zeigen(s3op.VORSCHLICHTEN_AUFMASS, einheiten.LAENGE, 1),
                ),
                True,
            ),
            # Zum Schluss eine Runde mit der Spitze auf dem Teilboden (schlichten3d_bahn.
            # _bodenrunde) – verborgen, bis die Vorschau zeigt, dass sie etwas wegnimmt; dann
            # von selbst an, mit der Mehrzeit am Haken (_haken_nach_vorschau; Manuel, 2026-11-21).
            ("bodenrunde", tr("ba.s3.bodenrunde"), tr("ba.s3.bodenrunde.tooltip"), False),
            # Leave out what other rings finish anyway (schlichten3d_bahn._ohne_entbehrliches):
            # on for new operations, the minutes it saves next to it (_haken_nach_vorschau).
            ("entbehrlich", tr("ba.s3.entbehrlich"), tr("ba.s3.entbehrlich.tooltip"), True),
            # Entlang fahren, in Zustellungen, statt in Höhenlagen vorzuschruppen – nur zu sehen,
            # wo alles Gewählte gerade in einer Richtung durchläuft (Manuel, 2026-11-28: „es gibt
            # keinerlei grund die werkzeugbahn so aufzubauen … einfach entlang der schräge
            # fahren“). Vorbelegt an.
            ("entlang", tr("ba.s3.entlang"), tr("ba.s3.entlang.tooltip"), True),
        )

    # Geht „entlang fahren“ mit der jetzigen Wahl (BearbeitungPanel._entlang_verteilen)?
    entlang_moeglich = False

    def haken_umgeschaltet(self, block, feld, an):
        """Entlang fahren an/aus: Das 3D-Schruppen gibt die Flächen ab oder bekommt sie wieder."""
        panel = block.panel
        if feld == "entlang" and panel.job is not None and not panel._fuellt:
            panel._haken_vorschlagen(vr.modell(panel.job).Shape)

    @staticmethod
    def stufe(werkzeug):
        """Die Zustellung je Stufe beim Entlangfahren (mm): beim Radienfräser sein Eckenradius,
        sonst ein Viertel des Durchmessers."""
        d = float(werkzeug.durchmesser)
        ecke = float(getattr(werkzeug, "eckradius", 0.0) or 0.0)
        return ecke if 0.0 < ecke < d / 2 - 1e-6 else d / 4

    def haken_verborgen(self, feld, block):
        if feld == "entlang":
            return not self.entlang_moeglich
        # Anstellen, Wegkippen und unter dem Rand nur an einer 5-Achs-Maschine – sonst wären sie
        # nur Rauschen; Vorschlichten nur nach „Flanke grob, Spirale fertig“ (Frage „Wände“).
        if feld == "vorschlichten" and getattr(block.panel, "_weg", {}).get("waende") != "spirale":
            return True
        if feld == "bodenrunde":
            # Nur im 3D-Schlichten, und erst, wenn die Vorschau einen Rest an der Unterkante
            # zeigt oder die gewählten Flächen den Teilboden erreichen (im groben Raster der
            # Vorschau fehlt ein dünner Rest sonst, die fertige Bahn hat ihn) oder der Haken schon
            # sitzt: sonst fährt die Runde nirgends – nur Rauschen.
            kasten = getattr(block, "haken_felder", {}).get(feld)
            vorschau = getattr(block, "vorschau", None)
            unten = getattr(vorschau, "unterkante", None) is not None or bool(
                getattr(vorschau, "boden_erreicht", False)
            )
            an = kasten is not None and kasten.isChecked()
            return self.kennung != "schlichten3d" or not (unten or an)
        if feld == "entbehrlich":
            return self.kennung != "schlichten3d" or not s3op.entbehrlich_moeglich(block.fraeser())
        return feld in KIPPHAKEN and not block.panel._fuenfachs()

    def haken_gesperrt(self, feld, block):
        if feld not in KIPPHAKEN:
            return None
        try:
            eintrag = block.panel.maschine()
        except AttributeError:  # die Wahl der Maschine gibt es noch nicht
            eintrag = None
        if eintrag is None or not eintrag.vorhanden or eintrag.art != msp.FRAESE_5:
            return tr("ba.s3.anstellen.ohne_maschine")
        werkzeug = block.fraeser()
        if werkzeug is None or werkzeug.art != wz.KUGELFRAESER:
            return tr("ba.s3.anstellen.ohne_kugel")
        return None

    def haken_gesperrt_warum(self, feld, block):
        # Manuel, 2026-10-16: „warum das anstellen aber nur mit einem kugelfräser geht weis ich
        # nun nicht ?“
        if feld != "wegkippen" and self.haken_gesperrt(feld, block) == tr(
            "ba.s3.anstellen.ohne_kugel"
        ):
            return tr("ba.s3.anstellen.ohne_kugel.warum")
        return None

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art in self.ARTEN and ff.von_werkzeug(werkzeug) is not None

    ohne = frozenset()  # wie beim 3D-Schruppen: was „Schnell – Fasenfräser“ der Fase gibt

    def passt(self, form, name):
        return name not in self.ohne and s3b.ist_freiform(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        # Sobald eine Freiformfläche gewählt ist – auch neben Oberseite und Bohrungen (eine
        # Formplatte, P-2026-10-02-14); gefräst werden nur die Freiformflächen (flaechen_fuer).
        return any(self.passt(form, n) for n in gewaehlte)

    def unmoeglich_text(self):
        return tr("ba.s3.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld != "grathoehe":
            return 0.0
        return SCHAFT_STUFE if _scharfe_ecke(werkzeug) else s3b.GRATHOEHE

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für schlichten3d.vorschau nach Job und Modell."""
        form = ff.von_werkzeug(werkzeug)
        if form is None:
            raise ValueError(tr("s3.fehler.form"))
        weiter = {
            "aufmass": werte["aufmass"],
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
        }
        weiter.update(self._unter_dem_rand(werkzeug, werte, form))
        if werte.get("bodenrunde"):  # ohne Haken die Bahn wie vorher, ohne neues Argument
            weiter["bodenrunde"] = True
        if werte.get("entbehrlich"):
            weiter["entbehrlich"] = True
        if self.entlang_moeglich and werte.get("entlang", True) and not self._ohne_stufen(werte):
            weiter["stufen"] = self.stufe(werkzeug)
        if werte.get("rinne_rest"):  # vorgefräst bis so weit über dem Grund der Kehlnut
            weiter["rinne_rest"] = float(werte["rinne_rest"])
        return (form, werte["grathoehe"], list(flaechen)), weiter

    # „Mit dem Radius der Rinne durchfahren“ (BearbeitungPanel._rinne_verteilen): einmal durch,
    # ohne Stufen – vorgefräst hat das 3D-Schruppen, oder der Fräser darf die Vollnut.
    ohne_stufen = False

    def _ohne_stufen(self, werte):
        return bool(werte.get("ohne_stufen", self.ohne_stufen))

    @staticmethod
    def _unter_dem_rand(werkzeug, werte, form):
        """Die Schlüsselwörter für schlichten3d.vorschau mit „Unter dem Rand“ (angehakt, eine
        Kugel): die Richtung, Halter und Schaft – sonst keine. Die Empfehlung rechnet der Block
        danach (_empfehlung_anstossen)."""
        weiter = {}
        if werte.get("hinterschnitt") and form.nur_kugel:
            weiter["richtung"] = s3op.hb.HINTERSCHNITT  # nur überdeckte Flächen, sonst „auto“
            weiter["spirale"] = bool(werte.get("spirale", True))
            if werte.get("vorschlichten", True) and werte.get("vorschlichten_bis") is not None:
                weiter["vorschlichten_bis"] = float(werte["vorschlichten_bis"])
            # Schaft und Halter aus der Werkzeugverwaltung (der Halter in Stücken, Kegel genau) –
            # wie sie im Magazin der Maschine stecken.
            bibliothek = _bibliothek_der_pruefung()
            if bibliothek is not None:
                masse = rw.masse_des_werkzeugs(werkzeug)
                laenge = rw.laenge_des_werkzeugs(werkzeug, bibliothek)[0]
                weiter["koerper"] = s3op.hb.koerper_des_werkzeugs(
                    masse, laenge, bibliothek.halter_fuer_pruefung(werkzeug)
                )
                weiter["schneide"] = float(masse.schneide)
        return weiter

    def _wegkippen(self, werkzeug, werte):
        """Rechnet die Vorschau den Bedarf zum Wegkippen mit (wegkippen.Bedarf)? Angehakt – oder an
        einer 5-Achs-Maschine für den Vorschlag (ergebnis_text; Manuel, 2026-11-06: „oder es mit
        Schwenken geht, weil es mal eine 5-Achs hat … Erst die Strategien mit den Werkzeugen, die
        wir haben“)."""
        self._wegkippen_an = bool(werte.get("wegkippen"))
        form = ff.von_werkzeug(werkzeug)
        gefragt = self._wegkippen_an or bool(werte.get("fuenfachs"))
        return gefragt and form is not None and form.nur_kugel

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        bahn = s3op.vorschau(job, job.Model.Group, *argumente, **weiter)
        if self._wegkippen(werkzeug, werte) and not getattr(bahn, "hinterschnitt", False):
            bahn.wegkippen = _wegkippen_bedarf(job, werkzeug, bahn, argumente[0])
        return bahn

    def zeit(self, bahn, vorschub, eintauchen):
        if getattr(bahn, "hinterschnitt", False):
            return bahn.zeit  # schon mit dem Vorschub (hinterschnitt_bahn)
        return super().zeit(bahn, vorschub, eintauchen)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie) – mit dem
        Wegkippen samt dessen Bedarf (bearbeitung_vorschau.schlichten3d_wegkippen: Halter und
        Länge liest der Arbeiter aus der Werkzeugverwaltung desselben Profils)."""
        argumente = self._argumente(werkzeug, werte, flaechen)
        if self._wegkippen(werkzeug, werte):
            return "schlichten3d_wegkippen", (werkzeug, *argumente)
        return "strategie", ("schlichten3d", *argumente)

    def ergebnis_text(self, bahn, zeit):
        text = self._ergebnis_text(bahn, zeit)
        bedarf = getattr(bahn, "wegkippen", None)
        if bedarf is None:
            return text
        werte = {
            "text": text,
            "senkrecht": groesse_zeigen(bedarf.senkrecht, einheiten.LAENGE, 1) or "0",
            "gekippt": groesse_zeigen(bedarf.gekippt, einheiten.LAENGE, 1) or "0",
            "auskragung": groesse_zeigen(bedarf.auskragung, einheiten.LAENGE, 1) or "0",
        }
        if not getattr(self, "_wegkippen_an", False):
            # Nicht angehakt: nur, wenn der Fräser senkrecht anstößt und weggekippt reicht.
            if bedarf.gekippt <= bedarf.auskragung < bedarf.senkrecht:
                knopf = html.escape(tr("ba.s3.wegkippen.anhaken"))
                satz = html.escape(tr("ba.s3.wegkippen.vorschlag", **werte), quote=False)
                return f"{satz} {_verweis('wegkippen:', knopf)}"
            return text
        if bedarf.auskragung < bedarf.gekippt:
            return tr("ba.s3.wegkippen.zu_kurz", **werte)
        return tr("ba.s3.wegkippen.bedarf", **werte)

    def _ergebnis_text(self, bahn, zeit):
        if getattr(bahn, "hinterschnitt", False):
            werte = {
                "n": bahn.linien,
                "neigung": f"{bahn.neigung:.0f}",
                "abstand": groesse_zeigen(bahn.abstand, einheiten.LAENGE, 2) or "0",
                "zeit": zeit,
            }
            if bahn.spirale:
                text = tr("ba.ergebnis_s3_unter_spirale", **werte)
            else:
                text = tr("ba.ergebnis_s3_unter", **werte)
            vor = getattr(bahn, "vor", None)
            if vor is not None:
                text = tr(
                    "ba.s3.vorschlichten.ergebnis",
                    text=text,
                    n=vor.linien,
                    zeit=_ziel_minuten(vor.zeit),
                )
            ecken = bahn.weggelassen - bahn.anstoesse
            if ecken and getattr(bahn, "ecken_radius", 0.0) > 0:
                d = groesse_zeigen(2.0 * bahn.ecken_radius, einheiten.LAENGE, 1) or "0"
                text += ". " + tr("ba.ergebnis_s3_unter.ecken_d", n=ecken, d=d)
            elif ecken:
                text += ". " + tr("ba.ergebnis_s3_unter.ecken", n=ecken)
            if bahn.anstoesse:
                text += (" " if ecken else ". ") + tr(
                    "ba.ergebnis_s3_unter.anstoss", n=bahn.anstoesse
                )
                if bahn.ausspannen is not None and bahn.ausspannen[1] is not None:
                    text += " " + tr(
                        "ba.ergebnis_s3_unter.mindestens",
                        heraus=f"{bahn.ausspannen[0]:.0f}",
                        mindestens=f"{math.ceil(bahn.ausspannen[1]):.0f}",
                    )
            return text
        # Rundungen mit (fast) dem Radius des Fräsers, je in einem Zug (rundung_bahn)
        n = int(getattr(bahn, "kehlen", 0) or 0)
        if n:
            kehlen = tr("ba.zahl.rundung") if n == 1 else tr("ba.zahl.rundungen", n=n)
            if not (bahn.zeilen or bahn.hoehenlinien or bahn.spirale):
                return tr("ba.ergebnis_s3_rundung", rundungen=kehlen, zeit=zeit)
            ohne = self.ergebnis_text(dataclasses.replace(bahn, kehlen=0), zeit)
            return tr("ba.ergebnis_s3_dazu", text=ohne, rundungen=kehlen)
        zeilen = tr("ba.zahl.zeile") if bahn.zeilen == 1 else tr("ba.zahl.zeilen", n=bahn.zeilen)
        werte = {
            "zeilen": zeilen,
            "richtung": "X" if bahn.laengs_x else "Y",
            "abstand": groesse_zeigen(bahn.abstand, einheiten.LAENGE, 2) or "0",
            "zeit": zeit,
        }
        if getattr(bahn, "aequidistant", False):
            ringe = tr("ba.zahl.ring") if bahn.zeilen == 1 else tr("ba.zahl.ringe", n=bahn.zeilen)
            return tr("ba.ergebnis_s3_aequi", ringe=ringe, **werte)
        if getattr(bahn, "flaeche", False):
            kurven = (
                tr("ba.zahl.kurve") if bahn.zeilen == 1 else tr("ba.zahl.kurven", n=bahn.zeilen)
            )
            return tr("ba.ergebnis_s3_flaeche", kurven=kurven, **werte)
        if bahn.spirale:
            werte["umlaeufe"] = (
                tr("ba.zahl.umlauf")
                if bahn.umlaeufe == 1
                else tr("ba.zahl.umlaeufe", n=bahn.umlaeufe)
            )
            if bahn.hoehenlinien:
                return tr("ba.ergebnis_s3_spirale_steil", n=bahn.hoehenlinien, **werte)
            return tr("ba.ergebnis_s3_spirale", **werte)
        if bahn.hoehenlinien:
            return tr("ba.ergebnis_s3_steil", n=bahn.hoehenlinien, **werte)
        return tr("ba.ergebnis_s3", **werte)

    def lege_an(self, job, tc, werte, flaechen):
        op = s3op.lege_an(job, tc, werte["grathoehe"], werte["aufmass"], flaechen=flaechen)
        s3op.stelle_an(op, werte.get("anstellen", False), _kippachse(job))
        s3op.stelle_weg(op, werte.get("wegkippen", False))
        s3op.unter_dem_rand(op, werte.get("hinterschnitt", False), werte.get("spirale", True))
        s3op.vorschlichten(op, _vorschlichten_bis(werte))
        s3op.bodenrunde(op, werte.get("bodenrunde", False))
        s3op.entbehrlich(op, werte.get("entbehrlich", False))
        self._stufen_setzen(op, tc, werte)
        return op

    @staticmethod
    def _rinne_rest_setzen(op, werte):
        """Die Kugel mit dem Radius der Kehlnut fährt nur unter dem Vorgefrästen (RinneRest). Ohne
        Angabe (beim „Ändern“) bleibt, was die Operation hat."""
        if "RinneRest" in op.PropertiesList and "rinne_rest" in werte:
            op.RinneRest = float(werte.get("rinne_rest", 0.0) or 0.0)

    def _stufen_setzen(self, op, tc, werte):
        if "Stufen" not in op.PropertiesList:
            return
        an = self.entlang_moeglich and werte.get("entlang", True) and not self._ohne_stufen(werte)
        werkzeug = getattr(tc, "Tool", None)
        d = float(getattr(werkzeug, "Diameter", 0.0) or 0.0)
        ecke = float(getattr(werkzeug, "CornerRadius", 0.0) or 0.0)
        stufe = ecke if 0.0 < ecke < d / 2 - 1e-6 else d / 4
        op.Stufen = stufe if an and d > 0 else 0.0
        self._rinne_rest_setzen(op, werte)

    def aendere(self, op, tc, werte, flaechen):
        s3op.aendere(op, tc, werte["grathoehe"], werte["aufmass"], flaechen=flaechen)
        s3op.stelle_an(op, werte.get("anstellen", False), _kippachse(_job_der(op)))
        s3op.stelle_weg(op, werte.get("wegkippen", False))
        s3op.unter_dem_rand(op, werte.get("hinterschnitt", False), werte.get("spirale", True))
        s3op.vorschlichten(op, _vorschlichten_bis(werte))
        s3op.bodenrunde(op, werte.get("bodenrunde", False))
        s3op.entbehrlich(op, werte.get("entbehrlich", False))
        self._stufen_setzen(op, tc, werte)

    def ist(self, op):
        return s3op.ist_schlichten3d(op) and not s3op.ist_restschlichten(op)

    def werte_von(self, op):
        return {
            "grathoehe": float(op.Grathoehe),
            "aufmass": float(op.Aufmass),
            "anstellen": bool(getattr(op, "Anstellen", False)),
            "wegkippen": bool(getattr(op, "Wegkippen", False)),
            "hinterschnitt": str(getattr(op, "Richtung", "")) == s3op.hb.HINTERSCHNITT,
            "spirale": bool(getattr(op, "UnterRandSpirale", False)),
            "bodenrunde": bool(getattr(op, "Bodenrunde", False)),
            "entbehrlich": bool(getattr(op, "Entbehrlich", False)),
            "entlang": float(getattr(op, "Stufen", 0.0) or 0.0) > 0,
        }


class _Flanke(_Strategie):
    """Die Flanke (5 Achsen simultan, flanke_bahn; Manuel, 2026-10-04: „Ja, so bauen“, „selbst
    anhaken, wenn schneller“): schräge Wände aus Geraden mit dem Mantel eines Schaftfräsers in
    einem Umlauf – an einer 5-Achs-Maschine, im Wettbewerb mit dem 3D-Schlichten."""

    kennung = "flanke"
    gemerkt = GEMERKT_FLANKENFRAESER
    einsatz_reihenfolge = (wz.SCHLICHTEN, wz.SCHRUPPEN)
    bevorzugt = wz.SCHAFTFRAESER
    aufloesung = flb.SCHRITT  # der Schritt an gekrümmten Kanten

    def aufloesung_erklaerung(self, vorschlag):
        return tr("ba.aufloesung.kante.tooltip", vorschlag=vorschlag)

    def titel(self):
        return tr("ba.fl")

    def text(self):
        return tr("ba.fl.text")

    def fraeser_tooltip(self):
        return tr("ba.fl.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.s3.einsatz.tooltip")

    def felder(self):
        return (
            ("aufmass", tr("ba.aufmass"), tr("ba.fl.aufmass.tooltip")),
            ("quer", tr("ba.fl.quer"), tr("ba.fl.quer.tooltip")),
        )

    def passt(self, form, name):
        return flb.ist_wand(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        return any(self.passt(form, n) for n in gewaehlte)  # die Zeit entscheidet (_wettbewerb)

    def unmoeglich_text(self):
        return tr("ba.fl.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "quer":
            # Am Keil unter einem überhängenden Rand mit voller Flanke: ein schmales ae – das des
            # dynamischen Einsatzes (Manuels T1: 2,4 bei ap 24,7) oder des Schruppens, sonst 20 %.
            durchmesser = float(getattr(werkzeug, "durchmesser", 0.0) or 0.0)
            if einsatz is not None and einsatz.art in (wz.DYNAMISCH, wz.SCHRUPPEN) and einsatz.ae:
                return (
                    min(float(einsatz.ae), 0.5 * durchmesser) if durchmesser else float(einsatz.ae)
                )
            return round(0.2 * durchmesser, 2)
        return 0.0

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für flanke.vorschau nach Job und Modell – die Körper über
        der Schneide aus der Werkzeugverwaltung (der Halter in der Wand: „bräuchte mindestens“)."""
        form = ff.von_werkzeug(werkzeug)
        if form is None or not form.eben:
            raise ValueError(tr("fl.fehler.fraeser"))
        radius = float(form.radius)
        schneide = float(getattr(werkzeug, "schneidenlaenge", 0.0) or 0.0) or 4.0 * radius
        bibliothek = _bibliothek_der_pruefung()
        return (form, radius, schneide, list(flaechen)), {
            "aufmass": werte["aufmass"],
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "koerper": flop.koerper_ueber_der_schneide(werkzeug, bibliothek),
            "quer": werte.get("quer", 0.0),
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return flop.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie) – am Kegel stand
        das Fenster dafür 2,7 s ohne Klick (P-2026-10-11-53)."""
        return "strategie", ("flanke", *self._argumente(werkzeug, werte, flaechen))

    def zeit(self, bahn, vorschub, eintauchen):
        return bahn.zeit  # mit dem Drehen der Achse (flanke_bahn._laenge_und_zeit)

    def ergebnis_text(self, bahn, zeit):
        umlaeufe = (
            tr("ba.fl.umlauf") if bahn.umlaeufe == 1 else tr("ba.fl.umlaeufe", n=bahn.umlaeufe)
        )
        werte = {"umlaeufe": umlaeufe, "neigung": f"{bahn.neigung:.0f}", "zeit": zeit}
        if bahn.lagen > 1:
            text = tr("ba.ergebnis_fl_lagen", lagen=bahn.lagen, **werte)
        else:
            text = tr("ba.ergebnis_fl", **werte)
        if getattr(bahn, "weiter_stellen", 0):
            # Schaft frei: in der unteren Lage weiter angestellt, an der Wand bleibt ein Keil.
            text = tr(
                "ba.fl.weiter",
                text=text,
                stellen=bahn.weiter_stellen,
                grad=zahl_zeigen(round(bahn.weiter, 2)),
                keil=groesse_zeigen(bahn.keil, einheiten.LAENGE, 2) or "0",
            )
        if getattr(bahn, "streift", 0):
            text = tr("ba.fl.streift", text=text, stellen=bahn.streift)
        return text

    def lege_an(self, job, tc, werte, flaechen):
        return flop.lege_an(
            job, tc, werte["aufmass"], flaechen=flaechen, quer=werte.get("quer", 0.0)
        )

    def aendere(self, op, tc, werte, flaechen):
        flop.aendere(op, tc, werte["aufmass"], flaechen=flaechen, quer=werte.get("quer", 0.0))

    def ist(self, op):
        return flop.ist_flanke(op)

    def werte_von(self, op):
        return {"aufmass": float(op.Aufmass), "quer": float(getattr(op, "Quer", 0.0))}


class _Restschlichten(_Schlichten3D):
    """Restschlichten: das 3D-Schlichten mit einem kleineren Fräser nur dort, wo der größere
    davor nicht hinkam (schlichten3d mit DurchmesserDavor) – nach dem 3D-Schlichten, den Haken
    setzt man selbst."""

    kennung = "restschlichten"
    gemerkt = GEMERKT_RESTFRAESER_3D
    ARTEN = (wz.KUGELFRAESER, wz.TORUSFRAESER)

    def titel(self):
        return tr("ba.rs")

    def text(self):
        return tr("ba.rs.text")

    def fraeser_tooltip(self):
        return tr("ba.rs.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.rs.einsatz.tooltip")

    def felder(self):
        return (("davor", tr("ba.rs.davor"), tr("ba.rs.davor.tooltip")),) + super().felder()

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob der kleine Fräser nachkommt, entscheidet man selbst

    def unmoeglich_text(self):
        return tr("ba.rs.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "davor":
            return 0.0  # vom Fenster (_zusatz)
        return super().vorschlag(feld, werkzeug, einsatz)

    def platzhalter(self, feld, werkzeug, einsatz):
        if feld == "davor":
            return tr("ba.rs.davor.leer")
        return super().platzhalter(feld, werkzeug, einsatz)

    @staticmethod
    def davor(werte):
        """(Ø, Eckenradius) des Fräsers davor aus den Werten – von Hand eingetragen eine Kugel.
        ValueError mit einem Satz, wenn keiner da ist."""
        durchmesser = float(werte.get("davor", 0.0) or 0.0)
        if durchmesser <= 0:
            raise ValueError(tr("ba.rs.davor.fehlt"))
        eckenradius = werte.get("davor_eck")
        return durchmesser, float(durchmesser / 2 if eckenradius is None else eckenradius)

    def _argumente(self, werkzeug, werte, flaechen):
        """(Argumente, Schlüsselwörter) für schlichten3d.vorschau – mit dem Fräser davor."""
        form = ff.von_werkzeug(werkzeug)
        if form is None:
            raise ValueError(tr("s3.fehler.form"))
        durchmesser, eckenradius = self.davor(werte)
        return (form, werte["grathoehe"], list(flaechen)), {
            "aufmass": werte["aufmass"],
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "davor": ff.torus(durchmesser / 2, min(eckenradius, durchmesser / 2)),
            **self._unter_dem_rand(werkzeug, werte, form),
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return s3op.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie)."""
        return "strategie", ("schlichten3d", *self._argumente(werkzeug, werte, flaechen))

    def lege_an(self, job, tc, werte, flaechen):
        op = s3op.lege_an(
            job,
            tc,
            werte["grathoehe"],
            werte["aufmass"],
            flaechen=flaechen,
            davor=self.davor(werte),
        )
        s3op.stelle_an(op, werte.get("anstellen", False), _kippachse(job))
        s3op.stelle_weg(op, werte.get("wegkippen", False))
        s3op.unter_dem_rand(op, werte.get("hinterschnitt", False))
        return op

    def aendere(self, op, tc, werte, flaechen):
        s3op.aendere(
            op, tc, werte["grathoehe"], werte["aufmass"], flaechen=flaechen, davor=self.davor(werte)
        )
        s3op.stelle_an(op, werte.get("anstellen", False), _kippachse(_job_der(op)))
        s3op.stelle_weg(op, werte.get("wegkippen", False))
        s3op.unter_dem_rand(op, werte.get("hinterschnitt", False))

    def ist(self, op):
        return s3op.ist_restschlichten(op)

    def werte_von(self, op):
        return {
            "davor": float(op.DurchmesserDavor),
            "grathoehe": float(op.Grathoehe),
            "aufmass": float(op.Aufmass),
            "anstellen": bool(getattr(op, "Anstellen", False)),
            "wegkippen": bool(getattr(op, "Wegkippen", False)),
            "hinterschnitt": str(getattr(op, "Richtung", "")) == s3op.hb.HINTERSCHNITT,
        }


class _Bleistift(_Strategie):
    """Die Kehlen der Freiformflächen nachfahren, wo der Kugelfräser zwei Flächen zugleich
    berührt (bleistift_bahn) – nach dem 3D-Schlichten, mit demselben Fräser; den Haken setzt man
    selbst."""

    kennung = "bleistift"
    aufloesung = bst.bb.RASTER
    gemerkt = GEMERKT_FRAESER_3D
    einsatz_reihenfolge = (wz.SCHLICHTEN, wz.SCHRUPPEN)
    bevorzugt = wz.KUGELFRAESER
    ARTEN = (wz.KUGELFRAESER, wz.TORUSFRAESER)

    def titel(self):
        return tr("ba.bs")

    def text(self):
        return tr("ba.bs.text")

    def fraeser_tooltip(self):
        return tr("ba.bs.fraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.bs.einsatz.tooltip")

    def felder(self):
        return (
            ("aufmass", tr("ba.aufmass"), tr("ba.bs.aufmass.tooltip")),
            ("breite", tr("ba.bs.breite"), tr("ba.bs.breite.tooltip")),
        )

    @staticmethod
    def _bahnen(werkzeug, werte):
        """Bahnen je Seite aus dem Feld „Breite je Seite“ (bleistift.bahnen_fuer)."""
        form = ff.von_werkzeug(werkzeug) if werkzeug is not None else None
        return bst.bahnen_fuer(werte.get("breite", 0.0), form)

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art in self.ARTEN and ff.von_werkzeug(werkzeug) is not None

    def passt(self, form, name):
        return s3b.ist_freiform(form, name)

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob die Kehle nachgefahren wird, entscheidet man selbst

    def unmoeglich_text(self):
        return tr("ba.bs.keine")

    def _argumente(self, werkzeug, werte, flaechen):
        """((Form, Flächen), weitere) für bleistift.vorschau – hier und im Nebenrechner."""
        form = ff.von_werkzeug(werkzeug)
        if form is None:
            raise ValueError(tr("bs.fehler.form"))
        weiter = {
            "aufmass": werte["aufmass"],
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "bahnen": self._bahnen(werkzeug, werte),
        }
        return (form, list(flaechen)), weiter

    def vorschau(self, job, werkzeug, werte, flaechen):
        argumente, weiter = self._argumente(werkzeug, werte, flaechen)
        return bst.vorschau(job, job.Model.Group, *argumente, **weiter)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.strategie) – im Hauptprozess
        stand das Fenster dafür 2,5 s am Stück (P-2026-10-11-71)."""
        return "strategie", ("bleistift", *self._argumente(werkzeug, werte, flaechen))

    def ergebnis_text(self, bahn, zeit):
        kehlen = tr("ba.zahl.kehle") if bahn.linien == 1 else tr("ba.zahl.kehlen", n=bahn.linien)
        laenge = groesse_zeigen(bahn.laenge, einheiten.LAENGE, 0) or "0"
        einheit = einheiten.einheit(einheiten.LAENGE)
        return tr("ba.ergebnis_bs", kehlen=kehlen, laenge=f"{laenge} {einheit}", zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        bahnen = bst.bahnen_fuer(werte.get("breite", 0.0), bst.vs.form_des_controllers(tc))
        return bst.lege_an(job, tc, werte["aufmass"], flaechen=flaechen, bahnen=bahnen)

    def aendere(self, op, tc, werte, flaechen):
        bahnen = bst.bahnen_fuer(werte.get("breite", 0.0), bst.vs.form_des_controllers(tc))
        bst.aendere(op, tc, werte["aufmass"], flaechen=flaechen, bahnen=bahnen)

    def ist(self, op):
        return bst.ist_bleistift(op)

    def werte_von(self, op):
        return {"aufmass": float(op.Aufmass), "breite": bst.breite_von(op)}


class _Senken(_Strategie):
    """FreeCADs Bohren mit einem Kegelsenker in die Senkungen des Modells (senken) – nach dem
    Bohren; das Modell sagt, dass sie kommen, darum vorgeschlagen."""

    kennung = "senken"
    gemerkt = GEMERKT_SENKER
    einsatz_reihenfolge = (wz.SENKEN, wz.FASEN)
    bevorzugt = wz.KEGELSENKER
    # Auch ein Fasenfräser mit dem Winkel der Senkung – erst, wenn man ihn unter „Nicht fertig“
    # nimmt (Panel._senken_angebot; Manuel zur Fase: „wenn in der werkzeugverwaltung
    # einfasenfräser ist .. sollte man fragen .. hey willst du den haben ?“).
    mit_fasenfraeser = False

    def titel(self):
        return tr("ba.senken")

    def text(self):
        return tr("ba.senken.text")

    def fraeser_tooltip(self):
        return tr("ba.senker.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.senken_einsatz.tooltip")

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.KEGELSENKER or (
            self.mit_fasenfraeser and werkzeug.art in wz.FASEND
        )

    def passt(self, form, name):
        return sk.ist_senkung(form, name)

    def unmoeglich_text(self):
        return tr("ba.senken.nicht")

    def vorschau(self, job, werkzeug, werte, flaechen):
        return sk.vorschau_senken(job, werkzeug, flaechen, werte.get("vorschub", 0.0))

    def ergebnis_text(self, bahn, zeit):
        return _kegel_ergebnis(bahn, zeit)

    def lege_an(self, job, tc, werte, flaechen):
        return sk.senken_anlegen(job, tc, flaechen)

    def ist(self, op):
        return False  # FreeCADs eigene Operation – sie ändert FreeCADs Fenster


class _Reiben(_Strategie):
    """FreeCADs Bohren mit einer Reibahle, G85 (reiben) – nach Bohren und Senken; der Bohrer
    bohrt dann kleiner vor, Bohrung fräsen und Kontur treten dort nicht an. Den Haken setzt
    man selbst: Ob eine Bohrung gerieben wird, steht nicht im Modell."""

    kennung = "reiben"
    gemerkt = GEMERKT_REIBAHLE
    einsatz_reihenfolge = (wz.REIBEN,)

    def titel(self):
        return tr("ba.reiben")

    def text(self):
        return tr("ba.reiben.text")

    def fraeser_tooltip(self):
        return tr("ba.reibahle.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.reiben_einsatz.tooltip")

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.REIBAHLE

    def passt(self, form, name):
        return any(b.durch or b.spitze > 0 for b in bb.bohrungen(form, [name]))

    def vorgeschlagen(self, form, gewaehlte):
        return False  # ob gerieben wird (H7), sagt das Modell nicht

    def unmoeglich_text(self):
        return tr("ba.reiben.nicht")

    def vorschau(self, job, werkzeug, werte, flaechen):
        return rbn.vorschau(job, werkzeug, flaechen, werte.get("vorschub", 0.0))

    def ergebnis_text(self, bahn, zeit):
        bohrungen = (
            tr("ba.zahl.bohrung")
            if bahn.bohrungen == 1
            else tr("ba.zahl.bohrungen", n=bahn.bohrungen)
        )
        return tr("ba.ergebnis_reiben", bohrungen=bohrungen, zeit=zeit)

    def lege_an(self, job, tc, werte, flaechen):
        return rbn.lege_an(job, tc, flaechen)

    def ist(self, op):
        return False  # FreeCADs eigene Operation – sie ändert FreeCADs Fenster


class _Ringnut(_Strategie):
    """„Ringnut fräsen“ (ringnut, ringnut_bahn): die Nuten in Bohrungen unter dem Rand
    (Sicherungsring, O-Ring) mit einem Scheiben- oder T-Nutenfräser. Mit dem Nutenfräser, der die
    meisten der gewählten Nuten kann, der größte (BearbeitungPanel._ringnutfraeser_waehlen);
    fehlt er, sagt es, womit es ginge, mit Knopf (_ringnut_angebot). Die Vorschau rechnet hier
    – Erkennen gemerkt, die Bahn und ihre Prüfung unter 0,1 s am Beispielteil: kein Nebenrechner."""

    kennung = "ringnut"
    gemerkt = GEMERKT_RINGNUTFRAESER
    einsatz_reihenfolge = (wz.VOLLNUT,)
    bevorzugt = wz.NUTENFRAESER

    def titel(self):
        return tr("ba.ringnut")

    def text(self):
        return tr("ba.ringnut.text")

    def fraeser_tooltip(self):
        return tr("ba.ringnutfraeser.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.ringnut_einsatz.tooltip")

    def felder(self):
        return (("zustellung", tr("ba.ringnut.zustellung"), tr("ba.ringnut.zustellung.tooltip")),)

    def haken(self):
        return (
            ("schlichten", tr("ba.ringnut.schlichten"), tr("ba.ringnut.schlichten.tooltip"), True),
            ("gleichlauf", tr("ba.gleichlauf"), tr("ba.gleichlauf.tooltip"), True),
        )

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.NUTENFRAESER

    def passt(self, form, name):
        return _ringnut_flaeche(form, name) and bool(rnb.ringnuten(form, [name]))

    def flaechen_fuer(self, form, gewaehlte):
        """Je gewählte Nut ihre Zylinderfläche – eine Ringfläche meint die Nut."""
        namen = []
        for nut in rnb.ringnuten(form, [n for n in gewaehlte if self.passt(form, n)]):
            if nut.name not in namen:
                namen.append(nut.name)
        return namen

    def unmoeglich_text(self):
        return tr("ba.ringnut.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        return rnop.zustellung_vorschlag(werkzeug, einsatz)

    def vorschau(self, job, werkzeug, werte, flaechen):
        return rnop.vorschau(
            job,
            job.Model.Group,
            werkzeug,
            werte["zustellung"],
            flaechen,
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            vorschub=werte.get("vorschub", 0.0),
            eintauchen=werte.get("eintauchen", 0.0),
            halter=werte.get("halter"),
            laenge=werte.get("laenge", 0.0),
            stand=werte.get("materialstand"),
        )

    def ergebnis_text(self, bahn, zeit):
        """Je Nut eine Zeile – „Face15: Ø 65 × 2,15, 1,5 tief – 2 Kreise, 3,2 min“ –, die das
        Werkzeug nicht kann, mit ihrem Grund."""
        zeilen = []
        for j in bahn.je_nut:
            kreise = (
                tr("ba.zahl.kreis") if j["kreise"] == 1 else tr("ba.zahl.kreise", n=j["kreise"])
            )
            zeilen.append(
                tr(
                    "ba.ergebnis_ringnut",
                    name=j["name"],
                    nut=j["nut"].text(),
                    kreise=kreise,
                    zeit=_zeit_text(j["zeit"]),
                )
            )
        for name, grund in getattr(bahn, "nicht_passend", ()) or ():
            zeilen.append(tr("ba.ringnut.nicht", name=name, grund=grund))
        if len(bahn.je_nut) > 1:
            zeilen.append(tr("ba.ringnut.zusammen", zeit=zeit))
        return "<br>".join(html.escape(z, quote=False) for z in zeilen)

    def lege_an(self, job, tc, werte, flaechen):
        return rnop.lege_an(
            job,
            tc,
            werte["zustellung"],
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
        )

    def aendere(self, op, tc, werte, flaechen):
        rnop.aendere(
            op,
            tc,
            werte["zustellung"],
            schlichten=werte["schlichten"],
            gleichlauf=werte["gleichlauf"],
            flaechen=flaechen,
        )

    def ist(self, op):
        return rnop.ist_ringnut(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "schlichten": bool(op.Schlichten),
            "gleichlauf": bool(op.Gleichlauf),
        }


class _Hobeln(_Strategie):
    """„Dichtnut hobeln“ (hobeln, hobeln_bahn; Spezifikation Strategien 13.10): den Grund einer
    umlaufenden Nut mit einem Stoßwerkzeug bei stehender Spindel in Umläufen hobeln – Riefen längs
    der Nut statt quer. Vorgefräst ist sie bis auf den Rest über dem Grund (das Räumen lässt ihn
    dort, BearbeitungPanel._zusatz). Nicht von sich aus angehakt: ob gehobelt wird, entscheidet
    man selbst (Strategiewahl). Fehlt ein Stoßwerkzeug, legt es ein Knopf an (_hobeln_angebot).
    Die Vorschau rechnet ein Nebenrechner (hintergrund)."""

    kennung = "hobeln"
    gemerkt = GEMERKT_STOSSWERKZEUG
    # Fläche hobeln (Manuel, 2026-12-01: „die Skizze auswählt und dann bearbeiten drückt und dann
    # als Hobeln sozusagen schon dasteht“): (Name der Skizze, Fläche darunter) – BearbeitungPanel
    skizze = None
    zaehler = ("leerumlaeufe",)
    einsatz_reihenfolge = (wz.HOBELN,)
    bevorzugt = wz.STOSSWERKZEUG

    def titel(self):
        return tr("ba.hobeln_flaeche") if self.skizze else tr("ba.hobeln")

    def text(self):
        return tr("ba.hobeln_flaeche.text") if self.skizze else tr("ba.hobeln.text")

    def fraeser_tooltip(self):
        return tr("ba.hobeln.werkzeug.tooltip")

    def einsatz_tooltip(self):
        return tr("ba.hobeln.einsatz.tooltip")

    def felder(self):
        return (
            ("zustellung", tr("ba.hobeln.zustellung"), tr("ba.hobeln.zustellung.tooltip")),
            ("rest", tr("ba.hobeln.rest"), tr("ba.hobeln.rest.tooltip")),
            ("leerumlaeufe", tr("ba.hobeln.leer"), tr("ba.hobeln.leer.tooltip")),
        )

    def haken(self):
        # Manuel, 2026-11-14: „das hobeln sollte auch bei nicht vor gefraeseter Nut funktionieren
        # oder?? Also das ja Sinn der Sache das man es nicht fräst“ – aus dem Vollen; das Vorfräsen
        # mit Rest bleibt wählbar, Vorgabe aus.
        return (
            ("vorfraesen", tr("ba.hobeln.vorfraesen"), tr("ba.hobeln.vorfraesen.tooltip"), False),
        )

    def haken_umgeschaltet(self, block, feld, an):
        """Vorfräsen an/aus: Räumen, „Schlichten danach“ und Kontur bekommen die Flächen der Nut
        zurück oder lassen sie aus (BearbeitungPanel._flaechen) – die Blöcke neu."""
        panel = block.panel
        if panel.job is not None and not panel._fuellt:
            panel._haken_vorschlagen(vr.modell(panel.job).Shape)

    def werkzeug_passt(self, werkzeug):
        return werkzeug.art == wz.STOSSWERKZEUG

    def passt(self, form, name):
        if self.skizze:  # Fläche hobeln: die Fläche unter der Skizze
            return name == self.skizze[1]
        return bool(hbn.hobelnuten(form, [name]))

    def flaechen_fuer(self, form, gewaehlte):
        """Je gewählte Nut ihr Grund – eine Wand meint die ganze Nut. Mit Skizze: die Fläche
        unter ihr."""
        if self.skizze:
            return [self.skizze[1]] if self.skizze[1] in gewaehlte else []
        namen = []
        for nut in hbn.hobelnuten(form, [n for n in gewaehlte if self.passt(form, n)]):
            if nut.name not in namen:
                namen.append(nut.name)
        return namen

    def vorgeschlagen(self, form, gewaehlte):
        # Ob gehobelt wird, entscheidet man selbst (Strategiewahl nur von Hand) – mit einer Skizze
        # hat man es entschieden.
        return bool(self.skizze) and self.skizze[1] in gewaehlte

    def unmoeglich_text(self):
        return tr("ba.hobeln.keine")

    def vorschlag(self, feld, werkzeug, einsatz):
        if feld == "zustellung":
            ap = float(getattr(einsatz, "ap", 0.0) or 0.0)
            return ap if ap > 0 else hop.ZUSTELLUNG
        if feld == "rest":
            return hop.REST
        if feld == "leerumlaeufe":
            return 1.0
        return 0.0

    def platzhalter(self, feld, werkzeug, einsatz):
        if feld == "leerumlaeufe":
            return "1"
        return super().platzhalter(feld, werkzeug, einsatz)

    @staticmethod
    def _leer(werte):
        return max(int(round(float(werte.get("leerumlaeufe", 1.0) or 0.0))), 0)

    def _weiter(self, werte):
        """Die Schlüsselwörter für hobeln.vorschau – reine Daten (auch für den Nebenrechner)."""
        return {
            "zustellung": werte["zustellung"],
            "rest": werte["rest"],
            "leerumlaeufe": self._leer(werte),
            "vorschub": werte.get("vorschub", 0.0),
            "eintauchen": werte.get("eintauchen", 0.0),
            "wand_aufmass": float(werte.get("wand_aufmass", 0.0) or 0.0),
            "vorgefraest": set(werte["vorgefraest"]) if "vorgefraest" in werte else None,
            "oben": werte.get("oben"),
            "aus_dem_vollen": not werte.get("vorfraesen"),
            "drehmaschine": werte.get("drehmaschine"),
            "skizze": self.skizze[0] if self.skizze else None,
        }

    def vorschau(self, job, werkzeug, werte, flaechen):
        return hop.vorschau(job, werkzeug, flaechen, **self._weiter(werte))

    def zeit(self, bahn, vorschub, eintauchen):
        """Die Zeit der Vorschau – schon gerechnet, wenn mit demselben Vorschub (bn.zeit über die
        167 000 Sätze am Deckel stand sonst 0,5 s im Fenster)."""
        if getattr(bahn, "zeit_mit", None) == (float(vorschub), float(eintauchen or 0.0)):
            return bahn.zeit
        return super().zeit(bahn, vorschub, eintauchen)

    def hintergrund(self, werkzeug, werte, flaechen):
        """Die Vorschau in einem Nebenrechner (bearbeitung_vorschau.hobeln): Im Fenster stand es
        dafür am Deckel 2,3 bis 3,2 s je geänderter Eingabe (gemessen 2026-11-15; bis 0.383.2
        hieß es hier „unter 0,1 s“). Die Spurlagen kommen mit zurück (hobeln_bahn.geplant), so
        rechnet „Anlegen“ sie nicht noch einmal."""
        return "hobeln", (werkzeug, list(flaechen), self._weiter(werte))

    def ergebnis_text(self, bahn, zeit):
        """Je Nut eine Zeile – „Face19: 3,6 breit, 2,7 tief, 265 lang, kleinster Radius 12 – 6
        Umläufe, 1,2 min“ –, dazu die gewählten, die nicht gehen, mit ihrem Grund."""
        zeilen = []
        for j in bahn.je_nut:
            umlaeufe = j["umlaeufe"] * j["spuren"]
            zeilen.append(
                tr(
                    "ba.ergebnis_hobeln",
                    name=j["name"],
                    nut=j["nut"].text(),
                    umlaeufe=umlaeufe,
                    zeit=_zeit_text(j["zeit"]),
                )
            )
        for name, grund in bahn.nicht_passend:
            zeilen.append(tr("ba.hobeln.nicht", name=name, grund=grund))
        if len(bahn.je_nut) > 1:
            zeilen.append(tr("ba.ringnut.zusammen", zeit=zeit))
        if getattr(bahn, "weg", ""):  # an der Drehmaschine: welcher Weg (hobeln_drehmaschine)
            zeilen.append(bahn.weg)
        return "<br>".join(html.escape(z, quote=False) for z in zeilen)

    def lege_an(self, job, tc, werte, flaechen):
        return hop.lege_an(
            job,
            tc,
            flaechen,
            zustellung=werte["zustellung"],
            rest=werte["rest"],
            leerumlaeufe=self._leer(werte),
            aufmass_wand=float(werte.get("wand_aufmass", 0.0) or 0.0),
            vorgefraest=bool(werte.get("vorfraesen")),
            oben=werte.get("oben"),
            skizze=job.Document.getObject(self.skizze[0]) if self.skizze else None,
        )

    def aendere(self, op, tc, werte, flaechen):
        hop.aendere(
            op,
            tc,
            flaechen,
            zustellung=werte["zustellung"],
            rest=werte["rest"],
            leerumlaeufe=self._leer(werte),
            vorgefraest=bool(werte.get("vorfraesen")),
        )

    def ist(self, op):
        return hop.ist_hobeln(op)

    def werte_von(self, op):
        return {
            "zustellung": float(op.Zustellung),
            "rest": float(op.Rest),
            "leerumlaeufe": float(op.Leerumlaeufe),
            "vorfraesen": bool(getattr(op, "Vorgefraest", False)),
        }


STRATEGIEN = (
    _Planfraesen,
    _Raeumen,
    _Tauchfraesen,  # der andere Weg für dieselben Böden
    _RestRaeumen,
    _SchlichtenDanach,
    _Nut,
    _Zentrieren,
    _Bohren,
    _Bohrung,
    # Die schräge Bohrung (3 Achsen): vorbohren, vorarbeiten, mit der Scheibe fertig.
    _SchraegVorbohren,
    _SchraegVorarbeiten,
    _SchraegFertig,
    _Kontur,
    _Rest,
    _Schruppen3D,
    _Restschruppen,
    _Schlichten3D,
    _Flanke,
    _Restschlichten,
    _Bleistift,
    _Senken,
    _Reiben,
    # Nach dem Fertigbearbeiten der Bohrungen (Bohrung fräsen, Schlichten danach, Reiben) – ihre
    # Scheibe fährt mittig im Eilgang durch die fertige Bohrung.
    _Ringnut,
    # Nach allem, was die Nut fräst (Räumen, Schlichten danach): Dort bleibt der Rest am Grund.
    _Hobeln,
    _Gewinde,
    _Gewindefraesen,
    _Fase,
    _Entgraten,
    _Entgraten3D,
)


# „Erst alles schruppen, dann alles schlichten“ (W-039; Manuel, 2026-10-25: „oder sollen wir
# alles rausschruppen und dann schlichten“; abends: Bohren, Senken und Gewinde zwischen Schruppen
# und Schlichten): je Strategie ihr Abschnitt – schruppen, Löcher, schlichten, Kanten; innerhalb
# eines Abschnitts die Folge aus STRATEGIEN. Bohrung fräsen gehört zu den Löchern (danach senkt
# und schneidet es dort); Nut und Kontur zum Schruppen (sie nehmen das meiste weg; fertig macht
# ihre Wände „Schlichten danach“, wenn es angehakt ist).
SCHRUPPEN_ZUERST = {
    "planfraesen": 0,
    "raeumen": 0,
    "tauchfraesen": 0,
    "restraeumen": 0,
    "nut": 0,
    "kontur": 0,
    "schruppen3d": 0,
    "restschruppen": 0,
    "zentrieren": 1,
    "bohren": 1,
    "bohrung": 1,
    "senken": 1,
    "reiben": 1,
    "gewinde": 1,
    "gewindefraesen": 1,
    "schraeg_vorbohren": 1,  # die schräge Bohrung: alle drei Schritte bei den Löchern
    "schraeg_vorarbeiten": 1,
    "schraeg_fertig": 1,
    "schlichtendanach": 2,
    "rest": 2,
    "schlichten3d": 2,
    "flanke": 2,
    "restschlichten": 2,
    "bleistift": 2,
    "ringnut": 2,  # nach dem Schlichten der Bohrung, vor den Kanten
    "hobeln": 2,  # nach dem Schlichten der Nutwände – zuletzt der Grund
    "fase": 3,
    "entgraten": 3,
    "entgraten3d": 3,
}


def _zahlenfeld(felder, name, text, tooltip, reihen, geaendert, einheit=None, mit_minus=False):
    """Ein Zahlenfeld mit Einheit in `reihen`; `mit_minus`: auch negative Werte (ein Versatz)."""
    eingabe = QtGui.QLineEdit()
    eingabe.setValidator(Zahlenpruefer(eingabe, mit_minus=mit_minus))
    eingabe.textChanged.connect(lambda _text: geaendert())
    felder[name] = eingabe
    if einheit is None:
        einheit = einheiten.einheit(einheiten.LAENGE)
    reihen.reihe(text, tooltip, mit_einheit(eingabe, einheit))
    return eingabe


class _Block:
    """Der Block einer Strategie im Fenster: der Haken als Titel, die Erklärung, Fräser und
    Einsatz, die Felder, das Ergebnis – und der Zustand dazu (Vorschau, Operation)."""

    def __init__(self, panel, strategie):
        self.panel = panel
        self.s = strategie
        self._fraeser = []  # die Werkzeuge in der Auswahl „Fräser“
        self._einsaetze = []
        self.vorwahl = None  # beim Ändern: Kennung des Fräsers der Operation
        self.tc_vorher = None  # beim Ändern: ihr Controller
        self.vorschau = None  # die grobe Bahn oder None
        # Die Vorschau zu den jetzigen Eingaben ist durch – mit Bahn, mit rotem Satz oder ohne
        # Fräser (vorschau_schritte); für die Szenarien: Ein Block mit rotem Satz hat keine Bahn.
        self.gerechnet = False
        self.genau = []  # die genauen Bahnen des Räumens im Nebenrechner (_genau_starten, W-036)
        self.schon_weg = False  # „Hier ist nichts mehr zu tun“ (Materialstand, W-012)
        self.zeit = None  # Minuten der Vorschau (bahn.zeit) – für den Wettbewerb
        self.ergebnis_basis = ""  # die Ergebniszeile ohne den Vergleich
        self.operation = None  # die angelegte Operation
        self.von_hand = False  # der Haken ist von Hand gesetzt – kein Vorschlag mehr
        self.fraeser_von_hand = False  # den Fräser hat man selbst gewählt (der Block „Fase“)
        self._setzt_selbst = False  # der Assistent wählt gerade den Fräser
        self.moeglich = True  # die Strategie geht mit der Wahl der Flächen
        # Schritt 2, der Überblick: der Haken mit dem Titel, das Ergebnis, rot was fehlt – oder,
        # passt die Strategie nicht zur Wahl, eine Zeile „Titel – was man anklicken muss“.
        self.widget = QtGui.QWidget()
        aufbau = QtGui.QVBoxLayout(self.widget)
        aufbau.setContentsMargins(0, 0, 0, 0)
        self.haken = QtGui.QCheckBox(strategie.titel())
        self.haken.setToolTip(strategie.text())
        schrift = self.haken.font()
        schrift.setBold(True)
        self.haken.setFont(schrift)
        self.haken.toggled.connect(lambda _an: self.panel.haken_geklickt(self))
        # Daneben „Vorschau“: die Werkzeugwege des Blocks im 3D (W-039; Manuel: „weg 1 ist so
        # und so [vorschau button]“) – nur, wenn seine Vorschau Punkte hat.
        kopfzeile = QtGui.QHBoxLayout()
        kopfzeile.setContentsMargins(0, 0, 0, 0)
        kopfzeile.addWidget(self.haken, 1)
        self.knopf_vorschau = knopf(
            tr("ba.frage.vorschau"),
            tr("ba.block.vorschau.tooltip"),
            lambda: self.panel._block_zeigen(self),
        )
        self.knopf_vorschau.setCheckable(True)
        self.knopf_vorschau.hide()
        kopfzeile.addWidget(self.knopf_vorschau)
        aufbau.addLayout(kopfzeile)
        self.kurz = _grau()
        self.kurz.setTextFormat(QtCore.Qt.RichText)
        self.kurz.setOpenExternalLinks(True)  # Vorschläge aus dem Katalog
        self.kurz.hide()
        aufbau.addWidget(self.kurz)
        self.ergebnis = _Satz(GRAU_TEXT)
        for etikett in (self.ergebnis, self.ergebnis.spiegel):  # „T… auf … mm ausspannen“
            etikett.linkActivated.connect(self._hinweis_verweis)
        aufbau.addWidget(self.ergebnis)
        # Was nach den Operationen davor noch zu tun ist (W-012; Manuel: „Ist überhaupt noch
        # viel Material vorhanden, was ich wegmachen muss“).
        self.material = _Satz(GRAU_TEXT)
        aufbau.addWidget(self.material)
        self.hinweis = _Satz(ROT)
        for etikett in (self.hinweis, self.hinweis.spiegel):
            etikett.linkActivated.connect(self._hinweis_verweis)
        aufbau.addWidget(self.hinweis)
        for satz in (self.ergebnis, self.material, self.hinweis):
            satz.zeige = panel.flaeche_hervorheben
        # Ein Angebot mit Knopf (der Block „Fase“: der Fasenfräser aus der Werkzeugverwaltung).
        self.angebot = _Angebot()
        aufbau.addWidget(self.angebot.zeilen[0][0])
        # Schritt 3, die Einstellungen – nur solange angehakt: der Titel, die Erklärung, Fräser,
        # Einsatz, Felder und Haken, darunter dasselbe Ergebnis.
        self.einstellungen = QtGui.QWidget()
        unten = QtGui.QVBoxLayout(self.einstellungen)
        unten.setContentsMargins(0, 0, 0, 0)
        self.titel = QtGui.QLabel(strategie.titel())
        schrift = self.titel.font()
        schrift.setBold(True)
        self.titel.setFont(schrift)
        unten.addWidget(self.titel)
        self.erklaerung = _grau(strategie.text())
        unten.addWidget(self.erklaerung)
        self.inhalt = QtGui.QWidget()
        innen = QtGui.QVBoxLayout(self.inhalt)
        innen.setContentsMargins(0, 0, 0, 0)
        self.reihen = _Reihen()
        self.wahl_fraeser = ganzer_text(QtGui.QComboBox())
        self.wahl_fraeser.currentIndexChanged.connect(lambda _i: self._fraeser_gewaehlt())
        # Steht nur „Anderer Fräser …“ in der Liste, ändert der Klick den Index nicht.
        self.wahl_fraeser.activated.connect(
            lambda i: self.anderer_fraeser(i) if not self._fraeser else None
        )
        self.reihen.reihe(tr("va.fraeser"), strategie.fraeser_tooltip(), self.wahl_fraeser)
        self.wahl_einsatz = QtGui.QComboBox()
        self.wahl_einsatz.currentIndexChanged.connect(lambda _i: self._einsatz_gewaehlt())
        self.reihen.reihe(tr("va.einsatz"), strategie.einsatz_tooltip(), self.wahl_einsatz)
        self.schnittwerte = _grau()
        self.reihen.ganz(self.schnittwerte)
        # Die Kühlart des Fräsers in diesem Job (kuehlung): zuerst die Vorgabe – wie im Magazin
        # beladen, sonst außen (Manuel, 2026-12-09: „Ja, Vorgabe außen, bau das so“).
        self.wahl_kuehlung = QtGui.QComboBox()
        self.wahl_kuehlung.addItem(tr("bs.kuehlung.vorgabe", art=wz.kuehlart_text("aussen")), "")
        for art in wz.KUEHLARTEN:
            self.wahl_kuehlung.addItem(wz.kuehlart_text(art), art)
        self.reihen.reihe(tr("ba.kuehlung"), tr("ba.kuehlung.tooltip"), self.wahl_kuehlung)
        # Steht der Fräser nicht im Magazin der Maschine (W-002 Stufe H2, E3 a): gelb, was das
        # heißt, und ein Knopf, der ihn dort einträgt.
        self.magazin_zeile = QtGui.QWidget()
        magazin = QtGui.QVBoxLayout(self.magazin_zeile)
        magazin.setContentsMargins(0, 0, 0, 0)
        self.magazin_satz = QtGui.QLabel()
        self.magazin_satz.setWordWrap(True)
        self.magazin_satz.setStyleSheet(f"color: {GELB};")
        magazin.addWidget(self.magazin_satz)
        self.knopf_magazin = knopf(
            tr("mg.uebernehmen"), tr("mg.uebernehmen.tooltip"), self.ins_magazin
        )
        magazin.addWidget(self.knopf_magazin, 0, QtCore.Qt.AlignLeft)
        self.magazin_zeile.hide()
        self.reihen.ganz(self.magazin_zeile)
        if strategie.kennung == "raeumen":
            self.wahl_bahn = QtGui.QComboBox()
            self.wahl_bahn.addItem(tr("ba.raeumen.bisherig"), "automatisch")
            self.wahl_bahn.addItem(tr("ba.raeumen.schnell_frei"), ra.ADAPTIV_FREI)
            self.reihen.reihe(tr("ba.raeumen.bahn"), tr("ba.raeumen.bahn.tooltip"), self.wahl_bahn)
            self.freivorschub = QtGui.QLineEdit()
            self.freivorschub.setValidator(Zahlenpruefer(self.freivorschub))
            self.freivorschub.setPlaceholderText(
                groesse_zeigen(ra.FREIVORSCHUB, einheiten.VORSCHUB)
            )
            self.freivorschub.textChanged.connect(lambda _text: self.panel.vorschau_starten())
            self.freivorschub_zeile = mit_einheit(
                self.freivorschub, einheiten.einheit(einheiten.VORSCHUB)
            )
            self.reihen.reihe(
                tr("ba.raeumen.freivorschub"),
                tr("ba.raeumen.freivorschub.tooltip"),
                self.freivorschub_zeile,
            )
            self.freivorschub_etikett = self.reihen._beschriftungen[-1]
            self.freivorschub_zeile.hide()
            self.freivorschub_etikett.hide()
            self.wahl_bahn.currentIndexChanged.connect(lambda _i: self._raeumwahl_geaendert())
        if strategie.kennung == "schruppen3d":
            # Wie das 3D-Schruppen fährt (Manuel, 2026-12-19: „schau das C der standart ist aber
            # man andere sachen irgendwie auch auswählen kann“): „Automatisch“ vorbelegt, je Weg
            # ein Satz als Tooltip des Eintrags und in der Zeile darunter.
            self.wahl_strategie = ganzer_text(QtGui.QComboBox())
            for i, (wert, name, satz) in enumerate(strategie.strategie_wahl()):
                self.wahl_strategie.addItem(name, wert)
                self.wahl_strategie.setItemData(i, satz, QtCore.Qt.ToolTipRole)
            self.reihen.reihe(
                tr("ba.r3.strategie"), tr("ba.r3.strategie.tooltip"), self.wahl_strategie
            )
            self.strategie_etikett = self.reihen._beschriftungen[-1]
            self.strategie_satz = _grau()
            # Im Fenster mit den Schritten steht die Auswahl gleich in der Karte des Blocks
            # (gui_bearbeitung_beta): dieselbe Zeile dort noch einmal.
            self.strategie_satz_karte = None
            self.reihen.ganz(self.strategie_satz)
            self._strategie_zeigen()
            self.wahl_strategie.currentIndexChanged.connect(lambda _i: self._strategie_gewaehlt())
        self.felder = {}
        for feld, text, tooltip in strategie.felder():
            _zahlenfeld(
                self.felder, feld, text, tooltip, self.reihen, self.panel.vorschau_starten,
                "" if feld in strategie.zaehler else None,  # eine Anzahl: ohne Einheit
            )  # fmt: skip
        if strategie.aufloesung:  # T-009: die Auflösung je Strategie, leer = Vorschlag
            _zahlenfeld(
                self.felder,
                "aufloesung",
                tr("ba.aufloesung"),
                strategie.aufloesung_erklaerung(
                    groesse_zeigen(strategie.aufloesung, einheiten.LAENGE)
                ),
                self.reihen,
                self.panel.vorschau_starten,
            )
        self.haken_felder = {}
        self._haken_texte = {}  # Name → (Beschriftung, Tooltip) – gesperrt kommt der Grund dazu
        for feld, text, tooltip, vorgabe in strategie.haken():
            # Umbrechend: „Cut along, in depth steps – instead of roughing in Z levels“ war im
            # schmalen Aufgabenbereich rechts abgeschnitten (Durchsicht 2026-12-19).
            kasten = UmbruchHaken(text)
            kasten.setToolTip(tooltip)
            kasten.setChecked(vorgabe)
            kasten.toggled.connect(lambda _an: self.panel.vorschau_starten())
            if hasattr(strategie, "haken_umgeschaltet"):
                kasten.toggled.connect(lambda an, f=feld: strategie.haken_umgeschaltet(self, f, an))
            self.haken_felder[feld] = kasten
            self._haken_texte[feld] = (text, tooltip)
            self.reihen.ganz(kasten)
        self._haken_nach_vorschau()  # noch ohne Vorschau: was erst sie zeigt, bleibt verborgen
        innen.addWidget(self.reihen.widget)
        # Die Eintauchstelle je geschlossener Nut (W-012 E1; Manuel: „an einer von mir aus
        # wählbaren Position in der Nut … aber natürlich mit Vorschlag“, Frage 2: a).
        self.eintauchen = {}  # Schlüssel der Nut → Anteil von A nach B; ohne: der Vorschlag
        self.stelle_waehlt = None  # „Im Bild wählen …“ wartet auf einen Klick: Schlüssel
        self._stellen = []  # aus der letzten Vorschau: (Schlüssel, Anteil, vorgeschlagen, A, B)
        self._stellen_zeilen = {}  # Schlüssel → die Teile ihrer Zeile
        self.stellen_box = QtGui.QWidget()
        self.stellen_aufbau = QtGui.QVBoxLayout(self.stellen_box)
        self.stellen_aufbau.setContentsMargins(0, 0, 0, 0)
        self.stellen_box.setVisible(False)
        innen.addWidget(self.stellen_box)
        unten.addWidget(self.inhalt)
        unten.addWidget(self.ergebnis.spiegel)
        unten.addWidget(self.material.spiegel)
        unten.addWidget(self.hinweis.spiegel)
        unten.addWidget(self.angebot.zeilen[1][0])

    # --- Zustand ---

    def aktiv(self):
        """Angehakt und möglich: Die Strategie wird gerechnet und angelegt (beim Ändern ist der
        Haken gesetzt und gesperrt)."""
        return self.moeglich and self.haken.isChecked()

    def zustand_zeigen(self):
        # Im Überblick (Schritt 2): passt die Strategie, der Haken und ihr Ergebnis – die Zeit
        # und um wie viel langsamer; passt sie nicht, der Titel und der Satz, was man dafür
        # anklicken muss. Ihre Felder stehen in Schritt 3, solange sie angehakt ist (Manuel,
        # 2026-10-02: „Du musst das irgendwie sinnvoll aufteilen … in Schritten“).
        self.haken.setVisible(self.moeglich)
        self.ergebnis.erlauben(self.moeglich)
        self.material.erlauben(self.moeglich)
        self.hinweis.erlauben(self.moeglich)
        # „Hier ist nichts zu tun“ an einem Block ohne Haken ist kein Fehler: grau, nicht rot
        # (an der Leiste mit Rinne stand unter „Kontur“ rot „die Wände räumt „Räumen“ bis durch“).
        self.hinweis.farbe_setzen(GRAU_TEXT if self.schon_weg and not self.aktiv() else ROT)
        self.angebot.erlauben(self.moeglich)
        self.kurz.setVisible(not self.moeglich)
        self.einstellungen.setVisible(self.aktiv())
        if not self.moeglich:
            titel = html.escape(self.s.titel())
            text = f"<b>{titel}</b> – {html.escape(self.erklaerung.text())}"
            if getattr(self, "katalog_zeile", ""):
                text += "<br>" + self.katalog_zeile  # mit Links (_im_katalog_zeile)
            self.kurz.setText(text)

    def fraeser(self):
        i = self.wahl_fraeser.currentIndex()
        return self._fraeser[i] if 0 <= i < len(self._fraeser) else None

    def einsatz(self):
        i = self.wahl_einsatz.currentIndex()
        return self._einsaetze[i] if 0 <= i < len(self._einsaetze) else None

    def vorschlag(self, feld):
        return self.s.vorschlag(feld, self.fraeser(), self.einsatz())

    def wert(self, feld):
        """Wert eines Felds (mm); leer oder ungültig gilt der Vorschlag."""
        text = self.felder[feld].text()
        try:
            if feld in self.s.zaehler:  # eine Anzahl: ohne Einheit, auch in Zoll
                return zahl_lesen(text) if text.strip() else self.vorschlag(feld)
            return groesse_lesen(text, einheiten.LAENGE) if text.strip() else self.vorschlag(feld)
        except ValueError:
            return self.vorschlag(feld)

    def haken_pruefen(self):
        """Haken, die nur mit einer bestimmten Maschine oder einem bestimmten Fräser gehen
        (Strategie.haken_gesperrt): gesperrt, abgehakt, der Grund hinter der Beschriftung."""
        for feld, kasten in getattr(self, "haken_felder", {}).items():
            grund = self.s.haken_gesperrt(feld, self)
            text, tooltip = self._haken_texte[feld]
            verborgen = self.s.haken_verborgen(feld, self)
            kasten.setVisible(not verborgen)
            if verborgen:
                grund = grund or ""
            kasten.setEnabled(grund is None)
            # Selbst abgehakt, weil er nicht ging – geht er wieder (eine andere Maschine), kommt
            # der Haken zurück (Entgraten 3D: „angestellt“ ist an einer 5-Achs-Maschine an).
            selbst_ab = self.__dict__.setdefault("_selbst_abgehakt", set())
            if grund is not None and kasten.isChecked():
                kasten.setChecked(False)
                selbst_ab.add(feld)
            elif grund is None and feld in selbst_ab:
                selbst_ab.discard(feld)
                kasten.setChecked(True)
            kasten.setText(
                text if grund is None else tr("ba.haken.gesperrt", text=text, grund=grund)
            )
            warum = self.s.haken_gesperrt_warum(feld, self) if grund else None
            kasten.setToolTip(f"{tooltip}\n\n{warum}" if warum else tooltip)

    def _haken_nach_vorschau(self):
        """Haken, die erst die Vorschau sichtbar macht („Zum Schluss eine Runde auf dem Teilboden“
        erst bei einem Rest an der Unterkante): nur sichtbar oder nicht (haken_verborgen)."""
        self._strategie_zeigen()  # „Automatisch: Entlang – 1,6 min“ (3D-Schruppen)
        entlang = getattr(self, "haken_felder", {}).get("entlang")
        if entlang is not None:
            sichtbar = not self.s.haken_verborgen("entlang", self)
            entlang.setVisible(sichtbar)
            if sichtbar and not entlang.isEnabled():
                # Verborgen sperrt haken_pruefen ihn und hängt „– geht …“ ohne Grund an (wie bei
                # der Bodenrunde unten): Sichtbar stand er grau mit „… – works“ da.
                entlang.setText(self._haken_texte["entlang"][0])
                entlang.setEnabled(True)
        kasten = getattr(self, "haken_felder", {}).get("entbehrlich")
        if kasten is not None and not self.s.haken_verborgen("entbehrlich", self):
            # Only rings run side by side like that: with any other pattern it would be noise. The
            # tick stays – it counts again when another cutter leads to rings.
            kasten.setVisible(bool(getattr(self.vorschau, "aequidistant", False)))
            text = self._haken_texte["entbehrlich"][0]
            spart = float(getattr(self.vorschau, "entbehrlich", 0.0) or 0.0)
            if kasten.isChecked() and spart >= 0.05:
                minuten = f"{spart:.1f}".replace(".", tr("zahl.komma"))
                text = tr("ba.s3.entbehrlich.spart", text=text, minuten=minuten)
            kasten.setText(text)
        kasten = getattr(self, "haken_felder", {}).get("bodenrunde")
        if kasten is not None:
            sichtbar = not self.s.haken_verborgen("bodenrunde", self)
            kasten.setVisible(sichtbar)
            if sichtbar:
                # Verborgen sperrt haken_pruefen ihn und hängt „– geht …“ an – er geht immer.
                text, tooltip = self._haken_texte["bodenrunde"]
                # Manuel, 2026-11-21: „wenn dadurch die gemoetrie besser an das hinkommt was
                # gefordert ist .. muss der benutzer darauf hingewiesen werden und der hacken muss
                # gesetzt werden ! aber halt mit dem hinweis "hey ... das dauert nen bissi
                # länger"“ – je Assistent einmal von selbst an; wer abwählt, bleibt dabei. Am Haken
                # steht, wie viel länger es dauert.
                if not getattr(self.panel, "_bodenrunde_gehakt", False):
                    self.panel._bodenrunde_gehakt = True
                    if not kasten.isChecked():
                        # Erst nach diesem Lauf: Das Anhaken startet die Vorschau neu und leert
                        # dabei block.vorschau – mitten im Lauf gemerkt, kam beim Abwählen (dieselben
                        # Werte wie zuerst) eine leere Vorschau aus dem Merker, der Haken verschwand.
                        QtCore.QTimer.singleShot(0, self._bodenrunde_anhaken)
                mehr = float(getattr(self.vorschau, "bodenrunde_minuten", 0.0) or 0.0)
                if kasten.isChecked() and mehr > 0:
                    minuten = f"{max(mehr, 0.1):.1f}".replace(".", tr("zahl.komma"))
                    text = tr("ba.s3.bodenrunde.laenger", text=text, minuten=minuten)
                kasten.setText(text)
                kasten.setToolTip(tooltip)
                kasten.setEnabled(True)

    def _bodenrunde_anhaken(self):
        """Hakt „Zum Schluss eine Runde auf dem Teilboden“ an (_haken_nach_vorschau) – nicht, wenn
        das Fenster inzwischen zu ist."""
        kasten = getattr(self, "haken_felder", {}).get("bodenrunde")
        if kasten is None or getattr(self.panel, "geschlossen", False):
            return
        try:
            if not kasten.isChecked():
                kasten.setChecked(True)  # rechnet die Vorschau neu
        except RuntimeError:  # Qt hat den Kasten schon abgebaut
            pass

    def werte(self):
        werte = {feld: self.wert(feld) for feld in self.felder}
        werte.update({feld: kasten.isChecked() for feld, kasten in self.haken_felder.items()})
        if self.s.kennung in ("schlichten3d", "restschlichten"):
            werte["aufnahme"] = self.panel.werkzeugaufnahme()  # für eine Empfehlung
            werte["fuenfachs"] = self.panel._fuenfachs()  # für den Vorschlag „Wegkippen“
        if self.s.kennung == "ringnut" and self.fraeser() is not None:
            # Schaft und Halter über der Oberkante prüft die Ringnut selbst (ringnut_bahn).
            werte["halter"], werte["laenge"] = self.panel._ringnut_halter(self.fraeser())
        if self.s.kennung == "schraeg_fertig" and self.fraeser() is not None:
            # Hals, Schaft und Halter gegen die Wand rechnet die schräge Bohrung selbst.
            werte["halter"], werte["laenge"] = self.panel._ringnut_halter(self.fraeser())
        if self.s.kennung == "schraeg_fertig":
            werte["vorgebohrt"], werte["vorarbeit_aufmass"] = self.panel._schraeg_geraeumt()
        if self.s.kennung == "schraeg_vorarbeiten":
            # Wie groß davor gebohrt wird: Bleibt rundum wenig, ist Vorarbeiten unnötig.
            bohren = self.panel.schraeg_vorbohren
            bohrer = bohren.fraeser() if bohren.aktiv() else None
            werte["vorgebohrt"] = float(bohrer.durchmesser) if bohrer is not None else 0.0
            # … und was das Werkzeug danach auf einmal nimmt (sein Überstand).
            if self.panel.job is not None:
                liste = self.panel._schraege_bohrungen_der_wahl(vr.modell(self.panel.job).Shape)
                werte["ueberstand"] = self.panel._schraeg_ueberstand(liste)
        if self.s.kennung in ("kontur", "raeumen"):
            werte["voll_ap"] = self.vollnut_ap()
        if self.s.kennung == "nut":
            werte["eintauchen_bei"] = dict(self.eintauchen)
        elif self.s.kennung == "schruppen3d":
            werte["strategie"] = self.wahl_strategie.currentData()
        elif self.s.kennung == "raeumen":
            werte["variante"] = self.wahl_bahn.currentData()
            text = self.freivorschub.text().strip()
            try:
                werte["freivorschub"] = (
                    groesse_lesen(text, einheiten.VORSCHUB) if text else ra.FREIVORSCHUB
                )
            except ValueError:  # unfertige Eingabe: die Vorschau nennt den ungültigen Vorschub
                werte["freivorschub"] = 0.0
        return werte

    def _strategie_gewaehlt(self):
        self._strategie_zeigen()
        self.panel.vorschau_starten()

    def _strategie_zeigen(self):
        """Die Zeile unter der Auswahl „Strategie“ des 3D-Schruppens: der Satz zum gewählten Weg –
        bei „Automatisch“, sobald die Vorschau da ist, was sie genommen hat („Automatisch:
        Entlang – 1,6 min“)."""
        wahl = getattr(self, "wahl_strategie", None)
        if wahl is None:
            return
        gewaehlt = wahl.currentData()
        text = next((satz for wert, _n, satz in self.s.strategie_wahl() if wert == gewaehlt), "")
        if gewaehlt == r3op.STRATEGIEN[0] and self.vorschau is not None:
            name = self.s.strategie_name(self.vorschau)
            if name:
                zeit = _ziel_minuten(self.zeit) if self.zeit is not None else "?"
                text = tr("ba.r3.strategie.genommen", name=name, zeit=zeit)
        self.strategie_satz.setText(text)
        if self.strategie_satz_karte is not None:
            self.strategie_satz_karte.setText(text)

    def strategie_von(self, op):
        """Die gespeicherte Strategie des 3D-Schruppens in der Auswahl zeigen (beim Ändern)."""
        nummer = self.wahl_strategie.findData(str(getattr(op, "Strategie", "") or ""))
        self.wahl_strategie.setCurrentIndex(max(nummer, 0))

    def _raeumwahl_geaendert(self):
        schnell = self.wahl_bahn.currentData() == ra.ADAPTIV_FREI
        self.freivorschub_zeile.setVisible(schnell)
        self.freivorschub_etikett.setVisible(schnell)
        self.panel.vorschau_starten()

    def raeumwahl_von(self, op):
        """Die gespeicherte Räumwahl zeigen; auch eine bisher vorgegebene Variante bleibt."""
        variante = str(op.Variante)
        bisher = "automatisch" if variante == ra.ADAPTIV_FREI else variante
        self.wahl_bahn.setItemData(0, bisher)
        if bisher != "automatisch":
            self.wahl_bahn.setItemText(0, tr("ba.raeumen.bisherig_variante", variante=bisher))
        self.wahl_bahn.setCurrentIndex(1 if variante == ra.ADAPTIV_FREI else 0)
        self.freivorschub.setText(groesse_zeigen(float(op.Freivorschub) * 60.0, einheiten.VORSCHUB))

    # --- Die Eintauchstelle der Nut (W-012 E1) ---

    def stellen_zeigen(self, stellen):
        """Je geschlossener Nut eine Zeile „Eintauchen bei“: die Liste – der Vorschlag, die beiden
        Enden, die Mitte, eine angeklickte Stelle – und „Im Bild wählen …“. Neu gebaut, wenn sich
        die Nuten ändern; sonst nur die Texte."""
        stellen = list(stellen or [])
        gleich = [st[0] for st in stellen] == [st[0] for st in self._stellen]
        self._stellen = stellen
        if not gleich:
            while self.stellen_aufbau.count():
                alt = self.stellen_aufbau.takeAt(0).widget()
                if alt is not None:
                    alt.deleteLater()
            self._stellen_zeilen = {}
            for nummer, (schluessel, *_rest) in enumerate(stellen):
                self._stellen_zeilen[schluessel] = self._stelle_zeile(nummer, len(stellen))
        for schluessel, anteil, vorgeschlagen, a, b in stellen:
            self._stelle_fuellen(schluessel, anteil, vorgeschlagen, a, b)
        self.stellen_box.setVisible(bool(stellen))

    def _stelle_zeile(self, nummer, anzahl):
        zeile = QtGui.QWidget()
        aufbau = QtGui.QHBoxLayout(zeile)
        aufbau.setContentsMargins(0, 0, 0, 0)
        text = tr("ba.nut.eintauchen")
        if anzahl > 1:
            text = tr("ba.nut.eintauchen.nut", n=nummer + 1)
        etikett = QtGui.QLabel(text)
        etikett.setToolTip(tr("ba.nut.eintauchen.tooltip"))
        aufbau.addWidget(etikett)
        wahl = QtGui.QComboBox()
        wahl.setToolTip(tr("ba.nut.eintauchen.tooltip"))
        ruhiges_mausrad(wahl)
        aufbau.addWidget(wahl, 1)
        im_bild = QtGui.QPushButton(tr("ba.nut.im_bild"))
        im_bild.setToolTip(tr("ba.nut.im_bild.tooltip"))
        im_bild.setCheckable(True)
        aufbau.addWidget(im_bild)
        self.stellen_aufbau.addWidget(zeile)
        teile = {"wahl": wahl, "im_bild": im_bild}
        wahl.currentIndexChanged.connect(lambda _i, t=teile: self._stelle_gewaehlt(t))
        im_bild.toggled.connect(lambda an, t=teile: self._im_bild(t, an))
        return teile

    def _stelle_fuellen(self, schluessel, anteil, vorgeschlagen, a, b):
        """Die Liste einer Nut: an erster Stelle der Vorschlag, dann Ende, Ende, Mitte und die
        angeklickte Stelle; gewählt, was im Block steht."""
        teile = self._stellen_zeilen[schluessel]
        teile["schluessel"], teile["a"], teile["b"] = schluessel, a, b
        wahl = teile["wahl"]

        def ort(t):
            x = a[0] + (b[0] - a[0]) * t
            y = a[1] + (b[1] - a[1]) * t
            return {
                "x": groesse_zeigen(x, einheiten.LAENGE) or "0",
                "y": groesse_zeigen(y, einheiten.LAENGE) or "0",
            }

        if vorgeschlagen and anteil is not None:
            vorschlag = tr("ba.nut.vorschlag.stelle", **ort(anteil))
        elif vorgeschlagen:
            vorschlag = tr("ba.nut.vorschlag.enden")
        else:  # gewählt – der Vorschlag rechnet erst ohne Wahl
            vorschlag = tr("ba.nut.vorschlag")
        eintraege = [
            (vorschlag, None),
            (tr("ba.nut.ende", **ort(0.0)), 0.0),
            (tr("ba.nut.ende", **ort(1.0)), 1.0),
            (tr("ba.nut.mitte", **ort(0.5)), 0.5),
        ]
        gewaehlt = self.eintauchen.get(schluessel)
        if gewaehlt is not None and all(abs(gewaehlt - wert) > 1e-6 for _t, wert in eintraege[1:]):
            eintraege.append((tr("ba.nut.angeklickt", **ort(gewaehlt)), gewaehlt))
        wahl.blockSignals(True)
        try:
            wahl.clear()
            for text, wert in eintraege:
                wahl.addItem(text, wert)
            index = 0
            if gewaehlt is not None:
                index = next(
                    (i for i, (_t, w) in enumerate(eintraege) if w is not None
                     and abs(w - gewaehlt) < 1e-6),
                    0,
                )  # fmt: skip
            wahl.setCurrentIndex(index)
        finally:
            wahl.blockSignals(False)

    def _stelle_gewaehlt(self, teile):
        if self.panel._fuellt or "schluessel" not in teile:
            return
        wert = teile["wahl"].currentData()
        if wert is None:
            self.eintauchen.pop(teile["schluessel"], None)
        else:
            self.eintauchen[teile["schluessel"]] = float(wert)
        self.panel.vorschau_starten()

    def _im_bild(self, teile, an):
        """„Im Bild wählen …“: der nächste Klick in die Nut ist ihre Eintauchstelle."""
        for andere in self._stellen_zeilen.values():
            if andere is not teile and andere["im_bild"].isChecked():
                andere["im_bild"].blockSignals(True)
                andere["im_bild"].setChecked(False)
                andere["im_bild"].blockSignals(False)
        self.stelle_waehlt = teile.get("schluessel") if an else None

    def stelle_angeklickt(self, punkt):
        """Der Klick für „Im Bild wählen …“: die Stelle der Mittellinie, die ihm am nächsten
        liegt, wird die Eintauchstelle der Nut."""
        teile = self._stellen_zeilen.get(self.stelle_waehlt)
        self.stelle_waehlt = None
        if teile is None:
            return
        teile["im_bild"].blockSignals(True)
        teile["im_bild"].setChecked(False)
        teile["im_bild"].blockSignals(False)
        a, b = teile["a"], teile["b"]
        dx, dy = b[0] - a[0], b[1] - a[1]
        laenge2 = dx * dx + dy * dy
        anteil = 0.0
        if laenge2 > 1e-12:
            x, y = float(punkt[0]), float(punkt[1])
            anteil = min(1.0, max(0.0, ((x - a[0]) * dx + (y - a[1]) * dy) / laenge2))
        self.eintauchen[teile["schluessel"]] = anteil
        self.panel.vorschau_starten()

    def kann_anlegen(self):
        return self.fraeser() is not None and self.einsatz() is not None and not self.hinweis.text()

    def merken(self):
        if self.fraeser() is not None:
            _parameter().SetString(self.s.gemerkt, self.fraeser().kennung)

    # --- Fräser und Einsatz ---

    @staticmethod
    def _passende_einsaetze(werkzeug, werkstoff):
        """Die Einsätze mit Drehzahl und Vorschub – nur mit ihnen gibt es einen Controller."""
        return [e for e in werkzeug.einsaetze(werkstoff) if js.werte(werkzeug, e)[1] > 0]

    def vollnut_ap(self):
        """Das ap des Einsatzes „Vollnut“ des gewählten Fräsers (mm) – so tief darf er in voller
        Breite schneiden (nut_bahn.voll_ap); 0 ohne ihn (dann VOLLNUT_AP · D)."""
        werkzeug = self.fraeser()
        if werkzeug is None:
            return 0.0
        for e in werkzeug.einsaetze(self.panel.werkstoff()):
            if e.art == wz.VOLLNUT and e.ap > 0:
                return float(e.ap)
        return 0.0

    def fraeser_setzen_selbst(self, werkzeug):
        """Wie fraeser_setzen – aber als Wahl des Assistenten, nicht von Hand."""
        jetzt = self.fraeser()
        if werkzeug is not None and jetzt is not None and jetzt.kennung == werkzeug.kennung:
            return True
        self._setzt_selbst = True
        try:
            return self.fraeser_setzen(werkzeug)
        finally:
            self._setzt_selbst = False

    def fraeser_setzen(self, werkzeug):
        """Wählt `werkzeug` in der Auswahl „Fräser“, wenn es dort steht; gibt zurück, ob."""
        kennungen = [w.kennung for w in self._fraeser]
        if werkzeug is None or werkzeug.kennung not in kennungen:
            return False
        self.wahl_fraeser.setCurrentIndex(mg.index_von(self._fraeser, werkzeug))
        return True

    def fraeser_fuellen(self, bibliothek, werkstoff):
        """Die Werkzeuge, mit denen die Strategie arbeitet (_Strategie.werkzeug_passt: Fräser mit
        ebener Stirn, beim Bohren Bohrer), mit Schnittwerten für den Werkstoff; vorgewählt der
        bisher gewählte, beim Ändern der der Operation, sonst der zuletzt benutzte, sonst
        einer mit dem ersten Einsatz der Reihenfolge, sonst ein Schaftfräser."""
        vorher = self.fraeser()
        # Mit Magazin der Maschine (W-002 Stufe H2, E7 a) dessen Werkzeuge vorn, beladene zuerst.
        magazin = self.panel.magazin()
        passende = [
            w
            for w in mg.sortiert(bibliothek.werkzeuge, magazin, bibliothek)
            # Ein Stoßwerkzeug hat keinen Durchmesser – seine Klinge hat eine Breite.
            if (w.durchmesser > 0 or w.art == wz.STOSSWERKZEUG)
            and self.s.werkzeug_passt(w)
            and self._passende_einsaetze(w, werkstoff)
        ]
        self._fraeser = [w for w in passende if self.panel.von_vorn_moeglich(w)]
        self._nur_radial = bool(passende) and not self._fraeser
        kennungen = [w.kennung for w in self._fraeser]
        gemerkt = _parameter().GetString(self.s.gemerkt, "")
        erster = self.s.einsatz_reihenfolge[0] if self.s.einsatz_reihenfolge else None
        if vorher is not None and vorher.kennung in kennungen:
            wahl = mg.index_von(self._fraeser, vorher)
        elif self.vorwahl in kennungen:
            wahl = kennungen.index(self.vorwahl)
        elif gemerkt in kennungen and (
            magazin is None
            or mg.rang(self._fraeser[kennungen.index(gemerkt)], magazin) != mg.NICHT_IM_MAGAZIN
        ):
            wahl = kennungen.index(gemerkt)
        else:
            wahl = min(
                range(len(self._fraeser)),
                key=lambda i: (
                    not any(
                        e.art == erster
                        for e in self._passende_einsaetze(self._fraeser[i], werkstoff)
                    ),
                    mg.rang(self._fraeser[i], magazin) == mg.NICHT_IM_MAGAZIN,
                    self._fraeser[i].art != self.s.bevorzugt,
                    i,
                ),
                default=0,
            )
        self.panel._fuellt = True
        try:
            self.wahl_fraeser.clear()
            for werkzeug in self._fraeser:
                self.wahl_fraeser.addItem(dezimal(mg.zeile(werkzeug, magazin)))
            # Zuletzt der Weg zu einem, der nicht in der Liste steht (Manuel, 2026-11-28: „ich hab
            # jetzt hier nur die möglichkeit die fräser die schon in der werkzeugliste sind
            # auszuwählen ... aber ich hätte auch gern die möglichkeit auf "anderen fräser
            # auswählen"“) – die Werkzeugverwaltung; nach dem Speichern steht er in der Liste.
            self.wahl_fraeser.addItem(tr("ba.fraeser.anderer"))
            if self._fraeser:
                self.wahl_fraeser.setCurrentIndex(wahl)
            self._fraeser_stand = self.wahl_fraeser.currentIndex()
        finally:
            self.panel._fuellt = False
        self.magazin_pruefen()
        self.einsatz_fuellen(werkstoff)

    def anderer_fraeser(self, index):
        """„Anderer Fräser …“ (der letzte Eintrag der Liste) gewählt: die Liste bleibt beim Fräser
        davor, die Werkzeugverwaltung geht auf. Gibt zurück, ob es dieser Eintrag war."""
        if self.panel._fuellt or index != len(self._fraeser):
            return False
        if self._fraeser:
            self.panel._fuellt = True
            try:
                stand = getattr(self, "_fraeser_stand", 0)
                self.wahl_fraeser.setCurrentIndex(stand if 0 <= stand < len(self._fraeser) else 0)
            finally:
                self.panel._fuellt = False
        self.panel.werkzeugverwaltung()
        return True

    def kuehlung(self):
        """Die gewählte Kühlart (werkzeuge.KUEHLARTEN); "" die Vorgabe."""
        return self.wahl_kuehlung.currentData() or ""

    def kuehlung_zeigen(self):
        """„Vorgabe: …“ nach dem gewählten Fräser (wie im Magazin beladen, sonst außen); beim
        Ändern die Kühlart, die am Werkzeug im Job gewählt ist."""
        art = kl.vorgabe(None, self.panel.bibliothek, self.panel.magazin(), self.fraeser())
        self.wahl_kuehlung.setItemText(0, tr("bs.kuehlung.vorgabe", art=wz.kuehlart_text(art)))
        if self.tc_vorher is not None and not getattr(self, "_kuehlung_gesetzt", False):
            self._kuehlung_gesetzt = True
            gewaehlt = kl.gewaehlt(self.tc_vorher)
            index = self.wahl_kuehlung.findData(gewaehlt) if gewaehlt else 0
            self.wahl_kuehlung.setCurrentIndex(max(index, 0))

    def _fraeser_gewaehlt(self):
        if self.anderer_fraeser(self.wahl_fraeser.currentIndex()):
            return
        self.kuehlung_zeigen()
        if not self.panel._fuellt:
            self._fraeser_stand = self.wahl_fraeser.currentIndex()
        self.haken_pruefen()
        if not self.panel._fuellt:
            if not self._setzt_selbst:
                self.fraeser_von_hand = True
            self.magazin_pruefen()
            self.einsatz_fuellen(self.panel.werkstoff())
            if self.s.kennung == "fase":
                self.panel._fase_angebot()

    def magazin_pruefen(self):
        """Der gelbe Satz, wenn der gewählte Fräser nicht im Magazin der Maschine steht (E3 a):
        Das Programm ruft ihn mit einer freien Nummer auf, an der Steuerung fehlt er."""
        werkzeug = self.fraeser()
        text = mg.fehlt_text(werkzeug, self.panel.magazin()) if werkzeug is not None else ""
        self.magazin_satz.setText(text)
        self.magazin_zeile.setVisible(bool(text))

    def ins_magazin(self):
        """„Ins Magazin übernehmen“: der gewählte Fräser ins Magazin der Maschine – mit der
        Nummer, die er im Job schon hat, sonst der nächsten freien –, die Werkzeugverwaltung
        gespeichert, die Listen neu. Gibt den Eintrag zurück – None, wenn es nicht geht."""
        magazin = self.panel.magazin()
        werkzeug = self.fraeser()
        if magazin is None or werkzeug is None:
            return None
        eintrag = mg.uebernehmen(self.panel.bibliothek, magazin, werkzeug, self.panel.job)
        self.panel._bearbeitung_fuellen()
        return eintrag

    def einsatz_fuellen(self, werkstoff):
        """Die Einsätze des Fräsers; vorgewählt nach der Reihenfolge der Strategie; beim
        Ändern der, mit dem der Controller gesetzt ist."""
        werkzeug = self.fraeser()
        self._einsaetze = (
            self._passende_einsaetze(werkzeug, werkstoff) if werkzeug is not None else []
        )
        arten = [e.art for e in self._einsaetze]
        wahl = next((arten.index(a) for a in self.s.einsatz_reihenfolge if a in arten), 0)
        if self.tc_vorher is not None and werkzeug is not None and werkzeug.kennung == self.vorwahl:
            gemerkt = js.vorgeschlagener_einsatz(self.tc_vorher, self._einsaetze, self.panel.job)
            wahl = gemerkt if gemerkt >= 0 else wahl
        self.panel._fuellt = True
        try:
            self.wahl_einsatz.clear()
            for einsatz in self._einsaetze:
                self.wahl_einsatz.addItem(wz.einsatz_name(einsatz))
            if self._einsaetze:
                self.wahl_einsatz.setCurrentIndex(wahl)
        finally:
            self.panel._fuellt = False
        self._einsatz_gewaehlt()

    def _einsatz_gewaehlt(self):
        """Drehzahl und Vorschub, die Vorschläge in die Felder."""
        if self.panel._fuellt:
            return
        werkzeug, einsatz = self.fraeser(), self.einsatz()
        if werkzeug is None or einsatz is None:
            self.schnittwerte.setText("")
        else:
            n, vf, _senkrecht = js.werte_im_job(werkzeug, einsatz, self.panel.job)
            text = tr("va.schnittwerte", n=f"{n:.0f}", vf=groesse_fest(vf, einheiten.VORSCHUB, 0))
            begrenzt = js.vorschub_begrenzt(werkzeug, einsatz, self.panel.job)
            self.schnittwerte.setText(f"{text} · {begrenzt}" if begrenzt else text)
        for feld, eingabe in self.felder.items():
            eingabe.setPlaceholderText(self.s.platzhalter(feld, werkzeug, einsatz))
        self.panel.vorschau_starten()

    # --- Vorschau ---

    def vorschau_rechnen(self, job, flaechen, zusatz=None):
        """Die grobe Bahn – Lagen, Zeilen bzw. Bahnen, Zeit – und damit „Anlegen“ weiß, ob
        es geht; der Grund steht rot. `zusatz`: Werte, die der Assistent vorgibt (die Breite
        der Kontur nach dem Räumen). Am Stück: Rechnet ein Nebenrechner, wartet es auf ihn."""
        for schritt in self.vorschau_schritte(job, flaechen, zusatz):
            _abwarten(schritt)

    def vorschau_schritte(self, job, flaechen, zusatz=None):
        """vorschau_rechnen als Schritte (ein Generator): Rechnet die Strategie in einem
        Nebenrechner (`hintergrund`, P-2026-10-11-23), gibt er den Auftrag aus – weiter geht es,
        wenn er erledigt ist; scheitert er, rechnet es hier. Danach ist `gerechnet` wahr."""
        self.gerechnet = False
        yield from self._vorschau_schritte(job, flaechen, zusatz)
        self.gerechnet = True

    def _vorschau_schritte(self, job, flaechen, zusatz):
        self.vorschau = None
        self.zeit = None
        self.schon_weg = False
        self.ergebnis_basis = ""
        self.ergebnis.setText("")
        self.material.setText("")
        self.hinweis.setText("")
        self._strategie_zeigen()  # ohne Vorschau: wieder der Satz zur Wahl
        self._angebot_flaechen = list(flaechen)  # für _bohrer_angebot
        self.zusatz_zuletzt = dict(zusatz or {})  # für den anderen Weg einer Frage (W-039)
        werkzeug, einsatz = self.fraeser(), self.einsatz()
        if werkzeug is None or einsatz is None:
            nur_radial = getattr(self, "_nur_radial", False)
            text = tr("ba.von_vorn.nur_radial") if nur_radial else tr("va.planfraeser.keiner")
            self.hinweis.setText(text)
            if self.s.kennung == "schraeg_vorbohren":
                self._vorbohrer_angebot()  # kein Bohrer: der Knopf, der einen anlegt
            return
        _n, vorschub, senkrecht = js.werte_im_job(werkzeug, einsatz, self.panel.job)
        werte = dict(self.werte(), vorschub=vorschub, eintauchen=senkrecht, **(zusatz or {}))
        # Woraus nichts anders ist als beim letzten Mal, kommt dasselbe heraus – nur das ändert
        # sich, wovon die Vorschau abhängt (am Testteil warm 4,2 s je Lauf für alle Blöcke).
        schluessel = _merk_schluessel(self.s.kennung, job, werkzeug, einsatz, werte, flaechen)
        merk = getattr(self.panel, "vorschau_merk", None)
        if schluessel is not None and merk is not None and schluessel in merk:
            merk.move_to_end(schluessel)
            self._gemerkt_zeigen(merk[schluessel])
            fehler_merk = self.panel.__dict__.get("_fehler_merk", {})
            if schluessel in fehler_merk:
                was = ("fehler", *fehler_merk[schluessel])
            elif self.vorschau is not None:
                zeit_ = _zeit_text(self.zeit) if self.zeit is not None else "?"
                was = ("bahn", zeit_, self.vorschau)
            else:
                was = None
            if was is not None:
                self._empfehlung_anstossen(job, werkzeug, flaechen, was)
            return
        frei = mitgerechnet = None
        auftrag = self._im_hintergrund(job, werkzeug, werte, flaechen, vorschub, senkrecht)
        if auftrag is not None:
            yield auftrag
            mitgerechnet = _aus_dem_hintergrund(auftrag)
        if mitgerechnet is not None and mitgerechnet[0] == "fehler":
            self.hinweis.setText(self._fehler_text(mitgerechnet[1], mitgerechnet[3]))
            self.schon_weg = mitgerechnet[2]
            self._merken(merk, schluessel)
            self._fehler_merken(schluessel, mitgerechnet[1], mitgerechnet[3])
            self._vorbohrer_angebot()
            self._empfehlung_anstossen(
                job, werkzeug, flaechen, ("fehler", mitgerechnet[1], mitgerechnet[3])
            )
            return
        if mitgerechnet is not None:
            self.vorschau, frei = mitgerechnet[1]
            # Die Flanke und die Kugel unter dem Rand aus dem Nebenrechner: „Anlegen“ nimmt sie,
            # statt sie noch einmal im Hauptprozess zu rechnen (flanke_bahn.planen,
            # hinterschnitt_bahn.planen; am 5-Achs-Teil „tief“ 30 s).
            if isinstance(self.vorschau, flb.Flankenbahn):
                flb.geplant_merken(self.vorschau)
            elif isinstance(self.vorschau, hsb.Bahn):
                hsb.geplant_merken(self.vorschau)
            elif isinstance(self.vorschau, hop.Hobelvorschau):
                hbn.geplant_merken(self.vorschau.geplant)
        else:
            try:
                self.vorschau = self.s.vorschau(job, werkzeug, werte, flaechen)
            except (ValueError, RuntimeError) as fehler:  # RuntimeError: OCC am Netz
                daten = getattr(fehler, "daten", None)
                self.hinweis.setText(self._fehler_text(str(fehler), daten))
                self.schon_weg = isinstance(fehler, mst.SchonWeg)
                self._merken(merk, schluessel)
                self._fehler_merken(schluessel, str(fehler), daten)
                self._vorbohrer_angebot()
                self._empfehlung_anstossen(job, werkzeug, flaechen, ("fehler", str(fehler), daten))
                return
        self.zeit = self.s.zeit(self.vorschau, vorschub, senkrecht) if vorschub > 0 else None
        if self.zeit is not None and self.s.kennung in IM_FREIEN_SCHNELL:
            self.zeit = (
                frei
                if frei is not None
                else _zeit_im_freien(job, werkzeug, werte, self.vorschau, vorschub, senkrecht)
            )
        self._ohne_vorbohren_rechnen(job, werkzeug, werte, vorschub, senkrecht)
        zeit = _zeit_text(self.zeit) if self.zeit is not None else "?"
        self.ergebnis_basis = self._mit_unterkante(
            self._mit_ecken(
                self._mit_ausspannen(self.s.ergebnis_text(self.vorschau, zeit), self.vorschau),
                self.vorschau,
            ),
            self.vorschau,
        )
        if self.s.kennung in ("kontur", "rest"):
            satz = ko.nicht_ueberall(self.vorschau)
            if satz:  # Er fährt, was er sicher kann – und sagt, was stehen bleibt.
                verweis = self._davor_raeumen_verweis() if self.vorschau.nicht_da else ""
                self.ergebnis_basis = (
                    f"{html.escape(self.ergebnis_basis, quote=False)}<br>"
                    f"{html.escape(satz, quote=False)}{verweis}"
                )
        self.ergebnis.setText(self.ergebnis_basis)
        self.material.setText(_material_text(self.vorschau))
        self._vorschau_knopf_zeigen()
        self._haken_nach_vorschau()
        self._vorbohrer_angebot()
        self._empfehlung_anstossen(job, werkzeug, flaechen, ("bahn", zeit, self.vorschau))
        if self.s.kennung == "nut":
            self.stellen_zeigen(getattr(self.vorschau, "stellen", None))
        if isinstance(self.s, _Raeumen) and getattr(self.vorschau, "variante", None) == "adaptiv":
            self._genau_starten(job, werkzeug, werte, flaechen)
        if isinstance(self.s, _Schlichten3D) and isinstance(self.vorschau, hsb.Bahn):
            self._genau_unter_dem_rand(job, werkzeug, werte, flaechen)
        self._merken(merk, schluessel)

    def _ohne_vorbohren_rechnen(self, job, werkzeug, werte, vorschub, senkrecht):
        """Die Zeit des Wegs ohne Vorbohren (raeumen.Vorbohren.ohne_frei) wie die eigene – im
        Nebenrechner schon gerechnet, sonst hier (die Frage „Eintauchen“, W-039)."""
        vorgebohrt = getattr(self.vorschau, "vorbohren", None)
        if vorgebohrt is None or not vorgebohrt.ohne_punkte or vorgebohrt.ohne_frei is not None:
            return
        if vorschub <= 0:
            return
        ohne = types.SimpleNamespace(punkte=vorgebohrt.ohne_punkte)
        if self.s.kennung in IM_FREIEN_SCHNELL:
            vorgebohrt.ohne_frei = _zeit_im_freien(job, werkzeug, werte, ohne, vorschub, senkrecht)
        else:
            vorgebohrt.ohne_frei = self.s.zeit(ohne, vorschub, senkrecht)

    def _genau_starten(self, job, werkzeug, werte, flaechen):
        """Die genaue Bahn des Räumens schon jetzt in einem Nebenrechner (W-036; Manuel,
        2026-10-23: „bitte immer darauf achten das alle resourcen genutzt werden !“): Die Vorschau
        rechnet adaptiv nur grob, „Anlegen“ dann genau – am Testteil 4 s, in denen nur der
        Adaptiv-Kern rechnet, eine Fläche nach der anderen. So rechnet er, während man noch
        schaut; „Anlegen“ holt die Ergebnisse ab (BearbeitungPanel._genau_abholen). Es bleiben
        die letzten GENAU_JE_BLOCK; ein älterer, der noch wartet, fällt weg."""
        from . import nebenrechner as nr

        pool = nr.pool()
        if not pool.verfuegbar():
            return
        while len(self.genau) >= GENAU_JE_BLOCK:
            alt = self.genau.pop(0)
            if not alt.erledigt and getattr(alt, "arbeiter", None) is None:
                pool.abbrechen(alt)
        try:
            *argumente, weiter = self.s._argumente(werkzeug, werte, flaechen)
            kopie = pool.kopie(job.Document, wiederverwenden=True)
            self.genau.append(
                pool.auftrag(
                    "bearbeitung_vorschau", "raeumen_genau", kopie, job.Name, *argumente, weiter
                )
            )
        except Exception as fehler:  # noqa: BLE001 – dann rechnet „Anlegen“ wie bisher
            FreeCAD.Console.PrintLog(f"CAM-Addon: genaue Bahn im Nebenrechner: {fehler}\n")

    def _genau_unter_dem_rand(self, job, werkzeug, werte, flaechen):
        """Die Bahn unter dem Rand (3D-Schlichten, Restschlichten), wie „Anlegen“ sie rechnet –
        Schritt wie die Operation statt gröber wie die Vorschau, die Sicherheitshöhe wie ihre
        (StartDepth plus SafeHeightOffset des Jobs) – in einem Nebenrechner, während man noch
        schaut; „Anlegen“ holt sie ab (_genau_abholen → hinterschnitt_bahn.geplant_merken). Am
        5-Achs-Teil „tief“ rechnete „Anlegen“ sie sonst 30 s im Hauptprozess. Mit Vorschlichten
        rechnen es und das Schlichten je in einem Nebenrechner, zugleich (nacheinander wartete
        „Anlegen“ dort 23 s)."""
        from . import nebenrechner as nr

        pool = nr.pool()
        if not pool.verfuegbar():
            return
        try:
            argumente, weiter = self.s._argumente(werkzeug, werte, flaechen)
            versatz = getattr(getattr(job, "SetupSheet", None), "SafeHeightOffset", None)
            versatz = float(getattr(versatz, "Value", versatz))
            weiter = dict(weiter, schritt=s3b.SCHRITT, sicher=pf.rohteil_von_oben(job)[4] + versatz)
            teile = [weiter]
            if "vorschlichten_bis" in weiter:
                ohne = {k: v for k, v in weiter.items() if k != "vorschlichten_bis"}
                teile = [ohne, dict(weiter, nur_vorschlichten=True)]
            while self.genau and len(self.genau) + len(teile) > GENAU_JE_BLOCK:
                alt = self.genau.pop(0)
                if not alt.erledigt and getattr(alt, "arbeiter", None) is None:
                    pool.abbrechen(alt)
            kopie = pool.kopie(job.Document, wiederverwenden=True)
            for teil in teile:
                self.genau.append(
                    pool.auftrag(
                        "bearbeitung_vorschau",
                        "schlichten3d_genau",
                        kopie,
                        job.Name,
                        argumente,
                        teil,
                    )
                )
        except Exception as fehler:  # noqa: BLE001 – dann rechnet „Anlegen“ wie bisher
            FreeCAD.Console.PrintLog(f"CAM-Addon: Bahn unter dem Rand im Nebenrechner: {fehler}\n")

    def _fehler_text(self, satz, daten):
        """Der rote Satz zur Vorschau – stößt der Halter an (flanke.vorschau: Daten
        „ausspannen“), mit dem nächsten Schritt dahinter: „T5 auf … mm ausspannen“, oder dass das
        Werkzeug dafür zu kurz ist (reichweite.ausspannen_auf; wie im 4-Achs-Assistenten)."""
        ausspannen = daten.get("ausspannen") if isinstance(daten, dict) else None
        empfehlung = daten.get("empfehlung") if isinstance(daten, dict) else None
        text = self._ausspannen_oder_empfehlung(satz, ausspannen, empfehlung) or satz
        if isinstance(daten, dict) and daten.get("rundung") is not None:
            # Der Fräser kommt in keine der Rundungen: die Kugel, die hineinpasst, als Verweis.
            verweis = self._rundung_verweis(daten.get("rundung_empfehlung"))
            if verweis:
                text = f"{html.escape(satz, quote=False)} {verweis}"
        if self.s.kennung == "bohrung":
            # Passt ein kleinerer eigener Fräser (_bohrungsfraeser_anbieten), ist er der nächste
            # Schritt – als Verweis, auch unter „Nicht dabei“ in der Übersicht. Bis 0.398.0 stand
            # dort nur „zu eng für den Fräser“: an der Leiste mit den Flachsenkungen Ø 11 und dem
            # T3 Ø 6 im Magazin blieben sie ungefräst (Prüfen 6,5 mm rot; Alltagsteile Runde 2).
            passend = getattr(self.panel, "_getauscht", {}).get(self)
            if passend is not None and passend[1] is not None:
                knopf_ = html.escape(
                    tr("ba.passt.knopf", werkzeug=_ziel_werkzeug(passend[1])), quote=False
                )
                text = (
                    f"{text if text is not satz else html.escape(satz, quote=False)}"
                    f" {_verweis('passend:', knopf_)}"
                )
            dazu = self.panel._bohrfraeser_aus_katalog(self)
            if dazu:
                text = f"{text if text is not satz else html.escape(satz, quote=False)}<br>{dazu}"
        if self.s.kennung == "rest" and isinstance(daten, dict) and daten.get("raeumen"):
            text = f"{html.escape(satz, quote=False)}{self._davor_raeumen_verweis()}"
        danach = self.panel.schlichten_danach
        if (
            self.s.kennung == "hobeln"
            and isinstance(daten, dict)
            and daten.get("waende")
            and danach.moeglich
            and not danach.aktiv()
        ):
            # Die Wände der Nut haben noch das Aufmaß des Räumens: der nächste Schritt als Verweis.
            knopf_ = html.escape(tr("ba.hobeln.schlichten_anhaken"), quote=False)
            text = (
                f"{html.escape(satz, quote=False)} {_verweis('anhaken:schlichtendanach', knopf_)}"
            )
        return text

    def _davor_raeumen_verweis(self):
        """„ → Räumen anhaken“ hinter dem Satz des Restmaterials, dass der große Fräser dort nicht
        hineinkam: die Nut, wenn die gewählten Wände eine sind, sonst „Rest räumen“ (nach dem
        Räumen, das die Tasche ausließ), sonst das Räumen mit dem Fräser des Restmaterials – mit
        dem großen bliebe dort wieder etwas stehen. "", wenn das schon angehakt ist."""
        panel, klein, raeumen = self.panel, self.fraeser(), self.panel.raeumen
        form = vr.modell(panel.job).Shape if panel.job is not None else None
        for block in (panel.nut, panel.restraeumen, raeumen):
            if form is None or not block.moeglich:
                continue
            if block is raeumen and klein is not None:
                sein = raeumen.fraeser()
                zu_gross = sein is None or sein.durchmesser > klein.durchmesser + 1e-6
                if zu_gross and klein.kennung in [w.kennung for w in raeumen._fraeser]:
                    knopf_ = html.escape(
                        tr(
                            "ba.rest.anhaken_mit",
                            block=raeumen.s.titel(),
                            werkzeug=_ziel_werkzeug(klein),
                        ),
                        quote=False,
                    )
                    return f" {_verweis('raeumen_mit:', knopf_)}"
            if block.aktiv():
                continue
            if block is panel.nut and not (
                set(panel._eigene(block, form)) & set(getattr(self, "_angebot_flaechen", ()))
            ):
                continue
            knopf_ = html.escape(tr("ba.rest.anhaken", block=block.s.titel()), quote=False)
            return f" {_verweis(f'anhaken:{block.s.kennung}', knopf_)}"
        return ""

    def _ausspannen_oder_empfehlung(self, satz, ausspannen, empfehlung):
        """`satz` und der nächste Schritt: „T5 auf … mm ausspannen“, wenn das Werkzeug dafür lang
        genug ist – eine Empfehlung (empfehlung.py: ein anderer Halter, ein anderer Fräser) dann
        als „Oder: …“; sonst die Empfehlung allein (bis P-2026-10-25-67 verdrängte sie das
        Ausspannen und sagte „mit dem Magazin geht es nicht“, obwohl T5 nur weiter heraus musste).
        "" ohne beides."""
        dazu = self._ausspannen_verweis(*ausspannen) if ausspannen else ""
        geht = dazu.startswith("<a ")
        if empfehlung is not None and not (geht and empfehlung == _keine_empfehlung()):
            # Nach „T5 ist dafür zu kurz“ bzw. „… ausspannen“ – sonst allein.
            dazu = f"{dazu} {self._empfehlung_text(empfehlung, oder=geht)}".strip()
        return f"{html.escape(satz, quote=False)} {dazu}" if dazu else ""

    def _empfehlung_text(self, empfehlung, oder=False):
        """Der Satz zur Empfehlung (empfehlung.Empfehlung) mit „So einrichten“ dahinter (Verweis
        „empfehlung:“, _hinweis_verweis) – oder, dass auch nichts anderes ginge (KEINE). `oder`:
        nach „… ausspannen“ – „Oder: …“."""
        from . import empfehlung as em

        if empfehlung == em.KEINE:
            return html.escape(tr("emp.keine"), quote=False)
        self._empfehlung = empfehlung
        self._empfehlung_besser = getattr(empfehlung, "besser", None)
        text = self._empfehlung_satz(empfehlung, "emp.oder" if oder else "emp.text")
        knopf = html.escape(tr("emp.einrichten"))
        satz = f"{html.escape(text, quote=False)} {_verweis('empfehlung:', knopf)}"
        if self._empfehlung_besser is not None:
            # Daneben, was mit Neuem besser ginge (Manuel, 2026-11-06: „wenn es was Besseres,
            # Schnelleres gibt … vom Katalog“).
            besser = self._empfehlung_satz(self._empfehlung_besser, "emp.besser")
            satz += f" {html.escape(besser, quote=False)} {_verweis('empfehlung:besser', knopf)}"
        return satz

    def _empfehlung_satz(self, empfehlung, schluessel):
        """Der Satz einer Empfehlung ohne Verweis – `schluessel`: emp.text, emp.oder, emp.besser."""
        from . import empfehlung as em

        dazu = []
        if empfehlung.bestellen and schluessel != "emp.besser":
            dazu.append(tr("emp.bestellen"))
        if (empfehlung.werkzeug or "").startswith(em.KATALOG):
            dazu.append(tr("emp.fraeser_katalog"))
        if empfehlung.halter_neu:
            dazu.append(tr("emp.halter_neu"))
        if not empfehlung.im_magazin:
            dazu.append(tr("emp.nicht_im_magazin"))
        werte = {
            "werkzeug": empfehlung.werkzeug_text,
            # Mit der Bezeichnung (aus dem Katalog: Artikelnummer und Hersteller) – so lässt er
            # sich bestellen.
            "halter": " – ".join(
                t for t in (empfehlung.halter.name, empfehlung.halter.bezeichnung) if t
            ),
            "heraus": einheiten.text(empfehlung.heraus, einheiten.LAENGE, 0),
            "laenge": einheiten.text(empfehlung.laenge, einheiten.LAENGE, 0),
        }
        if schluessel == "emp.besser":
            text = tr("emp.besser", **werte)
        elif schluessel == "emp.oder":
            text = tr("emp.oder", **werte)
        else:
            text = tr("emp.text", **werte)
        if dazu:
            text += " " + tr("emp.dazu", dazu="; ".join(dazu))
        return text

    def _empfehlung_anstossen(self, job, werkzeug, flaechen, was):
        """Unter dem Rand: Stößt etwas an (Bahn.pruefung, auch im Fehler) oder bleiben Ecken
        (Bahn.ecken), die Empfehlung (bearbeitung_vorschau.empfehlung) in einem eigenen Auftrag –
        die Vorschau ist schon zu sehen; je Fräser, Halter, Länge und Flächen einmal gerechnet
        (gemerkt), ein neuer Klick bricht sie nicht ab. Ist sie da, kommt sie in den Satz
        (_empfehlung_zeigen). `was`: ("fehler", Satz, Daten) oder ("bahn", Zeittext, Bahn)."""
        from . import nebenrechner as nr
        from . import reichweite as rw

        self._empfehlung_kontext = None
        unterkante = None
        if was[0] == "fehler":
            daten = was[2] if isinstance(was[2], dict) else {}
            pruefung = {
                "pruefung": daten.get("pruefung"),
                "ausspannen": daten.get("ausspannen"),
                "flanke": daten.get("flanke"),
            }
            ecken = None
            unterkante = daten.get("rundung")
        elif not getattr(was[2], "hinterschnitt", False):
            # Von oben: eine Kugel für den Rest an der Unterkante (_mit_unterkante), deren Hals,
            # Schaft und Halter frei bleiben – gerechnet wie die Empfehlungen (Zweifler
            # 2026-11-15: die Kopie mit dem Schaft Ø 6 ihres Vorbilds fuhr ins Teil).
            pruefung, ecken = {"pruefung": None, "ausspannen": None}, None
            if self.s.kennung == "schlichten3d":
                unterkante = getattr(was[2], "unterkante", None)
            # Oder für die Rundung, in die der Fräser nicht hineinpasst (_rundung_verweis).
            if unterkante is None and self.s.kennung in ("schlichten3d", "bleistift"):
                unterkante = getattr(was[2], "rundung", None)
        else:
            bahn = was[2]
            pruefung = {"pruefung": bahn.pruefung, "ausspannen": bahn.ausspannen}
            # Einen Fräser für die Ecken schlägt nur das 3D-Schlichten vor (_mit_ecken).
            ecken = (
                bahn.ecken if bahn.ecken_radius > 0 and self.s.kennung == "schlichten3d" else None
            )
        gesucht = pruefung["pruefung"] or pruefung.get("flanke") or ecken or unterkante is not None
        if not gesucht:
            return
        bibliothek = self.panel.bibliothek
        if bibliothek is None or werkzeug is None:
            return
        halter = bibliothek.halter_fuer_pruefung(werkzeug)
        try:
            laenge = rw.laenge_des_werkzeugs(werkzeug, bibliothek)[0]
        except Exception:  # noqa: BLE001
            laenge = 0.0
        schluessel = (
            self.s.kennung,
            werkzeug.kennung,
            getattr(halter, "kennung", ""),
            round(float(laenge), 2),
            tuple(flaechen),
            bool(pruefung["pruefung"]),
            bool(ecken),
            # Für die Unterkante: die Kugeln der Werkzeugverwaltung (nach „Kugel … anlegen“ ist
            # eine da) und wie hoch der Rest steht.
            _kugeln_der_verwaltung(bibliothek) if unterkante is not None else (),
            round(unterkante.hoehe, 3) if unterkante is not None else None,
        )
        self._empfehlung_kontext = (schluessel, was)
        gemerkt = self.panel.__dict__.setdefault("_empfehlungen", {})
        if schluessel in gemerkt:
            self._empfehlung_zeigen(schluessel, gemerkt[schluessel])
            return
        laeuft = self.panel.__dict__.setdefault("_empfehlung_laeuft", {})
        if schluessel in laeuft and not laeuft[schluessel].erledigt:
            self._empfehlung_suche_zeigen()
            return
        pool = nr.pool()
        if not pool.verfuegbar():
            return
        try:
            kopie = pool.kopie(job.Document, wiederverwenden=True)
            auftrag = pool.auftrag(
                "bearbeitung_vorschau",
                "empfehlung",
                kopie,
                job.Name,
                pruefung,
                ecken,
                werkzeug.kennung,
                self.panel.werkzeugaufnahme(),
                unterkante,
            )
        except Exception as fehler:  # noqa: BLE001 – dann eben ohne Empfehlung
            FreeCAD.Console.PrintLog(f"CAM-Addon: Empfehlung im Nebenrechner: {fehler}\n")
            return
        laeuft[schluessel] = auftrag
        auftrag.bei_fertig = lambda _a, s=schluessel: QtCore.QTimer.singleShot(
            0, functools.partial(self._empfehlung_fertig, s)
        )
        self._empfehlung_suche_zeigen()

    def _fehler_merken(self, schluessel, satz, daten):
        """Satz und Daten eines Fehlers der Vorschau zum Schlüssel – zeigt die Vorschau ihn aus dem
        Gemerkten, rechnet die Empfehlung damit (_empfehlung_anstossen)."""
        if schluessel is None or not isinstance(daten, dict):
            return
        if not any(daten.get(k) for k in ("pruefung", "flanke", "rundung")):
            return
        merk = self.panel.__dict__.setdefault("_fehler_merk", {})
        merk[schluessel] = (satz, daten)
        while len(merk) > VORSCHAU_MERK:
            merk.pop(next(iter(merk)))

    def _empfehlung_fertig(self, schluessel):
        """Der Auftrag der Empfehlung ist fertig: gemerkt, und gilt er noch, gezeigt."""
        laeuft = self.panel.__dict__.get("_empfehlung_laeuft", {})
        auftrag = laeuft.pop(schluessel, None)
        if auftrag is None or self.panel.geschlossen:
            return
        ergebnis = auftrag.ergebnis if auftrag.fertig else (None, None)
        if not auftrag.fertig and auftrag.fehler is not None:
            FreeCAD.Console.PrintLog(f"CAM-Addon: Empfehlung gescheitert: {auftrag.fehler}\n")
        self.panel.__dict__.setdefault("_empfehlungen", {})[schluessel] = ergebnis
        self._empfehlung_zeigen(schluessel, ergebnis)

    def _empfehlung_suche_zeigen(self):
        """Solange die Empfehlung rechnet: ein grauer Satz dahinter."""
        kontext = getattr(self, "_empfehlung_kontext", None)
        if kontext is None:
            return
        _schluessel, was = kontext
        suche = html.escape(tr("emp.sucht"), quote=False)
        if was[0] == "fehler":
            self.hinweis.setText(f"{self._fehler_text(was[1], was[2])} <i>{suche}</i>")
        else:
            self.ergebnis.setText(f"{self.ergebnis_basis} <i>{suche}</i>")

    def _empfehlung_zeigen(self, schluessel, ergebnis):
        """Die Empfehlung in den Satz – nur, wenn der Block noch dieselbe Vorschau zeigt."""
        kontext = getattr(self, "_empfehlung_kontext", None)
        if kontext is None or kontext[0] != schluessel:
            return
        haupt, ecke, unten = (tuple(ergebnis or ()) + (None, None, None))[:3]
        _s, was = kontext
        if was[0] == "fehler":
            daten = dict(was[2]) if isinstance(was[2], dict) else {}
            if haupt is not None:
                daten["empfehlung"] = haupt
            if unten is not None:
                daten["rundung_empfehlung"] = unten
            self.hinweis.setText(self._fehler_text(was[1], daten))
            return
        zeit, bahn = was[1], was[2]
        bahn.empfehlung, bahn.ecken_empfehlung = haupt, ecke
        bahn.unterkante_empfehlung = unten
        self._unterkante_von_selbst(bahn)
        self.ergebnis_basis = self._mit_unterkante(
            self._mit_ecken(self._mit_ausspannen(self.s.ergebnis_text(bahn, zeit), bahn), bahn),
            bahn,
        )
        self.ergebnis.setText(self.ergebnis_basis)
        if unten is not None:
            self.panel._empfehlung_da()  # die Übersicht nennt den Verweis auch

    def _ecken_werkzeug_anlegen(self):
        """„In der Werkzeugverwaltung anlegen und Restschlichten anhaken“: der vorgeschlagene
        Kugelfräser für die Ecken (mit Halter und Auskragung, empfehlung.einrichten), gespeichert,
        das Restschlichten mit ihm angehakt."""
        from . import empfehlung as em

        empfehlung = getattr(self, "_ecken_empfehlung", None)
        bibliothek = self.panel.bibliothek
        if empfehlung is None or bibliothek is None:
            return
        self.panel.magazin()
        werkzeug = em.einrichten(empfehlung, bibliothek)
        if werkzeug is None:
            return
        bibliothek.speichern()
        self.panel._werkzeuge_gespeichert()
        self.panel.restschlichten_mit(werkzeug.kennung)

    def _empfehlung_einrichten(self, besser=False):
        """„So einrichten“: die Empfehlung in die Werkzeugverwaltung (empfehlung.einrichten),
        gespeichert; ein anderer Fräser wird gewählt; der Assistent rechnet neu. `besser`: die
        daneben mit Neuem (Empfehlung.besser)."""
        from . import empfehlung as em

        empfehlung = getattr(self, "_empfehlung_besser" if besser else "_empfehlung", None)
        bibliothek = self.panel.bibliothek
        if empfehlung is None or bibliothek is None:
            return
        self.panel.magazin()  # das Magazin der Maschine (dort gilt der Halter des Platzes)
        werkzeug = em.einrichten(empfehlung, bibliothek)
        if werkzeug is None:
            return
        bibliothek.speichern()
        self.panel._werkzeuge_gespeichert()
        kennungen = [w.kennung for w in self._fraeser]
        if empfehlung.anderes_werkzeug and werkzeug.kennung in kennungen:
            self.wahl_fraeser.setCurrentIndex(kennungen.index(werkzeug.kennung))
            self.fraeser_von_hand = True

    def _ausspannen_verweis(self, heraus, mindestens):
        """„T5 auf … mm ausspannen“ als Verweis (_hinweis_verweis) – oder, dass das Werkzeug dafür
        zu kurz ist (reichweite.ausspannen_auf); "" ohne Fräser oder Werkzeugverwaltung."""
        from . import reichweite as rw

        werkzeug = self.fraeser()
        bibliothek = self.panel.bibliothek
        if mindestens is None or werkzeug is None or bibliothek is None:
            return ""
        kennung = rw.ausspannen_kennung(werkzeug)
        auf = rw.ausspannen_auf(werkzeug, bibliothek, heraus, mindestens)
        if auf is None:
            gesamt = einheiten.text(float(werkzeug.gesamtlaenge), einheiten.LAENGE, 0)
            return html.escape(
                tr("va.halter_zu_kurz", werkzeug=kennung, gesamt=gesamt), quote=False
            )
        ziel, laenge = auf
        text = tr(
            "va.halter_ausspannen",
            werkzeug=kennung,
            heraus=einheiten.text(ziel, einheiten.LAENGE, 0),
        )
        verweis = rw.ausspannen_ziel(werkzeug, laenge, ziel)
        return _verweis(verweis, html.escape(text))

    def _mit_ecken(self, text, bahn):
        """Hinter der Ergebniszeile unter dem Rand: Bleiben Ecken, für die eine kleinere Kugel
        passte (hinterschnitt_bahn.Bahn.ecken_radius), die größte solche aus der
        Werkzeugverwaltung mit „Restschlichten mit T… anhaken“ (Verweis „restschlichten:“) –
        oder, dass sie fehlt (Manuel: Empfehlungen auch, wenn es das Werkzeug nicht gibt)."""
        radius = float(getattr(bahn, "ecken_radius", 0.0) or 0.0)
        bibliothek = self.panel.bibliothek
        if radius <= 0 or bibliothek is None or self.s.kennung != "schlichten3d":
            return text
        kugeln = [
            w
            for w in bibliothek.werkzeuge
            if w.art == wz.KUGELFRAESER and 0 < float(w.durchmesser) <= 2.0 * radius + 1e-6
        ]
        d = groesse_zeigen(2.0 * radius, einheiten.LAENGE, 1) or "0"
        if not kugeln:
            from . import empfehlung as em

            dazu = html.escape(tr("ba.s3.unter.ecken_fehlt", d=d), quote=False)
            neu = getattr(bahn, "ecken_empfehlung", None)
            if isinstance(neu, em.Empfehlung):  # ein Fräser, den es noch nicht gibt
                self._ecken_empfehlung = neu
                vorschlag = tr(
                    "ba.s3.unter.ecken_neu",
                    werkzeug=neu.werkzeug_text,
                    halter=neu.halter.name,
                    heraus=einheiten.text(neu.heraus, einheiten.LAENGE, 0),
                )
                knopf = html.escape(tr("ba.s3.unter.ecken_anlegen"))
                return (
                    f"{text} {dazu} {html.escape(vorschlag, quote=False)} "
                    f"{_verweis('eckenwerkzeug:', knopf)}"
                )
            return f"{text} {dazu}"
        rest = self.panel.restschlichten
        jetzt = rest.fraeser() if rest.aktiv() else None
        if jetzt is not None and any(w.kennung == jetzt.kennung for w in kugeln):
            return text  # Restschlichten ist schon mit einer Kugel angehakt, die hineinpasst
        kugel = max(kugeln, key=lambda w: float(w.durchmesser))
        nummer = mg.genannt(kugel, self.panel.magazin()) if self.panel.magazin() else None
        knopf = html.escape(tr("ba.s3.unter.ecken_rest", werkzeug=nummer or wz.nummer_text(kugel)))
        return f"{text} " + _verweis(f"restschlichten:{kugel.kennung}", knopf)

    def _mit_unterkante(self, text, bahn):
        """Hinter der Ergebniszeile des 3D-Schlichtens und Restschlichtens: Bleibt an der Unterkante
        Rest stehen (schlichten3d_bahn.Unterkante – unter den Teilboden fährt die Spitze nie,
        B-033), wie hoch; beim 3D-Schlichten der nächste Schritt als Verweis (Manuel: der nächste
        Schritt ist ein Knopf, unterkante_verweis)."""
        text = self._mit_rundung(text, bahn)
        unterkante = getattr(bahn, "unterkante", None)
        if unterkante is None or self.s.kennung not in ("schlichten3d", "restschlichten"):
            return text
        hoehe = einheiten.text(unterkante.hoehe, einheiten.LAENGE, 1)
        satz = html.escape(tr("ba.s3.unterkante", hoehe=hoehe), quote=False)
        text = f"{text}. {satz}" if text else satz
        verweis = self.unterkante_verweis()
        return f"{text} {verweis}" if verweis else text

    def _mit_rundung(self, text, bahn):
        """Hinter der Ergebniszeile: Ist der Fräser zu groß für eine gewählte Rundung
        (rundung_bahn.Rundungsrest), wie viel dort stehen bleibt, der größte Radius, der
        hineinpasst, und der nächste Schritt als Verweis – steht der schon am Rest an der
        Unterkante, dort."""
        rundung = getattr(bahn, "rundung", None)
        if rundung is None:
            return text
        satz = html.escape(rdb.satz(rundung), quote=False)
        text = f"{text}. {satz}" if text else satz
        if getattr(bahn, "unterkante", None) is not None:
            return text
        verweis = self._rundung_verweis(getattr(bahn, "unterkante_empfehlung", None))
        return f"{text} {verweis}" if verweis else text

    def _rundung_verweis(self, vorschlag):
        """Die Kugel, die in die Rundung passt (empfehlung.unterkante_vorschlag): „Restschlichten
        mit T… anhaken“ hinter 3D-Schlichten und Bleistift, beim Restschlichten nichts – dort wählt
        man den Fräser im Block selbst."""
        if vorschlag is None or self.s.kennung not in ("schlichten3d", "bleistift"):
            return ""
        if self._unterkante_schon_kleiner():
            return ""
        return self._kugel_verweis(vorschlag)

    def unterkante_verweis(self):
        """Was den Rest an der Unterkante kleiner macht (_mit_unterkante), aus der Empfehlung
        (empfehlung.unterkante_vorschlag, im eigenen Auftrag, _empfehlung_anstossen):
        „Restschlichten mit T… anhaken“ mit einer kleineren Kugel der Werkzeugverwaltung, „Kugel
        Ø … anlegen und
        Restschlichten anhaken“, oder dass eine mit freiem Schaft fehlt. "" ohne: nicht beim
        3D-Schlichten, die Empfehlung noch nicht da, oder das Restschlichten ist schon mit einer
        kleineren Kugel angehakt."""
        if self.s.kennung != "schlichten3d" or self._unterkante_schon_kleiner():
            return ""
        vorschlag = getattr(self.vorschau, "unterkante_empfehlung", None)
        return self._kugel_verweis(vorschlag) if vorschlag is not None else ""

    def _kugel_verweis(self, vorschlag):
        """Der Verweis zu einem empfehlung.Unterkantenvorschlag (unterkante_verweis)."""
        self._kugel_vorschlag = vorschlag  # für _unterkante_kugel_anlegen
        d = einheiten.text(vorschlag.d, einheiten.LAENGE, 1)
        bibliothek = self.panel.bibliothek
        kugel = next(
            (w for w in getattr(bibliothek, "werkzeuge", ()) if w.kennung == vorschlag.werkzeug),
            None,
        )
        if kugel is not None:
            magazin = self.panel.magazin()
            nummer = mg.genannt(kugel, magazin) if magazin else None
            knopf_ = tr("ba.s3.unter.ecken_rest", werkzeug=nummer or wz.nummer_text(kugel))
            return _verweis(f"unterkante_rest:{kugel.kennung}", html.escape(knopf_))
        if vorschlag.werkzeug_neu:
            knopf_ = tr("ba.s3.unterkante.anlegen", d=d)
            return _verweis("unterkante_kugel:", html.escape(knopf_))
        return html.escape(tr("ba.s3.unterkante.fehlt", d=d), quote=False)

    def _unterkante_schon_kleiner(self):
        """Ist das Restschlichten schon mit einer Kugel angehakt, deren Radius kleiner ist als der,
        der den Rest an der Unterkante macht (beim Torus der Eckenradius)?"""
        werkzeug = self.fraeser()
        rest = self.panel.restschlichten
        jetzt = rest.fraeser() if rest.aktiv() else None
        form = ff.von_werkzeug(werkzeug) if werkzeug is not None else None
        if jetzt is None or form is None:
            return False
        return 0 < float(jetzt.durchmesser or 0.0) / 2 < s3op.eckenradius(form) - 1e-6

    def _unterkante_kugel_anlegen(self):
        """„Kugel Ø … anlegen und Restschlichten anhaken“: die Kugel der Empfehlung
        (empfehlung.unterkante_vorschlag – Schaft, Hals, Schneide und Länge wie für die Ecken,
        Hals, Schaft und Halter an der Unterkante frei) in die Werkzeugverwaltung, gespeichert, das
        Restschlichten mit ihr angehakt."""
        vorschlag = getattr(self, "_kugel_vorschlag", None)
        bibliothek = self.panel.bibliothek
        if vorschlag is None or not vorschlag.werkzeug_neu or bibliothek is None:
            return
        neu = wz.Werkzeug.aus_dict(vorschlag.werkzeug_neu)
        if any(w.kennung == neu.kennung for w in bibliothek.werkzeuge):
            return  # schon angelegt (ein zweiter Klick)
        neu.nummer = bibliothek.naechste_nummer()
        neu.name = tr(
            "ba.s3.unterkante.name",
            d=einheiten.text(neu.durchmesser, einheiten.LAENGE, 1),
            laenge=einheiten.text(float(neu.gesamtlaenge or 0.0), einheiten.LAENGE, 0),
        )
        bibliothek.werkzeuge.append(neu)
        bibliothek.speichern()
        self.panel._werkzeuge_gespeichert()
        self._unterkante_rest(neu.kennung)

    def _unterkante_von_selbst(self, bahn):
        """Bleibt beim 3D-Schlichten Rest an der Unterkante und ist eine kleinere Kugel in der
        Werkzeugverwaltung, hakt der Block das Restschlichten mit ihr von selbst an (Manuel,
        2026-11-15, Frage 4: „ja von selbst anhacken“) – je Assistent einmal: Wer es danach abwählt,
        bleibt dabei. Eine Kugel, die erst angelegt werden müsste, bleibt beim Knopf."""
        if self.s.kennung != "schlichten3d" or getattr(self.panel, "_unterkante_gehakt", False):
            return
        vorschlag = getattr(bahn, "unterkante_empfehlung", None)
        if getattr(bahn, "unterkante", None) is None or vorschlag is None:
            return
        if self._unterkante_schon_kleiner() or self.panel.restschlichten.aktiv():
            return
        werkzeuge = getattr(self.panel.bibliothek, "werkzeuge", ())
        if not any(w.kennung == vorschlag.werkzeug for w in werkzeuge):
            return
        self.panel._unterkante_gehakt = True
        self._unterkante_rest(vorschlag.werkzeug)

    def _unterkante_rest(self, kennung):
        """Das Restschlichten mit der Kugel `kennung` angehakt – „Unter dem Rand“ nur, wenn das
        3D-Schlichten es hat: Der Rest an der Unterkante ist einer von oben (an der 5-Achs-Fräse
        rechnete es sonst mit hinterschnitt_bahn, ohne Messung der Unterkante, Zweifler)."""
        kasten = self.haken_felder.get("hinterschnitt")
        unter = bool(kasten is not None and kasten.isEnabled() and kasten.isChecked())
        self.panel.restschlichten_mit(kennung, hinterschnitt=unter)

    def _vorbohrer_angebot(self):
        """Unter dem Räumen: Taucht es ins Volle ein und fehlt fürs Vorbohren ein Bohrer im
        Magazin (_vorbohrer), das Angebot „Bohrer Ø … anlegen und vorbohren“ (Manuel: Empfehlungen
        auch, wenn es das Werkzeug nicht gibt – der nächste Schritt als Knopf); sonst leer."""
        if self.s.kennung == "nut":
            self._vorbohrer_angebot_nut()
            return
        if self.s.kennung == "bohrung":
            self._bohrer_angebot()
            return
        if self.s.kennung == "schraeg_vorbohren":
            self._schraeg_bohrer_angebot()
            return
        if self.s.kennung != "raeumen":
            return
        bahn = self.vorschau
        fraeser = self.fraeser()
        if (
            bahn is None
            or not getattr(bahn, "eintauchen", None)
            or getattr(bahn, "vorbohren", None) is not None
            or fraeser is None
            or self.panel.job is None
            or self.panel._vorbohrer(fraeser) is not None
        ):
            self.angebot.leeren()
            return
        d = math.ceil((float(fraeser.durchmesser) + VORBOHRER_LUFT) * 2.0 - 1e-9) / 2.0
        *_rohteil, oben = pf.rohteil_von_oben(self.panel.job)
        tiefe = max(oben - z for _x, _y, z in bahn.eintauchen)
        text = tr(
            "ba.raeumen.vorbohren.fehlt",
            von=groesse_zeigen(fraeser.durchmesser, einheiten.LAENGE, 1) or "0",
            bis=groesse_zeigen(fraeser.durchmesser * VORBOHRER_HOECHSTENS, einheiten.LAENGE, 1)
            or "0",
        )
        knopf_ = tr("ba.raeumen.vorbohren.anlegen", d=groesse_zeigen(d, einheiten.LAENGE, 1) or "0")
        self.angebot.zeigen(text, [(knopf_, lambda: self.panel._vorbohrer_anlegen(d, tiefe))])

    def _bohrer_angebot(self):
        """Unter „Bohrung fräsen“: Bohrungen, in die sein Fräser nicht kommt, und kein Bohrer
        dafür (panel._fehlende_bohrer) – das Angebot „Bohrer Ø … anlegen“, danach bohrt sie
        „Bohren“ (Manuel: der nächste Schritt als Knopf, auch wenn das Werkzeug fehlt). Gilt, ob
        die Vorschau gelang (die kleineren „für den Bohrer“) oder rot blieb (in keine)."""
        fehlend = self.panel._fehlende_bohrer(self, getattr(self, "_angebot_flaechen", ()))
        if not fehlend:
            self.angebot.leeren()
            return
        namen = [n for _d, _w, _t, liste in fehlend for n in liste]
        durchmesser = [
            f"Ø {groesse_zeigen(d, einheiten.LAENGE, 2) or '0'}"
            + ("" if abs(winkel - bh.SPITZENWINKEL) <= bh.GLEICH_WINKEL else f" {winkel:g}°")
            for d, winkel, _t, _n in fehlend
        ]
        text = tr(
            "ba.bohrung.bohrer_fehlt",
            flaechen=", ".join(namen[:4]) + (" …" if len(namen) > 4 else ""),
        )
        knopf_ = tr("ba.bohrer_anlegen.knopf", d=", ".join(durchmesser))
        self.angebot.zeigen(text, [(knopf_, lambda: self.panel._bohrer_anlegen(fehlend))])

    def _schraeg_bohrer_angebot(self):
        """Unter „Schräge Bohrung vorbohren“: Steht in der Werkzeugverwaltung kein Bohrer, der
        hineinpasst, das Angebot „Bohrer Ø … anlegen und vorbohren“ – der größte, den es üblich
        gibt (SCHRAEG_BOHRER_HOECHSTENS), höchstens so groß wie der senkrechte Zylinder, der in
        die Bohrung passt (Manuel: der nächste Schritt ist ein Knopf)."""
        if self.fraeser() is not None or self.panel.job is None:
            self.angebot.leeren()
            return
        try:
            form = vr.modell(self.panel.job).Shape
            liste = _schraege_bohrungen(form, getattr(self, "_angebot_flaechen", ()))
        except ValueError:
            self.angebot.leeren()
            return
        r = min(sbb.vorbohr_zylinder(b, self.wert("aufmass"))[1] for b in liste)
        d = min(math.floor(2 * r), SCHRAEG_BOHRER_HOECHSTENS)
        if d < 1:
            self.angebot.leeren()
            return
        text = tr("ba.sb.bohrer_fehlt", bis=groesse_zeigen(2 * r, einheiten.LAENGE, 1) or "0")
        knopf_ = tr("ba.raeumen.vorbohren.anlegen", d=groesse_zeigen(d, einheiten.LAENGE, 1) or "0")
        tiefe = max(b.z_oben - b.z_unten for b in liste)

        def anlegen():
            self.panel._vorbohrer_anlegen(d, tiefe)
            if self.panel.job is not None:
                self.panel._haken_vorschlagen(vr.modell(self.panel.job).Shape)
            self.panel.vorschau_starten()

        self.angebot.zeigen(text, [(knopf_, anlegen)])

    def _vorbohrer_angebot_nut(self):
        """Unter der Nut: Passt für eine Nut kein Bohrer aus dem Magazin (nut.vorschau:
        `vorbohren_fehlt`), das Angebot, einen anzulegen – der größte in halben Millimetern, der
        hineinpasst."""
        bahn = self.vorschau
        haken = getattr(self, "haken_felder", {}).get("vorbohren")
        offen = [e for e in (getattr(bahn, "eintauchen", None) or []) if not e[5]]
        fehlt = getattr(bahn, "vorbohren_fehlt", None) if bahn is not None else None
        if fehlt is None and offen and haken is not None and not haken.isEnabled():
            fehlt = (offen[0][3], offen[0][4])  # kein Bohrer im Magazin: die erste Nut
        wollen = haken is not None and (haken.isChecked() or not haken.isEnabled())
        if not fehlt or not offen or not wollen or self.panel.job is None:
            self.angebot.leeren()
            return
        von, bis = fehlt
        d = math.floor(bis * 2.0 + 1e-9) / 2.0
        if d < von - 1e-6:
            d = math.floor(bis * 10.0 + 1e-9) / 10.0
        *_rohteil, oben = pf.rohteil_von_oben(self.panel.job)
        tiefe = max(oben - e[2] for e in (bahn.eintauchen or [(0, 0, oben)]))
        von_t = groesse_zeigen(von, einheiten.LAENGE, 1) or "0"
        bis_t = groesse_zeigen(bis, einheiten.LAENGE, 1) or "0"
        if von_t == bis_t:
            # Ein Maß (die Vollnut ohne Aufmaß: der Bohrer so groß wie der Fräser) – nicht
            # „Ø 12 bis 12“ (Zweifler, Szenario nut_wege, 2026-11-28).
            text = tr("ba.nut.vorbohren.fehlt_ein", d=bis_t)
        else:
            text = tr("ba.nut.vorbohren.fehlt", von=von_t, bis=bis_t)
        knopf_ = tr("ba.raeumen.vorbohren.anlegen", d=groesse_zeigen(d, einheiten.LAENGE, 1) or "0")
        self.angebot.zeigen(text, [(knopf_, lambda: self.panel._vorbohrer_anlegen(d, tiefe))])

    def _mit_ausspannen(self, text, bahn):
        """Die Ergebniszeile – stößt die Bahn stellenweise an (hinterschnitt_bahn.Bahn.ausspannen),
        dahinter „T… auf … mm ausspannen“ (Manuel: der nächste Schritt als Knopf)."""
        if not getattr(bahn, "anstoesse", 0):
            return text
        ausspannen = getattr(bahn, "ausspannen", None)
        if ausspannen and ausspannen[1] is None:
            ausspannen = None
        empfehlung = getattr(bahn, "empfehlung", None)
        return self._ausspannen_oder_empfehlung(text, ausspannen, empfehlung) or text

    def _hinweis_verweis(self, ziel):
        """„ausspannen:5:83.000:43“ im roten Satz: T5 in der Werkzeugverwaltung auf 83 mm ab
        Spindelnase, 43 mm heraus (rw.ausspannen_setzen), gespeichert; der Assistent liest es neu
        und rechnet die Vorschau."""
        if ziel == VERWEIS_AUFKLAPPEN:  # „Warum?“ – das klappt der Satz selbst auf
            return
        if ziel.startswith(("http://", "https://")):  # ein Werkzeug aus dem Katalog
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(ziel))
            return
        if ziel.startswith("wegkippen:"):  # der Haken, den der Satz vorschlägt
            kasten = self.haken_felder.get("wegkippen")
            if kasten is not None:
                kasten.setChecked(True)
            return
        if ziel.startswith("unterkante_kugel:"):  # Kugel anlegen, Restschlichten an der Unterkante
            self._unterkante_kugel_anlegen()
            return
        if ziel.startswith("unterkante_rest:"):  # Restschlichten an der Unterkante
            self._unterkante_rest(ziel.split(":", 1)[1])
            return
        if ziel.startswith("passend:"):  # der kleinere eigene Fräser, der hineinpasst
            passend = getattr(self.panel, "_getauscht", {}).get(self)
            if passend is not None and passend[1] is not None and self.fraeser_setzen(passend[1]):
                self.panel._getauscht.pop(self, None)
                self.panel.vorschau_starten()
            return
        if ziel.startswith("raeumen_mit:"):  # das Räumen mit dem Fräser des Restmaterials
            raeumen = self.panel.raeumen
            if raeumen.moeglich and raeumen.fraeser_setzen(self.fraeser()):
                raeumen.haken.setChecked(True)
            return
        if ziel.startswith("anhaken:"):  # eine andere Strategie anhaken (wie von Hand)
            kennung = ziel.split(":", 1)[1]
            anderer = next((b for b in self.panel.bloecke if b.s.kennung == kennung), None)
            if anderer is not None and anderer.moeglich:
                anderer.haken.setChecked(True)
            return
        bibliothek = self.panel.bibliothek
        if (
            not ziel.startswith(("ausspannen:", "empfehlung:", "restschlichten:", "eckenwerkzeug:"))
            or bibliothek is None
        ):
            return
        if ziel.startswith("empfehlung:"):
            self._empfehlung_einrichten(besser=ziel == "empfehlung:besser")
            return
        if ziel.startswith("restschlichten:"):
            self.panel.restschlichten_mit(ziel.split(":", 1)[1])
            return
        if ziel.startswith("eckenwerkzeug:"):
            self._ecken_werkzeug_anlegen()
            return
        nummer, laenge, heraus, platz = rw.ausspannen_lesen(ziel)
        self.panel.magazin()  # das Magazin der Maschine (dort gilt der Wert des Platzes)
        werkzeug = rw.ausspannen_werkzeug(bibliothek, nummer, platz)
        if werkzeug is None:
            return
        rw.ausspannen_setzen(werkzeug, laenge, heraus, bibliothek)
        bibliothek.speichern()
        self.panel._werkzeuge_gespeichert()

    def _im_hintergrund(self, job, werkzeug, werte, flaechen, vorschub, senkrecht):
        """Gibt die Vorschau einem Nebenrechner, wenn die Strategie das kann (`hintergrund`):
        der Auftrag, oder None – dann rechnet sie hier."""
        hintergrund = getattr(self.s, "hintergrund", None)
        if hintergrund is None or not _hintergrund_passt(type(self.s)):
            return None
        from . import freiwege as fw
        from . import nebenrechner as nr

        pool = nr.pool()
        if not pool.verfuegbar():
            return None
        try:
            ziel = hintergrund(werkzeug, werte, flaechen)
            if ziel is None:  # diesmal nicht (Schlichten 3D mit dem Wegkippen)
                return None
            funktion, argumente = ziel
            zeit = None
            if vorschub > 0 and self.s.kennung in IM_FREIEN_SCHNELL:
                # Wie _zeit_im_freien: im Materialstand, den der Assistent dem Block gibt.
                stand = werte.get("materialstand")
                zeit = (vorschub, senkrecht, fw.freivorschub_fuer(job), stand)
            kopie = pool.kopie(job.Document, wiederverwenden=True)
            return pool.auftrag("bearbeitung_vorschau", funktion, kopie, job.Name, *argumente, zeit)
        except Exception as fehler:  # noqa: BLE001 – dann rechnet sie hier, wie bisher
            FreeCAD.Console.PrintLog(f"CAM-Addon: Vorschau im Nebenrechner: {fehler}\n")
            return None

    def _merken(self, merk, schluessel):
        """Merkt, was die Vorschau ergab – höchstens VORSCHAU_MERK, die ältesten fallen heraus."""
        if schluessel is None or merk is None:
            return
        merk[schluessel] = (
            self.vorschau,
            self.zeit,
            self.schon_weg,
            self.ergebnis_basis,
            self.material.text(),
            self.hinweis.text(),
        )
        while len(merk) > VORSCHAU_MERK:
            merk.popitem(last=False)

    def _vorschau_knopf_zeigen(self):
        """„Vorschau“ neben dem Haken, wenn die Vorschau des Blocks Punkte hat."""
        knopf_ = getattr(self, "knopf_vorschau", None)
        if knopf_ is not None:
            knopf_.setVisible(bool(getattr(self.vorschau, "punkte", None)))

    def _gemerkt_zeigen(self, gemerkt):
        vorschau, zeit, schon_weg, basis, material, hinweis = gemerkt
        self.vorschau, self.zeit, self.schon_weg = vorschau, zeit, schon_weg
        if vorschau is not None and self.s.kennung == "schlichten3d":
            # Der Verweis zum Restschlichten hängt von dessen Haken ab, nicht von der Bahn.
            zeit_ = _zeit_text(zeit) if zeit is not None else "?"
            basis = self._mit_unterkante(
                self._mit_ecken(
                    self._mit_ausspannen(self.s.ergebnis_text(vorschau, zeit_), vorschau), vorschau
                ),
                vorschau,
            )
        self.ergebnis_basis = basis
        self.ergebnis.setText(basis)
        self.material.setText(material)
        self.hinweis.setText(hinweis)
        self._vorschau_knopf_zeigen()
        self._haken_nach_vorschau()
        self._vorbohrer_angebot()
        if self.s.kennung == "nut" and vorschau is not None:
            self.stellen_zeigen(getattr(vorschau, "stellen", None))

    def leeren(self):
        self.vorschau = None
        self.zeit = None
        self.schon_weg = False
        self.ergebnis_basis = ""
        self.ergebnis.setText("")
        self.material.setText("")
        self.hinweis.setText("")
        self._vorschau_knopf_zeigen()
        if self.s.kennung in ("raeumen", "nut", "bohrung"):
            self.angebot.leeren()  # das Angebot des Bohrers (_vorbohrer_angebot)


# Die Blöcke, deren Operationen im Freien mit dem Freivorschub fahren (freiwege) – ihre Zeit im
# Assistenten rechnet ihn mit, und der Wettbewerb vergleicht so die Zeiten der Operationen.
IM_FREIEN_SCHNELL = {
    "planfraesen",
    "raeumen",
    "restraeumen",
    "nut",
    "kontur",
    "fase",
    "entgraten",
    "schruppen3d",
    "restschruppen",
    "schlichten3d",
    "restschlichten",
    "bleistift",
}


def _vorwaermen():
    """Die Nebenrechner starten und laden, was die Vorschau dort braucht, während man noch
    Flächen anklickt – die erste Vorschau wartet dann nicht darauf (wie gui_vierachs). Für das
    Räumen auch, was es erst beim Rechnen holt (raeumen_bahn.NEBENRECHNER_MODULE)."""
    from . import nebenrechner as nr

    module = ["bearbeitung_vorschau", *rb.NEBENRECHNER_MODULE, "hoehenfeld", "freiwege"]
    try:
        nr.pool().vorwaermen(module)
    except Exception as fehler:  # noqa: BLE001 – ohne Vorwärmen rechnet die Vorschau wie bisher
        FreeCAD.Console.PrintLog(f"CAM-Addon: Nebenrechner vorwärmen: {fehler}\n")


def _hintergrund_passt(klasse):
    """Kommen `hintergrund` und `vorschau` der Strategie aus derselben Klasse? Eine Strategie, die
    vorschau() überschreibt, hintergrund() aber erbt, rechnete im Nebenrechner die ihrer
    Elternklasse – sie rechnet hier."""

    def woher(name):
        return next((k for k in klasse.__mro__ if name in vars(k)), None)

    return woher("hintergrund") is not None and woher("hintergrund") is woher("vorschau")


def _abwarten(schritt):
    """Ist der Schritt einer Vorschau ein Auftrag an einen Nebenrechner: auf ihn warten (das
    Fenster zeichnet sich dabei neu, nimmt aber keinen Klick an) – für das Rechnen am Stück."""
    from . import nebenrechner as nr

    if isinstance(schritt, nr.Auftrag) and not schritt.erledigt:
        with contextlib.suppress(nr.Fehler):  # was scheiterte, liest _aus_dem_hintergrund
            nr.pool().warten([schritt], zwischendurch=nr.ereignisse_ohne_eingaben)


def _wartende_zurueck(auftraege):
    """Nimmt die Aufträge zurück, die noch auf einen Nebenrechner warten – laufende rechnen zu
    Ende (ihr Arbeiter endete sonst und müsste neu starten)."""
    from . import nebenrechner as nr

    for auftrag in auftraege:
        if auftrag is None or auftrag.erledigt or getattr(auftrag, "arbeiter", None) is not None:
            continue
        with contextlib.suppress(Exception):
            nr.pool().abbrechen(auftrag)


def _aus_dem_hintergrund(auftrag):
    """Was ein Nebenrechner für die Vorschau gerechnet hat: ("ok", (Bahn, Zeit im Freien)),
    ("fehler", Satz, schon weg?, Daten der Ausnahme) für einen Grund, den die Strategie selbst nennt (ValueError,
    auch materialstand.SchonWeg; RuntimeError aus OpenCascade) – oder None: gescheitert oder
    abgebrochen, dann rechnet der Assistent hier."""
    if auftrag.fertig:
        return ("ok", auftrag.ergebnis)
    eigene = ("ValueError", "RuntimeError", "SchonWeg")  # Gründe der Strategie selbst
    if auftrag.fehler is not None and auftrag.fehlerart in eigene:
        return (
            "fehler",
            auftrag.fehlersatz,
            auftrag.fehlerart == "SchonWeg",
            getattr(auftrag, "fehlerdaten", None),
        )
    if auftrag.fehler is not None:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Vorschau im Nebenrechner gescheitert, rechne hier: {auftrag.fehler}\n"
        )
    return None


def _zeit_im_freien(job, werkzeug, werte, bahn, vorschub, eintauchen):
    """Die Zeit der Vorschau (min) mit dem Freivorschub im Freien – wie die Operation fährt
    (freiwege). Gerechnet im Materialstand, den der Assistent dem Block gibt; ohne ihn wie
    bisher."""
    from . import freiwege as fw

    return fw.zeit_im_freien(
        ff.von_werkzeug(werkzeug),
        werte.get("materialstand"),
        getattr(bahn, "punkte", None),
        vorschub,
        eintauchen,
        fw.freivorschub_fuer(job),
        job,
    )


def _kugeln_der_verwaltung(bibliothek):
    """((Kennung, Ø, Schaft, Hals, Länge), …) der Kugelfräser – woran die Empfehlung für die
    Unterkante hängt (Block._empfehlung_anstossen)."""
    return tuple(
        (w.kennung, w.durchmesser, w.schaft, w.hals_d, w.hals_laenge, w.gesamtlaenge, w.halter)
        for w in getattr(bibliothek, "werkzeuge", ())
        if w.art == wz.KUGELFRAESER
    )


def _merk_schluessel(kennung, job, werkzeug, einsatz, werte, flaechen):
    """Woraus die Vorschau eines Blocks gerechnet wird, als Text: Strategie, Flächen, Werkzeug,
    Einsatz, alle Werte (der Materialstand mit seiner Kennung), Teil und Rohteil im Job (Lage,
    Hüllquader, Volumen, Form). Was sich nicht eindeutig schreiben lässt (eine Adresse im Text),
    trifft nie – dann wird gerechnet. None, wenn es nicht geht."""
    try:
        stand = werte.get("materialstand")
        rein = sorted((k, repr(v)) for k, v in werte.items() if k != "materialstand")
        teile = []
        for objekt in (vr.modell(job), getattr(job, "Stock", None)):
            form = getattr(objekt, "Shape", None)
            if form is None or form.isNull():
                teile.append(None)
                continue
            bb = form.BoundBox
            huelle = (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)
            teile.append(
                (
                    repr(objekt.Placement),
                    huelle,
                    round(_volumen(form), 6),
                    shape_caches.number(form),
                )
            )
        text = repr(
            (
                kennung,
                tuple(flaechen),
                repr(werkzeug),
                repr(einsatz),
                rein,
                getattr(stand, "kennung", None) if stand is not None else None,
                teile,
            )
        )
    except Exception:  # ein Wert ohne Text – dann eben rechnen
        return None
    return None if " at 0x" in text else text


def rohteil_kandidaten(dokument, teil=None):
    """Die Körper im Dokument, die das Rohteil sein können (W-011 S4): geschlossene Körper oben
    im Baum – nicht das Teil selbst, nichts aus einem Job (Modell, Rohteil, Werkzeuge,
    Operationen), keine Features in einem Körper, keine Gruppen. Nach dem Namen sortiert."""
    ergebnis = []
    for objekt in dokument.Objects:
        if objekt is teil or not hasattr(objekt, "Shape") or hasattr(objekt, "Path"):
            continue
        if any(hasattr(objekt, e) for e in ("PathResource", "StockType", "ToolBitID", "ExtZpos")):
            continue
        if objekt.isDerivedFrom("App::DocumentObjectGroup"):
            continue
        if objekt.getParentGeoFeatureGroup() is not None:
            continue  # ein Feature in einem Körper – der Körper zählt
        ansicht = getattr(objekt, "ViewObject", None)
        if ansicht is not None and not getattr(ansicht, "ShowInTree", True):
            continue
        try:
            form = objekt.Shape
            fest = not form.isNull() and _volumen(form) > 1e-9 and form.isClosed()
        except Exception:  # eine kaputte Form: kein Rohteil
            fest = False
        if fest:
            ergebnis.append(objekt)
    return sorted(ergebnis, key=lambda o: o.Label)


class BearbeitungPanel:
    """Aufgabenfenster „Bearbeitung (Fräsen)“ – anlegen, oder mit `operation=` ändern."""

    offen = None  # das offene Fenster – für die Oberflächen-Szenarien

    def __init__(
        self, dokument, wahl=None, operation=None, neu=False, angeklickt=None, flaechen=None,
        folge=None, skizze=None,
    ):  # fmt: skip
        BearbeitungPanel.offen = self
        self.doc = dokument
        # Fläche hobeln (hobeln_flaeche): (Name der Skizze, Fläche darunter) – die Skizze war
        # gewählt (gewaehlte_skizze) oder die Operation, die man ändert, hat eine.
        if skizze is None and operation is not None and hop.ist_hobeln(operation):
            gesetzt = getattr(operation, "Skizze", None)
            if gesetzt is not None:
                skizze = (gesetzt.Name, (list(operation.Flaechen) or [""])[0])
        self.skizze = skizze
        # Aus „Alles aus dieser Aufspannung“ (_ebenen_der_aufspannung): die Flächen dieser Ebene,
        # gewählt zu Beginn, und der Satz „Ebene 1 von 2 …“ – nach „Anlegen“ kommt die nächste.
        self._vorwahl = list(flaechen) if flaechen else None
        self._folge = folge
        # Hat das Teil schon einen Job, kommen die neuen Operationen dort hinein (W-012 M2) –
        # außer `neu`: „Neuer Job …“ für eine zweite Aufspannung.
        self._neu = bool(neu)
        self._job_dazu = False  # der Job war schon da: Aufspannung fest, nichts zurückzunehmen
        self._wahl_anfang = wahl  # (Teil, „FaceN“) – für den Wechsel zum 4-Achs-Assistenten
        self.job = None
        self.teil = None
        self.bibliothek = None
        self.gewaehlte = []  # die Flächen („Face6“ …) – leer: die Oberseite
        self.kanten = []  # angeklickte Kanten („Edge12“ …) – nur für „Entgraten 3D“
        self.operation = operation  # die erste angelegte Operation – oder die, die man ändert
        self.operationen = []  # alle angelegten
        self.zu_aendern = operation
        self.block_zu_aendern = None
        self._fuellt = False
        self._ruhig = False  # das Fenster setzt selbst einen Fräser: keine neue Vorschau
        self.geschlossen = False
        self._knoepfe = None
        self._beobachter = None
        self._sichtbar_vorher = None  # (Teil, war sichtbar) – das Original
        self._aufspannung_vorher = []  # [(Objekt, war sichtbar)] – gui_schwenken.zeige_job
        self._rohteil_sichtbar_vorher = None  # (Körper, war sichtbar) – das Rohteil-Original
        # Je Block gemerkte Vorschauen über die Läufe hinweg: woraus gerechnet → was herauskam.
        self.vorschau_merk = OrderedDict()
        self._farben_vorher = None  # (Klon, DiffuseColor, ShapeAppearance) vor dem Färben
        self._job_offen = False  # die Transaktion des neuen Jobs ist offen
        self._job_fest = False  # der Job liegt schon als Schritt Rückgängig ab
        self._undo_vorher = len(dokument.UndoNames)
        self._vorschau_uhr = QtCore.QTimer()
        self._vorschau_uhr.setSingleShot(True)
        self._vorschau_uhr.setInterval(VORSCHAU_MS)
        self._vorschau_uhr.timeout.connect(
            uhren.aus_der_schleife(self._vorschau_uhr, self._vorschau_im_takt)
        )
        self._vorschau_lauf = None  # der Lauf, der gerade Block für Block rechnet (_im_takt)
        self._vorschau_auftrag = None  # sein Block in einem Nebenrechner
        _vorwaermen()
        self._rohteil_uhr = QtCore.QTimer()
        self._rohteil_uhr.setSingleShot(True)
        self._rohteil_uhr.setInterval(NACHZIEHEN_MS)
        self._rohteil_uhr.timeout.connect(
            uhren.aus_der_schleife(self._rohteil_uhr, self._rohteil_anwenden)
        )
        self._nullpunkt_uhr = QtCore.QTimer()
        self._nullpunkt_uhr.setSingleShot(True)
        self._nullpunkt_uhr.setInterval(NACHZIEHEN_MS)
        self._nullpunkt_uhr.timeout.connect(
            uhren.aus_der_schleife(self._nullpunkt_uhr, self._nullpunkt_anwenden)
        )
        self._nullpunkte = nullpunkte()
        self._unten = None  # die Fläche des Teils, die unten liegt („Face6“) – None: wie modelliert
        self._zugang = None  # „Alles aus dieser Aufspannung“: zugang.Zugang, bis sich etwas ändert
        self._viertel = 0  # X um so viele Viertel um Z gedreht
        self.bloecke = []
        self.form = self._baue()
        from . import gui_rechnet

        self._rechnet = gui_rechnet.Anzeige(
            self.rechnet,
            lambda: not self.geschlossen and self.vorschau_laeuft(),
            bei_wechsel=self._knoepfe_beschriften,
        )
        self._rechnet.rad(self.rad_unten)
        # Räumt FreeCAD das Fenster ohne „Abbrechen“ weg (das Dokument zu), hier aufräumen – sonst
        # riefen Beobachter und Uhren ins Leere (Manuel, 2026-10-12: „deleted object“).
        self.form.destroyed.connect(lambda *_a: self._verschwunden())
        self.plan = next(b for b in self.bloecke if b.s.kennung == "planfraesen")
        self.raeumen = next(b for b in self.bloecke if b.s.kennung == "raeumen")
        self.restraeumen = next(b for b in self.bloecke if b.s.kennung == "restraeumen")
        self.schlichten_danach = next(b for b in self.bloecke if b.s.kennung == "schlichtendanach")
        self.nut = next(b for b in self.bloecke if b.s.kennung == "nut")
        self._raeumen_boeden = None  # nur diese Taschenböden räumen (_folge); None: alle
        self._raeumen_bei_nut = False  # alle Gründe des Räumens fräst die Nut (_block_schritte)
        self.bohren = next(b for b in self.bloecke if b.s.kennung == "bohren")
        self.bohrung = next(b for b in self.bloecke if b.s.kennung == "bohrung")
        self.kontur = next(b for b in self.bloecke if b.s.kennung == "kontur")
        self.gewinde = next(b for b in self.bloecke if b.s.kennung == "gewinde")
        self.gewindefraesen = next(b for b in self.bloecke if b.s.kennung == "gewindefraesen")
        self.entgraten = next(b for b in self.bloecke if b.s.kennung == "entgraten")
        self.fase = next(b for b in self.bloecke if b.s.kennung == "fase")
        self.entgraten3d = next(b for b in self.bloecke if b.s.kennung == "entgraten3d")
        self.zentrieren = next(b for b in self.bloecke if b.s.kennung == "zentrieren")
        self.senken = next(b for b in self.bloecke if b.s.kennung == "senken")
        self.reiben = next(b for b in self.bloecke if b.s.kennung == "reiben")
        self.ringnut = next(b for b in self.bloecke if b.s.kennung == "ringnut")
        self.schraeg_vorbohren = next(b for b in self.bloecke if b.s.kennung == "schraeg_vorbohren")
        self.schraeg_vorarbeiten = next(
            b for b in self.bloecke if b.s.kennung == "schraeg_vorarbeiten"
        )
        self.schraeg_fertig = next(b for b in self.bloecke if b.s.kennung == "schraeg_fertig")
        self.hobeln = next(b for b in self.bloecke if b.s.kennung == "hobeln")
        if self.skizze is not None:
            self.hobeln.s.skizze = self.skizze
            self.hobeln.titel.setText(self.hobeln.s.titel())
            self.hobeln.haken.setText(self.hobeln.s.titel())
            kasten = self.hobeln.haken_felder.get("vorfraesen")
            if kasten is not None:  # die Fläche: das Fräsen lässt den Rest stehen
                kasten.setChecked(True)
        self.schlichten3d = next(b for b in self.bloecke if b.s.kennung == "schlichten3d")
        self.flanke = next(b for b in self.bloecke if b.s.kennung == "flanke")
        self.schruppen3d = next(b for b in self.bloecke if b.s.kennung == "schruppen3d")
        self.bleistift = next(b for b in self.bloecke if b.s.kennung == "bleistift")
        self.rest = next(b for b in self.bloecke if b.s.kennung == "rest")
        self.restschlichten = next(b for b in self.bloecke if b.s.kennung == "restschlichten")
        self.restschruppen = next(b for b in self.bloecke if b.s.kennung == "restschruppen")
        self._beobachter = _Beobachter(self)
        FreeCADGui.Selection.addObserver(self._beobachter)
        FreeCADGui.Selection.addSelectionGate(_NurFlaechen(self))
        if operation is not None:
            self._zum_aendern()
            self.seite_zeigen(2)
            return
        if wahl is not None:
            self._beginnen(wahl, angeklickt)
        self.seite_zeigen(0)
        self._auffrischen()

    # --- Aufbau -------------------------------------------------------------------------

    def _baue(self):
        form = QtGui.QWidget()
        form.setWindowTitle(tr("ba.titel"))
        form.setWindowIcon(QtGui.QIcon(symbol("bearbeitung.svg")))
        self._enter_filter = _EnterBleibtImDialog(form)
        form.installEventFilter(self._enter_filter)
        aufbau = QtGui.QVBoxLayout(form)
        kopf = kopfzeile(tr("ba.kopf"), "bearbeitung")
        aufbau.addWidget(kopf)
        self.kopf = kopf  # die Schritte setzen hier den Namen des Schritts hinein
        self.rechnet = QtGui.QLabel()  # gui_rechnet: dreht sich, solange es rechnet
        aufbau.addWidget(self.rechnet)
        # Oben, in welchem der drei Schritte man ist; darunter, was dort zu tun ist.
        self.schritt_text = QtGui.QLabel()
        schrift = self.schritt_text.font()
        schrift.setBold(True)
        schrift.setPointSizeF(schrift.pointSizeF() * 1.15)
        self.schritt_text.setFont(schrift)
        aufbau.addWidget(self.schritt_text)
        self.anleitung = QtGui.QLabel(tr("ba.anleitung"))
        self.anleitung.setWordWrap(True)
        aufbau.addWidget(self.anleitung)

        ziel = [aufbau]  # wohin titel() und grautext() setzen

        def titel(text, tooltip=""):
            etikett = QtGui.QLabel(text)
            etikett.setToolTip(tooltip)
            schrift = etikett.font()
            schrift.setBold(True)
            etikett.setFont(schrift)
            ziel[0].addWidget(etikett)
            return etikett

        def grautext(text=""):
            etikett = _grau(text)
            ziel[0].addWidget(etikett)
            return etikett

        # Drei Schritte wie im 4-Achs-Assistenten (Manuel, 2026-10-02: „man fragt es in Schritten
        # ab“, „Rohteil und Nullpunkt … wo man auf Weiter klicken kann, wenn's fertig ist“):
        # Aufspannung – was soll weg – Einstellungen. „Anlegen“ geht aus jedem Schritt.
        self.seiten = []
        for _nummer in range(3):
            seite = QtGui.QWidget()
            seite_aufbau = QtGui.QVBoxLayout(seite)
            seite_aufbau.setContentsMargins(0, 0, 0, 0)
            aufbau.addWidget(seite)
            self.seiten.append(seite)

        # --- Schritt 1: Aufspannung – Maschine, Teil, Rohteil, Nullpunkt ---
        ziel[0] = self.seiten[0].layout()
        # Hat das Teil schon einen Job, kommen die neuen Operationen dort hinein (W-012 M2).
        self.dazu_zeile = QtGui.QWidget()
        dazu = QtGui.QHBoxLayout(self.dazu_zeile)
        dazu.setContentsMargins(0, 0, 0, 0)
        self.dazu_text = QtGui.QLabel()
        self.dazu_text.setWordWrap(True)
        dazu.addWidget(self.dazu_text, 1)
        self.knopf_neuer_job = knopf(
            tr("ba.neuer_job"), tr("ba.neuer_job.tooltip"), lambda: self.neuer_job()
        )
        dazu.addWidget(self.knopf_neuer_job, 0, QtCore.Qt.AlignTop)
        self.dazu_zeile.setVisible(False)
        ziel[0].addWidget(self.dazu_zeile)
        oben = _Reihen()
        # Die Maschine zuerst (W-011 S2; Manuel, 2026-10-02: „Immer wenn ich ein Teil lade,
        # sollte ich die Maschine auswählen“): die Liste aus „Maschinen …“, gemerkt am Job.
        zeile = QtGui.QWidget()
        knoepfe = QtGui.QHBoxLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        self.wahl_maschine = ganzer_text(QtGui.QComboBox())
        knoepfe.addWidget(self.wahl_maschine, 1)
        self.knopf_maschinen = knopf(
            tr("befehl.maschinen.titel"), tr("ba.maschine.liste.tooltip"), self.maschinen_oeffnen
        )
        knoepfe.addWidget(self.knopf_maschinen)
        oben.reihe(tr("ba.maschine"), tr("ba.maschine.tooltip"), zeile)
        self.maschine_hinweis = _grau()
        self.maschine_hinweis.frage = tr("teile.mehr")  # dahinter steht das Wie, kein Warum
        oben.ganz(self.maschine_hinweis)
        # Welches Magazin der Maschine gilt – verschiedene Standard-Beladungen (Manuel,
        # 2026-10-18); die Fräserlisten sind seine Plätze (magazin.je_platz).
        self.wahl_magazin = QtGui.QComboBox()
        self.wahl_magazin.currentIndexChanged.connect(
            lambda _i: (
                None if getattr(self, "_magazine_fuellt", False) else self._magazin_gewaehlt()
            )
        )
        oben.reihe(tr("mg.wahl"), tr("mg.wahl.tooltip"), self.wahl_magazin)
        self.magazin_zeile = (oben._beschriftungen[-1], self.wahl_magazin)
        # Liegt die Datei nicht mehr dort: gleich hier weiter – wiederfinden oder aus der Liste
        # nehmen, statt über „Maschinen …“ (Manuel, 2026-10-10: im Flow bleiben).
        self.maschine_knoepfe = QtGui.QWidget()
        reihe = QtGui.QHBoxLayout(self.maschine_knoepfe)
        reihe.setContentsMargins(0, 0, 0, 0)
        self.knopf_maschine_suchen = knopf(
            tr("ms.suchen"), tr("ms.suchen.tooltip"), self.maschine_suchen
        )
        self.knopf_maschine_entfernen = knopf(
            tr("ba.maschine.entfernen"),
            tr("ba.maschine.entfernen.tooltip"),
            self.maschine_entfernen,
        )
        reihe.addWidget(self.knopf_maschine_suchen)
        reihe.addWidget(self.knopf_maschine_entfernen)
        reihe.addStretch()
        oben.ganz(self.maschine_knoepfe)
        self.maschine_knoepfe.hide()
        # Drehmaschine oder 4-Achs-Fräse: Das Rohteil ist eine Stange (W-011 S3) – weiter im
        # 4-Achs-Assistenten, mit Teil, Fläche und Maschine.
        self.knopf_vierachs = knopf(
            tr("ba.maschine.vierachs"), tr("ba.maschine.vierachs.tooltip"), self.zum_vierachs
        )
        self.knopf_vierachs.setVisible(False)
        oben.ganz(self.knopf_vierachs)
        self.teil_text = QtGui.QLabel(tr("ba.teil.keins"))
        self.teil_text.setWordWrap(True)
        oben.reihe(tr("ba.teil"), "", self.teil_text)
        # Wie das Teil auf dem Tisch liegt (Manuel, 2026-10-02: „man klickt auf eine Fläche,
        # welche dann sozusagen unten ist … fehlt nur noch die X- und Y-Achse – aber das muss
        # sein“): in Schritt 1 macht ein Klick auf eine ebene Fläche sie zur Unterseite, X dreht
        # in Vierteln um Z; Rohteil und Nullpunkt folgen.
        zeile = QtGui.QWidget()
        knoepfe = QtGui.QHBoxLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        self.unten_text = QtGui.QLabel(tr("ba.unten.modell"))
        knoepfe.addWidget(self.unten_text, 1)
        # Erst dieser Knopf macht den nächsten Klick zur Unterseite – ein Klick auf die Fläche,
        # die bearbeitet werden soll, dreht so nie aus Versehen das Teil.
        self.knopf_unten_waehlen = QtGui.QPushButton(tr("ba.unten.waehlen"))
        self.knopf_unten_waehlen.setToolTip(tr("ba.unten.waehlen.tooltip"))
        self.knopf_unten_waehlen.setCheckable(True)
        knoepfe.addWidget(self.knopf_unten_waehlen)
        self.knopf_unten_modell = knopf(
            tr("ba.unten.zurueck"), tr("ba.unten.zurueck.tooltip"), lambda: self.unten_waehlen(None)
        )
        knoepfe.addWidget(self.knopf_unten_modell)
        oben.reihe(tr("ba.unten"), tr("ba.unten.tooltip"), zeile)
        zeile = QtGui.QWidget()
        knoepfe = QtGui.QHBoxLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        self.x_text = QtGui.QLabel(tr("ba.x.modell"))
        knoepfe.addWidget(self.x_text, 1)
        self.knopf_x_links = knopf(tr("ba.x.links"), tr("ba.x.tooltip"), lambda: self.x_drehen(1))
        knoepfe.addWidget(self.knopf_x_links)
        self.knopf_x_rechts = knopf(
            tr("ba.x.rechts"), tr("ba.x.tooltip"), lambda: self.x_drehen(-1)
        )
        knoepfe.addWidget(self.knopf_x_rechts)
        oben.reihe(tr("ba.x"), tr("ba.x.tooltip"), zeile)
        ziel[0].addWidget(oben.widget)
        self._maschinen_fuellen()
        self.wahl_maschine.currentIndexChanged.connect(lambda _i: self._maschine_gewaehlt())
        self._lage_zeigen()
        titel(tr("ba.rohteil"), tr("ba.rohteil.text"))
        # Ein Quader mit Aufmaß – oder ein Körper aus dem Dokument (W-011 S4; Manuel,
        # 2026-10-02: „Rohteil kann auch ein konstruiertes Teil sein“).
        zeile = QtGui.QWidget()
        # Zwei Reihen: vier nebeneinander brauchten rund 590 px – im schmalen Aufgabenbereich
        # schnitt das die ganze Seite rechts ab (Manuel, 2026-12-19).
        knoepfe = QtGui.QGridLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        self.knopf_rohteil_quader = QtGui.QRadioButton(tr("ba.rohteil.quader"))
        self.knopf_rohteil_quader.setToolTip(tr("ba.rohteil.text"))
        self.knopf_rohteil_teil = QtGui.QRadioButton(tr("ba.rohteil.teil"))
        self.knopf_rohteil_teil.setToolTip(tr("ba.rohteil.teil.tooltip"))
        # Ein runder Rohling, stehend wie im Dreibackenfutter (W-021).
        self.knopf_rohteil_zylinder = QtGui.QRadioButton(tr("ba.rohteil.zylinder"))
        self.knopf_rohteil_zylinder.setToolTip(tr("ba.rohteil.zylinder.text"))
        # Ein Quader mit eingegebenen Maßen (W-028).
        self.knopf_rohteil_masse = QtGui.QRadioButton(tr("ba.rohteil.masse"))
        self.knopf_rohteil_masse.setToolTip(tr("ba.rohteil.masse.text"))
        self.knopf_rohteil_quader.setChecked(True)
        knoepfe.addWidget(self.knopf_rohteil_quader, 0, 0)
        knoepfe.addWidget(self.knopf_rohteil_masse, 0, 1)
        knoepfe.addWidget(self.knopf_rohteil_zylinder, 1, 0)
        knoepfe.addWidget(self.knopf_rohteil_teil, 1, 1)
        knoepfe.setColumnStretch(2, 1)
        ziel[0].addWidget(zeile)
        self.rohteil_erklaerung = grautext(tr("ba.rohteil.text"))
        koerper = _Reihen()
        self.wahl_rohteil = QtGui.QComboBox()
        koerper.reihe(tr("ba.rohteil.koerper"), tr("ba.rohteil.teil.tooltip"), self.wahl_rohteil)
        self.rohteil_koerper = koerper.widget
        self.rohteil_koerper.setVisible(False)
        ziel[0].addWidget(self.rohteil_koerper)
        self.knopf_rohteil_teil.toggled.connect(lambda _an: self._rohteil_art_geaendert())
        self.knopf_rohteil_zylinder.toggled.connect(lambda _an: self._rohteil_art_geaendert())
        self.knopf_rohteil_masse.toggled.connect(lambda _an: self._rohteil_art_geaendert())
        self.wahl_rohteil.currentIndexChanged.connect(lambda _i: self._rohteil_geaendert())
        rohteil = _Reihen()
        self.felder_rohteil = {}
        for feld, text, tooltip in (
            ("oben", tr("ba.rohteil.oben"), tr("ba.rohteil.oben.tooltip")),
            ("seite", tr("ba.rohteil.seite"), tr("ba.rohteil.seite.tooltip")),
            ("unten", tr("ba.rohteil.unten"), tr("ba.rohteil.unten.tooltip")),
        ):
            eingabe = _zahlenfeld(
                self.felder_rohteil, feld, text, tooltip, rohteil, self._rohteil_geaendert
            )
            eingabe.setPlaceholderText(groesse_zeigen(AUFMASS_ROHTEIL, einheiten.LAENGE) or "0")
        self.rohteilfelder = rohteil.widget
        ziel[0].addWidget(self.rohteilfelder)
        masse = _Reihen()
        self.felder_masse = {}
        for feld, text, tooltip in (
            ("x", tr("ba.rohteil.masse.x"), tr("ba.rohteil.masse.x.tooltip")),
            ("y", tr("ba.rohteil.masse.y"), tr("ba.rohteil.masse.y.tooltip")),
            ("z", tr("ba.rohteil.masse.z"), tr("ba.rohteil.masse.z.tooltip")),
        ):
            _zahlenfeld(self.felder_masse, feld, text, tooltip, masse, self._rohteil_geaendert)
        self.wahl_masse_lage = QtGui.QComboBox()
        self.wahl_masse_lage.addItem(tr("ba.rohteil.masse.oben"), "oben")
        self.wahl_masse_lage.addItem(tr("ba.rohteil.masse.unten"), "unten")
        self.wahl_masse_lage.setToolTip(tr("ba.rohteil.masse.lage.tooltip"))
        self.wahl_masse_lage.currentIndexChanged.connect(lambda _i: self._rohteil_geaendert())
        masse.reihe(
            tr("ba.rohteil.masse.lage"), tr("ba.rohteil.masse.lage.tooltip"), self.wahl_masse_lage
        )
        _zahlenfeld(
            self.felder_masse,
            "aufmass",
            tr("ba.rohteil.masse.aufmass"),
            tr("ba.rohteil.masse.aufmass.tooltip"),
            masse,
            self._rohteil_geaendert,
        ).setPlaceholderText(groesse_zeigen(AUFMASS_ROHTEIL, einheiten.LAENGE) or "0")
        self.rohteilmasse = masse.widget
        self.rohteilmasse.setVisible(False)
        ziel[0].addWidget(self.rohteilmasse)
        self.rohteil_warnung = QtGui.QLabel()
        self.rohteil_warnung.setWordWrap(True)
        self.rohteil_warnung.setStyleSheet(f"color: {ROT};")
        self.rohteil_warnung.setVisible(False)
        ziel[0].addWidget(self.rohteil_warnung)
        # Von unten gespannt (S3h, Manuel 2026-10-01): so viel steckt im Schraubstock – auch beim
        # Ändern einstellbar, es verschiebt nichts.
        reihen_spannung = _Reihen()
        self.felder_spannung = {}
        _zahlenfeld(
            self.felder_spannung,
            "gespannt",
            tr("ba.gespannt"),
            tr("ba.gespannt.tooltip"),
            reihen_spannung,
            self._spannung_geaendert,
        ).setPlaceholderText("0")
        self.spannungfelder = reihen_spannung.widget
        ziel[0].addWidget(self.spannungfelder)
        self.nullpunkt_titel = titel(tr("ba.nullpunkt"), tr("ba.nullpunkt.text"))
        self.nullpunkt_text = grautext(tr("ba.nullpunkt.text"))
        nullpunkt = _Reihen()
        self.wahl_nullpunkt = QtGui.QComboBox()
        self.wahl_nullpunkt.addItem(tr("ba.nullpunkt.modell"), 0)
        for nummer, (text, _lage) in enumerate(self._nullpunkte, start=1):
            self.wahl_nullpunkt.addItem(text, nummer)
        gemerkt = _gemerkter_nullpunkt()
        if gemerkt is not None:
            nummer = next(
                (n for n, (_t, lage) in enumerate(self._nullpunkte, start=1) if lage == gemerkt),
                0,
            )
            self.wahl_nullpunkt.setCurrentIndex(self.wahl_nullpunkt.findData(nummer))
        self.wahl_nullpunkt.currentIndexChanged.connect(lambda _i: self._nullpunkt_geaendert())
        nullpunkt.reihe(
            tr("ba.nullpunkt.wahl"), tr("ba.nullpunkt.wahl.tooltip"), self.wahl_nullpunkt
        )
        self.felder_nullpunkt = {}
        for feld, text in (
            ("x", tr("ba.nullpunkt.x")),
            ("y", tr("ba.nullpunkt.y")),
            ("z", tr("ba.nullpunkt.z")),
        ):
            eingabe = _zahlenfeld(
                self.felder_nullpunkt,
                feld,
                text,
                tr("ba.nullpunkt.versatz.tooltip"),
                nullpunkt,
                self._nullpunkt_geaendert,
                # Ein Versatz geht in beide Richtungen (Issue #9: kein Minus möglich).
                mit_minus=True,
            )
            eingabe.setPlaceholderText("0")
        self.nullpunktfelder = nullpunkt.widget
        ziel[0].addWidget(self.nullpunktfelder)

        # --- Schritt 2: was soll weg – Flächen, Werkstoff, Ziel, die Strategien im Überblick ---
        ziel[0] = self.seiten[1].layout()
        # Was in Schritt 1 gilt, als eine graue Zeile (ändern: „Zurück“).
        self.rohteil_kurz = grautext()
        titel(tr("ba.flaechen"), tr("ba.flaechen.tooltip"))
        self.flaechen_liste = QtGui.QListWidget()
        self.flaechen_liste.setAlternatingRowColors(True)
        self.flaechen_liste.setToolTip(tr("ba.flaechen.liste.tooltip"))
        self.flaechen_liste.itemDoubleClicked.connect(
            lambda eintrag: self.flaeche_umschalten(eintrag.data(QtCore.Qt.UserRole))
        )
        # Die Maus über einer Zeile lässt ihre Fläche im Teil aufleuchten – „Face27“ sagt
        # niemandem, welche das ist.
        self.flaechen_liste.setMouseTracking(True)
        self.flaechen_liste.itemEntered.connect(
            lambda eintrag: self.flaeche_hervorheben(eintrag.data(QtCore.Qt.UserRole) or "")
        )
        self.flaechen_liste.viewportEntered.connect(lambda: self.flaeche_hervorheben(""))
        ziel[0].addWidget(self.flaechen_liste)
        self.flaechen_text = grautext()
        zeile = QtGui.QWidget()
        knoepfe = QtGui.QHBoxLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        knoepfe.addWidget(
            knopf(
                tr("ba.flaechen.oberseite_knopf"),
                tr("ba.flaechen.oberseite_knopf.tooltip"),
                self.oberseite_waehlen,
            )
        )
        knoepfe.addWidget(
            knopf(
                tr("ba.flaechen.aufspannung_knopf"),
                tr("ba.flaechen.aufspannung_knopf.tooltip"),
                self.aus_der_aufspannung,
            )
        )
        knoepfe.addWidget(
            knopf(tr("ba.flaechen.leeren"), tr("ba.flaechen.leeren.tooltip"), self.flaechen_leeren)
        )
        knoepfe.addStretch()
        ziel[0].addWidget(zeile)
        # Nach einem Klick auf eine Rundung, Fase oder einen Boden: alle gleichen dazu (Manuel,
        # 2026-10-16: „gibts auf gleicher höhe auch noch andere radien gleiche radien wenn ja fragen
        # "alle anwählen"“) – ein Knopf, keine Rückfrage.
        self._gleiche = []
        self.gleiche_knopf = knopf("", tr("ba.gleiche.tooltip"), self.gleiche_dazu)
        self.gleiche_knopf.hide()
        ziel[0].addWidget(self.gleiche_knopf, 0, QtCore.Qt.AlignLeft)
        # „Alles aus dieser Aufspannung“: je weitere Richtung eine Zeile in ihrer Farbe mit „Ebene
        # schwenken …“, darunter rot, was in dieser Aufspannung nicht geht (Frage 14).
        self.richtungen_box = QtGui.QWidget()
        self._richtungen_aufbau = QtGui.QVBoxLayout(self.richtungen_box)
        self._richtungen_aufbau.setContentsMargins(0, 0, 0, 0)
        self.richtungen_box.hide()
        ziel[0].addWidget(self.richtungen_box)
        # Eine schräge ebene Fläche gewählt: geschwenkt fräsen (3+2, W-014).
        self.schwenken_zeile = QtGui.QWidget()
        schwenken = QtGui.QVBoxLayout(self.schwenken_zeile)
        schwenken.setContentsMargins(0, 0, 0, 0)
        self.schwenken_text = QtGui.QLabel()
        self.schwenken_text.setWordWrap(True)
        schwenken.addWidget(self.schwenken_text)
        # An einer 3-Achs-Fräse: schräg gespannt fräsen (Manuel, 2026-10-16) – als Haken,
        # angehakt.
        self.gekippt_haken = QtGui.QCheckBox(tr("ba.gekippt.haken"))
        self.gekippt_haken.setToolTip(tr("ba.gekippt.haken.tooltip"))
        self.gekippt_haken.setChecked(True)
        self.gekippt_haken.toggled.connect(lambda _an: self._gekippt_umgeschaltet())
        schwenken.addWidget(self.gekippt_haken)
        self.schwenken_zeile.hide()
        ziel[0].addWidget(self.schwenken_zeile)
        werkstoff = _Reihen()
        self.wahl_werkstoff = QtGui.QComboBox()
        self.wahl_werkstoff.currentIndexChanged.connect(lambda _i: self._werkstoff_gewaehlt())
        werkstoff.reihe(tr("va.werkstoff"), tr("va.werkstoff.tooltip"), self.wahl_werkstoff)
        zeile = QtGui.QWidget()
        knoepfe = QtGui.QHBoxLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        knoepfe.addWidget(
            knopf(
                tr("va.werkzeugverwaltung"),
                tr("va.werkzeugverwaltung.tooltip"),
                self.werkzeugverwaltung,
            )
        )
        knoepfe.addStretch()
        werkstoff.ganz(zeile)
        ziel[0].addWidget(werkstoff.widget)
        # Das Ziel: wie viel weg muss und wie lange es mindestens dauert (Manuel, 2026-10-02:
        # „dass man erstmal ein Ziel rechnet von der Zeit her“).
        self.ziel_text = grautext()
        self.ziel_text.setToolTip(tr("ba.ziel.tooltip"))
        # Kommt der Fräser von Planfräsen oder Räumen nicht in eine gewählte Fläche: rot, welcher
        # passt, und ein Knopf, ihn zu nehmen (Manuel, 2026-10-17: „ein hinweis an den anwender ..
        # und dann mit einem klick kleinen fräser übernehmen klar !!“) – vorher tauschten sie selbst.
        self.passt_text = QtGui.QLabel()
        self.passt_text.setWordWrap(True)
        self.passt_text.setStyleSheet(f"color: {ROT};")
        self.passt_text.hide()
        ziel[0].addWidget(self.passt_text)
        self.knopf_passt = knopf("", tr("ba.passt.knopf.tooltip"), self.passenden_uebernehmen)
        self.knopf_passt.hide()
        zeile_passt = QtGui.QHBoxLayout()
        zeile_passt.setContentsMargins(0, 0, 0, 0)
        zeile_passt.addWidget(self.knopf_passt)
        zeile_passt.addStretch()
        ziel[0].addLayout(zeile_passt)
        # Der schnellere Fräser aus der Ziel-Zeile mit einem Klick – freiwillig (Manuel,
        # 2026-10-02: „ja, aber man muss nicht – wenn man es mit einem Fräser fräsen will, ist
        # das so“).
        self._schneller = None  # zielzeit.Angebot hinter „Schneller aus der Werkzeugkiste“
        self.knopf_schneller = knopf(
            tr("ba.ziel.uebernehmen"), tr("ba.ziel.uebernehmen.tooltip"), self.schneller_uebernehmen
        )
        self.knopf_schneller.hide()
        zeile_schneller = QtGui.QHBoxLayout()
        zeile_schneller.setContentsMargins(0, 0, 0, 0)
        zeile_schneller.addWidget(self.knopf_schneller)
        zeile_schneller.addStretch()
        ziel[0].addLayout(zeile_schneller)
        # Fragen, wie man vorgehen will (W-039): je Weg ein Satz, seine Zeit und „Vorschau“.
        # Vorbelegt, was der Assistent bisher tat: die Flanke fertig, die Folge wie vorgeschlagen.
        self._weg = {"waende": "flanke", "reihenfolge": "vorgeschlagen"}
        self._wege = {}  # (Frage, Weg) → (Minuten, [Vorschau je Block], woraus gerechnet)
        self._bahnvorschau = None  # gui_bahnvorschau.Bahnvorschau
        self.frage_waende = _Frage(
            tr("ba.frage.waende"),
            [
                ("flanke", tr("ba.frage.waende.flanke"), tr("ba.frage.waende.flanke.satz")),
                (
                    "spirale",
                    tr("ba.frage.waende.spirale"),
                    tr(
                        "ba.frage.waende.spirale.satz",
                        aufmass=groesse_zeigen(FLANKE_VOR_SPIRALE, einheiten.LAENGE, 2) or "0",
                    ),
                ),
            ],
            "flanke",
            lambda weg: self._weg_waehlen("waende", weg),
            lambda weg: self._weg_zeigen("waende", weg),
            bilder={"flanke": "weg_flanke.svg", "spirale": "weg_spirale.svg"},
        )
        for weg, kurz in (
            ("flanke", tr("ba.frage.waende.flanke.kurz")),
            ("spirale", tr("ba.frage.waende.spirale.kurz")),
        ):
            self.frage_waende.satz_setzen(weg, self.frage_waende.satz(weg), kurz)
        self.frage_waende.widget.hide()
        # Eine schräge Fläche an der 3-Achs-Fräse (Manuel, 2026-11-28, Antwort 1): vorbelegt
        # „schön“ – vorfräsen und mit der Kugel abzeilen.
        self._weg["schraege"] = "schoen"
        self.frage_schraege = _Frage(
            tr("ba.frage.schraege"),
            [
                ("schoen", tr("ba.frage.schraege.schoen"), tr("ba.frage.schraege.schoen.satz")),
                ("schnell", tr("ba.frage.schraege.schnell"), tr("ba.frage.schraege.schnell.satz")),
                ("gekippt", tr("ba.frage.schraege.gekippt"), tr("ba.frage.schraege.gekippt.satz")),
            ],
            "schoen",
            self._schraege_waehlen,
            lambda weg: self._weg_zeigen("schraege", weg),
            bilder={
                "schoen": "weg_schraege_schoen.svg",
                "schnell": "weg_schraege_schnell.svg",
                "gekippt": "weg_schraege_gekippt.svg",
            },
        )
        for weg, kurz in (
            ("schoen", tr("ba.frage.schraege.schoen.kurz")),
            ("schnell", tr("ba.frage.schraege.schnell.kurz")),
            ("gekippt", tr("ba.frage.schraege.gekippt.kurz")),
        ):
            self.frage_schraege.satz_setzen(weg, self.frage_schraege.satz(weg), kurz)
        # Gekippt kommt die Schräge in einer anderen Aufspannung dran – hier gibt es keine Wege.
        self.frage_schraege.vorschau_knoepfe["gekippt"].hide()
        # Was „schnell“ oder „schön“ fehlt – mit dem Knopf, der den Fasenfräser anlegt.
        self.schraege_hinweis = _grau()
        self.schraege_hinweis.setWordWrap(True)
        self.schraege_hinweis.hide()
        self.frage_schraege.widget.layout().addWidget(self.schraege_hinweis)
        self.schraege_knopf = knopf(
            "", tr("ba.frage.schraege.knopf.tooltip"), self._schraege_knopf_geklickt
        )
        self.schraege_knopf.hide()
        self.frage_schraege.widget.layout().addWidget(self.schraege_knopf, 0, QtCore.Qt.AlignLeft)
        # Fehlt für „schön“ die Kugel: der Knopf, der eine anlegt (der nächste Schritt als Knopf).
        self.schraege_kugel_knopf = knopf(
            "", tr("ba.frage.schraege.kugel.tooltip"), self._schraeg_kugel_anlegen
        )
        self.schraege_kugel_knopf.hide()
        self.frage_schraege.widget.layout().addWidget(
            self.schraege_kugel_knopf, 0, QtCore.Qt.AlignLeft
        )
        self.frage_schraege.widget.hide()
        # Eine Kehlnut an der 3-Achs-Fräse (Manuel, 2026-11-28): „ich persönlich würde wenn ich
        # eine kugel habe es schätzungsweise von oben fräsen in stufen“, „wenn ich ne runden
        # fröser mit r10 habe .. muss auch das auf einmal durchfräsen angeboten werden“, „oder
        # eben man legt es auf die seite“. Vorbelegt rechnet _rinne_vorbelegt.
        self._weg["rinne"] = None  # None: wie vorbelegt; sonst die Wahl
        self.frage_rinne = _Frage(
            tr("ba.frage.rinne"),
            [
                ("oben", tr("ba.frage.rinne.oben"), tr("ba.frage.rinne.oben.satz")),
                ("durch", tr("ba.frage.rinne.durch"), tr("ba.frage.rinne.durch.satz")),
                ("seite", tr("ba.frage.rinne.seite"), tr("ba.frage.rinne.seite.satz")),
            ],
            "oben",
            self._rinne_waehlen,
            lambda weg: self._weg_zeigen("rinne", weg),
            bilder={
                "oben": "weg_rinne_oben.svg",
                "durch": "weg_rinne_durch.svg",
                "seite": "weg_rinne_seite.svg",
            },
        )
        # Die andere Aufspannung hat hier keine Wege.
        self.frage_rinne.vorschau_knoepfe["seite"].hide()
        # Was einem Weg fehlt – mit dem Knopf, der die Kugel anlegt (der nächste Schritt).
        self.rinne_hinweis = _grau()
        self.rinne_hinweis.setWordWrap(True)
        self.rinne_hinweis.hide()
        self.frage_rinne.widget.layout().addWidget(self.rinne_hinweis)
        self.rinne_knoepfe = {}
        for weg in ("oben", "durch"):
            zeigen = knopf(
                "", tr("ba.frage.rinne.kugel.tooltip"), lambda w=weg: self._rinne_kugel_anlegen(w)
            )
            zeigen.hide()
            self.frage_rinne.widget.layout().addWidget(zeigen, 0, QtCore.Qt.AlignLeft)
            self.rinne_knoepfe[weg] = zeigen
        self.frage_rinne.widget.hide()
        # Eine Nut so breit wie ein Fräser im Magazin (Manuel, 2026-11-28, Hals der T-Nut 12 × 14
        # mit Ø 12): „Aber gibt dem User doch die Entscheidung an die Hand“ – mehrere Durchgänge
        # mit dem passenden, oder ein kleinerer mit Aufmaß, Leergang, messen, Fertigmaß.
        # Vorbelegt rechnet _nut_vorbelegt.
        self._weg["nut"] = None  # None: wie vorbelegt; sonst die Wahl
        self.frage_nut = _Frage(
            tr("ba.frage.nut"),
            [
                ("passend", tr("ba.frage.nut.passend"), tr("ba.frage.nut.passend.satz")),
                ("klein", tr("ba.frage.nut.klein"), tr("ba.frage.nut.klein.satz")),
            ],
            "klein",
            self._nut_waehlen,
            lambda weg: self._weg_zeigen("nut", weg),
            bilder={"passend": "weg_nut_passend.svg", "klein": "weg_nut_klein.svg"},
        )
        # Was dem Weg „mit Aufmaß“ fehlt – mit dem Knopf, der den Fräser anlegt.
        self.nut_hinweis = _grau()
        self.nut_hinweis.setWordWrap(True)
        self.nut_hinweis.hide()
        self.frage_nut.widget.layout().addWidget(self.nut_hinweis)
        self.nut_knopf = knopf("", tr("ba.frage.nut.anlegen.tooltip"), self._nut_fraeser_anlegen)
        self.nut_knopf.hide()
        self.frage_nut.widget.layout().addWidget(self.nut_knopf, 0, QtCore.Qt.AlignLeft)
        self.frage_nut.widget.hide()
        # Wo der Fräser ins Volle eintaucht: vorbohren oder schraubend? (Manuel, 2026-10-25: „hey
        # wie willst du vorgehen sollen wir erst vorborhren … oder sollen wir alles rausschruppen
        # und dann schlichten“) – dieselben Haken wie bei Räumen und Nut („Vorbohren“).
        self.frage_eintauchen = _Frage(
            tr("ba.frage.eintauchen"),
            [
                (
                    "vorbohren",
                    tr("ba.frage.eintauchen.vorbohren"),
                    tr("ba.frage.eintauchen.vorbohren.satz"),
                ),
                ("helix", tr("ba.frage.eintauchen.helix"), tr("ba.frage.eintauchen.helix.satz")),
                # Plan C2 (Manuel, 2026-10-31: „bohrfräsen/stechend … alles möglichkeiten die der
                # benutzer haben muss“): Tauchfräsen statt Räumen, als Weg dieser Frage.
                (
                    "tauchen",
                    tr("ba.frage.eintauchen.tauchen"),
                    tr("ba.frage.eintauchen.tauchen.satz"),
                ),
            ],
            "vorbohren",
            self._eintauchen_waehlen,
            lambda weg: self._weg_zeigen("eintauchen", weg),
            bilder={
                "vorbohren": "weg_vorbohren.svg",
                "helix": "weg_helix.svg",
                "tauchen": "weg_tauchen.svg",
            },
        )
        for weg, kurz in (
            ("vorbohren", tr("ba.frage.eintauchen.vorbohren.kurz")),
            ("helix", tr("ba.frage.eintauchen.helix.kurz")),
            ("tauchen", tr("ba.frage.eintauchen.tauchen.kurz")),
        ):
            self.frage_eintauchen.satz_setzen(weg, self.frage_eintauchen.satz(weg), kurz)
        self.frage_eintauchen.widget.hide()
        # Erst alles schruppen, dann alles schlichten? (Manuel, 2026-10-25: „oder sollen wir alles
        # rausschruppen und dann schlichten“; abends: Bohren, Senken und Gewinde dazwischen.)
        self.frage_reihenfolge = _Frage(
            tr("ba.frage.reihenfolge"),
            [
                ("vorgeschlagen", tr("ba.frage.reihenfolge.vorgeschlagen"), ""),
                ("schruppen", tr("ba.frage.reihenfolge.schruppen"), ""),
            ],
            "vorgeschlagen",
            lambda weg: self._weg_waehlen("reihenfolge", weg),
            None,
        )
        self.frage_reihenfolge.widget.hide()
        ziel[0].addWidget(self.frage_reihenfolge.widget)
        ziel[0].addWidget(self.frage_eintauchen.widget)
        ziel[0].addWidget(self.frage_waende.widget)
        ziel[0].addWidget(self.frage_schraege.widget)
        ziel[0].addWidget(self.frage_rinne.widget)
        ziel[0].addWidget(self.frage_nut.widget)
        # Je Strategie ein Haken mit ihrem Ergebnis – was zur Wahl passt oben, darunter
        # eingeklappt, was (noch) nicht passt (_bloecke_ordnen).
        strategien = QtGui.QWidget()
        self._block_aufbau = QtGui.QVBoxLayout(strategien)
        self._block_aufbau.setContentsMargins(0, 0, 0, 0)
        self._block_anfang = 0
        ziel[0].addWidget(strategien)
        for strategie in STRATEGIEN:
            block = _Block(self, strategie())
            self.bloecke.append(block)
            self._block_aufbau.addWidget(block.widget)
        # Was nicht passt, steht eingeklappt unter einer Zeile mit seiner Zahl; ein Klick zeigt je
        # Strategie, was man dafür im 3D anklicken muss.
        self.passt_nicht = QtGui.QWidget()
        kopf_aufbau = QtGui.QHBoxLayout(self.passt_nicht)
        kopf_aufbau.setContentsMargins(0, 0, 0, 0)
        self.passt_nicht_knopf = _klappknopf("", tr("ba.passt_nicht.tooltip"))
        kopf_aufbau.addWidget(self.passt_nicht_knopf)
        self.passt_nicht_kurz = _grau(tr("ba.passt_nicht.zu"))
        kopf_aufbau.addWidget(self.passt_nicht_kurz, 1)
        self.passt_nicht.hide()
        self._block_aufbau.addWidget(self.passt_nicht)
        self._reihe = [b.widget for b in self.bloecke] + [self.passt_nicht]
        self.passt_nicht_knopf.toggled.connect(self._passt_nicht_aufklappen)

        # --- Schritt 3: die Einstellungen der angehakten Strategien ---
        ziel[0] = self.seiten[2].layout()
        self.nichts_angehakt = grautext(tr("ba.einstellungen.leer"))
        for block in self.bloecke:
            ziel[0].addWidget(block.einstellungen)
            block.zustand_zeigen()
        ziel[0] = aufbau
        for seite in self.seiten:
            seite.layout().addStretch()

        # Unter allen Schritten: rot, welche gewählte Fläche am Ende keine genaue Bahn hätte
        # (Grundsatz 0; Manuel, 2026-10-03: „das Teil sollte danach schon so ausschauen, wie's
        # ausschauen soll“), rot, was nicht geht, und „Zurück“ / „Weiter“.
        self.unfertig = QtGui.QLabel()
        self.unfertig.setWordWrap(True)
        self.unfertig.setStyleSheet(f"color: {ROT};")
        self.unfertig.hide()
        aufbau.addWidget(self.unfertig)
        # Darunter, was die Fläche doch fertig macht, als Knopf (_senken_angebot).
        self.unfertig_angebot = QtGui.QWidget()
        reihe = QtGui.QHBoxLayout(self.unfertig_angebot)
        reihe.setContentsMargins(0, 0, 0, 0)
        self.unfertig_satz = QtGui.QLabel()
        self.unfertig_satz.setWordWrap(True)
        reihe.addWidget(self.unfertig_satz, 1)
        self.unfertig_knopf = knopf("", "", self._unfertig_angebot_nehmen)
        reihe.addWidget(self.unfertig_knopf)
        self.unfertig_angebot.hide()
        aufbau.addWidget(self.unfertig_angebot)
        self._unfertig_aktion = None
        self.hinweis = QtGui.QLabel()
        self.hinweis.setWordWrap(True)
        self.hinweis.setStyleSheet(f"color: {ROT};")
        aufbau.addWidget(self.hinweis)
        zeile = QtGui.QWidget()
        knoepfe = QtGui.QHBoxLayout(zeile)
        knoepfe.setContentsMargins(0, 0, 0, 0)
        self.knopf_zurueck = knopf(tr("ba.zurueck"), tr("ba.zurueck.tooltip"), self.zurueck)
        knoepfe.addWidget(self.knopf_zurueck)
        knoepfe.addStretch()
        self.knopf_weiter = knopf(tr("ba.weiter"), tr("ba.weiter.tooltip"), self.weiter)
        self.knopf_weiter.setStyleSheet(primaer_knopf_stil())
        knoepfe.addWidget(self.knopf_weiter)
        # Dasselbe wie „OK“ der Aufgabe: „Anlegen“, beim Ändern „Übernehmen“.
        self.knopf_fertig = knopf(tr("va.anlegen"), tr("ba.anlegen.tooltip"), self.accept)
        self.knopf_fertig.setStyleSheet(primaer_knopf_stil())
        self.knopf_fertig.hide()
        from . import gui_rechnet

        self.rad_unten = gui_rechnet.Rad()  # dreht, solange gerechnet wird
        knoepfe.addWidget(self.rad_unten)
        knoepfe.addWidget(self.knopf_fertig)
        aufbau.addWidget(zeile)
        self._seite = 0
        # Die Beschriftungen aller Blöcke gleich breit: die Felder stehen untereinander.
        reihen = [oben, koerper, rohteil, nullpunkt, werkstoff] + [b.reihen for b in self.bloecke]
        breite = max(r.breite_beschriftung() for r in reihen)
        for r in reihen:
            r.raster.setColumnMinimumWidth(0, breite)
        aufbau.addStretch()
        for feld in form.findChildren(QtGui.QComboBox):
            feld.setSizeAdjustPolicy(QtGui.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            feld.setMinimumContentsLength(10)
        ruhiges_mausrad(form)
        return form

    # --- Die Schritte -----------------------------------------------------------------------

    def seite(self):
        """Der gezeigte Schritt: 0 Aufspannung, 1 was soll weg, 2 Einstellungen."""
        return self._seite

    def seite_zeigen(self, nummer):
        """Zeigt den Schritt `nummer` (0–2): seine Seite, oben „Schritt 2 von 3 – …“, darunter
        die passende Anleitung; „Zurück“ und „Weiter“, wo es sie gibt – weiter erst mit Job."""
        self._seite = max(0, min(int(nummer), len(self.seiten) - 1))
        for i, seite in enumerate(self.seiten):
            seite.setVisible(i == self._seite)
        namen = (
            tr("ba.schritt.aufspannung"),
            tr("ba.schritt.was"),
            tr("ba.schritt.einstellungen"),
        )
        self.schritt_text.setText(
            tr(
                "ba.schritt",
                nummer=self._seite + 1,
                anzahl=len(self.seiten),
                name=namen[self._seite],
            )
        )
        if self.zu_aendern is not None:
            # Beim Ändern gibt es keine drei Schritte – der Titel nennt die Operation.
            titel = tr("ba.aendern.titel", name=self.zu_aendern.Label)
            if self._seite < len(self.seiten) - 1:
                titel += " – " + namen[self._seite]
            self.schritt_text.setText(titel)
        if self.zu_aendern is None:
            if self._job_dazu:
                erste = tr("ba.anleitung.dazu")  # die Zeile darunter sagt, welcher Job
            else:
                erste = tr("ba.anleitung") if self.job is None else tr("ba.anleitung.job")
            anleitungen = (
                erste,
                tr("ba.anleitung.was"),
                tr("ba.anleitung.einstellungen"),
            )
            self.anleitung.setText(anleitungen[self._seite])
        self._rohteil_kurz_zeigen()
        letzte = self._seite == len(self.seiten) - 1
        self.knopf_zurueck.setVisible(self._seite > 0)
        self.knopf_weiter.setVisible(not letzte)
        self.knopf_weiter.setEnabled(self.job is not None and not self.nur_vierachs())
        # Im letzten Schritt steht „Anlegen“ dort, wo vorher „Weiter“ stand (Manuel,
        # 2026-10-02: „als Mensch erwartet man dann den Button unten, wo der Weiter-Button war“).
        self.knopf_fertig.setVisible(letzte)
        self._knoepfe_beschriften()
        self.nichts_angehakt.setVisible(not self.aktive_bloecke())

    def weiter(self):
        if self.job is not None and not self.nur_vierachs():
            self.seite_zeigen(self._seite + 1)

    def zurueck(self):
        self.seite_zeigen(self._seite - 1)

    # --- Schnittstelle zu FreeCAD ---------------------------------------------------------

    def getStandardButtons(self):
        return QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel

    def modifyStandardButtons(self, knoepfe):
        self._knoepfe = knoepfe
        knopfleiste_beschriften(knoepfe)
        with contextlib.suppress(Exception):  # links neben den Knöpfen: das Rad (gui_rechnet)
            knoepfe.layout().insertWidget(0, self._rechnet.rad())
        oben = knoepfe.button(QtGui.QDialogButtonBox.Ok)
        if oben is not None:
            # Gedrückt kommt vor FreeCADs accept(): So weiß accept(), dass es der Knopf oben war.
            oben.pressed.connect(self._oben_gedrueckt)
        self._knoepfe_beschriften()

    def _oben_gedrueckt(self):
        self._oben_weiter = self.zu_aendern is None and self._vor_anlegen()

    def _vor_anlegen(self):
        """Steht der Knopf oben noch für „Weiter“? Hier vor dem letzten Schritt; die Beta
        (gui_bearbeitung_beta) legt schon ab dem Schruppen an."""
        return getattr(self, "_seite", 0) < len(getattr(self, "seiten", ())) - 1

    def knopf_anlegen(self):
        if self._knoepfe is None:
            return None
        return self._knoepfe.button(QtGui.QDialogButtonBox.Ok)

    def _knoepfe_beschriften(self):
        aendern = self.zu_aendern is not None
        geht = self.job is not None and self._kann_anlegen()
        anzeige = getattr(self, "_rechnet", None)
        if anzeige is not None and anzeige.an:
            geht = False  # solange gerechnet wird (gui_rechnet; Manuel, 2026-10-12)
        unten = getattr(self, "knopf_fertig", None)
        # Vor dem letzten Schritt heißt der Knopf oben „Weiter“ und blättert weiter, wie der unten
        # rechts (Manuel, 2026-10-16: „anklickbar obwohl noch zwei weitere auswahl felder kommen
        # vll sollte man das als "weiter" button deklarieren exakt wie den unten rechts“).
        vorher = not aendern and self._vor_anlegen()
        for knopf_ in (self.knopf_anlegen(), unten):
            if knopf_ is None:
                continue
            if aendern:
                knopf_.setText(tr("va.uebernehmen"))
                knopf_.setToolTip(tr("ba.uebernehmen.tooltip"))
            elif vorher and knopf_ is not unten:
                knopf_.setText(tr("ba.weiter"))
                knopf_.setToolTip(tr("ba.weiter.tooltip"))
                knopf_.setEnabled(self.job is not None and not self.nur_vierachs())
                continue
            elif self._folge_ohne_operation():
                if _FOLGE:
                    knopf_.setText(tr("ba.folge.naechste"))
                    knopf_.setToolTip(tr("ba.folge.naechste.tooltip"))
                else:
                    knopf_.setText(tr("ba.folge.fertig"))
                    knopf_.setToolTip(tr("ba.folge.fertig.tooltip"))
            else:
                knopf_.setText(tr("va.anlegen"))
                knopf_.setToolTip(tr("ba.anlegen.tooltip"))
            knopf_.setEnabled(geht)

    def aktive_bloecke(self):
        return [b for b in self.bloecke if b.aktiv()]

    def _kann_anlegen(self):
        aktive = self.aktive_bloecke()
        if self.hinweis.text():
            return False
        if not aktive:
            # Nur schräge Flächen gewählt: „Anlegen“ legt die Ebene bzw. Aufspannung dafür an.
            if self._folge_ohne_operation():
                return True
            return self.job is not None and self._nur_geschwenkt(vr.modell(self.job).Shape)
        return all(b.kann_anlegen() for b in aktive)

    def _folge_ohne_operation(self):
        """Eine Ebene der Kette (_ebenen_der_aufspannung), in der nichts angehakt ist – oft haben
        die Ebenen davor alles genommen: Der Knopf geht weiter zur nächsten, die Ebene bleibt ohne
        Operation. Sonst bliebe nur „Abbrechen“, und das beendet die Kette (am Geist an der
        5-Achs-Fräse Ebene 6 von 7)."""
        return (
            self.zu_aendern is None
            and bool(getattr(self, "_folge", None))
            and self.job is not None
            and not self.aktive_bloecke()
        )

    def accept(self):
        _FOLGE_FENSTER["klasse"] = type(self)
        if getattr(self, "_oben_weiter", False):
            # Der Knopf oben vor dem letzten Schritt: „Weiter“ (_knoepfe_beschriften).
            self._oben_weiter = False
            self.weiter()
            return False
        if self.job is None:
            return self.reject()
        if self.nur_vierachs():
            QtGui.QMessageBox.information(
                self.form, tr("ba.titel"), _drehmaschine_text(self.maschine())
            )
            return False
        if self._rohteil_uhr.isActive():
            self._rohteil_uhr.stop()
            self._rohteil_anwenden()
        if self._nullpunkt_uhr.isActive():
            self._nullpunkt_uhr.stop()
            self._nullpunkt_anwenden()
        magazin = self.magazin()  # die gewählte Beladung (nur wenn nicht die geltende)
        mg.merken(self.job, None if magazin is None or magazin.gilt else magazin)
        # Rechnet die Vorschau noch (im Takt, oder gleich nach einer Eingabe): erst ganz fertig –
        # der Wettbewerb am Ende setzt noch Haken.
        anzulegen = self._nur_diese_anlegen
        if self.vorschau_laeuft() or any(
            b.vorschau is None for b in anzulegen(self.aktive_bloecke())
        ):
            self._vorschau_rechnen()
        if not self._kann_anlegen() or any(
            b.vorschau is None for b in anzulegen(self.aktive_bloecke())
        ):
            return False  # der Grund steht rot im Fenster
        if self.zu_aendern is not None:
            if not self._aendern():
                return False
        else:
            # Job und Rohteil: ein Schritt Rückgängig. Die Operationen kommen in einem eigenen –
            # in einen gemeinsamen lässt FreeCAD es nicht (_im_befehl).
            if self._job_offen:
                self.doc.commitTransaction()
                self._job_offen = False
                self._job_fest = True
            if not self._anlegen():
                self.doc.openTransaction(tr("ba.titel"))  # für weitere Eingaben
                self._job_offen = True
                return False
        folge = self._folge_vorbereiten() if self.zu_aendern is None else None
        self._vor_dem_schliessen()
        for block in self.aktive_bloecke():
            block.merken()
        if not self._aufspannung_fest():
            nullpunkt_vorgeben(self.nullpunkt())
        dialog_schliessen(self.doc)
        with uhren.still():  # Qt baut das Fenster noch ab
            self.doc.recompute()
        if folge is not None:
            uhren.gleich(folge)
        elif self._folge:
            uhren.gleich(_folge_weiter)
        return True

    def _folge_vorbereiten(self):
        """Was nach „Anlegen“ angelegt wird – eine Funktion ohne Argumente oder None: an einer
        5-Achs-Maschine die Ebenen der weiteren Richtungen aus „Alles aus dieser Aufspannung“
        und der gewählten schrägen Flächen (_ebenen_der_aufspannung); an einer 3-Achs-Fräse die
        gekippten Aufspannungen der schrägen Flächen (_gekippt_anlegen)."""
        grundjob = rw.grundjob_von(self.job)
        schraege = self._schraege_richtungen(vr.modell(self.job).Shape)
        if not self._fuenfachs():
            return (lambda: _gekippt_anlegen(grundjob, schraege)) if schraege else None
        z = self._zugang
        weitere = [r for r in z.richtungen if r.achse[2] <= 1 - 1e-6] if z is not None else []
        for r in schraege:
            gleich = next(
                (
                    w
                    for w in weitere
                    if (FreeCAD.Vector(*w.achse) - FreeCAD.Vector(*r.achse)).Length < zg.GLEICH
                ),
                None,
            )
            if gleich is None:
                weitere.append(r)
            else:
                gleich.flaechen = sorted(
                    set(gleich.flaechen) | set(r.flaechen), key=lambda n: int(n[4:])
                )
        if not weitere:
            return None
        werkzeug, einsatz = self.raeumen.fraeser(), self.raeumen.einsatz()
        waagerecht = self._spindel_quer()
        return lambda: _ebenen_der_aufspannung(grundjob, weitere, werkzeug, einsatz, waagerecht)

    def reject(self):
        if self._folge:
            _FOLGE.clear()  # „Abbrechen“ hört mit der Kette auf – die Ebenen bleiben
        self._vor_dem_schliessen()
        if self._aufspannung_vorher:
            from .gui_schwenken import zeige_wieder

            zeige_wieder(self._aufspannung_vorher)
            self._aufspannung_vorher = []
        if self._job_offen:
            self._sichtbarkeit_zurueck()
            self.doc.abortTransaction()
            self._job_offen = False
        if self._job_fest:  # „Anlegen“ ging nicht, der Job liegt schon als Schritt ab
            self._sichtbarkeit_zurueck()
            while len(self.doc.UndoNames) > self._undo_vorher:
                self.doc.undo()
        dialog_schliessen(self.doc)
        with uhren.still():  # Qt baut das Fenster noch ab
            self.doc.recompute()
        return True

    def _verschwunden(self):
        """Das Fenster ist weg, ohne dass es geschlossen wurde: aufräumen wie beim Schließen."""
        if not self.geschlossen:
            with contextlib.suppress(Exception):
                self._vor_dem_schliessen()
            self.geschlossen = True

    def flaeche_hervorheben(self, name):
        """Lässt eine Fläche oder Kante („Face27“, „Edge3“) im Teil aufleuchten – wie unter der
        Maus (Vorauswahl), ohne sie zu wählen; „“ nimmt es weg. An dem Körper, der zu sehen ist
        (meist der Klon im Job)."""
        try:
            auswahl = FreeCADGui.Selection
            name = str(name or "")
            if not name or self.job is None or self._ist_stl():
                # „clearPreselection“ heißt es im Wochen-Build; ältere kennen „removePreselection“.
                weg = getattr(auswahl, "clearPreselection", None) or getattr(
                    auswahl, "removePreselection", None
                )
                if weg is not None:
                    weg()
                return
            klon = vr.modell(self.job)
            teil = vr.original(klon)
            ansicht = getattr(klon, "ViewObject", None)
            sichtbar = ansicht is not None and ansicht.Visibility
            auswahl.setPreselection(klon if sichtbar or teil is None else teil, name)
        except Exception as fehler:  # noqa: BLE001 – nur Anzeige
            FreeCAD.Console.PrintLog(f"Fläche hervorheben: {fehler}\n")

    def _vor_dem_schliessen(self):
        BearbeitungPanel.offen = None
        self.geschlossen = True
        self._knoepfe = None  # sonst stürzt FreeCAD später ab (gui_hilfe.dialog_schliessen)
        from . import nebenrechner as nr

        nr.memory_back_soon()
        self.flaeche_hervorheben("")
        if self._bahnvorschau is not None:
            self._bahnvorschau.weg()
        self._rechnet.ende()
        self._vorschau_lauf_beenden()
        self._genau_beenden()
        from .gui_reichweite import job_merken

        job_merken(self.job)  # Prüfen, Bestückung und Programm nehmen ihn ohne Auswahl
        self._vorschau_uhr.stop()
        self._rohteil_uhr.stop()
        self._nullpunkt_uhr.stop()
        self._farben_zurueck()
        if self._beobachter is not None:
            FreeCADGui.Selection.removeObserver(self._beobachter)
            FreeCADGui.Selection.removeSelectionGate()
            self._beobachter = None
        FreeCADGui.Selection.clearSelection()

    # --- Teil, Job, Rohteil ---------------------------------------------------------------

    def angeklickt(self, objekt, unterelement, punkt=None, dokument=None):
        """Eine angeklickte Fläche: ohne Job macht sie ihr Teil zum Teil des Jobs – liegt es in
        einem anderen Dokument (`dokument`, sein Name) oder hinter einem Link dorthin, öffnet sich
        das Fenster dort neu (B-020); mit Job nimmt sie die Fläche dazu oder heraus – wartet „Im
        Bild wählen …“ auf eine Eintauchstelle der Nut, ist der Punkt diese Stelle."""
        if self.geschlossen:
            return
        if self.nut.stelle_waehlt is not None and self.job is not None and punkt is not None:
            FreeCADGui.Selection.clearSelection()
            self.nut.stelle_angeklickt(punkt)
            return
        if self.job is None:
            wo = self.doc
            wahl = gewaehlte_flaeche(wo)
            if wahl is None and dokument and dokument != self.doc.Name:
                wo = FreeCAD.listDocuments().get(dokument)
                wahl = gewaehlte_flaeche(wo) if wo is not None else None
            if wahl is None:
                return
            teil = teil_hinter_link(wahl[0])
            if teil.Document is not self.doc:
                self._im_dokument_neu(teil, wahl[1])
            else:
                self._beginnen(wahl, angeklicktes_teil(wo))
            return
        weg = unterelement.split(".") if unterelement else []
        if weg and weg[-1].startswith("Edge"):
            teil, _flaeche = _entlang(self.doc, self.doc.getObject(objekt), ".".join(weg[:-1]))
            klon = vr.modell(self.job)
            if teil is None or vr.original(teil) is not vr.original(klon):
                return
            FreeCADGui.Selection.clearSelection()
            self.kante_umschalten(weg[-1])
            return
        teil, flaeche = _entlang(self.doc, self.doc.getObject(objekt), unterelement)
        klon = vr.modell(self.job)
        if teil is None or flaeche is None or vr.original(teil) is not vr.original(klon):
            return
        FreeCADGui.Selection.clearSelection()
        if self.knopf_unten_waehlen.isChecked() and not self._aufspannung_fest():
            self.knopf_unten_waehlen.setChecked(False)
            self.unten_waehlen(flaeche)  # „Fläche anklicken …“: die Fläche, die unten liegt
            return
        self.flaeche_umschalten(flaeche)

    # --- Wie das Teil auf dem Tisch liegt -------------------------------------------------

    def unten_waehlen(self, flaeche):
        """Macht die ebene Fläche `flaeche` („Face6“) zur Unterseite: Das Teil im Job dreht sich
        so, dass sie nach unten zeigt, Rohteil und Nullpunkt folgen. None: wie modelliert."""
        if self.job is None or self._aufspannung_fest():
            return
        if flaeche is not None and _aussennormale(self.teil.Shape, flaeche) is None:
            self.hinweis.setText(tr("ba.unten.nicht_eben", name=flaeche))
            return
        self.hinweis.setText("")
        self._unten = flaeche
        self._zugang = None  # eine andere Fläche im Spannmittel – neu fragen
        self._lage_geaendert()

    def x_drehen(self, viertel):
        """Dreht das Teil im Job um Z – X zeigt danach ein Viertel weiter (+1: gegen den
        Uhrzeigersinn, von oben gesehen)."""
        if self.job is None or self._aufspannung_fest():
            return
        self._viertel = (self._viertel + int(viertel)) % 4
        self._lage_geaendert()

    def aufspannung(self):
        """Die Drehung vom Teil, wie es modelliert ist, in den Job: die Unterseite nach −Z, dann
        um Z in Vierteln."""
        drehung = FreeCAD.Rotation()
        if self._unten is not None and self.teil is not None:
            normale = _aussennormale(self.teil.Shape, self._unten)
            if normale is not None:
                drehung = FreeCAD.Rotation(normale, FreeCAD.Vector(0, 0, -1))
        um_z = FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), 90.0 * self._viertel)
        return um_z.multiply(drehung)

    def _lage_geaendert(self):
        self._lage_zeigen()
        self._nullpunkt_setzen(self.job)
        if FreeCADGui.ActiveDocument is not None and FreeCADGui.ActiveDocument.ActiveView:
            FreeCADGui.SendMsgToActiveView("ViewFit")  # gedreht liegt das Teil woanders
        self._flaechen_zeigen()
        self._ziel_gemerkt = None  # gedreht kann der Kasten gleich bleiben, das Teil nicht
        self.vorschau_starten()

    def _lage_zeigen(self):
        """„Face6 liegt unten“ / „wie modelliert“, „um 90° gedreht“ – neben den Knöpfen."""
        if self._unten is None:
            self.unten_text.setText(tr("ba.unten.modell"))
        else:
            self.unten_text.setText(tr("ba.unten.flaeche", name=self._unten))
        self.knopf_unten_modell.setEnabled(self._unten is not None)
        if self._viertel == 0:
            self.x_text.setText(tr("ba.x.modell"))
        else:
            self.x_text.setText(tr("ba.x.gedreht", grad=90 * self._viertel))

    def _beginnen(self, wahl, angeklickt=None):
        """Das angeklickte Teil: Hat es schon einen Job, kommen die neuen Operationen dort
        hinein (job_dazu), sonst entsteht ein neuer (teil_waehlen)."""
        teil, flaeche = wahl
        job = None if self._neu else vorhandener_job(self.doc, teil, angeklickt)
        if job is not None:
            self.job_dazu(job, flaeche)
        else:
            self.teil_waehlen(teil, flaeche)

    def job_dazu(self, job, flaeche=None):
        """Ein weiterer Lauf am Teil (W-012 M2): die neuen Operationen in den Job, den es schon
        hat, hinter die vorhandenen – Maschine, Rohteil, Nullpunkt und Lage bleiben, wie sie
        dort stehen (Schritt 1 grau). „Neuer Job …“ legt stattdessen einen neuen an."""
        if self.job is not None or self.geschlossen:
            return
        self.job = job
        self._job_dazu = True
        self.teil = vr.original(vr.modell(job))
        self.teil_text.setText(self.teil.Label)
        # Hat der Job geschwenkte Ebenen (3+2), nur sein Teil und seine Bahnen im Bild.
        from .gui_schwenken import zeige_job

        self._aufspannung_vorher = zeige_job(job)
        self._aufspannung_zeigen()
        ops = [o for o in js.operationen(job) if getattr(o, "Active", True)]
        if not ops:
            text = tr("ba.dazu.keine", job=job.Label)
        elif len(ops) == 1:
            text = tr("ba.dazu.eine", job=job.Label, name=ops[0].Label)
        else:
            text = tr("ba.dazu.mehrere", job=job.Label, n=len(ops), name=ops[-1].Label)
        if self._folge:
            text = f"{self._folge}\n{text}"
        self.dazu_text.setText(text)
        self.dazu_zeile.setVisible(True)
        form = vr.modell(job).Shape
        self.gewaehlte = self._vorwahl_nehmen(form, flaeche)
        self.kanten = [n for n in self._vorwahl or () if n.startswith("Edge")]
        FreeCADGui.Selection.clearSelection()
        self._bearbeitung_fuellen()
        self._flaechen_zeigen()
        self._auffrischen()
        self.seite_zeigen(self._seite)
        self.vorschau_starten()

    def _vorwahl_nehmen(self, form, flaeche):
        """Die Flächen, die zu Beginn gewählt sind: die einer Ebene aus „Alles aus dieser
        Aufspannung“ – sonst die angeklickte –, soweit eine Strategie sie nimmt."""
        if self._vorwahl and self._ist_stl():
            return s3b.freiformflaechen(form, self._vorwahl)
        if self._vorwahl:
            return [n for n in self._vorwahl if self._nimmt_eine(form, n)]
        return [flaeche] if flaeche and any(b.s.passt(form, flaeche) for b in self.bloecke) else []

    def _nimmt_eine(self, form, name):
        """Nimmt eine Strategie die Fläche einer Richtung aus „Alles aus dieser Aufspannung“? Eine
        ebene, zylindrische oder kegelige nicht über die Freiform-Strategien – die Spitze einer
        Bohrung gehört zu ihr, nicht zum 3D-Schlichten."""
        nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
        if not 0 <= nummer < ft.anzahl(form):
            return False
        flaeche = ft.flaeche(form, nummer)
        analytisch = (
            not self._ist_stl()  # die Dreiecke eines STL sind eben – und doch Freiform
            and flaeche.Surface.__class__.__name__ in ANALYTISCH
            # Eine schräge Ebene, die nach oben offen ist (die Flanke einer V-Nut), gehört zu
            # nichts anderem: Sie nehmen 3D-Schruppen und -Schlichten, wenn sonst keiner.
            and not _schraeg_nach_oben(flaeche)
        )
        return any(
            b.s.passt(form, name)
            for b in self.bloecke
            if not (analytisch and b.s.kennung in FREIFORM_STRATEGIEN)
        )

    def _im_dokument_neu(self, teil, flaeche):
        """Das Teil liegt in einem anderen Dokument als das Fenster: Es schließt und öffnet sich
        dort neu, mit Teil und Fläche (ein Aufgabenfenster gehört zu seinem Dokument)."""
        dokument, neu = teil.Document, self._neu
        self.reject()

        def oeffnen():
            _aktivieren(dokument)
            FreeCADGui.Control.showDialog(BearbeitungPanel(dokument, (teil, flaeche), neu=neu))

        QtCore.QTimer.singleShot(0, oeffnen)

    def neuer_job(self):
        """„Neuer Job …“: statt in den vorhandenen Job einen neuen anlegen – eine zweite
        Aufspannung. Dieses Fenster schließt, ein neues öffnet sich mit Teil und Flächen."""
        if not self._job_dazu or self.teil is None:
            return
        dokument, teil = self.doc, self.teil
        flaeche = self.gewaehlte[0] if self.gewaehlte else None
        self.reject()

        fenster = self._neues_fenster(dokument, (teil, flaeche))

        def oeffnen():
            FreeCADGui.Control.showDialog(fenster())

        QtCore.QTimer.singleShot(0, oeffnen)

    def _neues_fenster(self, dokument, wahl):
        """Was „Neuer Job …“ öffnet – die Beta (gui_bearbeitung_beta) öffnet sich selbst."""
        return lambda: BearbeitungPanel(dokument, wahl, neu=True)

    def _aufspannung_fest(self):
        """Stehen Maschine, Rohteil, Nullpunkt und Lage im Job schon fest – beim Ändern einer
        Operation und bei einem weiteren Lauf am selben Job (W-012 M2)?"""
        return self.zu_aendern is not None or self._job_dazu

    def teil_waehlen(self, teil, flaeche=None):
        """Das Teil für den Job – der Job mit dem Rohteil entsteht sofort (eine Transaktion,
        bis „Anlegen“ oder „Abbrechen“). `flaeche`: die angeklickte Fläche („Face6“) – ist sie
        eben nach oben oder eine Wand, ist sie gewählt, sonst die Oberseite."""
        if self.job is not None or teil is None or self.geschlossen:
            return
        self.teil = teil
        self.teil_text.setText(teil.Label)
        if self.wahl_rohteil.count():
            self._rohteil_liste_fuellen()  # das Teil selbst ist kein Rohteil
        try:
            self.job = _im_befehl(self._neuer_job)
        except Exception as fehler:  # CAM meldet vieles nur als Ausnahme
            FreeCAD.Console.PrintError(f"Bearbeitung: {fehler}\n{traceback.format_exc()}")
            kaputt = _fehler_im_modell(teil)
            if kaputt is not None:
                # Statt CAMs „length of box too small“ (Manuels Stifthalter in 1.1.4: die Drehung
                # fand ihre Skizzenfläche nicht – das Modell rechnete beim Anlegen nicht).
                text = tr("ba.fehler.modell", teil=teil.Label, objekt=kaputt[0], fehler=kaputt[1])
            else:
                text = tr("ba.fehler.anlegen", fehler=str(fehler))
            self.hinweis.setText(text)
            self.teil = None
            return
        self._job_offen = True
        self._job_zeigen()
        self._maschine_gewaehlt()  # der neue Job bekommt die gewählte Maschine
        if self.nullpunkt() is not None or self._nullpunkt_versatz().Length > 0:
            self._nullpunkt_setzen(self.job)
        form = vr.modell(self.job).Shape
        self.gewaehlte = self._vorwahl_nehmen(form, flaeche)
        self.kanten = [n for n in self._vorwahl or () if n.startswith("Edge")]
        FreeCADGui.Selection.clearSelection()
        self._bearbeitung_fuellen()
        self._flaechen_zeigen()
        self._auffrischen()
        self.seite_zeigen(self._seite)  # mit dem Job geht „Weiter“
        self.vorschau_starten()

    def _neuer_job(self):
        """Legt den Job an und öffnet dafür die Transaktion des Assistenten – nur in
        _im_befehl (wie gui_vierachs._neuer_job)."""
        import Path.Main.Job as PathJob

        self.doc.openTransaction(tr("ba.titel"))
        FreeCAD.setActiveDocument(self.doc.Name)
        job = PathJob.Create("Job", [self.teil])
        job.Label = tr("ba.job", teil=self.teil.Label)
        self._rohteil_setzen(job)
        self._rohteil_zeigen(job)
        spannung.setze(job, self._gespannt())
        self.doc.recompute()
        if _globale_transaktionen():
            FreeCAD.setActiveTransaction(tr("ba.titel"), True)
        return job

    # --- Maschine (W-011 S2) ------------------------------------------------------------------

    def _maschinen_fuellen(self, auswahl=None):
        """Die Maschinen aus der Liste („Maschinen …“) in die Wahl. Vorgewählt `auswahl` (eine
        Datei; "" heißt keine), ohne die des Jobs, sonst die zuletzt benutzte, sonst die
        erste. Ohne Maschine in der Liste steht „keine“ da – der Assistent rechnet dann mit
        einer 3-Achs-Fräse."""
        msp.aufraeumen()  # verschwundene Dateien aus dem temporären Ordner
        eintraege = msp.laden()
        gewollt = auswahl is not None
        if not gewollt:
            auswahl = rw.gemerkte_maschine(self.job)
        index = next(
            (i for i, e in enumerate(eintraege) if msp.gleiche_datei(e.datei, auswahl)), None
        )
        keine = not eintraege or (index is None and gewollt)
        self._maschinen_fuellt = True
        try:
            self.wahl_maschine.clear()
            if keine:
                self.wahl_maschine.addItem(tr("ba.maschine.keine"), "")
            for eintrag in eintraege:
                art = msp.art_text(eintrag)
                text = (
                    eintrag.name
                    if eintrag.name == art
                    else tr("ba.maschine.eintrag", name=eintrag.name, art=art)
                )
                if not eintrag.vorhanden:
                    text = tr("ba.maschine.fehlt", maschine=text)
                self.wahl_maschine.addItem(text, eintrag.datei)
            if index is not None:
                self.wahl_maschine.setCurrentIndex(index + int(keine))
            else:
                self.wahl_maschine.setCurrentIndex(0)
        finally:
            self._maschinen_fuellt = False
        self._maschine_gewaehlt()

    def _fuenfachs(self):
        """Ist eine 5-Achs-Maschine gewählt (für Anstellen und Flanke)?"""
        try:
            eintrag = self.maschine()
        except AttributeError:  # die Wahl der Maschine gibt es noch nicht
            return False
        return eintrag is not None and eintrag.vorhanden and eintrag.art == msp.FRAESE_5

    def restschlichten_mit(self, kennung, hinterschnitt=True):
        """„Restschlichten mit T… anhaken“: der Block Restschlichten angehakt, mit dem Fräser
        `kennung`, unter dem Rand wie das 3D-Schlichten – mit `hinterschnitt` False von oben (die
        Unterkante, Block._unterkante_rest)."""
        block = self.restschlichten
        kennungen = [w.kennung for w in getattr(block, "_fraeser", [])]
        block.haken.setChecked(True)
        block.von_hand = True
        if kennung in kennungen:
            block.wahl_fraeser.setCurrentIndex(kennungen.index(kennung))
            block.fraeser_von_hand = True
        kasten = block.haken_felder.get("hinterschnitt")
        if kasten is not None and kasten.isEnabled():
            kasten.setChecked(bool(hinterschnitt))
        self.vorschau_starten()

    def _empfehlung_da(self):
        """Eine Empfehlung ist aus ihrem Auftrag gekommen (Block._empfehlung_zeigen) – im
        Assistenten in Schritten zeigt die Übersicht sie auch."""

    def werkzeugaufnahme(self):
        """Die Werkzeugaufnahme der Spindel der gewählten Maschine („SK40“ …; maschine.
        werkzeugaufnahme) aus ihrem offenen Dokument, gemerkt je Maschine; "" ohne (dann SK40)."""
        from . import gui_reichweite
        from . import maschine as m

        eintrag = self.maschine() if hasattr(self, "wahl_maschine") else None
        datei = os.path.abspath(getattr(eintrag, "datei", "") or "") if eintrag else ""
        gemerkt = getattr(self, "_aufnahme_merk", None)
        if gemerkt is not None and gemerkt[0] == datei:
            return gemerkt[1]
        aufnahme = ""
        try:
            for assembly, maschine in gui_reichweite.offene_maschinen():
                if datei and os.path.abspath(assembly.Document.FileName or "") == datei:
                    aufnahme = m.werkzeugaufnahme(maschine)
                    break
        except Exception:  # noqa: BLE001 – ohne Dokumente: SK40
            aufnahme = ""
        self._aufnahme_merk = (datei, aufnahme)
        return aufnahme

    def _spindel_quer(self):
        """Steht an der gewählten 5-Achs-Fräse die Spindel in der Grundstellung quer zu Z – waagerecht
        wie an der GROB G550? Dann kommt auch, was von oben gefräst wird, in eine Ebene: Die
        Maschine schwenkt das Teil zur Spindel, das Programm gibt den Schwenk aus (Manuel,
        2026-10-17: „Automatisch Ebene A−90“, „aber im progromm muss das natürlich dann auch
        ausgegeben werden“). Nicht in einer Ebene – die ist schon geschwenkt."""
        from . import schwenken as sw

        if self.job is None or self.zu_aendern is not None or sw.ist_ebene(self.job):
            return False
        if not self._fuenfachs() or self._ist_stl():
            return False  # ein Teil aus einem STL: je Dreieck eine Fläche – bleibt im Grundjob
        eintrag = self.maschine()
        if eintrag.spindel_quer is None:
            eintrag = _spindel_nachrechnen(eintrag)
        return bool(eintrag.spindel_quer)

    def maschine(self):
        """Der Eintrag der gewählten Maschine (maschinenspeicher.Eintrag) – oder None."""
        datei = self.wahl_maschine.currentData() or ""
        return msp.finde(msp.laden(), datei) if datei else None

    def magazin(self):
        """Das gewählte Magazin der gewählten Maschine („Magazin“; sonst das am Job gemerkte,
        sonst das, das gilt – W-002 Stufe H2) – None ohne."""
        wahl = getattr(self, "wahl_maschine", None)  # die Wahl der Maschine gibt es noch nicht
        datei = (wahl.currentData() or "") if wahl is not None else ""
        if not datei or self.bibliothek is None:
            return None
        return mg.des_jobs(None, self.bibliothek, datei, kennung=self._magazin_kennung())

    def _magazin_kennung(self):
        wahl = getattr(self, "wahl_magazin", None)
        kennung = (wahl.currentData() or "") if wahl is not None and wahl.count() else ""
        return kennung or (mg.gewaehlt(self.job) if self.job is not None else "")

    def _magazine_fuellen(self):
        """Die Liste „Magazin“: die Magazine der gewählten Maschine, das geltende zuerst –
        vorgewählt das bisher gewählte, sonst das am Job gemerkte, sonst das geltende; die Zeile
        versteckt ohne Magazin, grau mit nur einem."""
        wahl = getattr(self, "wahl_magazin", None)
        if wahl is None:
            return
        vorher = (wahl.currentData() if wahl.count() else None) or (
            mg.gewaehlt(self.job) if self.job is not None else ""
        )
        maschine = getattr(self, "wahl_maschine", None)
        datei = (maschine.currentData() or "") if maschine is not None else ""
        bibliothek = self.bibliothek if self.bibliothek is not None else mg.bibliothek_laden()
        magazine = bibliothek.magazine_der_maschine(datei) if bibliothek and datei else []
        self._magazine_fuellt = True
        try:
            wahl.clear()
            for magazin in magazine:
                text = tr(
                    "mg.wahl.eintrag",
                    name=magazin.name or tr("mg.ohne_name"),
                    anzahl=len(magazin.eintraege),
                )
                if magazin.gilt:
                    text += " – " + tr("mg.wahl.gilt")
                wahl.addItem(text, magazin.kennung)
            if magazine:
                wahl.setCurrentIndex(max(0, wahl.findData(vorher)))
        finally:
            self._magazine_fuellt = False
        wahl.setEnabled(len(magazine) > 1)
        zeile = getattr(self, "magazin_zeile", None)
        for teil in zeile if isinstance(zeile, (list, tuple)) else (wahl,):
            teil.setVisible(bool(magazine))

    def _magazin_gewaehlt(self):
        """Eine andere Beladung: am Job gemerkt (nur, wenn es nicht die geltende ist), die
        Fräserlisten neu – ihre Plätze."""
        magazin = self.magazin()
        if self.job is not None:  # die Beladung gilt für den Job – auch für einen fertigen
            mg.merken(self.job, None if magazin is None or magazin.gilt else magazin)
        for block in getattr(self, "bloecke", ()):
            if self.bibliothek is not None:
                block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        if self.job is not None and self.gewaehlte:
            self.vorschau_starten()

    def von_vorn_moeglich(self, werkzeug):
        """Kommt `werkzeug` in die Fräserlisten? (von_vorn_moeglich: an der Stange nur axial)"""
        return von_vorn_moeglich(self.job, self.bibliothek, werkzeug)

    def _maschine_gewaehlt(self):
        """Die Wahl gilt: am Job gemerkt (und als zuletzt benutzt), der Satz darunter, die
        graue Zeile in Schritt 2."""
        if getattr(self, "_maschinen_fuellt", False):
            return
        eintrag = self.maschine()
        stange = eintrag is not None and eintrag.vorhanden and eintrag.art in STANGE_ARTEN
        if eintrag is None:
            self.maschine_hinweis.setText(tr("ba.maschine.leer"))
            self.maschine_hinweis.setStyleSheet(f"color: {GRAU_TEXT};")
        elif not eintrag.vorhanden:
            self.maschine_hinweis.setText(tr("ba.maschine.nicht_gefunden"))
            self.maschine_hinweis.setStyleSheet(f"color: {ROT};")
        elif eintrag.art == msp.DREHMASCHINE and self.job is not None and stangen_job(self.job):
            # Von vorn an der Stange der Drehmaschine mit Y oder C (W-025): der 4-Achs-Assistent hat
            # sie eingerichtet, hier kommen die Flächen der Stirnseite dran.
            self.maschine_hinweis.setText(tr("ba.maschine.drehmaschine_stirn"))
            self.maschine_hinweis.setStyleSheet(f"color: {GRAU_TEXT};")
        elif eintrag.art == msp.DREHMASCHINE:
            self.maschine_hinweis.setText(_drehmaschine_text(eintrag, kurz=True))
            self.maschine_hinweis.setStyleSheet(f"color: {ROT};")
        elif stange:
            self.maschine_hinweis.setText(tr("ba.maschine.rundachse"))
            self.maschine_hinweis.setStyleSheet(f"color: {GRAU_TEXT};")
        else:
            self.maschine_hinweis.setText("")
        self.maschine_hinweis.setVisible(bool(self.maschine_hinweis.text()))
        self.maschine_knoepfe.setVisible(eintrag is not None and not eintrag.vorhanden)
        self.knopf_vierachs.setVisible(stange and not self._aufspannung_fest())
        if hasattr(self, "knopf_weiter"):
            self.seite_zeigen(self._seite)  # „Weiter“ geht auf der Drehmaschine nicht
        if eintrag is not None and self.job is not None and not self._aufspannung_fest():
            rw.merke_maschine(self.job, eintrag.datei)
        self._magazine_fuellen()
        for block in getattr(self, "bloecke", ()):
            block.haken_pruefen()  # Anstellen geht nur an einer 5-Achs-Maschine
            if self.bibliothek is not None:  # das Magazin der Maschine (W-002 Stufe H2)
                block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        if hasattr(self, "flanke") and self.job is not None and self.gewaehlte:
            self._flaechen_zeigen()  # die Flanke auch
            self.vorschau_starten()
        self._rohteil_kurz_zeigen()

    def nur_vierachs(self):
        """Ob die gewählte Maschine eine Drehmaschine ist: Dann ist das Rohteil eine Stange, und
        nur der 4-Achs-Assistent passt – „Weiter“ und „Anlegen“ gehen hier nicht."""
        eintrag = self.maschine() if hasattr(self, "wahl_maschine") else None
        return (
            eintrag is not None
            and eintrag.vorhanden
            and eintrag.art == msp.DREHMASCHINE
            and not self._aufspannung_fest()
        )

    def zum_vierachs(self):
        """Drehmaschine oder 4-Achs-Fräse: Dieser Assistent schließt (der Job geht zurück), der
        4-Achs-Assistent öffnet sich mit dem Teil, der angeklickten Fläche und der Maschine –
        ihre Datei ist dann offen, er wählt sie vor."""
        from . import gui_reichweite, gui_vierachs

        eintrag = self.maschine()
        if eintrag is None or not eintrag.vorhanden:
            return
        doc = self.doc
        wahl = self._wahl_anfang or ((self.teil, None) if self.teil is not None else None)
        self.reject()
        try:
            maschine = gui_reichweite.oeffne_datei(eintrag.datei)
        except Exception as fehler:  # nicht mehr lesbar: ohne Maschine weiter
            QtGui.QMessageBox.warning(
                FreeCADGui.getMainWindow(),
                tr("ba.titel"),
                tr("ms.datei_fehler", datei=eintrag.datei, fehler=fehler),
            )
            maschine = None
        gui_reichweite.zeige_dokument(doc)
        FreeCAD.setActiveDocument(doc.Name)
        QtCore.QTimer.singleShot(
            0,
            lambda: FreeCADGui.Control.showDialog(
                gui_vierachs.VierachsPanel(doc, wahl, maschine=maschine)
            ),
        )

    def maschine_suchen(self):
        """„Suchen …“: die Datei der gewählten Maschine liegt nicht mehr dort – die neue wählen,
        der Eintrag zieht mit (wie in „Maschinen …“)."""
        from . import gui_maschinen

        eintrag = self.maschine()
        if eintrag is None:
            return
        datei = gui_maschinen.datei_waehlen(self.form, os.path.dirname(eintrag.datei))
        if not datei:
            return
        try:
            gefunden = gui_maschinen.einlesen(datei)
        except Exception as fehler:  # keine FreeCAD-Datei, kaputt: sagen statt still scheitern
            QtGui.QMessageBox.warning(
                self.form, tr("ba.titel"), tr("ms.datei_fehler", datei=datei, fehler=fehler)
            )
            return
        if gefunden and not msp.gleiche_datei(datei, eintrag.datei):
            msp.entfernen(eintrag.datei)
        self._maschinen_fuellen(gefunden[0].datei if gefunden else eintrag.datei)

    def maschine_entfernen(self):
        """„Aus der Liste nehmen“: der Eintrag ohne Datei verschwindet; eine Datei bleibt."""
        eintrag = self.maschine()
        if eintrag is None:
            return
        msp.entfernen(eintrag.datei)
        self._maschinen_fuellen("")

    def maschinen_oeffnen(self):
        """„Maschinen …“: die Liste zum Hinzufügen und Bauen; danach ist die Wahl neu gefüllt."""
        from . import gui_maschinen

        dialog = gui_maschinen.oeffne()
        dialog.finished.connect(
            lambda _ergebnis: (
                self._maschinen_fuellen(self.wahl_maschine.currentData() or None)
                if not self.geschlossen
                else None
            )
        )

    def _rohteil_liste_fuellen(self):
        """Die Körper, die das Rohteil sein können – der gewählte bleibt, wenn es ihn noch gibt."""
        vorher_name = self.wahl_rohteil.currentData()
        vorher, self._fuellt = self._fuellt, True
        try:
            self.wahl_rohteil.clear()
            for koerper in rohteil_kandidaten(self.doc, self.teil):
                self.wahl_rohteil.addItem(koerper.Label, koerper.Name)
            index = self.wahl_rohteil.findData(vorher_name) if vorher_name else -1
            self.wahl_rohteil.setCurrentIndex(max(index, 0))
        finally:
            self._fuellt = vorher

    def _rohteil_art_geaendert(self):
        """Quader oder Körper aus dem Dokument: die Felder dazu, die Liste der Körper."""
        teil = self.knopf_rohteil_teil.isChecked()
        masse = self.knopf_rohteil_masse.isChecked()
        if teil and self.wahl_rohteil.count() == 0:
            self._rohteil_liste_fuellen()
        if teil and self.wahl_rohteil.count() == 0:
            self.knopf_rohteil_teil.blockSignals(True)
            self.knopf_rohteil_quader.setChecked(True)
            self.knopf_rohteil_teil.blockSignals(False)
            self.rohteil_erklaerung.setText(tr("ba.rohteil.keine_teile"))
            return
        stange = self.job is not None and stangen_job(self.job)
        if stange:
            # Der Stangen-Job der Drehmaschine (W-025): die Stange hat der 4-Achs-Assistent
            # eingerichtet – hier nur gesagt, nicht zu ändern.
            self.rohteil_erklaerung.setText(
                tr("ba.rohteil.stange.text", durchmesser=self._stangen_text())
            )
        elif teil:
            self.rohteil_erklaerung.setText(tr("ba.rohteil.teil.text"))
        elif self.knopf_rohteil_zylinder.isChecked():
            self.rohteil_erklaerung.setText(tr("ba.rohteil.zylinder.text"))
        elif masse:
            self.rohteil_erklaerung.setText(tr("ba.rohteil.masse.text"))
        else:
            self.rohteil_erklaerung.setText(tr("ba.rohteil.text"))
        self.rohteil_koerper.setVisible(teil and not stange)
        self.rohteilfelder.setVisible(not teil and not masse and not stange)
        self.rohteilmasse.setVisible(masse and not stange)
        if not masse:
            self.rohteil_warnung.setVisible(False)
        if masse and not self._fuellt:
            self._masse_vorschlag_zeigen()
            # Der Vorschlag dazu: der Nullpunkt Mitte oben (Manuel: „gut das sind die masse und
            # nullpunkt ist mittig oben“) – nur, solange er „wie im Modell“ steht.
            if not self.wahl_nullpunkt.currentData():
                mitte_oben = next(
                    (
                        n
                        for n, (_t, lage) in enumerate(self._nullpunkte, start=1)
                        if lage == (0, 0, 1)
                    ),
                    0,
                )
                self.wahl_nullpunkt.setCurrentIndex(self.wahl_nullpunkt.findData(mitte_oben))
        self._rohteil_geaendert()

    def _stangen_text(self):
        """„Ø 70 mm“ – die Stange des Jobs (Stock mit Radius)."""
        radius = float(getattr(getattr(self.job, "Stock", None), "Radius", 0.0) or 0.0)
        mm = einheiten.einheit(einheiten.LAENGE)
        return f"Ø {groesse_zeigen(2 * radius, einheiten.LAENGE) or '0'} {mm}"

    def rohteil_koerper_gewaehlt(self):
        """Der Körper aus dem Dokument, der das Rohteil ist – None beim Quader mit Aufmaß."""
        if not self.knopf_rohteil_teil.isChecked():
            return None
        name = self.wahl_rohteil.currentData()
        return self.doc.getObject(name) if name else None

    def _rohteil_original_zeigen(self, koerper):
        """Wie beim Teil: Ist ein Körper das Rohteil, zeigt der Job seinen Klon, das Original
        verschwindet – ein anderer Körper oder der Quader holt das vorige zurück."""
        if self._rohteil_sichtbar_vorher is not None:
            vorher, sichtbar = self._rohteil_sichtbar_vorher
            if vorher is koerper:
                return
            self._rohteil_sichtbar_vorher = None
            with contextlib.suppress(ReferenceError, RuntimeError, AttributeError):
                vorher.ViewObject.Visibility = sichtbar
        if koerper is not None and getattr(koerper, "ViewObject", None) is not None:
            self._rohteil_sichtbar_vorher = (koerper, koerper.ViewObject.Visibility)
            koerper.ViewObject.Visibility = False

    def _zylinder_felder(self, rohteil):
        """Das Aufmaß eines vorhandenen runden Rohteils in die Felder: am Umfang über dem
        kleinsten Kreis um das Teil, oben und unten über seiner Höhe."""
        with contextlib.suppress(Exception):
            form = vr.modell(self.job).Shape
            _x, _y, r, z, hoehe = vr.zylinder_um(form)
            unten = z - float(rohteil.Placement.Base.z)
            werte = {
                "oben": float(rohteil.Placement.Base.z) + _mm(rohteil.Height) - (z + hoehe),
                "seite": _mm(rohteil.Radius) - r,
                "unten": unten,
            }
            for feld, wert in werte.items():
                self.felder_rohteil[feld].setText(
                    groesse_zeigen(max(wert, 0.0), einheiten.LAENGE) or "0"
                )

    def _rohteil_ersetzen(self, job, neu):
        """Setzt `neu` als Rohteil des Jobs und löscht das alte (wie FreeCADs Job-Fenster)."""
        alt = getattr(job, "Stock", None)
        job.Stock = neu
        if alt is not None and alt is not neu:
            self.doc.removeObject(alt.Name)

    @staticmethod
    def _rohteil_zeigen(job):
        """Das Rohteil im Bild, während man es einstellt – wie FreeCADs Job-Fenster
        (setupEditVisibility). Der Quader, den der Job beim Anlegen bekommt, war unsichtbar; erst
        der Zylinder, ein neues Objekt, erschien (Issue #10)."""
        vo = getattr(getattr(job, "Stock", None), "ViewObject", None)
        if vo is not None and not vo.Visibility:
            vo.Visibility = True

    def _rohteil_setzen(self, job):
        """Das Rohteil des Jobs: der gewählte Körper aus dem Dokument (ein Klon von ihm, wie bei
        FreeCADs „Rohteil aus vorhandenem Körper“) oder ein Quader um das Teil mit dem Aufmaß aus
        den Feldern."""
        import Path.Main.Job as PathJob
        import Path.Main.Stock as PathStock

        koerper = self.rohteil_koerper_gewaehlt()
        rohteil = getattr(job, "Stock", None)
        self._rohteil_original_zeigen(koerper)
        if koerper is not None:
            if koerper not in (getattr(rohteil, "Objects", None) or []):
                FreeCAD.setActiveDocument(self.doc.Name)
                klon = PathJob.createResourceClone(job, koerper, "Stock", "Stock")
                PathStock.SetupStockObject(klon, PathStock.StockType.Unknown)
                klon.Proxy.execute(klon)
                if klon.ViewObject is not None:
                    klon.ViewObject.Visibility = True
                self._rohteil_ersetzen(job, klon)
            return
        werte = {feld: self._rohteil_wert(feld) for feld in ROHTEIL_FELDER}
        if self.knopf_rohteil_zylinder.isChecked():
            # Stehend um das Teil, wie im Dreibackenfutter (W-021): der kleinste Kreis um den
            # Umriss von oben, Aufmaß am Umfang und in der Höhe.
            x, y, radius, z, hoehe = vr.zylinder_um(
                vr.modell(job).Shape, werte["oben"], werte["seite"], werte["unten"]
            )
            lage = FreeCAD.Placement(FreeCAD.Vector(x, y, z), FreeCAD.Rotation())
            if not hasattr(rohteil, "Radius") or not hasattr(rohteil, "Height"):
                FreeCAD.setActiveDocument(self.doc.Name)
                self._rohteil_ersetzen(job, PathStock.CreateCylinder(job, radius, hoehe, lage))
                return
            if abs(_mm(rohteil.Radius) - radius) > 1e-9:
                rohteil.Radius = radius
            if abs(_mm(rohteil.Height) - hoehe) > 1e-9:
                rohteil.Height = hoehe
            if not rohteil.Placement.isSame(lage, 1e-9):
                rohteil.Placement = lage
            return
        if rohteil is None or not hasattr(rohteil, "ExtZpos"):
            FreeCAD.setActiveDocument(self.doc.Name)
            self._rohteil_ersetzen(job, PathStock.CreateFromBase(job))
            rohteil = job.Stock
        if self.knopf_rohteil_masse.isChecked():
            # Mit Maßen genau: FreeCAD baut das Rohteil um den groben Hüllquader des Modells
            # (Path.Main.Stock.shapeBoundBox, vom Netz abhängig) – die Aufmaße gleichen den
            # Unterschied zum genauen aus, so ist es genau so groß wie eingetragen.
            klon = vr.modell(job).Shape
            genau, grob = klon.optimalBoundingBox(False, False), klon.BoundBox
            ausdehnung, _warnung = self._ausdehnung(genau)
            ausdehnung["ExtXneg"] -= genau.XMin - grob.XMin
            ausdehnung["ExtXpos"] -= grob.XMax - genau.XMax
            ausdehnung["ExtYneg"] -= genau.YMin - grob.YMin
            ausdehnung["ExtYpos"] -= grob.YMax - genau.YMax
            ausdehnung["ExtZneg"] -= genau.ZMin - grob.ZMin
            ausdehnung["ExtZpos"] -= grob.ZMax - genau.ZMax
        else:
            ausdehnung = dict(
                zip(
                    ("ExtZpos", "ExtZneg", "ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos"),
                    (werte["oben"], werte["unten"], *[werte["seite"]] * 4),
                    strict=True,
                )
            )
        for name, wert in ausdehnung.items():
            if abs(_mm(getattr(rohteil, name)) - wert) > 1e-9:
                setattr(rohteil, name, wert)
        self._masse_merken(job)

    def _rohteil_wert(self, feld):
        """Wert eines Rohteil-Felds (mm); leer oder ungültig gilt 1 mm."""
        text = self.felder_rohteil[feld].text()
        try:
            return groesse_lesen(text, einheiten.LAENGE) if text.strip() else AUFMASS_ROHTEIL
        except ValueError:
            return AUFMASS_ROHTEIL

    def _teil_kasten(self, job=None):
        """Der genaue Hüllquader des Teils, wie es auf dem Tisch liegt (mit der Aufspannung
        gedreht; optimalBoundingBox ohne Netz – BoundBox hängt vom angehängten Netz ab und war am
        C-Ring bis 0,04 mm größer) – None ohne Job."""
        job = job if job is not None else self.job
        if job is None:
            return None
        gedreht = vr.original(vr.modell(job)).Shape.copy()
        gedreht.Placement = FreeCAD.Placement(FreeCAD.Vector(), self.aufspannung()).multiply(
            gedreht.Placement
        )
        return gedreht.optimalBoundingBox(False, False)

    @staticmethod
    def _masse_vorschlag(kasten):
        """(x, y, z) – das Teil mit AUFMASS_ROHTEIL je Seite, auf ganze mm aufgerundet."""
        return tuple(
            float(math.ceil(laenge + 2 * AUFMASS_ROHTEIL - 1e-6))
            for laenge in (kasten.XLength, kasten.YLength, kasten.ZLength)
        )

    def _masse_vorschlag_zeigen(self):
        """Der Vorschlag grau in den Feldern Länge, Breite, Höhe."""
        kasten = self._teil_kasten()
        if kasten is None:
            return
        for feld, wert in zip(("x", "y", "z"), self._masse_vorschlag(kasten), strict=True):
            self.felder_masse[feld].setPlaceholderText(groesse_zeigen(wert, einheiten.LAENGE))

    def _masse(self, kasten):
        """(x, y, z, „oben“|„unten“, Aufmaß) des Quaders mit Maßen – leere Felder: der Vorschlag."""
        werte = []
        for feld, vorschlag in zip(("x", "y", "z"), self._masse_vorschlag(kasten), strict=True):
            text = self.felder_masse[feld].text()
            try:
                werte.append(groesse_lesen(text, einheiten.LAENGE) if text.strip() else vorschlag)
            except ValueError:
                werte.append(vorschlag)
        text = self.felder_masse["aufmass"].text()
        try:
            aufmass = groesse_lesen(text, einheiten.LAENGE) if text.strip() else AUFMASS_ROHTEIL
        except ValueError:
            aufmass = AUFMASS_ROHTEIL
        return (*werte, self.wahl_masse_lage.currentData() or "oben", aufmass)

    def _ausdehnung(self, kasten):
        """({ExtXneg: …, …}, Warnung) – so weit reicht das Rohteil über den Hüllquader `kasten` des
        Teils hinaus. Mit Maßen: in X und Y mittig, in der Höhe das Aufmaß oben oder unten, das
        andere ergibt sich aus der Höhe; passt das Teil nicht hinein, der Satz dazu (und das
        Rohteil nie kleiner als das Teil)."""
        namen = ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos")
        if not self.knopf_rohteil_masse.isChecked():
            werte = {feld: self._rohteil_wert(feld) for feld in ROHTEIL_FELDER}
            seite, unten, oben = werte["seite"], werte["unten"], werte["oben"]
            return dict(zip(namen, (seite, seite, seite, seite, unten, oben), strict=True)), ""
        x, y, z, lage, aufmass = self._masse(kasten)
        seite_x = (x - kasten.XLength) / 2
        seite_y = (y - kasten.YLength) / 2
        rest = z - kasten.ZLength - aufmass
        unten, oben = (aufmass, rest) if lage == "unten" else (rest, aufmass)
        warnung = ""
        if min(seite_x, seite_y, unten, oben) < -1e-6:
            mm = einheiten.einheit(einheiten.LAENGE)
            warnung = tr(
                "ba.rohteil.masse.passt_nicht",
                x=groesse_fest(kasten.XLength, einheiten.LAENGE, 2),
                y=groesse_fest(kasten.YLength, einheiten.LAENGE, 2),
                z=groesse_fest(kasten.ZLength + max(aufmass, 0.0), einheiten.LAENGE, 2),
                lage=tr(f"ba.rohteil.masse.{lage}"),
                aufmass=groesse_zeigen(aufmass, einheiten.LAENGE) or "0",
                mm=mm,
            )
        werte = (seite_x, seite_x, seite_y, seite_y, unten, oben)
        return dict(zip(namen, (max(w, 0.0) for w in werte), strict=True)), warnung

    def _masse_merken(self, job):
        """Am Job: die eingegebenen Maße (ROHTEIL_MASSE) – fürs Einrichtblatt und beim nächsten
        Öffnen; ohne Maße leer."""
        text = ""
        if self.knopf_rohteil_masse.isChecked():
            kasten = self._teil_kasten(job)
            x, y, z, lage, aufmass = self._masse(kasten)
            text = ";".join([f"{x:g}", f"{y:g}", f"{z:g}", lage, f"{aufmass:g}"])
        if ROHTEIL_MASSE not in job.PropertiesList:
            if not text:
                return
            job.addProperty("App::PropertyString", ROHTEIL_MASSE, "CAM-Addon", "", 4)
        if getattr(job, ROHTEIL_MASSE) != text:
            setattr(job, ROHTEIL_MASSE, text)

    def _rohteil_kurz_zeigen(self):
        """„Aufmaß 1 mm rundum · Nullpunkt: wie im Modell“ – oben in Schritt 2."""
        if not hasattr(self, "rohteil_kurz") or not hasattr(self, "wahl_nullpunkt"):
            return
        mm = einheiten.einheit(einheiten.LAENGE)
        werte = [self._rohteil_wert(feld) for feld in ROHTEIL_FELDER]
        zahlen = [groesse_zeigen(w, einheiten.LAENGE) or "0" for w in werte]
        koerper = self.rohteil_koerper_gewaehlt() if hasattr(self, "knopf_rohteil_teil") else None
        zylinder = getattr(self, "knopf_rohteil_zylinder", None)
        if self.job is not None and stangen_job(self.job):
            aufmass = tr("ba.rohteil.kurz_stange", durchmesser=self._stangen_text())
        elif koerper is not None:
            aufmass = tr("ba.rohteil.kurz_teil", name=koerper.Label)
        elif zylinder is not None and zylinder.isChecked():
            aufmass = tr(
                "ba.rohteil.kurz_zylinder", oben=zahlen[0], seite=zahlen[1], unten=zahlen[2], mm=mm
            )
        elif self.knopf_rohteil_masse.isChecked() and self.job is not None:
            x, y, z, lage, wert = self._masse(self._teil_kasten())
            aufmass = tr(
                "ba.rohteil.kurz_masse",
                x=groesse_zeigen(x, einheiten.LAENGE),
                y=groesse_zeigen(y, einheiten.LAENGE),
                z=groesse_zeigen(z, einheiten.LAENGE),
                mm=mm,
                lage=tr(f"ba.rohteil.masse.{lage}"),
                wert=groesse_zeigen(wert, einheiten.LAENGE) or "0",
            )
        elif len(set(zahlen)) == 1:
            aufmass = tr("ba.rohteil.kurz_rundum", wert=f"{zahlen[0]} {mm}")
        else:
            aufmass = tr("ba.rohteil.kurz", oben=zahlen[0], seite=zahlen[1], unten=zahlen[2], mm=mm)
        verschoben = any(self.felder_nullpunkt[f].text().strip() for f in VERSATZ_FELDER)
        wahl = self.wahl_nullpunkt.currentText()
        if verschoben:
            nullpunkt = tr("ba.nullpunkt.kurz_verschoben", wahl=wahl)
        else:
            nullpunkt = tr("ba.nullpunkt.kurz", wahl=wahl)
        teile = [aufmass, nullpunkt]
        if self._gespannt() > 0:
            wert = groesse_zeigen(self._gespannt(), einheiten.LAENGE)
            teile.append(tr("ba.gespannt.kurz", wert=f"{wert} {mm}"))
        eintrag = self.maschine() if hasattr(self, "wahl_maschine") else None
        if eintrag is not None:
            teile.insert(0, tr("ba.maschine.kurz", name=eintrag.name))
        self.rohteil_kurz.setText(" · ".join(teile))

    def _gespannt(self):
        """Von unten gespannt (mm) – leer oder ungültig 0."""
        text = self.felder_spannung["gespannt"].text() if hasattr(self, "felder_spannung") else ""
        try:
            return max(groesse_lesen(text, einheiten.LAENGE), 0.0) if text.strip() else 0.0
        except ValueError:
            return 0.0

    def _spannung_geaendert(self):
        self._rohteil_kurz_zeigen()
        if not self._fuellt and self.job is not None and not self.geschlossen:
            spannung.setze(rw.grundjob_von(self.job), self._gespannt())

    def _rohteil_geaendert(self):
        self._rohteil_kurz_zeigen()
        if not self._fuellt and self.job is not None and not self._aufspannung_fest():
            self._rohteil_uhr.start()

    def _rohteil_anwenden(self):
        if self.job is None or self._aufspannung_fest() or self.geschlossen:
            return
        self._rohteil_setzen(self.job)
        self._rohteil_zeigen(self.job)
        self.doc.recompute()
        if self.knopf_rohteil_masse.isChecked():
            self._masse_vorschlag_zeigen()
            _ausdehnung, warnung = self._ausdehnung(self._teil_kasten())
            self.rohteil_warnung.setText(warnung)
            self.rohteil_warnung.setVisible(bool(warnung))
        self._nullpunkt_setzen(self.job)  # die Ecken des Rohteils sind gewandert
        # Mehr oder weniger über den Flächen: Planen oder Schruppen (P-2026-10-02-54).
        self._planeinsatz_waehlen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    # --- Nullpunkt ------------------------------------------------------------------------

    def nullpunkt(self):
        """(sx, sy, sz) des gewählten Punkts am Rohteil-Quader – None: wie im Modell."""
        nummer = self.wahl_nullpunkt.currentData()
        return self._nullpunkte[nummer - 1][1] if nummer else None

    def _nullpunkt_versatz(self):
        """Der Versatz vom gewählten Punkt (mm) – leer oder ungültig 0."""
        werte = []
        for feld in VERSATZ_FELDER:
            text = self.felder_nullpunkt[feld].text()
            try:
                werte.append(groesse_lesen(text, einheiten.LAENGE) if text.strip() else 0.0)
            except ValueError:
                werte.append(0.0)
        return FreeCAD.Vector(*werte)

    def _nullpunkt_geaendert(self):
        self._rohteil_kurz_zeigen()
        if not self._fuellt and self.job is not None and not self._aufspannung_fest():
            self._nullpunkt_uhr.start()

    def _nullpunkt_anwenden(self):
        if self.job is None or self._aufspannung_fest() or self.geschlossen:
            return
        self._nullpunkt_setzen(self.job)
        self.vorschau_starten()

    def _nullpunkt_setzen(self, job):
        """Rückt das Teil im Job (den Klon) mit dem Rohteil so, dass der gewählte Punkt des
        Rohteil-Quaders, um den Versatz verschoben, im Ursprung liegt – „wie im Modell“ legt
        den Klon wieder auf das Original. Der Quader kommt aus dem Original und den
        Aufmaßen der Felder; das Rohteil aus dem Modell merkt sich seine Lage nur beim
        Anlegen (Path.Main.Stock), darum wird es mitgeschoben."""
        klon = vr.modell(job)
        teil = vr.original(klon)
        lage = self.nullpunkt()
        from . import einrichtblatt as eb

        # Für das Einrichtblatt: „Mitte oben“, wie hier gewählt (Manuel, 2026-10-18).
        eb.nullpunkt_merken(
            job, lage, tuple(self._nullpunkt_versatz()) if lage is not None else (0, 0, 0)
        )
        punkt = FreeCAD.Vector()
        drehung = FreeCAD.Placement(FreeCAD.Vector(), self.aufspannung())
        koerper = self.rohteil_koerper_gewaehlt()
        if lage is not None:
            # Die Ecken des Rohteils: der Körper aus dem Dokument – oder Teil plus Aufmaß.
            gedreht = (koerper if koerper is not None else teil).Shape.copy()
            gedreht.Placement = drehung.multiply(gedreht.Placement)
            # Der genaue Hüllquader – wie FreeCAD das Rohteil in der Oberfläche um das angezeigte
            # (vernetzte) Teil baut: BoundBox einer Kopie ohne Netz war an Manuels tiefer Tasche
            # (Loft aus B-Splines) oben 3,32 mm zu hoch, Z0 lag so weit über dem Rohteil.
            bb = gedreht.optimalBoundingBox(False, False)
            if koerper is not None:
                aus = dict.fromkeys(
                    ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"), 0.0
                )
            else:
                aus, _warnung = self._ausdehnung(bb)
            unten = (bb.XMin - aus["ExtXneg"], bb.YMin - aus["ExtYneg"], bb.ZMin - aus["ExtZneg"])
            oben = (bb.XMax + aus["ExtXpos"], bb.YMax + aus["ExtYpos"], bb.ZMax + aus["ExtZpos"])
            punkt = FreeCAD.Vector(
                *(
                    (u + o) / 2 if s == 0 else (o if s > 0 else u)
                    for s, u, o in zip(lage, unten, oben, strict=True)
                )
            )
            punkt = punkt + self._nullpunkt_versatz()
        neu = (
            FreeCAD.Placement(punkt * -1.0, FreeCAD.Rotation())
            .multiply(drehung)
            .multiply(teil.Placement)
        )
        rohteil = getattr(job, "Stock", None)
        if koerper is not None and koerper in (getattr(rohteil, "Objects", None) or []):
            # Der Klon des Körpers wandert wie das Teil: dieselbe Verschiebung und Drehung.
            neu_rohteil = neu.multiply(teil.Placement.inverse()).multiply(koerper.Placement)
            alt_rohteil = rohteil.Placement
            if (alt_rohteil.Base - neu_rohteil.Base).Length > 1e-9 or not (
                alt_rohteil.Rotation.isSame(neu_rohteil.Rotation, 1e-9)
            ):
                rohteil.Placement = neu_rohteil
                self.doc.recompute()
        alt = klon.Placement
        if (alt.Base - neu.Base).Length < 1e-9 and alt.Rotation.isSame(neu.Rotation, 1e-9):
            return
        klon.Placement = neu
        self.doc.recompute()
        if rohteil is not None and hasattr(rohteil, "ExtZpos"):
            kasten = klon.Shape.BoundBox
            rohteil.Placement = FreeCAD.Placement(
                FreeCAD.Vector(kasten.XMin, kasten.YMin, kasten.ZMin), FreeCAD.Rotation()
            )
            self.doc.recompute()

    def _job_zeigen(self):
        """Anzeige des neuen Jobs wie bei FreeCADs Befehl „Job“ – aber in unserer Transaktion.
        Der Klon ist das Teil im Job, das Original verschwindet solange."""
        import Path.Main.Gui.Job as PathJobGui

        ansicht = self.job.ViewObject
        if ansicht is not None and getattr(ansicht, "Proxy", None) is None:
            ansicht.Proxy = PathJobGui.ViewProvider(ansicht)
            ansicht.addExtension("Gui::ViewProviderGroupExtensionPython")
        klon = vr.modell(self.job)
        if klon.ViewObject is not None:
            klon.ViewObject.Transparency = 0
            if self._ist_stl():
                from .gui_stl import ohne_kanten

                ohne_kanten(klon)
            stl_anzeige.zeigen(klon, True)  # ein Teil aus einem STL als Netz
        if self.teil.ViewObject is not None:
            self._sichtbar_vorher = (self.teil, stl_anzeige.sichtbar(self.teil))
            stl_anzeige.zeigen(self.teil, False)

    def _sichtbarkeit_zurueck(self):
        self._rohteil_original_zeigen(None)
        if self._sichtbar_vorher is None:
            return
        teil, sichtbar = self._sichtbar_vorher
        self._sichtbar_vorher = None
        try:
            if teil.ViewObject is not None:
                stl_anzeige.zeigen(teil, sichtbar)
        except (ReferenceError, RuntimeError):
            pass

    def _aufspannung_zeigen(self):
        """Maschine, Rohteil, Nullpunkt und Lage, wie sie im Job stehen – nur zum Lesen: beim
        Ändern einer Operation und bei einem weiteren Lauf am selben Job (W-012 M2)."""
        rohteil = getattr(self.job, "Stock", None)
        self._fuellt = True
        try:
            original = (getattr(rohteil, "Objects", None) or [None])[0]
            if original is not None:  # ein Körper aus dem Dokument (W-011 S4)
                self.wahl_rohteil.addItem(original.Label, original.Name)
                self.knopf_rohteil_teil.setChecked(True)
                self.rohteil_koerper.setVisible(True)
                self.rohteilfelder.setVisible(False)
            elif rohteil is not None and hasattr(rohteil, "Radius") and hasattr(rohteil, "Height"):
                self.knopf_rohteil_zylinder.setChecked(True)  # ein runder Rohling (W-021)
                self._zylinder_felder(rohteil)
            masse_text = getattr(self.job, ROHTEIL_MASSE, "") if self.job is not None else ""
            if masse_text and original is None:  # ein Quader mit Maßen (W-028)
                teile = masse_text.split(";")
                self.knopf_rohteil_masse.setChecked(True)
                for feld, wert in zip(("x", "y", "z"), teile[:3], strict=False):
                    self.felder_masse[feld].setText(
                        groesse_zeigen(float(wert), einheiten.LAENGE) or "0"
                    )
                if len(teile) >= 5:
                    self.wahl_masse_lage.setCurrentIndex(
                        max(self.wahl_masse_lage.findData(teile[3]), 0)
                    )
                    self.felder_masse["aufmass"].setText(
                        groesse_zeigen(float(teile[4]), einheiten.LAENGE) or "0"
                    )
                self.rohteilmasse.setVisible(True)
                self.rohteilfelder.setVisible(False)
            for knopf_art in (
                self.knopf_rohteil_quader,
                self.knopf_rohteil_masse,
                self.knopf_rohteil_zylinder,
                self.knopf_rohteil_teil,
            ):
                knopf_art.setEnabled(False)
            self.wahl_rohteil.setEnabled(False)
            if rohteil is not None and hasattr(rohteil, "ExtZpos"):
                for feld, name in (("oben", "ExtZpos"), ("seite", "ExtXpos"), ("unten", "ExtZneg")):
                    wert = _mm(getattr(rohteil, name))
                    self.felder_rohteil[feld].setText(groesse_zeigen(wert, einheiten.LAENGE) or "0")
            tiefe = spannung.gespannt(self.job)
            self.felder_spannung["gespannt"].setText(
                groesse_zeigen(tiefe, einheiten.LAENGE) if tiefe > 0 else ""
            )
        finally:
            self._fuellt = False
        self.rohteilfelder.setEnabled(False)
        self.rohteilmasse.setEnabled(False)
        # Die des Jobs – sie bleibt, wie sie im Job steht (ohne: „keine“).
        self._maschinen_fuellen(getattr(self.job, rw.EIGENSCHAFT_MASCHINE, ""))
        self.wahl_maschine.setEnabled(False)
        self.knopf_maschinen.setEnabled(False)
        for widget in (self.nullpunkt_titel, self.nullpunkt_text, self.nullpunktfelder):
            widget.setVisible(False)  # der Nullpunkt bleibt, wie er im Job steht
        # Wie das Teil liegt, bleibt ebenso.
        self.unten_text.setText(tr("ba.lage.job"))
        self.x_text.setText(tr("ba.lage.job"))
        for widget in (
            self.knopf_unten_waehlen,
            self.knopf_unten_modell,
            self.knopf_x_links,
            self.knopf_x_rechts,
        ):
            widget.setEnabled(False)

    def _zum_aendern(self):
        """Mit den Werten der Operation: Teil und Rohteil wie im Job (nicht änderbar), Flächen,
        ihr Block mit Fräser, Einsatz, Werten – die anderen Blöcke bleiben weg; „Übernehmen“
        statt „Anlegen“."""
        op = self.zu_aendern
        self.job = job_von(op)
        if self.job is None:
            return
        block = next((b for b in self.bloecke if b.s.ist(op)), None)
        if block is None:
            return
        self.block_zu_aendern = block
        block.tc_vorher = op.ToolController
        self.teil = vr.original(vr.modell(self.job))
        self.teil_text.setText(self.teil.Label)
        # Wenig zu lesen (Manuel, 2026-11-11): Der Titel sagt, was geändert wird; der lange Satz
        # und die Erklärung der Strategie sind Tooltips – und die Wege stehen im Teil
        # (_gezeigten_block_erneuern), sie zeigen, was eine Änderung bewirkt.
        self.anleitung.setText(tr("ba.aendern.kurz"))
        self.anleitung.setToolTip(tr("ba.aendern.text", name=op.Label))
        block.titel.setToolTip(block.erklaerung.text())
        block.erklaerung.hide()
        self._aufspannung_zeigen()
        self._fuellt = True
        try:
            for anderer in self.bloecke:
                if anderer is not block:
                    anderer.widget.setVisible(False)
                    anderer.haken.setChecked(False)
            block.haken.setChecked(True)
            block.haken.setEnabled(False)
            block.von_hand = True
        finally:
            self._fuellt = False
        for b in self.bloecke:
            b.zustand_zeigen()
        namen = mds.faces(op, self.job)
        self.gewaehlte = [n for n in namen if not n.startswith("Edge")]
        self.kanten = [n for n in namen if n.startswith("Edge")]
        self._bearbeitung_fuellen()
        self._fuellt = True
        try:
            werte_der_op = dict(block.s.werte_von(op))
            if "aufloesung" in block.felder:
                werte_der_op["aufloesung"] = au.wert(op, 0.0)
            for feld, wert in werte_der_op.items():
                if feld == "eintauchen_bei":  # die Eintauchstellen der Nut (W-012 E1)
                    block.eintauchen = dict(wert)
                    continue
                if feld in block.haken_felder:
                    block.haken_felder[feld].setChecked(bool(wert))
                    continue
                wert = float(wert)
                if abs(wert - block.vorschlag(feld)) > 1e-6:
                    if feld in block.s.zaehler:
                        block.felder[feld].setText(zahl_zeigen(wert) or "0")
                        continue
                    block.felder[feld].setText(groesse_zeigen(wert, einheiten.LAENGE) or "0")
            if block is self.raeumen:
                block.raeumwahl_von(op)
            if block is self.schruppen3d:
                block.strategie_von(op)
        finally:
            self._fuellt = False
        self._flaechen_zeigen()
        self._auffrischen()
        self.vorschau_starten()

    # --- Flächen --------------------------------------------------------------------------

    def kante_umschalten(self, name):
        """Nimmt die Kante `name` („Edge12“) dazu – oder heraus, wenn sie schon gewählt ist. Mit
        Kanten arbeitet nur „Entgraten 3D“."""
        if not name or self.job is None:
            return
        if name in self.kanten:
            self.kanten.remove(name)
        else:
            self.kanten.append(name)
        self._flaechen_zeigen()
        self.vorschau_starten()

    def _wahl(self, block):
        """Was der Block bekommt: die gewählten Flächen – „Entgraten 3D“ dazu die Kanten."""
        if self._ist_stl() and block.s.kennung not in FREIFORM_STRATEGIEN:
            return []  # ein Teil aus einem STL: nur Freiform (W-017)
        gewaehlte, kanten = self.gewaehlte, self.kanten
        if self.job is not None and (gewaehlte or kanten):
            # Die schrägen Flächen kommen in einer eigenen Ebene oder Aufspannung dran – an einer
            # Maschine mit waagerechter Spindel auch der Rest samt Kanten (Ebene „von oben“).
            weg = set(self._geschwenkt(vr.modell(self.job).Shape))
            if weg:
                gewaehlte = [n for n in gewaehlte if n not in weg]
                kanten = [k for k in kanten if k not in weg]
        fase = getattr(self, "fase", None)
        if (
            block.s.kennung in FREIFORM_STRATEGIEN
            and gewaehlte
            and fase is not None
            and fase._fraeser
            and self.job is not None
            and not self._ist_stl()
        ):
            # Fasen fräst der Block „Fase“ (W-037) – 3D nicht noch einmal (am Messspitzenhalter
            # standen 3D-Schruppen und -Schlichten mit Ø 12 rot an der Fase).
            form = vr.modell(self.job).Shape
            gewaehlte = [n for n in gewaehlte if not _fase_fuer_block(form, n)]
        if gewaehlte and block.s.kennung != "ringnut" and self.job is not None:
            # Die Flächen einer Ringnut liegen unter dem Rand – nur „Ringnut fräsen“ bekommt sie
            # (Räumen nähme sonst den Boden der Nut, „Bohrung fräsen“ ihre Wand von oben).
            gewaehlte = _ohne_ringnuten(vr.modell(self.job).Shape, gewaehlte)
        if getattr(block.s, "nimmt_kanten", False):
            return list(gewaehlte) + list(kanten)
        return gewaehlte

    def _schraege(self, form):
        """Die gewählten schrägen ebenen Flächen, die „Anlegen“ woanders hinbringt: an einer
        5-Achs-Fräse in eine eigene Ebene (die Maschine schwenkt), an einer 3-Achs-Fräse in eine
        gekippte Aufspannung (_geschwenkt: nur mit dem Haken). Nicht gezeichnete Fasen (die
        macht das Entgraten), an der 5-Achs-Fräse nicht die schrägen Wände der Flanke; beim
        Ändern einer Operation keine. Manuel, 2026-10-16: „das soll doch in der bearbeitung
        anhand des rohteils … ausgerechnet werden das man das schwenken muss“."""
        if self.job is None or self.zu_aendern is not None or not self.gewaehlte:
            return []
        if self._ist_stl():
            return []
        fuenf = self._fuenfachs()
        # Die Lage gehört dazu: „unten“ oder „um Z gedreht“ macht aus einer schrägen Fläche eine
        # waagerechte und umgekehrt.
        weg = self._weg.get("schraege", "schoen")
        seite = self._rinne_seite(form)
        schluessel = (id(self.job), tuple(self.gewaehlte), fuenf, _lage_von(form), weg, seite)
        merk = getattr(self, "_schraege_merk", None)
        if merk is not None and merk[0] == schluessel:
            return list(merk[1])
        namen = [
            n for n in self.gewaehlte if _schraeg(form, n) is not None and not _kleine_fase(form, n)
        ]
        # „Auf die Seite legen“: Die Kehlnut kommt in einer eigenen Aufspannung dran
        # (_schraege_gruppen, mit ihrer Stirn oben).
        namen += [n for n in seite if n not in namen]
        if not fuenf and weg != "gekippt":
            # „Schön“ oder „schnell“ (Frage „Wie soll die Schräge werden?“): Die offenen Schrägen
            # bleiben hier – die 3D-Blöcke oder der Fasenfräser machen sie von oben.
            offen = set(self._schraege_offen(form))
            namen = [n for n in namen if n not in offen]
        if fuenf:
            namen = [n for n in namen if not self.flanke.s.passt(form, n)]
            # Die Wand einer schrägen Bohrung: Die Maschine stellt ihre Achse senkrecht, in der
            # Ebene ist sie eine gewöhnliche Bohrung – nicht die Flanke und nicht die Schritte der
            # 3-Achs-Fräse (an Manuels Testteil bot der Assistent sonst „Flanke“ und „vorarbeiten“).
            namen += [
                n for n in self.gewaehlte if n not in namen and _bohrachse(form, n) is not None
            ]
        self._schraege_merk = (schluessel, namen)
        return list(namen)

    # --- Schräge Flächen an der 3-Achs-Fräse: „Wie soll die Schräge werden?“ ------------------
    # Manuel, 2026-11-28: „das kommt drauf an ... darum ist ja beides gebaut worden .. ich für
    # meinen teil würde es mit dem 12er fräser vorfräsen wollen und dann mit der kugel wegen der
    # oberfläche abzeilen … oder mit einem 12 er fräser der einen 3er radius dran hat .. fürs
    # schlichten ... aber wenn das ganze quick and dirty sein darf .. würde ich denke ich einen
    # fasen fräser nehmen“. Vorbelegt „schön“ (seine Vorliebe), „gekippt“ der Weg seit 0.398.

    def _schraege_offen(self, form):
        """Die gewählten schrägen ebenen Flächen, die von oben offen sind (_schraeg_offen) – um die
        die Frage geht: nur an der 3-Achs-Fräse, nicht beim Ändern, nicht an einem STL."""
        if self.job is None or self.zu_aendern is not None or not self.gewaehlte:
            return []
        if self._fuenfachs() or self._ist_stl():
            return []
        schluessel = (id(self.job), tuple(self.gewaehlte), _lage_von(form))
        merk = getattr(self, "_offen_merk", None)
        if merk is not None and merk[0] == schluessel:
            return list(merk[1])
        namen = [n for n in self.gewaehlte if _schraeg_offen(form, n)]
        self._offen_merk = (schluessel, namen)
        return list(namen)

    def _schraeg_weg(self, form):
        """Der Weg der Frage, der gilt: der gewählte – „schnell“ nur, wenn ein Fasenfräser es kann
        (_schraeg_schnell), sonst „schön“."""
        weg = self._weg.get("schraege", "schoen")
        if weg == "schnell" and self._schraeg_schnell(form)[0] is None:
            return "schoen"
        return weg

    def _schraege_verteilen(self, form):
        """Wer die offenen Schrägen bekommt: „schnell“ – vorgefräst wie „schön“ (3D-Schruppen),
        fertig macht sie der Block „Fase“ (Fasenfräser) statt des 3D-Schlichtens; „schön“ die
        3D-Blöcke; „gekippt“ die gekippte Aufspannung (_schraege, wie bis 0.398). Ohne das Vorfräsen
        tauchte der Fasenfräser am Absatz 12 mm senkrecht ins Volle und nahm die ganze Schräge in
        einem Zug (gemessen 2026-11-28: „senkrecht ins Material“) – das Fertigteil traf er nicht,
        aber so fährt niemand."""
        offen = frozenset(self._schraege_offen(form))
        schnell = bool(offen) and self._schraeg_weg(form) == "schnell"
        self.fase.s.gross = offen if schnell else frozenset()
        self.schlichten3d.s.ohne = offen if schnell else frozenset()
        self._entlang_verteilen(form)
        self._rinne_verteilen(form)

    def _entlang_verteilen(self, form):
        """Läuft alles, was das 3D-Schlichten bekommt, gerade in einer Richtung durch (eine Leiste
        mit Schrägen und Rundungen, eine einzelne Schräge – schlichten3d_bahn.laengsrichtung),
        fährt es dort entlang, in Zustellungen parallel zur Fläche, und das 3D-Schruppen lässt
        diese Flächen aus: keine Höhenlagen mit Runden ums Teil. Nur an der 3-Achs-Fräse, nicht an
        einem STL, mit dem Haken „Entlang fahren“ (vorbelegt an). Manuel, 2026-11-28: „es gibt
        keinerlei grund die werkzeugbahn so aufzubauen wie auf den bild einfach entlang der schräge
        fahren“ – „generell bei schrägen das geht meistens mit einem radien fräser indem man
        entlang fährt“."""
        strategie = self.schlichten3d.s
        namen = []
        if (
            self.job is not None
            and self.zu_aendern is None
            and not self._fuenfachs()
            and not self._ist_stl()
        ):
            namen = [n for n in self.gewaehlte if strategie.passt(form, n)]
        moeglich = bool(namen) and s3b.laengsrichtung(form, namen) is not None
        strategie.entlang_moeglich = moeglich
        kasten = self.schlichten3d.haken_felder.get("entlang")
        selbst_ab = self.schlichten3d.__dict__.get("_selbst_abgehakt", set())
        if moeglich and kasten is not None and "entlang" in selbst_ab:
            # Verborgen hatte haken_pruefen ihn selbst abgehakt (der Haken kommt erst mit dem
            # nächsten haken_pruefen zurück): Bis dahin galt er als aus, und das 3D-Schruppen
            # nahm die Kehlnut nach „Alles vorschlagen“ in Höhenlagen (Szenario Kehlnut).
            selbst_ab.discard("entlang")
            vorher, self._fuellt = self._fuellt, True
            try:
                kasten.setChecked(True)
            finally:
                self._fuellt = vorher
        if moeglich and kasten is not None and self.zu_aendern is None:
            # Vorbelegung nach dem Fräser: Entlang fahren in Zustellungen ist der Weg des
            # Radienfräsers (Manuel, 2026-11-28: „das geht meistens mit einem radien fräser“). Ein
            # Schaftfräser mit scharfer Ecke schruppt erst in Höhenlagen und schlichtet dann –
            # Manuel, 2026-12-12: „einfach ein Schruppen und ein schlichten wäre am einfachsten“.
            # Der Haken bleibt als Wahl; hat man ihn selbst angefasst, gilt das.
            block = self.schlichten3d
            if not block.__dict__.get("_entlang_verbunden"):
                block._entlang_verbunden = True
                kasten.clicked.connect(lambda *_: setattr(block, "_entlang_von_hand", True))
            # Womit wird geschlichtet? Selbst gewählt: damit. Sonst nimmt das 3D-Schlichten ein
            # rundes Werkzeug, sobald eines da ist (_schraege_werkzeuge läuft erst danach).
            womit = block.fraeser()
            if not block.fraeser_von_hand:
                womit = self._schraeg_kugel() or womit
            soll = not _scharfe_ecke(womit)
            if not block.__dict__.get("_entlang_von_hand") and kasten.isChecked() != soll:
                vorher, self._fuellt = self._fuellt, True
                try:
                    kasten.setChecked(soll)
                finally:
                    self._fuellt = vorher
        an = moeglich and (kasten is None or kasten.isChecked())
        self.schruppen3d.s.entlang = frozenset(namen) if an else frozenset()
        if kasten is not None:
            kasten.setVisible(moeglich)

    def _schraeg_schnell(self, form):
        """(Fasenfräser, Satz, Knopf) für „Schnell – Fasenfräser“: der Fasenfräser im Magazin mit
        dem Winkel der Schrägen, dessen Kegel von ihrem Fuß bis über sie reicht – sonst None, der
        Satz, was fehlt, und, wenn ein Fasenfräser es könnte, (Beschriftung, Aktion) „Fasenfräser
        90° Ø 32 anlegen“. Treffen sich zwei Schrägen unten (eine V-Nut), ginge der Kegel in die
        andere – dann nicht (Fertigteil nie beschädigen)."""
        offen = self._schraege_offen(form)
        schluessel = (
            _lage_von(form),
            tuple(offen),
            tuple(w.kennung for w in getattr(self.bibliothek, "werkzeuge", ()) or ()),
            getattr(self.magazin(), "Name", None),
            self.werkstoff(),
        )
        merk = getattr(self, "_schnell_merk", None)
        if merk is not None and merk[0] == schluessel:
            return merk[1]
        ergebnis = self._schraeg_schnell_rechnen(form, offen)
        self._schnell_merk = (schluessel, ergebnis)
        return ergebnis

    def _schraeg_schnell_rechnen(self, form, offen):
        if not offen:
            return None, None, None
        fasen = fb.fasen(form, offen, offen)
        if len(fasen) < len(offen):
            return None, tr("ba.frage.schraege.schnell.form"), None
        if _treffen_sich_unten(form, offen):
            return None, tr("ba.frage.schraege.schnell.v"), None
        winkel = round(2 * fasen[0].winkel)
        if not all(fb.kegel_passt(f, winkel) for f in fasen):
            return None, tr("ba.frage.schraege.schnell.winkel"), None
        hoehe = max(f.z_oben - f.z_unten for f in fasen) + SCHRAEG_FASE_LUFT
        magazin = self.magazin()

        def reicht(w):
            spitze, _h, kegel_winkel = wf.kegel(w)
            tan = math.tan(math.radians(kegel_winkel / 2))
            abstand = max(spitze / 2, fb.MINDEST_ABSTAND)
            return tan > 0 and (w.durchmesser / 2 - abstand) / tan >= hoehe - 1e-6

        passende = [
            w
            for w in getattr(self.bibliothek, "werkzeuge", ()) or ()
            if w.art in wz.FASEND
            and all(fb.kegel_passt(f, wf.kegel(w)[2]) for f in fasen)
            and (magazin is None or mg.rang(w, magazin) != mg.NICHT_IM_MAGAZIN)
            and self.fase._passende_einsaetze(w, self.werkstoff())
        ]
        gut = [w for w in passende if reicht(w)]
        if gut:
            return min(gut, key=lambda w: w.durchmesser), None, None
        tan = math.tan(math.radians(winkel / 2))
        neu = next(
            (
                d
                for d in SCHRAEG_FASENFRAESER_REIHE
                if (d / 2 - max(FASENFRAESER_SPITZE / 2, fb.MINDEST_ABSTAND)) / tan >= hoehe
            ),
            None,
        )
        satz = tr("ba.frage.schraege.schnell.fehlt", winkel=f"{winkel:g}")
        if neu is None:
            return None, satz, None
        beschriftung = tr(
            "ba.fase.fasenfraeser_anlegen",
            winkel=f"{winkel:g}",
            d=groesse_zeigen(neu, einheiten.LAENGE, 1) or "0",
        )
        return None, satz, (beschriftung, lambda: self._schraeg_fasenfraeser_anlegen(winkel, neu))

    def _schraeg_fasenfraeser_anlegen(self, winkel, durchmesser):
        """Der Knopf unter „Schnell – Fasenfräser“: ihn anlegen (wie im Block „Fase“), dann gilt
        der Weg „schnell“."""
        self._fasenfraeser_anlegen(winkel, durchmesser)
        self._schnell_merk = None
        self._weg["schraege"] = "schnell"
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    def _schraeg_kugel(self):
        """Der Fräser fürs Abzeilen („schön“): eine Kugel – oder ein Torusfräser, wenn er bei
        derselben Grathöhe schneller ist (Zeilenabstand × Vorschub wie im 3D-Schlichten,
        schlichten3d_bahn.zeilenabstand: beim Torus trägt dort die Eckrundung). None ohne beide
        im Magazin."""
        block = self.schlichten3d
        magazin = self.magazin()
        grat = float(block.werte().get("grathoehe", 0.0) or 0.0) or s3b.GRATHOEHE
        beste, leistung = None, 0.0
        for w in block._fraeser:
            if w.art not in (wz.KUGELFRAESER, wz.TORUSFRAESER):
                continue
            if magazin is not None and mg.rang(w, magazin) == mg.NICHT_IM_MAGAZIN:
                continue
            form = ff.von_werkzeug(w)
            einsaetze = block._passende_einsaetze(w, self.werkstoff())
            if form is None or not einsaetze:
                continue
            einsatz = next((e for e in einsaetze if e.art == wz.SCHLICHTEN), einsaetze[0])
            vf = float(js.werte_im_job(w, einsatz, self.job)[1])
            jetzt = s3b.zeilenabstand(s3b._gewoelbt(form), grat) * vf
            if jetzt > leistung + 1e-9:
                beste, leistung = w, jetzt
        return beste

    def _schraeg_kugel_d(self):
        """Der Ø der Kugel, die „Kugel Ø … anlegen“ anlegt (SCHRAEG_KUGEL_REIHE)."""
        vor = self.schruppen3d.fraeser()
        bis = float(vor.durchmesser) if vor is not None and vor.durchmesser > 0 else 10.0
        return next((d for d in SCHRAEG_KUGEL_REIHE if d <= bis + 1e-9), SCHRAEG_KUGEL_REIHE[-1])

    def _schraeg_kugel_anlegen(self):
        """Der Knopf unter „Schön“: eine VHM-Kugel mit Richtwerten in die Werkzeugverwaltung (und
        ins Magazin), das 3D-Schlichten nimmt sie, dann gilt der Weg „schön“."""
        if self.bibliothek is None:
            return
        d = self._schraeg_kugel_d()
        werkzeug = wz.Werkzeug(
            nummer=self.bibliothek.naechste_nummer(),
            name=tr("ba.frage.schraege.kugel.name", d=f"{d:g}"),
            art=wz.KUGELFRAESER,
            durchmesser=d,
            schneiden=2,
            schneidenlaenge=2.0 * d,
            schaft=d,
            schneidstoff=wz.VHM,
        )
        self._werkzeug_anlegen(werkzeug)
        block = self.schlichten3d
        block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        if block.fraeser_setzen(werkzeug):
            block.fraeser_von_hand = True
        self._weg["schraege"] = "schoen"
        if self.job is not None:
            form = vr.modell(self.job).Shape
            self._schraege_verteilen(form)
            self._haken_vorschlagen(form)
        self.vorschau_starten()

    def _schraege_werkzeuge(self, form):
        """Die Werkzeuge des gewählten Wegs: „schön“ – das 3D-Schlichten mit der Kugel (oder dem
        schnelleren Torusfräser, _schraeg_kugel); „schnell“ – der Fasenfräser im Block „Fase“.
        Was man von Hand gewählt hat, bleibt."""
        if not self._schraege_offen(form):
            return
        weg = self._schraeg_weg(form)
        if weg == "schoen":
            block = self.schlichten3d
            kugel = self._schraeg_kugel()
            if kugel is not None and not block.fraeser_von_hand:
                block.fraeser_setzen_selbst(kugel)
        elif weg == "schnell":
            block = self.fase
            werkzeug = self._schraeg_schnell(form)[0]
            if werkzeug is not None and not block.fraeser_von_hand:
                block.fraeser_setzen_selbst(werkzeug)

    def _schraege_waehlen(self, weg):
        """Ein Weg der Frage gewählt: die Flächen neu verteilt, die Haken neu."""
        if self._weg.get("schraege") == weg:
            return
        self._weg["schraege"] = weg
        if self.job is not None:
            form = vr.modell(self.job).Shape
            self._schraege_verteilen(form)
            self._flaechen_zeigen()
        self.vorschau_starten()

    def _schraege_frage_zeigen(self, form):
        """Die Frage „Wie soll die Schräge werden?“ – sichtbar, wenn offene Schrägen gewählt
        sind; „schnell“ nur wählbar, wenn ein Fasenfräser es kann (sonst steht da, was fehlt, mit
        dem Knopf, der einen anlegt); „schön“ sagt, wenn eine Kugel fehlt."""
        frage = self.frage_schraege
        offen = self._schraege_offen(form)
        self._frage_passt("schraege", frage, bool(offen))
        if not offen:
            return
        weg = self._schraeg_weg(form)
        frage.waehlen(weg)
        werkzeug, satz, knopf_ = self._schraeg_schnell(form)
        frage.knoepfe["schnell"].setEnabled(werkzeug is not None)
        texte = []
        if werkzeug is None and satz:
            texte.append(satz)
        ohne_kugel = self._schraeg_kugel() is None
        if ohne_kugel:
            texte.append(
                tr(
                    "ba.frage.schraege.schoen.ohne_kugel",
                    stufe=groesse_zeigen(SCHAFT_STUFE, einheiten.LAENGE, 2) or "0",
                )
            )
            self.schraege_kugel_knopf.setText(
                tr(
                    "ba.frage.schraege.kugel.anlegen",
                    d=groesse_zeigen(self._schraeg_kugel_d(), einheiten.LAENGE, 1) or "0",
                )
            )
        self.schraege_kugel_knopf.setVisible(ohne_kugel)
        self.schraege_hinweis.setText(" ".join(texte))
        self.schraege_hinweis.setVisible(bool(texte))
        self._schraege_knopf_aktion = knopf_[1] if knopf_ else None
        self.schraege_knopf.setText(knopf_[0] if knopf_ else "")
        self.schraege_knopf.setVisible(knopf_ is not None)
        frage.zeiten["gekippt"].setText(tr("ba.frage.schraege.gekippt.zeit"))

    def _schraege_knopf_geklickt(self):
        aktion = getattr(self, "_schraege_knopf_aktion", None)
        if aktion is not None:
            aktion()

    def _schraege_schritte(self, form):
        """Nach dem Rechnen: je Weg hier die Zeit seiner Blöcke an den Schrägen und ihre Wege für
        „Vorschau“ – der gewählte aus den Blöcken, der andere gerechnet (im Nebenrechner, wenn es
        geht)."""
        self._schraege_frage_zeigen(form)
        offen = self._schraege_offen(form)
        if not offen:
            return
        frage = self.frage_schraege
        jetzt = self._schraeg_weg(form)
        woraus = repr((tuple(offen), self._waende_woraus(), repr(self.fase.fraeser())))
        for weg, bloecke in (
            ("schoen", (self.schruppen3d, self.schlichten3d)),
            ("schnell", (self.schruppen3d, self.fase)),
        ):
            eintrag = self._wege.get(("schraege", weg))
            if weg == jetzt:
                fertig = [b for b in bloecke if b.aktiv() and b.vorschau is not None]
                zeit = sum(b.zeit or 0.0 for b in fertig) if fertig else False
                self._wege[("schraege", weg)] = (zeit, [b.vorschau for b in fertig], woraus)
            elif eintrag is None or eintrag[2] != woraus:
                if weg == "schnell" and self._schraeg_schnell(form)[0] is None:
                    self._wege[("schraege", weg)] = (False, [], woraus)
                else:
                    gerechnet = yield from self._schraeg_weg_rechnen(form, weg, offen)
                    self._wege[("schraege", weg)] = (*(gerechnet or (False, [])), woraus)
            frage.zeit_setzen(weg, self._wege[("schraege", weg)][0])
        self._gezeigten_weg_erneuern("schraege", woraus)

    def _schraeg_weg_rechnen(self, form, weg, offen):
        """(Minuten, [Vorschau]) der Blöcke des Wegs `weg` nur an den Schrägen `offen` – ohne den
        Materialstand der Blöcke davor (nur zum Vergleichen der Wege); None, wenn es nicht geht."""
        if weg == "schnell":
            reihe = [
                (self.schruppen3d, self.schruppen3d.fraeser(), {}),
                (self.fase, self._schraeg_schnell(form)[0], {"gross": tuple(offen)}),
            ]
        else:
            reihe = [
                (self.schruppen3d, self.schruppen3d.fraeser(), {}),
                (self.schlichten3d, self._schraeg_kugel() or self.schlichten3d.fraeser(), {}),
            ]
        bahnen, zeit = [], 0.0
        for block, werkzeug, dazu in reihe:
            einsaetze = block._passende_einsaetze(werkzeug, self.werkstoff()) if werkzeug else []
            if not einsaetze:
                return None
            einsatz = next(
                (e for art in block.s.einsatz_reihenfolge for e in einsaetze if e.art == art),
                einsaetze[0],
            )
            _n, vorschub, senkrecht = js.werte_im_job(werkzeug, einsatz, self.job)
            # Mit dem Material, das die Blöcke davor lassen – wie die Blöcke des gewählten Wegs
            # (ohne zählte das 3D-Schruppen am Absatz das ganze Rohteil: 9 statt 5 min).
            stand = yield from self._materialstand_schritte(block, form, flaechen=offen)
            werte = dict(
                block.werte(), vorschub=vorschub, eintauchen=senkrecht, materialstand=stand, **dazu
            )
            if bahnen and stand is not None:
                fraeser_davor = ff.von_werkzeug(reihe[0][1])
                if fraeser_davor is not None:  # das 3D-Schlichten nach dem 3D-Schruppen
                    werte["materialstand"] = mst.mit_bahn(
                        stand, reihe[0][0].s.titel(), bahnen[0].punkte, fraeser_davor
                    )
            auftrag = block._im_hintergrund(self.job, werkzeug, werte, offen, vorschub, senkrecht)
            if auftrag is not None:
                yield auftrag
                gerechnet = _aus_dem_hintergrund(auftrag)
                if gerechnet is None or gerechnet[0] != "ok":
                    return None
                bahn = gerechnet[1][0]
            else:
                try:
                    bahn = block.s.vorschau(self.job, werkzeug, werte, offen)
                except (ValueError, RuntimeError):
                    return None
                yield
            bahnen.append(bahn)
            if vorschub > 0:
                zeit += block.s.zeit(bahn, vorschub, senkrecht)
        return zeit, bahnen

    # --- Eine Kehlnut an der 3-Achs-Fräse: „Wie soll die Rinne werden?“ ------------------------
    # Manuel, 2026-11-28: „naja man kann das 1. auf zwei aufspannungen machen ... einmal von oben
    # fräsen wie du sagst mit einem radien fräser .. oder eben man legt es auf die seite und färt
    # mit nem normalen schaftfräser die runde nut da rein .. je nachdem was es für ein radius ist
    # diese nut .. ich persönlich würde wenn ich eine kugel habe es schätzungsweise von oben
    # fräsen in stufen vll mit versatz .. so das wenn das eine rundung mit einem 10er radius ist
    # .. würde ich das mit einerm runden fräser der nen radius von 4 hat abzeilen wollen“ – und
    # „wenn ich ne runden fröser mit r10 habe .. muss auch das auf einmal durchfräsen angeboten
    # werden .. also erst vorfräsen mit was anderem und dann druchfräsen auser die werte des
    # fräsers erlauben eine vollnut“.

    def _rinne(self, form):
        """Die Kehlnut unter den gewählten Flächen (schlichten3d_bahn.rinne) – nur an der
        3-Achs-Fräse, nicht beim Ändern, nicht an einem STL; sonst None."""
        if self.job is None or self.zu_aendern is not None or not self.gewaehlte:
            return None
        if getattr(self, "schlichten3d", None) is None or self._fuenfachs() or self._ist_stl():
            return None
        schluessel = (id(self.job), tuple(self.gewaehlte), _lage_von(form))
        merk = getattr(self, "_rinne_merk", None)
        if merk is not None and merk[0] == schluessel:
            return merk[1]
        try:
            rinne_ = s3b.rinne(form, self.gewaehlte)
        except Exception as fehler:  # noqa: BLE001 – dann keine Frage
            FreeCAD.Console.PrintLog(f"CAM-Addon: Rinne: {fehler}\n")
            rinne_ = None
        self._rinne_merk = (schluessel, rinne_)
        return rinne_

    def _rinne_kugeln(self):
        """[(Werkzeug, Radius)] der Kugeln (auch ein Torusfräser, dessen Ecke der halbe Ø ist)
        im Magazin, mit Schnittwerten für den Werkstoff – was das 3D-Schlichten nehmen kann."""
        block = self.schlichten3d
        magazin = self.magazin()
        kugeln = []
        for w in block._fraeser:
            if magazin is not None and mg.rang(w, magazin) == mg.NICHT_IM_MAGAZIN:
                continue
            form = ff.von_werkzeug(w)
            if form is None or not form.nur_kugel:
                continue
            if not block._passende_einsaetze(w, self.werkstoff()):
                continue
            kugeln.append((w, float(form.radius)))
        return kugeln

    def _rinne_kugel(self, rinne_, weg):
        """Die Kugel für den Weg `weg`: „oben“ die größte, die kleiner ist als die Rinne (sie
        zeilt ab), „durch“ eine mit ihrem Radius – None ohne."""
        if rinne_ is None:
            return None
        kugeln = self._rinne_kugeln()
        if weg == "durch":
            gleich = [w for w, r in kugeln if s3b.gleicher_radius(r, rinne_.radius)]
            return gleich[0] if gleich else None
        kleiner = [
            (r, i) for i, (_w, r) in enumerate(kugeln) if r < rinne_.radius - s3b.RINNE_GLEICH
        ]
        return kugeln[max(kleiner)[1]][0] if kleiner else None

    def _rinne_tiefe(self, rinne_):
        """mm von der Oberkante des Rohteils bis zum Grund der Rinne."""
        try:
            oben = float(self.job.Stock.Shape.BoundBox.ZMax)
        except Exception:  # noqa: BLE001 – kein Rohteil
            oben = rinne_.oben
        return max(oben - rinne_.unten, 0.0)

    def _rinne_vollnut(self, werkzeug):
        """Der Einsatz „Vollnut“ (werkzeuge.VOLLNUT) von `werkzeug` mit Drehzahl und Vorschub –
        dann fährt die Kugel mit dem Radius der Rinne ohne Vorfräsen; None ohne."""
        if werkzeug is None:
            return None
        einsaetze = self.schlichten3d._passende_einsaetze(werkzeug, self.werkstoff())
        return next((e for e in einsaetze if e.art == wz.VOLLNUT), None)

    def _rinne_vorbelegt(self, rinne_):
        """Der Weg ohne Wahl: „von oben“ mit einer kleineren Kugel (Manuels Weg), sonst „durch“
        mit einer Kugel mit ihrem Radius; ist die Rinne so groß, dass keine Kugel, die der Knopf
        anlegen würde, sinnvoll von oben hineinpasst (RINNE_SEITE_AB), „auf die Seite legen“."""
        if self._rinne_kugel(rinne_, "oben") is not None:
            return "oben"
        if self._rinne_kugel(rinne_, "durch") is not None:
            return "durch"
        if rinne_.radius > RINNE_SEITE_AB and rinne_.stirn is not None:
            return "seite"
        return "oben"

    def _rinne_weg(self, form):
        """Der Weg der Frage, der gilt – None ohne Kehlnut. „Durch“ nur mit einer Kugel mit dem
        Radius der Rinne, „seite“ nur mit einer Stirn, sonst wie vorbelegt."""
        rinne_ = self._rinne(form)
        if rinne_ is None:
            return None
        vorbelegt = self._rinne_vorbelegt(rinne_)
        weg = self._weg.get("rinne") or vorbelegt
        if weg == "durch" and self._rinne_kugel(rinne_, "durch") is None:
            weg = vorbelegt if vorbelegt != "durch" else "oben"
        if weg == "seite" and rinne_.stirn is None:
            weg = "oben"
        return weg

    def _rinne_seite(self, form):
        """Die Flächen der Kehlnut, wenn sie auf der Seite liegend drankommt („seite“) – sonst
        ()."""
        rinne_ = self._rinne(form)
        if rinne_ is None or self._rinne_weg(form) != "seite":
            return ()
        return tuple(rinne_.flaechen)

    def _rinne_durch_stufen(self, rinne_, kugel):
        """„Durch“ mit Vollnut: ob die Kugel selbst in Stufen hinab muss (ap der Vollnut kleiner
        als die Tiefe der Rinne)."""
        vollnut = self._rinne_vollnut(kugel)
        return vollnut is not None and float(vollnut.ap or 0.0) < self._rinne_tiefe(rinne_) - 1e-6

    def _rinne_vorfraeser(self, rinne_):
        """Der Schaftfräser fürs Vorfräsen unter „durch“: der größte, der schmaler ist als die
        Rinne (RINNE_VOR_ANTEIL) – None ohne."""
        breit = rinne_.breite * RINNE_VOR_ANTEIL
        schmal = [
            w
            for w in self.schruppen3d._fraeser
            if w.art == wz.SCHAFTFRAESER and 0 < w.durchmesser <= breit + 1e-6
        ]
        return max(schmal, key=lambda w: w.durchmesser) if schmal else None

    def _rinne_rest(self, rinne_, schaft=None, aufmass=None):
        """mm über dem Grund, bis wohin der Schaftfräser die Rinne vorfräst
        (schlichten3d_bahn.vorfraesen_rest) – darunter fährt die Kugel mit ihrem Radius in
        Schritten (durchfahren mit `rest`). Ohne Schaftfräser 0."""
        r3 = self.schruppen3d
        schaft = schaft if schaft is not None else r3.fraeser()
        if schaft is None or not float(getattr(schaft, "durchmesser", 0.0) or 0.0) > 0:
            return 0.0
        if aufmass is None:
            aufmass = r3.werte().get("aufmass")
            if not aufmass:
                aufmass = r3.s.vorschlag("aufmass", schaft, None) or 0.0
        return s3b.vorfraesen_rest(rinne_, 0.5 * float(schaft.durchmesser), float(aufmass))

    def _rinne_verteilen(self, form):
        """Wer die Kehlnut bekommt: „oben“ das 3D-Schlichten mit der kleineren Kugel in Stufen
        (wie „Entlang fahren“, _entlang_verteilen); „durch“ das 3D-Schlichten mit der Kugel mit
        ihrem Radius einmal durch, davor das 3D-Schruppen mit dem Schaftfräser in Stufen längs
        der Rinne (_Schruppen3D.rinne_vor) – ohne, wenn die Kugel die Vollnut darf; „seite“ eine
        eigene Aufspannung (_schraege, _schraege_gruppen)."""
        rinne_ = self._rinne(form)
        weg = self._rinne_weg(form)
        r3 = self.schruppen3d.s
        durch = weg == "durch"
        kugel = self._rinne_kugel(rinne_, "durch") if durch else None
        vollnut = durch and self._rinne_vollnut(kugel) is not None
        # Ohne Schaftfräser fürs Vorfräsen geht die Kugel selbst in Stufen hinab – nie die ganze
        # Tiefe in einem Zug.
        vorfraesen = durch and not vollnut and self._rinne_vorfraeser(rinne_) is not None
        self.schlichten3d.s.ohne_stufen = vorfraesen or (
            vollnut and not self._rinne_durch_stufen(rinne_, kugel)
        )
        vor = frozenset(rinne_.flaechen) if vorfraesen else frozenset()
        r3.rinne_vor = vor
        if vor:
            r3.entlang = frozenset(r3.entlang) - vor

    def _rinne_werkzeuge(self, form):
        """Die Werkzeuge des Wegs: die Kugel im 3D-Schlichten (Einsatz „Vollnut“, wenn sie ihn
        hat und durchfährt); fürs Vorfräsen ein Schaftfräser, der schmaler ist als die Rinne
        (RINNE_VOR_ANTEIL). Was man von Hand gewählt hat, bleibt."""
        weg = self._rinne_weg(form)
        block = self.schlichten3d
        vollnut = False
        if weg in ("oben", "durch"):
            rinne_ = self._rinne(form)
            kugel = self._rinne_kugel(rinne_, weg)
            if kugel is not None and not block.fraeser_von_hand:
                block.fraeser_setzen_selbst(kugel)
            vollnut = weg == "durch" and self._rinne_vollnut(block.fraeser()) is not None
            r3 = self.schruppen3d
            jetzt = r3.fraeser()
            breit = rinne_.breite * RINNE_VOR_ANTEIL
            if (
                r3.s.rinne_vor
                and not r3.fraeser_von_hand
                and (jetzt is None or jetzt.durchmesser > breit + 1e-6)
            ):
                schmal = self._rinne_vorfraeser(rinne_)
                if schmal is not None:
                    r3.fraeser_setzen_selbst(schmal)
        if vollnut != block.s.vollnut:
            block.s.vollnut = vollnut
            block.einsatz_fuellen(self.werkstoff())

    def _rinne_waehlen(self, weg):
        """Ein Weg der Frage gewählt: die Flächen neu verteilt, Haken und Werkzeuge neu."""
        if self._weg.get("rinne") == weg:
            return
        self._weg["rinne"] = weg
        if self.job is not None:
            form = vr.modell(self.job).Shape
            self._schraege_verteilen(form)
            self._flaechen_zeigen()
        self.vorschau_starten()

    def _rinne_kugel_d(self, rinne_, weg):
        """Der Ø der Kugel, die „Kugel Ø … anlegen“ unter dem Weg `weg` anlegt: „durch“ der Ø
        der Rinne, „oben“ aus RINNE_KUGEL_REIHE die größte bis RINNE_KUGEL_ANTEIL × ihr Radius
        (Manuels Beispiel: Rinne R 10, Kugel R 4)."""
        if weg == "durch":
            return round(2.0 * rinne_.radius, 3)
        grenze = RINNE_KUGEL_ANTEIL * rinne_.radius + 1e-9
        return next((d for d in RINNE_KUGEL_REIHE if d <= grenze), RINNE_KUGEL_REIHE[-1])

    def _rinne_kugel_anlegen(self, weg):
        """Der Knopf unter „von oben“ oder „durch“: die Kugel mit Richtwerten in die
        Werkzeugverwaltung (und ins Magazin); das 3D-Schlichten nimmt sie, der Weg gilt."""
        if self.bibliothek is None or self.job is None:
            return
        form = vr.modell(self.job).Shape
        rinne_ = self._rinne(form)
        if rinne_ is None:
            return
        d = self._rinne_kugel_d(rinne_, weg)
        werkzeug = wz.Werkzeug(
            nummer=self.bibliothek.naechste_nummer(),
            name=tr("ba.frage.schraege.kugel.name", d=f"{d:g}"),
            art=wz.KUGELFRAESER,
            durchmesser=d,
            schneiden=2,
            schneidenlaenge=max(2.0 * d, self._rinne_tiefe(rinne_) + 2.0),
            schaft=d,
            schneidstoff=wz.VHM,
        )
        self._werkzeug_anlegen(werkzeug)
        block = self.schlichten3d
        block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        if block.fraeser_setzen(werkzeug):
            block.fraeser_von_hand = True
        self._weg["rinne"] = weg
        self._schraege_verteilen(form)
        self._haken_vorschlagen(form)
        self.vorschau_starten()

    def _rinne_frage_zeigen(self, form):
        """Die Frage „Wie soll die Rinne werden?“ – sichtbar mit einer Kehlnut; je Weg ein kurzer
        Satz mit dem Werkzeug; „durch“ nur wählbar mit einer Kugel mit ihrem Radius; was fehlt,
        steht darunter mit dem Knopf, der die Kugel anlegt."""
        frage = self.frage_rinne
        rinne_ = self._rinne(form)
        self._frage_passt("rinne", frage, rinne_ is not None)
        for zeigen in self.rinne_knoepfe.values():
            zeigen.hide()
        if rinne_ is None:
            self.rinne_hinweis.hide()
            return
        weg = self._rinne_weg(form)
        frage.waehlen(weg)
        # Überall der Ø wie im Knopf und in der Werkzeugliste – nicht R und Ø gemischt.
        d = groesse_zeigen(2.0 * rinne_.radius, einheiten.LAENGE, 1) or "0"
        oben = self._rinne_kugel(rinne_, "oben")
        durch = self._rinne_kugel(rinne_, "durch")
        frage.knoepfe["durch"].setEnabled(durch is not None)
        texte = []
        if oben is not None:
            kurz = tr("ba.frage.rinne.oben.kurz", werkzeug=wz.nummer_text(oben))
        else:
            kurz = tr("ba.frage.rinne.oben.kurz_ohne")
            texte.append(tr("ba.frage.rinne.oben.fehlt", d=d))
            self._rinne_knopf("oben", rinne_)
        frage.satz_setzen("oben", tr("ba.frage.rinne.oben.satz"), kurz)
        if durch is None:
            kurz = tr("ba.frage.rinne.durch.kurz_ohne", d=d)
            texte.append(tr("ba.frage.rinne.durch.fehlt", d=d))
            self._rinne_knopf("durch", rinne_)
        elif self._rinne_vollnut(durch) is not None:
            kurz = tr("ba.frage.rinne.durch.vollnut", werkzeug=wz.nummer_text(durch))
        else:
            kurz = tr("ba.frage.rinne.durch.kurz", werkzeug=wz.nummer_text(durch))
        frage.satz_setzen("durch", tr("ba.frage.rinne.durch.satz"), kurz)
        frage.knoepfe["seite"].setEnabled(rinne_.stirn is not None)
        if rinne_.stirn is None:
            kurz = tr("ba.frage.rinne.seite.ohne")
        else:
            kurz = tr("ba.frage.rinne.seite.kurz", name=rinne_.stirn)
        frage.satz_setzen("seite", tr("ba.frage.rinne.seite.satz"), kurz)
        frage.zeiten["seite"].setText(tr("ba.frage.schraege.gekippt.zeit"))
        self.rinne_hinweis.setText(" ".join(texte))
        self.rinne_hinweis.setVisible(bool(texte))

    def _rinne_knopf(self, weg, rinne_):
        """Zeigt „Kugel Ø … anlegen“ unter dem Weg `weg`."""
        d = groesse_zeigen(self._rinne_kugel_d(rinne_, weg), einheiten.LAENGE, 1) or "0"
        zeigen = self.rinne_knoepfe[weg]
        zeigen.setText(tr("ba.frage.schraege.kugel.anlegen", d=d))
        zeigen.show()

    def _rinne_schritte(self, form):
        """Nach dem Rechnen: je Weg die Zeit seiner Blöcke an der Rinne und ihre Wege für
        „Vorschau“ – der gewählte aus den Blöcken, der andere gerechnet."""
        self._rinne_frage_zeigen(form)
        rinne_ = self._rinne(form)
        if rinne_ is None:
            return
        frage = self.frage_rinne
        jetzt = self._rinne_weg(form)
        woraus = repr(
            (
                tuple(rinne_.flaechen),
                tuple(w.kennung for w, _r in self._rinne_kugeln()),
                repr(self.schruppen3d.fraeser()),
                repr(sorted(self.schlichten3d.werte().items())),
            )
        )
        for weg in ("oben", "durch"):
            eintrag = self._wege.get(("rinne", weg))
            if weg == jetzt:
                bloecke = (self.schlichten3d,)
                if self.schruppen3d.s.rinne_vor:
                    bloecke = (self.schruppen3d, self.schlichten3d)
                fertig = [b for b in bloecke if b.aktiv() and b.vorschau is not None]
                zeit = sum(b.zeit or 0.0 for b in fertig) if fertig else False
                self._wege[("rinne", weg)] = (zeit, [b.vorschau for b in fertig], woraus)
            elif eintrag is None or eintrag[2] != woraus:
                if self._rinne_kugel(rinne_, weg) is None:
                    self._wege[("rinne", weg)] = (False, [], woraus)
                else:
                    gerechnet = yield from self._rinne_weg_rechnen(weg, rinne_)
                    self._wege[("rinne", weg)] = (*(gerechnet or (False, [])), woraus)
            frage.zeit_setzen(weg, self._wege[("rinne", weg)][0])
        self._gezeigten_weg_erneuern("rinne", woraus)

    def _rinne_weg_rechnen(self, weg, rinne_):
        """(Minuten, [Vorschau]) des Wegs `weg` nur an der Rinne – None, wenn es nicht geht."""
        kugel = self._rinne_kugel(rinne_, weg)
        flaechen = list(rinne_.flaechen)
        if weg == "oben":
            reihe = [(self.schlichten3d, kugel, {"ohne_stufen": False}, ())]
        elif self._rinne_vollnut(kugel) is not None:
            stufen = self._rinne_durch_stufen(rinne_, kugel)
            reihe = [(self.schlichten3d, kugel, {"ohne_stufen": not stufen}, (wz.VOLLNUT,))]
        else:
            schaft = self._rinne_vorfraeser(rinne_)
            if schaft is None:
                reihe = [(self.schlichten3d, kugel, {"ohne_stufen": False}, ())]
            else:
                reihe = [
                    (self.schruppen3d, schaft, {"rinne_vor": True}, ()),
                    (self.schlichten3d, kugel, {"ohne_stufen": True}, ()),
                ]
        bahnen, zeit = [], 0.0
        vor_aufmass = None  # das Aufmaß des Vorfräsens (der erste Block der Reihe)
        for block, werkzeug, dazu, zuerst in reihe:
            einsaetze = block._passende_einsaetze(werkzeug, self.werkstoff()) if werkzeug else []
            if not einsaetze:
                return None
            arten = tuple(zuerst) + tuple(block.s.einsatz_reihenfolge)
            einsatz = next((e for art in arten for e in einsaetze if e.art == art), einsaetze[0])
            _n, vorschub, senkrecht = js.werte_im_job(werkzeug, einsatz, self.job)
            werte = dict(block.werte(), vorschub=vorschub, eintauchen=senkrecht, **dazu)
            if block is self.schruppen3d:
                for feld in ("zustellung", "aufmass"):
                    if not werte.get(feld):
                        werte[feld] = block.s.vorschlag(feld, werkzeug, einsatz)
                vor_aufmass = werte["aufmass"]
            elif dazu.get("ohne_stufen") and weg == "durch" and len(reihe) > 1:
                werte["rinne_rest"] = self._rinne_rest(rinne_, reihe[0][1], vor_aufmass)
            auftrag = block._im_hintergrund(
                self.job, werkzeug, werte, flaechen, vorschub, senkrecht
            )
            if auftrag is not None:
                yield auftrag
                gerechnet = _aus_dem_hintergrund(auftrag)
                if gerechnet is None or gerechnet[0] != "ok":
                    return None
                bahn = gerechnet[1][0]
            else:
                try:
                    bahn = block.s.vorschau(self.job, werkzeug, werte, flaechen)
                except (ValueError, RuntimeError):
                    return None
                yield
            bahnen.append(bahn)
            if vorschub > 0:
                zeit += block.s.zeit(bahn, vorschub, senkrecht)
        return zeit, bahnen

    # --- Eine Nut so breit wie ein Fräser: „Wie soll die Nut werden?“ --------------------------
    # Manuel, 2026-11-28, zum Hals der T-Nut (12 breit, 14 tief, Ø 12 im Magazin): „14 tief auf
    # einmal wird er nicht packen... Aber gibt dem User doch die Entscheidung an die Hand denken
    # mehrere Durchgänge sind sinnvoll aber ich denke auch mit kleinem Fräser und hin und
    # herfahren ist sinnvoll vor allem wenn's passen muss kann man das mit Aufmaß erstmal fahren
    # dann messen dann aufnfetig mass fahren...“

    def _nut_fraeserliste(self):
        """Die Fräser, die der Block Nut nehmen kann – im Magazin, mit Schnittwerten."""
        block = self.nut
        magazin = self.magazin()
        liste = []
        for w in block._fraeser:
            if magazin is not None and mg.rang(w, magazin) == mg.NICHT_IM_MAGAZIN:
                continue
            if block._passende_einsaetze(w, self.werkstoff()):
                liste.append(w)
        return liste

    def _nut_breit(self, form):
        """(Nut, passender Fräser, kleinerer Fräser oder None) – die schmalste gewählte Nut, für
        die ein Fräser im Magazin so breit ist wie sie oder nur wenig schmaler (nut_bahn.verfahren
        ohne Aufmaß: „vollnut“); der kleinere fräst sie mit dem Aufmaß in Bögen. None ohne solche
        Nut, beim Ändern, an einem STL, ohne angehakte Nut."""
        if self.job is None or self.zu_aendern is not None or not self.gewaehlte:
            return None
        if getattr(self, "nut", None) is None or not self.nut.aktiv() or self._ist_stl():
            return None
        liste = self._nut_fraeserliste()
        schluessel = (
            id(self.job),
            tuple(self.gewaehlte),
            _lage_von(form),
            tuple(w.kennung for w in liste),
        )
        merk = getattr(self, "_nut_breit_merk", None)
        if merk is not None and merk[0] == schluessel:
            return merk[1]
        try:
            namen = self.nut.s.flaechen_fuer(form, self.gewaehlte)
            nuten = nb.nuten(form, namen) if namen else []
        except Exception as fehler:  # noqa: BLE001 – dann keine Frage
            FreeCAD.Console.PrintLog(f"CAM-Addon: Nut so breit wie der Fräser: {fehler}\n")
            nuten = []
        beste = None
        for n in nuten:
            if n.ring:
                continue
            passend = [w for w in liste if nb.verfahren(n, w.durchmesser / 2, 0.0) == "vollnut"]
            if not passend:
                continue
            p = max(passend, key=lambda w: w.durchmesser)
            klein = [
                w
                for w in liste
                if w.durchmesser < p.durchmesser - 1e-6
                and nb.verfahren(n, w.durchmesser / 2, nu.AUFMASS) == "boegen"
            ]
            k = max(klein, key=lambda w: w.durchmesser) if klein else None
            if beste is None or n.radius < beste[0].radius:
                beste = (n, p, k)
        self._nut_breit_merk = (schluessel, beste)
        return beste

    def _nut_passung(self):
        """Soll es passen – ist bei „Schlichten danach“ „Passung – erst vorfräsen“ angehakt?"""
        haken = self.schlichten_danach.haken_felder.get("passung")
        return bool(haken is not None and haken.isChecked())

    def _nut_vorbelegt(self, breit):
        """Der Weg ohne Wahl: der passende Fräser in Zustellungen – so fräste das Addon eine Nut
        in Fräserbreite bis 0.407 (der Ø 12 in der Nut 12,1 in voller Breite). „Mit Aufmaß“ nur,
        wenn ein kleinerer Fräser da ist UND es passen soll (Manuel, 2026-11-28: „vor allem
        wenn's passen muss kann man das mit Aufmaß erstmal fahren dann messen dann aufnfetig
        mass fahren“). Bis zum Zweifler galt „klein“, sobald ein kleinerer im Magazin war: An
        drei Nuten 12,1/13/15 × 14 wurden aus 10 min 32, an der Leiste mit T-Nut aus knapp 3
        etwa 11 – still, ohne dass jemand Passung wollte."""
        return "klein" if breit[2] is not None and self._nut_passung() else "passend"

    def _nut_weg(self, form):
        """Der Weg der Frage, der gilt – None ohne Nut so breit wie ein Fräser. „Klein“ nur mit
        einem kleineren Fräser, sonst „passend“."""
        breit = self._nut_breit(form)
        if breit is None:
            return None
        weg = self._weg.get("nut") or self._nut_vorbelegt(breit)
        if weg == "klein" and breit[2] is None:
            weg = "passend"
        return weg

    def _nut_werkzeuge(self, form):
        """Die Werkzeuge des Wegs im Block Nut: „passend“ der Fräser so breit wie die Nut, in
        voller Breite (Einsatz „Vollnut“ zuerst), ohne Aufmaß (_Nut.passend) – in Lagen von
        höchstens nut_bahn._vollnut_ap; „klein“ der kleinere mit dem Aufmaß, danach „Schlichten
        danach“ mit Leergang und Messstopp. Was man von Hand gewählt hat, bleibt."""
        block = self.nut
        breit = self._nut_breit(form)
        passend = False
        if breit is not None:
            weg = self._nut_weg(form)
            ziel = breit[1] if weg == "passend" else breit[2]
            if ziel is not None and not block.fraeser_von_hand:
                block.fraeser_setzen_selbst(ziel)
            passend = weg == "passend"
        jetzt = block.fraeser()
        vollnut = block.s.vollnut
        if breit is not None and jetzt is not None:
            aufmass = 0.0 if passend else nu.AUFMASS
            vollnut = nb.verfahren(breit[0], jetzt.durchmesser / 2, aufmass) == "vollnut"
        if passend != block.s.passend or vollnut != block.s.vollnut:
            block.s.passend = passend
            block.s.vollnut = vollnut
            block.einsatz_fuellen(self.werkstoff())
        self._nut_frage_zeigen(form)

    def _nut_waehlen(self, weg):
        """Ein Weg der Frage gewählt: Fräser, Aufmaß und „Schlichten danach“ neu."""
        if self._weg.get("nut") == weg:
            return
        self._weg["nut"] = weg
        if self.job is not None:
            form = vr.modell(self.job).Shape
            self._nut_werkzeuge(form)
        self.vorschau_starten()

    def _nut_tiefe(self, nut):
        """mm von der Oberkante des Rohteils bis zum Grund der Nut."""
        try:
            oben = float(self.job.Stock.Shape.BoundBox.ZMax)
        except Exception:  # noqa: BLE001 – kein Rohteil
            oben = nut.z_oben
        return max(oben - nut.z_unten, 0.0)

    def _nut_lagen(self, nut, werkzeug):
        """So viele Durchgänge fährt der passende Fräser in voller Breite (nut_bahn._vollnut_ap:
        das ap seines Einsatzes, höchstens VOLLNUT_AP · D und die Schneide)."""
        einsaetze = self.nut._passende_einsaetze(werkzeug, self.werkstoff())
        einsatz = next(
            (e for a in (wz.VOLLNUT, wz.SCHRUPPEN, wz.DYNAMISCH) for e in einsaetze if e.art == a),
            None,
        )
        d = float(werkzeug.durchmesser)
        ap = float(einsatz.ap) if einsatz is not None and einsatz.ap > 0 else d
        ap = min(ap, nb.VOLLNUT_AP * d)
        if werkzeug.schneidenlaenge:
            ap = min(ap, float(werkzeug.schneidenlaenge))
        return max(1, math.ceil(self._nut_tiefe(nut) / max(ap, 1e-3) - 1e-9))

    @staticmethod
    def _nut_klein_d(nut):
        """Der Ø, den „Fräser Ø … anlegen“ anlegt: der größte aus NUT_KLEIN_REIHE, der die Nut mit
        dem Aufmaß in Bögen fräst."""
        for d in NUT_KLEIN_REIHE:
            if nb.verfahren(nut, d / 2, nu.AUFMASS) == "boegen":
                return d
        return NUT_KLEIN_REIHE[-1]

    def _nut_frage_zeigen(self, form):
        """Die Frage „Wie soll die Nut werden?“ – sichtbar mit einer Nut so breit wie ein Fräser;
        je Weg ein kurzer Satz mit dem Werkzeug; „klein“ nur wählbar mit einem kleineren Fräser,
        sonst steht darunter, was fehlt, mit dem Knopf, der ihn anlegt."""
        frage = self.frage_nut
        breit = self._nut_breit(form)
        self._frage_passt("nut", frage, breit is not None)
        self.nut_hinweis.hide()
        self.nut_knopf.hide()
        if breit is None:
            return
        n, p, k = breit
        frage.waehlen(self._nut_weg(form))
        kurz = tr("ba.frage.nut.passend.kurz", werkzeug=wz.nummer_text(p), n=self._nut_lagen(n, p))
        frage.satz_setzen("passend", tr("ba.frage.nut.passend.satz"), kurz)
        frage.knoepfe["klein"].setEnabled(k is not None)
        aufmass = groesse_zeigen(nu.AUFMASS, einheiten.LAENGE, 2) or "0"
        if k is not None:
            kurz = tr("ba.frage.nut.klein.kurz", werkzeug=wz.nummer_text(k), aufmass=aufmass)
        else:
            kurz = tr("ba.frage.nut.klein.kurz_ohne")
            d = groesse_zeigen(self._nut_klein_d(n), einheiten.LAENGE, 1) or "0"
            breite = groesse_zeigen(2 * n.radius, einheiten.LAENGE, 1) or "0"
            self.nut_hinweis.setText(tr("ba.frage.nut.klein.fehlt", breite=breite))
            self.nut_hinweis.show()
            self.nut_knopf.setText(tr("ba.frage.nut.anlegen", d=d))
            self.nut_knopf.show()
        frage.satz_setzen("klein", tr("ba.frage.nut.klein.satz"), kurz)

    def _nut_fraeser_anlegen(self):
        """Der Knopf unter „mit Aufmaß“: ein Schaftfräser kleiner als die Nut mit Richtwerten in
        die Werkzeugverwaltung (und ins Magazin); der Weg gilt, die Nut nimmt ihn."""
        if self.bibliothek is None or self.job is None:
            return
        form = vr.modell(self.job).Shape
        breit = self._nut_breit(form)
        if breit is None:
            return
        n = breit[0]
        d = self._nut_klein_d(n)
        werkzeug = wz.Werkzeug(
            nummer=self.bibliothek.naechste_nummer(),
            name=tr("ba.frage.nut.fraeser.name", d=f"{d:g}"),
            art=wz.SCHAFTFRAESER,
            durchmesser=d,
            schneiden=4 if d >= 6 else 3,
            schneidenlaenge=max(2.0 * d, self._nut_tiefe(n) + 2.0),
            schaft=d,
            schneidstoff=wz.VHM,
        )
        self._weg["nut"] = "klein"
        self._werkzeug_anlegen(werkzeug)
        block = self.nut
        block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        self._nut_breit_merk = None
        if block.fraeser_setzen(werkzeug):
            block.fraeser_von_hand = False
        self._nut_werkzeuge(form)
        self.vorschau_starten()

    def _nut_schritte(self, form):
        """Nach dem Rechnen: je Weg die Zeit an der Nut und seine Wege für „Vorschau“ – beide
        gleich gerechnet (_nut_weg_rechnen: die Nut, beim kleineren Fräser die Wände dazu), nicht
        aus den Blöcken: „Schlichten danach“ macht oft mehr Wände fertig (die Außenwände neben dem
        Räumen bis durch) – der gewählte Weg sah sonst um sie langsamer aus (Szenario nut_wege:
        4 statt 2 min)."""
        self._nut_frage_zeigen(form)
        breit = self._nut_breit(form)
        if breit is None:
            return
        n, p, k = breit
        frage = self.frage_nut
        haken = {f: v for f, v in self.nut.werte().items() if isinstance(v, bool)}
        woraus = repr(
            (
                n.waende,
                p.kennung,
                getattr(k, "kennung", None),
                repr(sorted(haken.items())),
                bool(self.schlichten_danach.werte().get("leergang", True)),
                self.werkstoff(),
            )
        )
        for weg in ("passend", "klein"):
            eintrag = self._wege.get(("nut", weg))
            if eintrag is None or eintrag[2] != woraus:
                werkzeug = p if weg == "passend" else k
                if werkzeug is None:
                    self._wege[("nut", weg)] = (False, [], woraus)
                else:
                    gerechnet = yield from self._nut_weg_rechnen(weg, werkzeug, n)
                    self._wege[("nut", weg)] = (*(gerechnet or (False, [])), woraus)
            frage.zeit_setzen(weg, self._wege[("nut", weg)][0])
        self._gezeigten_weg_erneuern("nut", woraus)

    def _nut_weg_rechnen(self, weg, werkzeug, nut):
        """(Minuten, [Vorschau]) des Wegs `weg` nur an der Nut – None, wenn es nicht geht. „Klein“
        mit dem Schlichtzug an den Wänden (eine Kontur mit Breite = Aufmaß), mit Leergang davor
        zweimal – wie „Schlichten danach“ es fährt."""
        block = self.nut
        flaechen = list(nut.waende)
        einsaetze = block._passende_einsaetze(werkzeug, self.werkstoff())
        if not einsaetze:
            return None
        if weg == "passend":
            arten = (wz.VOLLNUT, wz.SCHRUPPEN, wz.DYNAMISCH)
        else:
            arten = (wz.DYNAMISCH, wz.SCHRUPPEN, wz.VOLLNUT)
        einsatz = next((e for a in arten for e in einsaetze if e.art == a), einsaetze[0])
        _n, vorschub, senkrecht = js.werte_im_job(werkzeug, einsatz, self.job)
        aufmass = 0.0 if weg == "passend" else nu.AUFMASS
        werte = dict(block.werte(), vorschub=vorschub, eintauchen=senkrecht, vorbohren=False)
        werte["zustellung"] = block.s.vorschlag("zustellung", werkzeug, einsatz)
        werte["zeilenabstand"] = block.s.vorschlag("zeilenabstand", werkzeug, einsatz)
        werte["aufmass"] = aufmass
        werte["schlichten"] = False
        try:
            bahn = block.s.vorschau(self.job, werkzeug, werte, flaechen)
        except (ValueError, RuntimeError):
            return None
        yield
        bahnen = [bahn]
        zeit = block.s.zeit(bahn, vorschub, senkrecht) if vorschub > 0 else 0.0
        if weg == "klein":
            schlicht = next((e for e in einsaetze if e.art == wz.SCHLICHTEN), einsatz)
            _n, vf, vs_ = js.werte_im_job(werkzeug, schlicht, self.job)
            schneide = float(werkzeug.schneidenlaenge or 0.0)
            try:
                wand = ko.vorschau(
                    self.job, self.job.Model.Group, ff.von_werkzeug(werkzeug),
                    schneide or self._nut_tiefe(nut), aufmass, aufmass, True, flaechen,
                    breite=aufmass, schneidenlaenge=schneide,
                    eintauchwinkel=_eintauchwinkel(werkzeug),
                )  # fmt: skip
            except ValueError:
                wand = None
            yield
            if wand is not None:
                bahnen.append(wand)
                mal = 2 if self.schlichten_danach.werte().get("leergang", True) else 1
                zeit += mal * self.kontur.s.zeit(wand, vf, vs_) if vf > 0 else 0.0
        return zeit, bahnen

    def _geschwenkt(self, form):
        """Die gewählten Flächen, die nach „Anlegen“ woanders drankommen (_schraege_gruppen) – an
        der 3-Achs-Fräse nur mit „Bahnen dafür anlegen und im Einrichtblatt notieren“."""
        if not self._schraege(form) and not self._spindel_quer():
            return []
        if not self._fuenfachs() and not self.gekippt_haken.isChecked():
            return []
        return [name for r in self._schraege_gruppen(form) for name in r.flaechen]

    def _unter_dem_rand_an(self):
        """Ist im 3D-Schlichten „Unter dem Rand“ angehakt?"""
        kasten = getattr(self, "schlichten3d", None)
        kasten = kasten.haken_felder.get("hinterschnitt") if kasten is not None else None
        return kasten is not None and kasten.isChecked()

    def _schraege_gruppen(self, form):
        """[zugang.Richtung] – die schrägen Flächen (_schraege) je Richtung, die flachste zuerst,
        mit den Wänden ihrer Tasche: Eine gewählte Fläche, die an eine Fläche der Richtung grenzt
        und quer zu ihr steht (eben mit der Normalen senkrecht zur Richtung, ein Zylinder mit
        der Achse längs – eine Ecke), ist eine Wand dort, auch wenn sie im Grundjob senkrecht
        steht. Sonst bekäme jede schräge Wand der Tasche in der Schräge ihre eigene Ebene, und
        die senkrechten blieben im Grundjob (wie zugang: die Wand geht zu ihrer Tasche)."""
        schraege = self._schraege(form)
        # Nicht „quer“: So heißt unten die Prüfung einer Wand (eine Funktion – immer wahr).
        waagerecht = self._spindel_quer()
        if not schraege and not waagerecht:
            return []
        schluessel = (
            id(self.job),
            tuple(self.gewaehlte),
            tuple(self.kanten),
            tuple(schraege),
            waagerecht,
            _lage_von(form),
            self._unter_dem_rand_an(),
        )
        merk = getattr(self, "_gruppen_merk", None)
        if merk is not None and merk[0] == schluessel:
            return [zg.Richtung(r.achse, list(r.flaechen), r.stellung, r.stirn) for r in merk[1]]
        kanten = {}
        for name in self.gewaehlte:
            nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
            if 0 <= nummer < ft.anzahl(form):
                kanten[name] = {k.hashCode() for k in ft.flaeche(form, nummer).Edges}

        def grenzt(name, r):
            return any(kanten.get(name, set()) & kanten.get(f, set()) for f in r.flaechen)

        def quer(name, r):
            achse = FreeCAD.Vector(*r.achse)
            nummer = int(name[4:]) - 1
            flaeche = ft.flaeche(form, nummer)
            if type(flaeche.Surface).__name__ == "Cylinder":
                return abs(abs(FreeCAD.Vector(flaeche.Surface.Axis).dot(achse)) - 1.0) < 1e-6
            n = _aussennormale(form, name)
            return n is not None and abs(n.dot(achse)) < 1e-6

        def darueber(name, r):
            """Steht die Wand über einer ebenen Fläche der Richtung, an die sie grenzt (dem Boden
            einer Tasche darin) – nicht nur darunter wie die Seiten eines Keils unter der Schräge,
            die zum Grundjob gehören? Grenzt sie an keine (eine Ecke zwischen zwei Wänden), gilt
            sie wie diese. Gegen jede angrenzende, nicht gegen die erste Fläche: Sind Boden und
            Schräge darüber gewählt, steht die Wand unter der Schräge, aber über dem Boden."""
            achse = FreeCAD.Vector(*r.achse)
            try:
                mitte = ft.flaeche(form, int(name[4:]) - 1).CenterOfMass
            except Exception:  # noqa: BLE001
                return False
            eben = []
            for f in r.flaechen:
                n = _aussennormale(form, f)
                if n is None or (n - achse).Length >= zg.GLEICH:
                    continue
                if kanten.get(name, set()) & kanten.get(f, set()):
                    eben.append(f)
            if not eben:
                return True
            for f in eben:
                try:
                    unten = ft.flaeche(form, int(f[4:]) - 1).CenterOfMass
                except Exception:  # noqa: BLE001
                    continue
                if (mitte - unten).dot(achse) > 1e-6:
                    return True
            return False

        def wand_von(name):
            return next(
                (r for r in richtungen if quer(name, r) and grenzt(name, r) and darueber(name, r)),
                None,
            )

        richtungen = []
        seite = self._rinne_seite(form)
        schraege = [name for name in schraege if name not in seite]
        for name in sorted(schraege, key=lambda n: _schwenkwinkel(form, n) or 0.0):
            n = _schwenkachse(form, name)
            if n is None:
                continue
            gleich = next(
                (r for r in richtungen if (FreeCAD.Vector(*r.achse) - n).Length < zg.GLEICH),
                None,
            )
            wand = wand_von(name)
            if gleich is not None:
                gleich.flaechen.append(name)
            elif wand is not None:
                wand.flaechen.append(name)
            else:
                richtungen.append(zg.Richtung(achse=(n.x, n.y, n.z), flaechen=[name], stirn=name))
        # Die übrigen gewählten Wände und Ecken der Taschen dazu – reihum, eine Ecke grenzt oft
        # nur an Wände.
        uebrig = [n for n in self.gewaehlte if n not in schraege and n not in seite and n in kanten]
        weiter = True
        while weiter:
            weiter = False
            for name in list(uebrig):
                r = wand_von(name)
                if r is not None:
                    r.flaechen.append(name)
                    uebrig.remove(name)
                    weiter = True
        if seite:
            # Die Kehlnut auf der Seite: ihre Stirn (quer zur Rinne) oben, die Rinne senkrecht –
            # dort fräst sie ein Schaftfräser als Kontur (Manuel, 2026-11-28: „man legt es auf
            # die seite und färt mit nem normalen schaftfräser die runde nut da rein“). Erst nach
            # den Wänden: Die Oberseite grenzt an die Rinne und stünde quer zu ihr.
            stirn = self._rinne(form).stirn
            n = _aussennormale(form, stirn)
            richtungen.append(zg.Richtung(achse=(n.x, n.y, n.z), flaechen=list(seite), stirn=stirn))
        if waagerecht:
            # Die Spindel steht waagerecht: Auch was von oben gefräst wird, kommt in eine Ebene –
            # ohne die Flächen der Flanke (die schwenkt simultan) und mit den Kanten.
            fuenf = self._fuenfachs()  # die Flanke gibt es nur an der 5-Achs-Fräse
            # Ebenso die Flächen unter dem Rand, wenn die Kugel sie gekippt schlichtet.
            unter = s3op.hb.ueberdeckte(form, uebrig) if fuenf and self._unter_dem_rand_an() else ()
            oben = [
                n for n in uebrig if not (fuenf and (self.flanke.s.passt(form, n) or n in unter))
            ]
            oben += list(self.kanten)
            if not self.gewaehlte and not self.kanten:
                oben = hf.oberseite(form)  # nichts angeklickt: die Oberseite, wie die Blöcke
            if oben:
                richtungen.insert(0, zg.Richtung(achse=(0.0, 0.0, 1.0), flaechen=oben))
        self._gruppen_merk = (schluessel, richtungen)
        return [zg.Richtung(r.achse, list(r.flaechen), r.stellung, r.stirn) for r in richtungen]

    def _nur_geschwenkt(self, form):
        """Kommen alle gewählten Flächen woanders dran? Dann legt „Anlegen“ hier nichts an. Ohne
        Wahl nur an einer Maschine mit waagerechter Spindel: Die Oberseite kommt in die Ebene
        „von oben“ (_schraege_gruppen)."""
        if not self.gewaehlte and not self.kanten:
            return self._spindel_quer() and bool(self._geschwenkt(form))
        dort = set(self._geschwenkt(form))
        return set(self.gewaehlte) <= dort and set(self.kanten) <= dort

    def _schraege_richtungen(self, form):
        """[zugang.Richtung] der Flächen aus _geschwenkt (_schraege_gruppen) – ihre erste Fläche
        die Stirn; leer, wenn sie hier nicht woanders hingehen."""
        return self._schraege_gruppen(form) if self._geschwenkt(form) else []

    def _gekippt_umgeschaltet(self):
        self._flaechen_zeigen()
        self.vorschau_starten()

    def _ist_stl(self):
        """Ist das Teil im Job ein Körper aus einem STL (stl_teil.daten – je Form gemerkt)? Dann
        ist jedes Dreieck eine Fläche, und der Assistent fragt nicht Fläche für Fläche nach Nut,
        Bohrung, Wand … (P-2026-10-11-103)."""
        if self.job is None:
            return False
        from . import stl_teil

        return stl_teil.daten(vr.modell(self.job).Shape) is not None

    def flaeche_umschalten(self, name):
        """Nimmt die Fläche `name` („Face6“) dazu – oder heraus, wenn sie schon gewählt ist; eine
        Kante („Edge12“) wie kante_umschalten."""
        if name and str(name).startswith("Edge"):
            self.kante_umschalten(name)
            return
        if not name or self.job is None:
            return
        if name in self.gewaehlte:
            self.gewaehlte.remove(name)
            self._gleiche_anbieten(None)
        else:
            self.gewaehlte.append(name)
            self._gleiche_anbieten(name)
        self._flaechen_zeigen()
        self.vorschau_starten()

    def _gleiche_anbieten(self, name):
        """Der Knopf „Alle N gleichen … dazu“ nach einem Klick auf `name` – wenn das Teil weitere
        Flächen derselben Art, desselben Maßes auf derselben Höhe hat (gleiche_flaechen), die
        noch nicht gewählt sind. None: weg."""
        self._gleiche = []
        self.gleiche_knopf.hide()
        if name is None or self.job is None or self._ist_stl():
            return
        art, andere = glf.gleiche(vr.modell(self.job).Shape, name)
        weitere = [n for n in andere if n not in self.gewaehlte]
        if art is None or not weitere:
            return
        von = groesse_zeigen(art.unten, einheiten.LAENGE, 2) or "0"
        bis = groesse_zeigen(art.oben, einheiten.LAENGE, 2) or "0"
        mass = groesse_zeigen(art.mass, einheiten.LAENGE, 2) or "0"
        anzahl = len(weitere)
        if art.art == glf.RUNDUNG:
            text = tr("ba.gleiche.rundung", anzahl=anzahl, radius=mass, von=von, bis=bis)
        elif art.art == glf.ECKRADIUS:
            text = tr("ba.gleiche.eckradius", anzahl=anzahl, radius=mass, von=von, bis=bis)
        elif art.art == glf.FASE:
            winkel = zahl_zeigen(round(art.mass, 1)) or "0"
            text = tr("ba.gleiche.fase", anzahl=anzahl, winkel=winkel, von=von, bis=bis)
        else:
            text = tr("ba.gleiche.boden", anzahl=anzahl, hoehe=bis)
        self._gleiche = weitere
        self.gleiche_knopf.setText(text)
        self.gleiche_knopf.show()

    def gleiche_dazu(self):
        """Nimmt die gleichen Flächen (_gleiche_anbieten) alle dazu."""
        neue = [n for n in self._gleiche if n not in self.gewaehlte]
        self._gleiche_anbieten(None)
        if not neue or self.job is None:
            return
        self.gewaehlte.extend(neue)
        self._flaechen_zeigen()
        self.vorschau_starten()

    def oberseite_waehlen(self):
        if self.job is None:
            return
        self._gleiche_anbieten(None)
        self._zugang = None
        self.gewaehlte = hf.oberseite(vr.modell(self.job).Shape)
        self._flaechen_zeigen()
        self.vorschau_starten()

    def aus_der_aufspannung(self):
        """„Alles aus dieser Aufspannung“ (Frage 14; Manuel, 2026-10-11: „ich gebe eine Fläche an,
        die in dem Spannmittel ist .. und dann wird bearbeitet“): jede Fläche, die in dieser
        Aufspannung erreichbar ist, nach Richtung (zugang) – die von oben gewählt; die anderen je
        Richtung eine Zeile in ihrer Farbe mit „Ebene schwenken …“; was nicht geht, rot mit Grund.
        Ohne 5-Achs-Maschine nur von oben."""
        if self.job is None:
            return
        form = vr.modell(self.job).Shape
        spann = self._unten or zg.spannflaeche_unten(form)
        ergebnis = zg.zugang(form, spannflaeche=spann)
        if not self._fuenfachs():
            ergebnis = zg.ohne_schwenken(ergebnis, form=form)
        from . import n_eck as ne

        if ne.ist_n_eck(self.job):
            # Die N-Eck-Stange (W-018): Was hier nicht von oben geht, kommt in einer anderen
            # Aufspannung dran – nicht „die Maschine schwenkt nicht so weit“ oder „ins Spannmittel“.
            anders = {tr("zg.grund.maschine"), tr("zg.grund.spannmittel")}
            neu = tr("zg.grund.aufspannung")
            ergebnis = zg.Zugang(
                ergebnis.richtungen,
                {k: neu if v in anders else v for k, v in ergebnis.unerreichbar.items()},
                ergebnis.spannflaeche,
            )
        self._zugang = ergebnis
        oben = ergebnis.richtungen[0] if ergebnis.richtungen else None
        oben = oben if oben is not None and oben.achse[2] > 1 - 1e-6 else None
        namen = list(oben.flaechen) if oben is not None else []
        if self._ist_stl():  # die Freiform-Dreiecke alle auf einmal
            self.gewaehlte = s3b.freiformflaechen(form, namen)
        else:
            # Keine ebene Fläche nach oben, über der kein Rohteil steht (wand_ohne_rohteil): die
            # Stirn mit Planaufmaß 0 – sonst stand an Manuels Messspitzenhalter (2026-10-23) das
            # Planfräsen mit „steht nichts“ da, und „Anlegen“ ging nicht. Wände bleiben: An ihnen
            # hängt das Räumen bis durch (der Mantel im Rundmaterial, W-034).
            gewaehlte = [
                n
                for n in namen
                if self._nimmt_eine(form, n)
                and not (hf.ebenen_oben(form, [n]) and self._ohne_rohteil(form, n))
            ]
            # Fasen nur angeklickt (Manuel, 2026-10-24, Frage 1: „wenn sie angeklickt ist … wenn
            # nicht wird sie nicht gemacht“) – die Zeile unter der Liste bietet sie an.
            self._ohne_fasen = [n for n in gewaehlte if _fase_fuer_block(form, n)]
            self.gewaehlte = [n for n in gewaehlte if n not in self._ohne_fasen]
        self.kanten = []
        self._flaechen_zeigen()
        self.vorschau_starten()

    def _richtungen_zeigen(self, farben):
        """Die Zeilen unter der Liste (aus_der_aufspannung) und die Farben der Flächen anderer
        Richtungen und der unerreichbaren in `farben` ({Nummer: Farbe}) – gewählte behalten
        ihre."""
        while self._richtungen_aufbau.count():
            widget = self._richtungen_aufbau.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        z = self._zugang
        if z is None:
            self.richtungen_box.hide()
            return
        weitere = [r for r in z.richtungen if r.achse[2] <= 1 - 1e-6]
        gewaehlt = set(self.gewaehlte)  # ein STL hat 68.242 Flächen: nicht je Name die Liste
        for i, r in enumerate(weitere):
            farbe = RICHTUNG_FARBEN[i % len(RICHTUNG_FARBEN)]
            for name in r.flaechen:
                if name not in gewaehlt:
                    farben[int(name[4:]) - 1] = farbe
            zeile = QtGui.QWidget()
            aufbau = QtGui.QHBoxLayout(zeile)
            aufbau.setContentsMargins(0, 0, 0, 0)
            text = QtGui.QLabel(
                dezimal(
                    tr(
                        "ba.richtung.zeile",
                        winkel=f"{r.neigung:.0f}",
                        anzahl=len(r.flaechen),
                        namen=_namen_kurz(r.flaechen),
                    )
                )
            )
            text.setWordWrap(True)
            text.setStyleSheet(f"color: {farbe};")
            aufbau.addWidget(text, 1)
            # Kein Knopf „Ebene schwenken (3+2) …“ mehr je Zeile: „Anlegen“ legt die Ebenen selbst
            # an (Manuel, 2026-10-16: „ich weis nicht für was das da sein soll“).
            self._richtungen_aufbau.addWidget(zeile)
        gruende = {}
        for name, grund in z.unerreichbar.items():
            gruende.setdefault(grund, []).append(name)
            if name not in gewaehlt:
                farben[int(name[4:]) - 1] = ROT
        for grund, namen in gruende.items():
            # Die Flächen stehen rot im Teil – das Kästchen in derselben Farbe und wie viele es
            # sind, statt ihrer FreeCAD-Namen („Face7“ sagt niemandem, welche Fläche das ist);
            # die Namen stehen im Tooltip.
            anzahl = (
                tr("ba.zahl.flaeche") if len(namen) == 1 else tr("ba.zahl.flaechen", n=len(namen))
            )
            text = QtGui.QLabel(tr("ba.richtung.unerreichbar.kurz", anzahl=anzahl, grund=grund))
            text.setToolTip(tr("ba.richtung.unerreichbar", namen=_namen_kurz(namen), grund=grund))
            text.setWordWrap(True)
            text.setStyleSheet(f"color: {ROT};")
            self._richtungen_aufbau.addWidget(text)
        if weitere and self._fuenfachs():
            self._richtungen_aufbau.addWidget(_grau(tr("ba.richtung.danach")))
        fasen = [n for n in getattr(self, "_ohne_fasen", []) if n not in gewaehlt]
        if fasen:
            zeile = QtGui.QWidget()
            aufbau = QtGui.QVBoxLayout(zeile)
            aufbau.setContentsMargins(0, 0, 0, 0)
            aufbau.addWidget(_grau(tr("ba.alles.ohne_fasen", namen=_namen_kurz(fasen))))
            aufbau.addWidget(
                knopf(tr("ba.alles.fasen_dazu"), "", self.fasen_dazu), 0, QtCore.Qt.AlignLeft
            )
            self._richtungen_aufbau.addWidget(zeile)
        self.richtungen_box.setVisible(bool(weitere or gruende or fasen))

    def fasen_dazu(self):
        """„Fasen dazu“: die Fasen, die „Alles aus dieser Aufspannung“ ausließ, in die Wahl."""
        dazu = [n for n in getattr(self, "_ohne_fasen", []) if n not in self.gewaehlte]
        if not dazu:
            return
        self.gewaehlte = list(self.gewaehlte) + dazu
        self._flaechen_zeigen()
        self.vorschau_starten()

    def flaechen_leeren(self):
        self._gleiche_anbieten(None)
        self._zugang = None
        self._ohne_fasen = []
        self.gewaehlte = []
        self.kanten = []
        self._flaechen_zeigen()
        self.vorschau_starten()

    def flaechen(self):
        """Die gewählten Flächen („Face6“ …) – leer: die Oberseite."""
        return list(self.gewaehlte)

    def _flaechen_zeigen(self):
        """Die Liste der gewählten Flächen, der Satz darunter, die Farben am Teil – und die
        Haken der Blöcke, wie die Wahl sie nahelegt."""
        self.flaechen_liste.clear()
        self.flaechen_liste.setVisible(bool(self.gewaehlte or self.kanten))
        self.schwenken_zeile.hide()
        if self.job is None:
            self.flaechen_text.setText("")
            return
        form = vr.modell(self.job).Shape
        if self._ist_stl():
            self._flaechen_zeigen_stl(form)
            return
        farben = {}
        geschwenkt = set(self._geschwenkt(form))
        neigung_von = {
            f: r.neigung
            for r in (self._schraege_gruppen(form) if geschwenkt else [])
            for f in r.flaechen
        }

        def hoehe(z):
            return (groesse_zeigen(z, einheiten.LAENGE, 2) or "0").replace("-", "−")

        for name in self.gewaehlte:
            nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
            if nummer < 0 or nummer >= ft.anzahl(form):
                text, farbe = tr("ba.flaeche.fehlt", name=name), ROT
            elif name in geschwenkt:
                winkel = f"{neigung_von.get(name, 0.0):.0f}"  # die der Ebene, auch für ihre Wände
                if neigung_von.get(name, 0.0) < 0.5:  # von oben, die Spindel steht waagerecht
                    text = tr("ba.flaeche.spindel_quer", name=name)
                elif self._fuenfachs():
                    text = tr("ba.flaeche.geschwenkt", name=name, winkel=winkel)
                else:
                    text = tr("ba.flaeche.gekippt", name=name, winkel=winkel)
                farbe = GRUEN
            elif self.ringnut.s.passt(form, name):
                nut = rnb.ringnuten(form, [name])[0]
                text, farbe = tr("ba.flaeche.ringnut_unter", name=name, nut=nut.text()), GRUEN
            elif self.schraeg_fertig.s.passt(form, name):
                b = sbb.schraege_bohrungen(form, [name])[0]
                text, farbe = tr("ba.flaeche.schraeg_bohrung", name=name, bohrung=b.text()), GRUEN
            elif self.hobeln.s.skizze and self.hobeln.s.passt(form, name):
                text = tr("ba.flaeche.hobelflaeche", name=name, skizze=self.hobeln.s.skizze[0])
                farbe = GRUEN
            elif self.hobeln.s.passt(form, name):
                nut = hbn.hobelnuten(form, [name])[0]
                text, farbe = tr("ba.flaeche.hobelnut", name=name, nut=nut.text()), GRUEN
            elif self.fase.s.passt(form, name):
                fase = fb.fasen(form, [name], self.fase.s.gross)[0]
                text = tr(
                    "ba.flaeche.fase_mass",
                    name=name,
                    winkel=f"{90.0 - fase.winkel:.0f}",
                    breite=groesse_zeigen(fase.breite, einheiten.LAENGE, 2) or "0",
                    z=hoehe(fase.z_unten),
                )
                farbe = GRUEN
            elif self.nut.s.passt(form, name):
                n = nb.nuten(form, [name])[0]
                breite = groesse_zeigen(2 * n.radius, einheiten.LAENGE, 2) or "0"
                laenge = groesse_zeigen(n.gesamtlaenge, einheiten.LAENGE, 2) or "0"
                if n.ring:
                    z = hoehe(n.z_unten)
                    innen = groesse_zeigen(2 * (n.bogen[2] - n.radius), einheiten.LAENGE, 2) or "0"
                    aussen = groesse_zeigen(2 * (n.bogen[2] + n.radius), einheiten.LAENGE, 2) or "0"
                    text = tr(
                        "ba.flaeche.ringnut",
                        name=name,
                        breite=breite,
                        innen=innen,
                        aussen=aussen,
                        z=z,
                    )
                elif n.offen:
                    z = hoehe(n.z_unten)
                    text = tr("ba.flaeche.nut_offen", name=name, breite=breite, laenge=laenge, z=z)
                elif n.durch:
                    text = tr("ba.flaeche.nut_durch", name=name, breite=breite, laenge=laenge)
                else:
                    z = hoehe(n.z_unten)
                    text = tr("ba.flaeche.nut_grund", name=name, breite=breite, laenge=laenge, z=z)
                farbe = GRUEN
            elif self.plan.s.passt(form, name):
                z = hoehe(hf.ebenen_oben(form, [name])[0].z)
                text, farbe = tr("ba.flaeche.eben", name=name, z=z), GRUEN
            elif self.bohrung.s.passt(form, name):
                b = bb.bohrungen(form, [bb.bohrung_ueber_boden(form, name) or name])[0]
                d = groesse_zeigen(2 * b.radius, einheiten.LAENGE, 2) or "0"
                if b.durch:
                    text = tr("ba.flaeche.bohrung_durch", name=name, d=d)
                elif b.spitze > 0:
                    z = hoehe(b.z_unten)
                    text = tr(
                        "ba.flaeche.bohrung_spitze", name=name, d=d, z=z, winkel=f"{b.spitze:.0f}"
                    )
                else:
                    z = hoehe(b.z_unten)
                    text = tr("ba.flaeche.bohrung_sack", name=name, d=d, z=z)
                farbe = GRUEN
            elif self.kontur.s.passt(form, name):
                z = hoehe(kb.waende(form, [name])[0].z_unten)
                text, farbe = tr("ba.flaeche.wand", name=name, z=z), GRUEN
            elif self.senken.s.passt(form, name):
                senkung = sk.senkungen(form, [name])[0]
                d = groesse_zeigen(senkung.durchmesser, einheiten.LAENGE, 2) or "0"
                winkel = f"{round(senkung.winkel, 1):g}"
                text, farbe = tr("ba.flaeche.senkung", name=name, d=d, winkel=winkel), GRUEN
            elif self._fuenfachs() and self.flanke.s.passt(form, name):
                z = hoehe(ft.flaeche(form, nummer).BoundBox.ZMin)
                text, farbe = tr("ba.flaeche.flanke", name=name, z=z), GRUEN
            elif self.schlichten3d.s.passt(form, name):
                z = hoehe(ft.flaeche(form, nummer).BoundBox.ZMin)
                text, farbe = tr("ba.flaeche.freiform", name=name, z=z), GRUEN
            elif eb.ist_fase(form, name):
                text, farbe = tr("ba.flaeche.fase", name=name), GRUEN
            elif _schraeg(form, name) is not None:
                winkel = f"{_schraeg(form, name):.0f}"
                text, farbe = tr("ba.flaeche.schraeg", name=name, winkel=winkel), ROT
            elif hf.ebenen_oben(form, [name]):
                # Der Boden einer Tasche, einer Nut oder eines Absatzes: Das Planfräsen nimmt ihn
                # nicht (es bringt nur rundum offene Flächen auf Maß), das Räumen schon.
                z = hoehe(hf.ebenen_oben(form, [name])[0].z)
                if hf.eingeschlossen(form, name):
                    text = tr("ba.flaeche.boden", name=name, z=z)
                else:
                    text = tr("ba.flaeche.absatz", name=name, z=z)
                farbe = GRUEN
            else:
                text, farbe = tr("ba.flaeche.nichts", name=name), ROT
            eintrag = QtGui.QListWidgetItem(dezimal(text))
            eintrag.setData(QtCore.Qt.UserRole, name)
            eintrag.setForeground(QtGui.QColor(farbe))
            self.flaechen_liste.addItem(eintrag)
            if nummer >= 0:
                farben[nummer] = farbe
        kanten_farben = {}
        for name in self.kanten:
            nummer = int(name[4:]) - 1 if name[4:].isdigit() else -1
            if 0 <= nummer < form.countElement("Edge") and self.entgraten3d.s.passt(form, name):
                laenge = groesse_zeigen(form.Edges[nummer].Length, einheiten.LAENGE, 2) or "0"
                text, farbe = tr("ba.kante.fase", name=name, laenge=laenge), GRUEN
            else:
                text, farbe = tr("ba.kante.nichts", name=name), ROT
            eintrag = QtGui.QListWidgetItem(dezimal(text))
            eintrag.setData(QtCore.Qt.UserRole, name)
            eintrag.setForeground(QtGui.QColor(farbe))
            self.flaechen_liste.addItem(eintrag)
            if nummer >= 0:
                kanten_farben[nummer] = farbe
        # Die Liste so hoch wie ihre Einträge – höchstens fünf, dann rollt sie.
        zeile = max(self.flaechen_liste.sizeHintForRow(0), 1)
        rand = 2 * self.flaechen_liste.frameWidth() + 4
        self.flaechen_liste.setFixedHeight(
            min(5, max(1, self.flaechen_liste.count())) * zeile + rand
        )
        if not self.gewaehlte and self.kanten:
            self.flaechen_text.setText(tr("ba.flaechen.nur_kanten"))
        elif not self.gewaehlte:
            namen = ", ".join(hf.oberseite(form)) or "–"
            self.flaechen_text.setText(tr("ba.flaechen.oberseite", namen=namen))
        else:
            self.flaechen_text.setText(tr("ba.flaechen.nur"))
        self._schwenken_zeigen(form)
        self._richtungen_zeigen(farben)
        self._farben_zeigen(farben, kanten_farben)
        self._haken_vorschlagen(form)

    def _flaechen_zeigen_stl(self, form):
        """_flaechen_zeigen() für ein Teil aus einem STL: statt einer Zeile je Dreieck zwei – wie
        viele Freiform sind (3D-Schruppen, 3D-Schlichten) und wie viele keine Strategie hat (eben
        nach oben, senkrecht oder nach unten gewandt); die Farben am Teil wie sonst."""
        from . import stl_teil

        daten = stl_teil.daten(form)
        nummern = daten.nummern(self.gewaehlte)
        nz = daten.normale[nummern, 2]
        frei = (nz > s3b.NACH_OBEN) & (nz < 1.0 - hf.GERADE)
        farben = {int(n): GRUEN for n in nummern[frei]}
        farben.update({int(n): ROT for n in nummern[~frei]})
        anzahl = lambda n: f"{int(n):,}".replace(",", "\u202f")  # noqa: E731
        if frei.any():
            z = groesse_fest(float(daten.unten[nummern[frei], 2].min()), einheiten.LAENGE, 1)
            eintrag = QtGui.QListWidgetItem(
                dezimal(tr("ba.stl.freiform", anzahl=anzahl(frei.sum()), z=z or "0"))
            )
            eintrag.setForeground(QtGui.QColor(GRUEN))
            self.flaechen_liste.addItem(eintrag)
        if (~frei).any():
            eintrag = QtGui.QListWidgetItem(tr("ba.stl.ohne", anzahl=anzahl((~frei).sum())))
            eintrag.setForeground(QtGui.QColor(ROT))
            self.flaechen_liste.addItem(eintrag)
        # Die Sätze sind länger als das Feld breit ist: umbrechen statt eines waagrechten Balkens,
        # der die einzige Zeile verdeckt. Jede Zeile bekommt die Höhe ihres umbrochenen Textes.
        liste = self.flaechen_liste
        liste.setWordWrap(True)
        liste.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        rand = 2 * liste.frameWidth() + 4
        breite = liste.width() if liste.width() > 200 else self.flaechen_text.width()
        breite = max(breite - rand - 8, 200)
        mass = liste.fontMetrics()
        hoehe = 0
        for i in range(liste.count()):
            eintrag = liste.item(i)
            eintrag.setToolTip(eintrag.text())
            platz = mass.boundingRect(
                QtCore.QRect(0, 0, breite - 8, 10000), QtCore.Qt.TextWordWrap, eintrag.text()
            )
            eintrag.setSizeHint(QtCore.QSize(breite, platz.height() + 6))
            hoehe += platz.height() + 6
        liste.setFixedHeight(max(hoehe, mass.height() + 6) + rand)
        self.flaechen_text.setText(tr("ba.stl.text") if self.gewaehlte else tr("ba.stl.keine"))
        self._richtungen_zeigen(farben)
        self._farben_zeigen(farben, {})
        self._haken_vorschlagen(form)

    def _schwenken_zeigen(self, form):
        """Ist eine gewählte Fläche schräg (_schraege), die Zeile darunter: an einer 5-Achs-Fräse,
        dass „Anlegen“ die Ebene dafür anlegt und dort weitermacht; an einer 3-Achs-Fräse der
        Haken „Bahnen dafür anlegen und im Einrichtblatt notieren“ mit Winkel und Achse."""
        from . import schwenken as sw

        self._schraege_frage_zeigen(form)
        self._rinne_frage_zeigen(form)
        schraege = self._schraege(form)
        self.gekippt_haken.hide()
        if not schraege:
            if self._geschwenkt(form):  # von oben, die Spindel steht waagerecht
                self.schwenken_text.setText(tr("ba.schwenken.spindel_quer"))
                self.schwenken_zeile.show()
            return
        name = schraege[0]
        seite = self._rinne_seite(form)
        if seite and name in seite:
            # Die Kehlnut auf der Seite: welche Fläche oben liegt, dazu der Haken.
            self.schwenken_text.setText(
                tr("ba.frage.rinne.seite.text", name=self._rinne(form).stirn)
            )
            self.gekippt_haken.show()
            self.schwenken_zeile.show()
            return
        winkel = f"{_schwenkwinkel(form, name):.0f}"
        if self._fuenfachs():
            self.schwenken_text.setText(tr("ba.schwenken.automatisch", name=name, winkel=winkel))
        else:
            _neigung, achse = sw.kippung(_aussennormale(form, name))
            self.schwenken_text.setText(
                tr("ba.gekippt.text", name=name, winkel=winkel, achse=_achse_text(achse))
            )
            self.gekippt_haken.show()
        self.schwenken_zeile.show()

    def _haken_vorschlagen(self, form):
        """Je Block: möglich mit dieser Wahl? Dann der Haken, wie die Wahl ihn nahelegt –
        solange ihn niemand von Hand gesetzt hat."""
        if self.zu_aendern is not None:
            return
        self._schraege_verteilen(form)
        stl = self._ist_stl()
        gerieben = False
        if (
            not stl
        ):  # ein Teil aus einem STL hat nur Freiform – die Werkzeuge dafür wählen die Blöcke
            self._reibahle_waehlen(form)
            gerieben = self._gerieben(form)
            self._bohrer_waehlen(form, gerieben)
            self._gewindebohrer_waehlen(form)
            self._gewindefraeser_waehlen(form)
            self._senker_waehlen(form)
            self._entgratfraeser_waehlen(form)
            self._nutfraeser_waehlen(form)
            self._planeinsatz_waehlen(form)
            self._flaechenfraeser_waehlen(form)
        nur_dort = None
        self._alles_dort = False
        if not stl and self._nur_geschwenkt(form):
            self._alles_dort = True
            # Alles Gewählte kommt in der Ebene (5 Achsen) bzw. gekippt gespannt dran.
            if self._fuenfachs() and not self._schraege(form):
                nur_dort = tr("ba.schwenken.alles_oben")
            elif self._fuenfachs():
                nur_dort = tr("ba.schwenken.alles_dort")
            else:
                nur_dort = tr("ba.gekippt.alles_dort")
        # Nur Kanten hier: keine Fläche gewählt – oder alle kommen woanders dran (geschwenkt,
        # gekippt gespannt); sonst schlügen Planfräsen und Räumen die ganze Oberseite vor.
        weg = set(self._geschwenkt(form)) if self.gewaehlte and not stl else set()
        nur_kanten = bool(self.kanten) and not [n for n in self.gewaehlte if n not in weg]
        fuenfachs = self._fuenfachs()
        # Steht die Spindel waagerecht (GROB G550), fräst der Grundjob nur simultan – sonst führe
        # die Maschine eine Bahn von oben mit der Spindel quer (P-2026-10-25-21: ein „3D-Schruppen“
        # im Grundjob ohne Schwenk). Was von oben gefräst wird, kommt in der Ebene dran.
        quer = not stl and self._spindel_quer() and bool(self.gewaehlte or self.kanten)
        self._fuellt = True
        try:
            for block in self.bloecke:
                if stl and block.s.kennung not in FREIFORM_STRATEGIEN:
                    block.moeglich = False
                    block.haken.setEnabled(False)
                    block.haken.setChecked(False)
                    block.erklaerung.setText(tr("ba.stl.nur_freiform"))
                    block.zustand_zeigen()
                    continue
                if nur_dort:
                    block.moeglich = False
                    block.haken.setEnabled(False)
                    block.haken.setChecked(False)
                    block.erklaerung.setText(nur_dort)
                    block.zustand_zeigen()
                    continue
                if quer and block.s.kennung not in SIMULTAN_IM_GRUNDJOB:
                    block.moeglich = False
                    block.haken.setEnabled(False)
                    block.haken.setChecked(False)
                    block.erklaerung.setText(tr("ba.waagerecht.nur_simultan"))
                    block.zustand_zeigen()
                    continue
                if block is self.flanke and not fuenfachs:
                    # Ohne 5-Achs-Maschine geht die Flanke nie – ihre Mantellinien je Fläche nicht
                    # erst rechnen (am Testteil 1,4 s, in denen das Fenster stand).
                    block.moeglich = False
                    block.haken.setEnabled(False)
                    block.haken.setChecked(False)
                    block.erklaerung.setText(tr("ba.fl.ohne_maschine"))
                    block.zustand_zeigen()
                    continue
                moeglich = block.s.moeglich(form, self._wahl(block))
                grund = None
                if moeglich and block in (self.raeumen, self.kontur, self.nut, self.plan):
                    # „Dichtnut hobeln“ macht die Nut aus dem Vollen: Bleibt dem Block nichts
                    # anderes, tritt er nicht an (die Nut ganz ohne Fräser).
                    gehobelt = self._aus_dem_vollen(form)
                    if gehobelt and set(self._eigene(block, form)) <= gehobelt:
                        moeglich, grund = False, tr("ba.hobeln.nimmt")
                if block is self.bohren:
                    moeglich = moeglich and self._bohrer_da(form, gerieben)
                if block is self.reiben:
                    moeglich = moeglich and self._reibahle_da(form)
                if gerieben and block in (self.bohrung, self.kontur) and moeglich:
                    # Geriebene Bohrungen bohrt der Bohrer kleiner vor – gefräst wären sie auf
                    # Maß, die Reibahle hätte nichts zu tun.
                    geriebene = set(self.reiben.s.flaechen_fuer(form, self.gewaehlte))
                    eigene = set(block.s.flaechen_fuer(form, self.gewaehlte))
                    if eigene <= geriebene:
                        moeglich, grund = False, tr("ba.bohrung.gerieben")
                if block is self.gewinde:
                    moeglich = moeglich and self._gewindebohrer_da(form)
                if block is self.gewindefraesen:
                    moeglich = moeglich and self._gewindefraeser_da(form)
                if block in (self.entgraten, self.entgraten3d, self.zentrieren):
                    moeglich = moeglich and bool(block._fraeser)
                if block is self.senken:
                    moeglich = moeglich and self._senker_da(form)
                if block is self.ringnut and moeglich and not block._fraeser:
                    # Kein Nutenfräser in der Werkzeugverwaltung: Was fehlt, sagt „Nicht fertig“
                    # mit dem Knopf, der einen anlegt (_ringnut_angebot).
                    moeglich, grund = False, tr("ba.ringnut.kein_fraeser")
                if moeglich and block in (
                    self.schraeg_vorbohren,
                    self.schraeg_vorarbeiten,
                    self.schraeg_fertig,
                ):
                    # An der 5-Achs-Maschine stellt man an (Ebene schwenken): Der Weg für drei
                    # Achsen gilt nur, wenn Schwenken nicht geht (Manuel, 2026-11-27).
                    eigene = set(block.s.flaechen_fuer(form, self.gewaehlte))
                    if eigene and eigene <= set(self._geschwenkt(form)):
                        moeglich, grund = False, tr("ba.sb.geschwenkt")
                if block is self.schraeg_fertig and moeglich and not block._fraeser:
                    # Kein Werkzeug, das unter den Rand reicht: „Nicht fertig“ nennt den Überhang
                    # mit dem Knopf, der eins anlegt (_schraeg_angebot).
                    moeglich, grund = False, tr("ba.sb.kein_werkzeug")
                if block is self.hobeln and moeglich and not block._fraeser:
                    # Kein Stoßwerkzeug: Den Knopf, der eins anlegt, zeigt „Nicht fertig“
                    # (_hobeln_angebot) – auch wenn sonst alles fertig wird.
                    moeglich, grund = False, tr("ba.hobeln.kein_werkzeug")
                if block is self.schlichten_danach:
                    # Mit dem Räumen oder der Nut (sie stehen davor in der Liste) – ein Haken von
                    # Hand bleibt.
                    moeglich = self.raeumen.aktiv() or self._nut_laesst_aufmass()
                block.moeglich = moeglich
                block.haken.setEnabled(moeglich)
                block.erklaerung.setText(
                    block.s.text() if moeglich else grund or block.s.unmoeglich_text()
                )
                block.katalog_zeile = ""
                if (
                    not moeglich
                    and grund is None
                    and block in (self.bohren, self.gewinde, self.reiben, self.gewindefraesen)
                ):
                    block.katalog_zeile = self._im_katalog_zeile(block, form)
                if not moeglich:
                    block.haken.setChecked(False)
                elif not block.von_hand:
                    vorschlag = block.s.vorgeschlagen(form, self._wahl(block))
                    if block is self.bohrung and self._von_raeumen_geraeumt(form):
                        vorschlag = False  # Räumen + Kontur ist dort die Folge
                    if block is self.bohren and self._passung() and not self._eigene(block, form):
                        vorschlag = False  # Passung: „Bohrung fräsen“ bohrt selbst vor
                    if block is self.bohrung and self._passung():
                        vorschlag = True
                    if nur_kanten and block is not self.entgraten3d:
                        vorschlag = False  # nur Kanten gewählt: die sollen eine Fase bekommen
                    block.haken.setChecked(vorschlag)
                block.zustand_zeigen()
        finally:
            self._fuellt = False
        self._restfraeser_waehlen()
        self._rest_vorschlagen(form)
        self._restschlichtfraeser_waehlen()
        self._fase_fraeser_waehlen(form)
        self._schraege_werkzeuge(form)
        self._rinne_werkzeuge(form)
        self._nut_werkzeuge(form)
        self._bohrfraeser_waehlen(form)
        self._ringnutfraeser_waehlen(form)
        self._schraeg_werkzeuge_waehlen(form)
        self._hobelwerkzeug_waehlen(form)
        self._bloecke_ordnen()

    def _bloecke_ordnen(self):
        """Die Blöcke, die zur Wahl passen, oben – in ihrer Reihenfolge –, darunter unter einer
        Zeile mit ihrer Zahl, was (noch) nicht passt: eingeklappt, bis man darauf klickt, dann je
        Strategie der Titel und der Satz, was man anklicken muss. Passt nichts, steht alles da."""
        passend = [b.widget for b in self.bloecke if b.moeglich]
        andere = [b.widget for b in self.bloecke if not b.moeglich]
        reihe = passend + [self.passt_nicht] + andere
        if reihe != self._reihe:
            for widget in self._reihe:
                self._block_aufbau.removeWidget(widget)
            for i, widget in enumerate(reihe):
                self._block_aufbau.insertWidget(self._block_anfang + i, widget)
            self._reihe = reihe
        self.passt_nicht.setVisible(bool(andere) and bool(passend))
        dort = getattr(self, "_alles_dort", False)  # alles kommt in der Ebene dran: keine Blöcke
        self.nichts_angehakt.setVisible(not self.aktive_bloecke() and not dort)
        self.passt_nicht_knopf.setText(tr("ba.passt_nicht", anzahl=len(andere)))
        offen = (self.passt_nicht_knopf.isChecked() or not passend) and not dort
        for widget in passend:
            widget.setVisible(True)
        for widget in andere:
            widget.setVisible(offen)

    def _passt_nicht_aufklappen(self, offen):
        """Klappt die Liste auf oder zu, was nicht zur Wahl passt."""
        self.passt_nicht_knopf.setArrowType(QtCore.Qt.DownArrow if offen else QtCore.Qt.RightArrow)
        self.passt_nicht_kurz.setText(
            tr("ba.passt_nicht.offen") if offen else tr("ba.passt_nicht.zu")
        )
        self._bloecke_ordnen()

    def haken_geklickt(self, block):
        if self._fuellt:
            return
        block.von_hand = True
        block.zustand_zeigen()
        self.nichts_angehakt.setVisible(not self.aktive_bloecke())
        if block in (self.reiben, self.hobeln) and self.job is not None:
            # Gerieben: kleiner vorbohren, Bohrung fräsen und Kontur treten dort nicht an. Gehobelt
            # (aus dem Vollen): Räumen, „Schlichten danach“ und Kontur lassen die Nut aus.
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        # Gewinde bohren oder fräsen – beides in dieselben Bohrungen schnitte zwei Gänge. Räumen
        # oder Tauchfräsen – zwei Wege für dieselben Böden (Plan C2).
        tauchen = next((b for b in self.bloecke if b.s.kennung == "tauchfraesen"), None)
        paar = {self.gewinde: self.gewindefraesen, self.gewindefraesen: self.gewinde}
        if tauchen is not None:
            paar.update({tauchen: self.raeumen, self.raeumen: tauchen})
        anderer = paar.get(block)
        if anderer is not None and block.aktiv() and anderer.aktiv():
            self._fuellt = True
            try:
                anderer.haken.setChecked(False)
                anderer.von_hand = True
                anderer.zustand_zeigen()
            finally:
                self._fuellt = False
        self.vorschau_starten()

    def _farben_zeigen(self, farben, kanten=None):
        """Färbt die Flächen (und die angeklickten Kanten) des Teils im Job (wie
        gui_vierachs._farben_zeigen) – nur die Anzeige; _farben_zurueck() stellt sie wieder her."""
        if (not farben and not kanten) or self.job is None:
            self._farben_zurueck()
            return
        klon = vr.modell(self.job)
        ansicht = klon.ViewObject
        if stl_anzeige.als_netz(klon):  # ein Teil aus einem STL: das Netz trägt die Farben
            stl_anzeige.flaechen_faerben(klon, farben)
            self._farben_vorher = (klon, None, None, None)
            return
        if ansicht is None:
            return
        if not hasattr(ansicht, "DiffuseColor"):  # 26.3: ein Material je Fläche
            if not hasattr(ansicht, "ShapeAppearance"):
                return
            if self._farben_vorher is None:
                linien = getattr(ansicht, "LineColorArray", None)
                self._farben_vorher = (
                    klon,
                    None,
                    list(ansicht.ShapeAppearance),
                    list(linien) if linien is not None else None,
                )
            self._kanten_faerben(ansicht, klon, kanten or {})
            gui_zeigen.flaechen_material(
                ansicht, ft.anzahl(klon.Shape), self._farben_vorher[2], farben
            )
            return
        if self._farben_vorher is None:
            aussehen = getattr(ansicht, "ShapeAppearance", None)
            linien = getattr(ansicht, "LineColorArray", None)
            self._farben_vorher = (
                klon,
                list(ansicht.DiffuseColor),
                list(aussehen) if aussehen is not None else None,
                list(linien) if linien is not None else None,
            )
        self._kanten_faerben(ansicht, klon, kanten or {})
        grund = self._farben_vorher[1]
        anzahl = ft.anzahl(klon.Shape)
        if len(grund) != anzahl:
            grund = [tuple(grund[0]) if grund else tuple(ansicht.ShapeColor)] * anzahl
        alpha = grund[0][3] if grund and len(grund[0]) > 3 else 0.0
        neu = list(grund)
        for nummer, farbe in farben.items():
            if nummer < anzahl:
                neu[nummer] = (*(int(farbe[i : i + 2], 16) / 255 for i in (1, 3, 5)), alpha)
        ansicht.DiffuseColor = neu

    def _kanten_faerben(self, ansicht, klon, kanten):
        """Die angeklickten Kanten in ihrer Farbe (LineColorArray), die anderen wie vorher."""
        if not hasattr(ansicht, "LineColorArray") or self._farben_vorher[3] is None:
            return
        anzahl = klon.Shape.countElement("Edge")
        grund = list(self._farben_vorher[3])
        if len(grund) != anzahl:
            grund = [tuple(grund[0]) if grund else tuple(ansicht.LineColor)] * anzahl
        alpha = grund[0][3] if grund and len(grund[0]) > 3 else 0.0
        neu = list(grund)
        for nummer, farbe in kanten.items():
            if nummer < anzahl:
                neu[nummer] = (*(int(farbe[i : i + 2], 16) / 255 for i in (1, 3, 5)), alpha)
        with contextlib.suppress(TypeError, ValueError):  # ohne Farbe je Kante: wie vorher
            ansicht.LineColorArray = neu

    def _farben_zurueck(self):
        if self._farben_vorher is None:
            return
        klon, farben, aussehen, linien = self._farben_vorher
        self._farben_vorher = None
        try:
            ansicht = klon.ViewObject
            if ansicht is None:
                return
            if farben is None and aussehen is None:  # das Netz (stl_anzeige)
                stl_anzeige.flaechen_faerben(klon, {})
                return
            if linien is not None and hasattr(ansicht, "LineColorArray"):
                ansicht.LineColorArray = linien
            if aussehen is not None:
                ansicht.ShapeAppearance = aussehen
            else:
                ansicht.DiffuseColor = farben
        except (ReferenceError, RuntimeError):  # das Teil ist schon weg (Abbrechen)
            pass

    # --- Werkstoff, Fräser, Einsatz -------------------------------------------------------

    def _bearbeitung_fuellen(self):
        """Werkstoff und Fräser anbieten – die Werkzeugverwaltung frisch gelesen."""
        from .gui_werkzeuge import werkstoffe_anbieten

        vorher = self.werkstoff() if self.bibliothek is not None else None
        self.hinweis.setText("")
        try:
            self.bibliothek = wz.Bibliothek.laden()
        except wz.BeschaedigteDatei as fehler:
            self.bibliothek = wz.Bibliothek()
            self.hinweis.setText(tr("wv.fehler.laden", fehler=fehler, datei=fehler.beiseite))
        tc_vorher = self.block_zu_aendern.tc_vorher if self.block_zu_aendern else None
        self._fuellt = True
        try:
            werkstoffe_anbieten(self.wahl_werkstoff, self.bibliothek)
            if vorher is None:
                alle = self.bibliothek.alle_werkstoffe()
                werkstoff, _gemerkt = js.werkstoff_fuer(self.job, alle, tc_vorher)
                vorher = werkstoff.kennung if werkstoff is not None else wz.ALLE
            self.wahl_werkstoff.setCurrentIndex(max(0, self.wahl_werkstoff.findData(vorher)))
        finally:
            self._fuellt = False
        block = self.block_zu_aendern
        if block is not None and block.tc_vorher is not None and block.vorwahl is None:
            werkzeug = js.werkzeug_von(block.tc_vorher, self.bibliothek)
            block.vorwahl = werkzeug.kennung if werkzeug is not None else ""
        for block in self.bloecke:
            block.fraeser_fuellen(self.bibliothek, self.werkstoff())

    def werkstoff(self):
        return self.wahl_werkstoff.currentData() or wz.ALLE

    def _werkstoff_gewaehlt(self):
        if not self._fuellt:
            for block in self.bloecke:
                block.fraeser_fuellen(self.bibliothek, self.werkstoff())

    def fraeser(self):
        """Der Fräser des Planfräsens – für die Szenarien und zum Lesen."""
        return self.plan.fraeser()

    def einsatz(self):
        return self.plan.einsatz()

    def werkzeugverwaltung(self, nummer=None):
        """Öffnet die Werkzeugverwaltung; speichert man dort, liest der Assistent sie neu."""
        from . import gui_werkzeuge

        dialog = gui_werkzeuge.oeffne(nummer)
        if getattr(self, "_werkzeugdialog", None) is not dialog:
            self._werkzeugdialog = dialog
            dialog.gespeichert.connect(self._werkzeuge_gespeichert)

    def _werkzeuge_gespeichert(self):
        if BearbeitungPanel.offen is self and self.job is not None:
            # Was die Vorschau sich merkte, galt für die Werkzeuge davor – ihr Schlüssel kennt den
            # Platz im Magazin nicht (Manuel, 2026-10-25: „T1 auf 54 mm ausspannen“ – danach kam
            # der alte rote Satz aus dem Merker zurück).
            self.vorschau_merk.clear()
            self.__dict__.pop("_fehler_merk", None)
            self._wege.clear()
            self._bearbeitung_fuellen()

    # --- Werte und Vorschau -----------------------------------------------------------------

    def vorschau_starten(self):
        if self._fuellt or self._ruhig or self.geschlossen:
            return
        self._vorschau_lauf_beenden()  # was noch zur Eingabe davor rechnet, ist veraltet
        for block in self.bloecke:
            block.vorschau = None
            block.gerechnet = False
        self._vorschau_uhr.start()
        self._knoepfe_beschriften()

    def _vorschau_lauf_beenden(self):
        """Der Lauf im Takt hört auf; rechnet sein Block in einem Nebenrechner, endet der."""
        self._vorschau_lauf = None
        auftrag, self._vorschau_auftrag = self._vorschau_auftrag, None
        if auftrag is not None and not auftrag.erledigt:
            auftrag.abbrechen()

    def vorschau_laeuft(self):
        """Steht eine Vorschau noch aus – die Uhr nach einer Eingabe läuft, oder ein Lauf rechnet
        im Takt?"""
        return self._vorschau_uhr.isActive() or self._vorschau_lauf is not None

    def _vorschau_rechnen(self):
        """Die grobe Bahn je angehaktem Block – und damit „Anlegen“ weiß, ob es geht. Was die
        Strategien mit den gewählten Flächen anfangen können, gilt für den ganzen Lauf
        (_eigene, P-2026-10-03-28: am Testteil 95 Fragen je Lauf). Am Stück – für „Anlegen“;
        nach einer Eingabe rechnet sie Schritt für Schritt (_vorschau_im_takt)."""
        self._vorschau_uhr.stop()
        self._vorschau_lauf_beenden()  # ein Lauf im Takt ist damit erledigt
        if self.geschlossen or self.job is None:
            return
        self._flaechen_merk = {}
        try:
            self._vorschau_rechnen_mit_merk()
        finally:
            self._flaechen_merk = None

    def _vorschau_im_takt(self):
        """Wie _vorschau_rechnen, aber Block für Block aus der Ereignisschleife: Dazwischen nimmt
        das Fenster Klicks an, und eine neue Eingabe (vorschau_starten) macht den Lauf ungültig
        – er hört beim nächsten Schritt auf. Bis P-2026-10-11-16 rechnete die Vorschau am Stück
        im Prozess der Oberfläche: am 3-Achs-Testteil 4 und 9 s nach dem Anklicken der Flächen,
        in denen FreeCAD keinen Klick annahm (Manuel, 2026-10-09: „ein Lag … wo ich nichts
        klicken kann … sowas muss unbedingt vermieden werden“)."""
        self._vorschau_uhr.stop()
        if self.geschlossen or self.job is None:
            return
        lauf = self._vorschau_schritte()
        self._vorschau_lauf = lauf
        QtCore.QTimer.singleShot(0, functools.partial(self._vorschau_schritt, lauf, {}))

    def _vorschau_schritt(self, lauf, merk):
        """Ein Schritt des Laufs; der nächste kommt aus der Ereignisschleife. `merk`: die Flächen
        je Block für diesen Lauf (_eigene) – nur während eines Schritts gesetzt, dazwischen kann
        sich die Wahl ändern."""
        from . import nebenrechner as nr

        if lauf is not self._vorschau_lauf or self.geschlossen:
            lauf.close()
            return
        if uhren.verschachtelt():
            # Mitten in einer anderen Rechnung (eine, die Ereignisse abarbeitet): danach weiter.
            QtCore.QTimer.singleShot(
                UHR_SCHRITT_MS, functools.partial(self._vorschau_schritt, lauf, merk)
            )
            return
        self._flaechen_merk = merk
        try:
            schritt = next(lauf)
        except StopIteration:
            if self._vorschau_lauf is lauf:
                self._vorschau_lauf = None
            return
        except Exception:
            if self._vorschau_lauf is lauf:
                self._vorschau_lauf = None
            raise
        finally:
            self._flaechen_merk = None
        weiter = functools.partial(self._vorschau_schritt, lauf, merk)
        if isinstance(schritt, nr.Auftrag) and not schritt.erledigt:
            # Ein Nebenrechner rechnet den Block: Weiter geht es, wenn er fertig ist – bis dahin
            # ist das Fenster ganz frei.
            self._vorschau_auftrag = schritt
            schritt.bei_fertig = lambda _auftrag: QtCore.QTimer.singleShot(0, weiter)
            return
        # partial, kein lambda: Ein Rahmen aus Python darunter hielte uhren.verschachtelt() für
        # eine laufende Rechnung.
        QtCore.QTimer.singleShot(0, weiter)

    def _vorschau_rechnen_mit_merk(self):
        for schritt in self._vorschau_schritte():
            _abwarten(schritt)

    def _vorschau_schritte(self):
        """Die Vorschau aller Blöcke als Schritte (ein Generator): nach jedem Block, nach dem
        Wettbewerb und vor jedem der letzten Teile ein `yield`."""
        form = vr.modell(self.job).Shape
        self._raeumen_boeden = None
        self._raeumen_bei_nut = False  # alle Gründe des Räumens fräst die Nut (_block_schritte)
        boeden = self._nur_boeden(form)
        gerechnet = {}  # Block → woraus seine Vorschau gerechnet ist (_block_rechnen)
        reihe = list(self.bloecke)
        if self._weg.get("waende") == "spirale":
            # Die Flanke vor dem 3D-Schlichten: Ihr Keil sagt, bis wohin es vorschlichtet
            # (_vorschlichten_zusatz) – sonst rechnete es danach noch einmal.
            reihe.remove(self.flanke)
            reihe.insert(reihe.index(self.schlichten3d), self.flanke)
        for block in reihe:
            yield from self._block_schritte(block, form, boeden, gerechnet)
            yield
        self._wettbewerb(form, nur_bohrung=boeden is not None)
        yield
        # Der Wettbewerb setzt Haken um: Das Planfräsen verliert ihn ans Räumen oder umgekehrt.
        # Wer dahinter gerechnet hat, stand dann auf dem Material des Verlierers („… hat
        # „Planfräsen“ schon weggenommen“ unter dem 3D-Schruppen, obwohl das Räumen angehakt ist –
        # B-009; die Kontur mit „die Tasche räumt das Räumen“ ohne Räumen, P-2026-10-02-17): Er
        # rechnet noch einmal, und der Wettbewerb entscheidet mit den neuen Zeiten. Höchstens
        # zweimal – dann steht es.
        for _runde in range(2):
            neu = []
            for b in self.bloecke:
                if (yield from self._block_schritte(b, form, boeden, gerechnet, True)):
                    neu.append(b)
                    yield
            if not neu:
                break
            self._wettbewerb(form, nur_bohrung=boeden is not None)
            yield
        self._schon_weg_abhaken()
        self._ziel_zeigen(form)
        yield
        self._raeumen_ausgelassen_zeigen()
        self._unfertig_zeigen(form)
        self._fase_angebot()
        self._knoepfe_beschriften()
        yield from self._fragen_schritte(form)
        self._gezeigten_block_erneuern()

    def _gezeigten_block_erneuern(self):
        """Nach dem Rechnen: Zeigte das 3D die Wege eines Blocks, die neuen – hat er keine mehr,
        keine."""
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        zu_aendern = getattr(self, "block_zu_aendern", None)
        if (
            gezeigt is None
            and zu_aendern is not None
            and zu_aendern.vorschau is not None
            and not getattr(self, "_aendern_gezeigt", False)
        ):
            # Beim Ändern stehen die neuen Wege von selbst im Teil (einmal – wer sie mit
            # „Vorschau“ wegnimmt, behält das): So sieht man, was ein geänderter Wert bewirkt.
            self._aendern_gezeigt = True
            self._block_zeigen(zu_aendern)
            return
        if gezeigt is None or gezeigt[0] != "block":
            return
        block = next((b for b in self.bloecke if b.s.kennung == gezeigt[1]), None)
        if block is None or block.vorschau is None:
            self._bahnvorschau.weg()
        else:
            self._bahnvorschau.zeigen(gezeigt, [block.vorschau], self._job_zum_teil())
        self._vorschau_knoepfe_setzen()

    # --- Fragen: wie willst du vorgehen? (W-039) ----------------------------------------------

    def _weg_waehlen(self, frage, weg):
        if self._weg.get(frage) == weg:
            return
        self._weg[frage] = weg
        if frage == "waende":
            self.schlichten3d.haken_pruefen()  # „Vorschlichten“ nur bei „Flanke grob, Spirale …“
        self.vorschau_starten()

    def _block_zeigen(self, block):
        """„Vorschau“ neben einem Haken: die Werkzeugwege des Blocks im 3D – noch ein Klick nimmt
        sie weg."""
        from . import gui_bahnvorschau as gb

        if self._bahnvorschau is None:
            self._bahnvorschau = gb.Bahnvorschau(self.doc)
        kennung = ("block", block.s.kennung)
        if self._bahnvorschau.kennung == kennung or block.vorschau is None:
            self._bahnvorschau.weg()
        else:
            self._bahnvorschau.zeigen(kennung, [block.vorschau], self._job_zum_teil())
        self._vorschau_knoepfe_setzen()

    def _vorschau_knoepfe_setzen(self):
        """Gedrückt ist nur der Knopf „Vorschau“ dessen, was gerade im 3D zu sehen ist."""
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        for block in self.bloecke:
            block.knopf_vorschau.blockSignals(True)
            block.knopf_vorschau.setChecked(gezeigt == ("block", block.s.kennung))
            block.knopf_vorschau.blockSignals(False)
        for frage, widget in (
            ("waende", self.frage_waende),
            ("eintauchen", self.frage_eintauchen),
            ("schraege", self.frage_schraege),
            ("rinne", self.frage_rinne),
            ("nut", self.frage_nut),
        ):
            widget.gezeigt(gezeigt[1] if gezeigt and gezeigt[0] == frage else None)

    def _weg_zeigen(self, frage, weg):
        """„Vorschau“: die Werkzeugwege des Wegs im 3D – noch ein Klick nimmt sie weg. Rechnet er
        noch, kommt sie, sobald er fertig ist."""
        from . import gui_bahnvorschau as gb

        if self._bahnvorschau is None:
            self._bahnvorschau = gb.Bahnvorschau(self.doc)
        if self._bahnvorschau.kennung == (frage, weg):
            self._bahnvorschau.weg()
        else:
            eintrag = self._wege.get((frage, weg))
            if eintrag is None or not eintrag[1]:
                self._bahnvorschau.weg()
                self._bahnvorschau.kennung = (frage, weg)  # kommt nach dem Rechnen
            else:
                self._bahnvorschau.zeigen((frage, weg), eintrag[1], self._job_zum_teil())
        self._vorschau_knoepfe_setzen()

    def _job_zum_teil(self):
        """Die Lage, die Punkte im Job ans Teil bringt, wie es in der Ansicht liegt: Der Klon im
        Job ist Lage · Original (vierachs_rohteil.richte_ein) – also Original · Klon⁻¹."""
        if self.job is None:
            return None
        klon = vr.modell(self.job)
        teil = vr.original(klon)
        if teil is klon:
            return None

        def sichtbar(objekt):
            ansicht = getattr(objekt, "ViewObject", None)
            return bool(ansicht is not None and ansicht.Visibility)

        # Zu sehen ist meist der Klon im Job (FreeCAD blendet das Original aus, sobald der Job
        # steht): Dort liegen die Wege schon richtig. Nur wenn das Original zu sehen ist und der
        # Klon nicht, gehören sie dorthin – sonst hingen sie um den Nullpunkt-Versatz neben dem
        # Teil (gesehen 2026-11-11 am Bild der Übersicht: Nullpunkt Mitte oben, Wege um die halbe
        # Teilgröße daneben).
        if sichtbar(klon) or not sichtbar(teil):
            return None
        return teil.Placement.multiply(klon.Placement.inverse())

    def _waende_woraus(self):
        """Woraus die Wege der Frage „Wände“ gerechnet sind – ändert sich etwas, gelten sie
        nicht mehr."""
        teile = [tuple(self.gewaehlte)]
        for block in (self.flanke, self.schlichten3d):
            teile.append((getattr(block.fraeser(), "kennung", None), repr(block.einsatz())))
            teile.append(repr(sorted(block.werte().items())))
        return repr(teile)

    def _fragen_schritte(self, form):
        """Die Fragen (W-039) nach dem Rechnen der Blöcke: „Eintauchen“, „Wände unter dem
        Rand“, „Reihenfolge“."""
        yield from self._eintauchen_schritte(form)
        yield from self._waende_schritte(form)
        yield from self._schraege_schritte(form)
        yield from self._rinne_schritte(form)
        yield from self._nut_schritte(form)
        self._reihenfolge_zeigen(form)

    # Die Zeit eines Wegs: alles, was angehakt ist, und die Werkzeugwechsel seiner Folge (W-040).

    def _werkzeugfolge(self, reihe, bohrer=None):
        """Die Werkzeuge der Blöcke in `reihe` nacheinander (Kennungen); vor einem Block die
        Bohrer, die für ihn vorbohren – aus `bohrer` ({Block: [Kennung]}), sonst aus seiner
        Vorschau."""
        bohrer = bohrer or {}
        folge = []
        for block in reihe:
            if block in bohrer:
                folge += bohrer[block]
            else:
                folge += _bohrer_von(getattr(block.vorschau, "vorbohren", None))
            folge.append(getattr(block.fraeser(), "kennung", None))
        return folge

    def _reihe_mit(self, form, frage, weg):
        """Die Folge der angehakten Blöcke im Job, wäre in der Frage `frage` der Weg `weg`
        gewählt."""
        alt, self._weg[frage] = self._weg.get(frage), weg
        try:
            return self._in_anlege_reihe(self.aktive_bloecke(), form)
        finally:
            self._weg[frage] = alt

    def _gesamt(self, teil, bloecke=(), bohrer=None, reihe=None):
        """Die Zeit für alles, was angehakt ist (min), mit dem Weg einer Frage: `teil` die Zeit
        ihrer `bloecke` (mit ihrem Vorbohren), die anderen mit ihrer Zeit und der ihres
        Vorbohrens, dazu je Werkzeugwechsel der Folge (`reihe`, ohne: die im Job; `bohrer` wie
        bei _werkzeugfolge) die Wechselzeit. So zeigen die Fragen je Weg, was am Ende dauert –
        auch wenn ein Weg den Wettbewerb verschiebt (ohne Vorbohren nahm das Räumen am
        Gehäuseunterteil dem Planfräsen die Oberseite ab: nur Räumen gezählt 11 statt 13 min).
        `teil` None (rechnet) und False (geht nicht) bleiben."""
        if teil is None or isinstance(teil, bool):
            return teil
        zeit = teil
        for block in self.aktive_bloecke():
            if block in bloecke or block.zeit is None:
                continue
            zeit += block.zeit
            gebohrt = getattr(block.vorschau, "vorbohren", None)
            if gebohrt is not None:
                zeit += gebohrt.zeit
        if reihe is None:
            reihe = self._in_anlege_reihe(self.aktive_bloecke(), self._form_im_job())
        return zeit + _wechsel_zahl(self._werkzeugfolge(reihe, bohrer)) * self._wechsel_minuten()

    def _form_im_job(self):
        return vr.modell(self.job).Shape if self.job is not None else None

    def _reihenfolge_zeigen(self, form):
        """Die Frage „Reihenfolge“: zeigen, wenn „Erst alles schruppen“ eine andere Folge ergäbe
        als die vorgeschlagene; je Weg die Folge als Satz (die Bahnen sind dieselben – keine
        Vorschau), die Zeit mit den Werkzeugwechseln dieser Folge."""
        frage = self.frage_reihenfolge
        reihen = {weg: self._reihe_mit(form, "reihenfolge", weg) for weg in frage.knoepfe}
        passt = self.zu_aendern is None and reihen["vorgeschlagen"] != reihen["schruppen"]
        self._frage_passt("reihenfolge", frage, passt)
        if not passt:
            return
        frage.waehlen(self._weg["reihenfolge"])
        for weg, reihe in reihen.items():
            frage.zeit_setzen(weg, self._gesamt(0.0, reihe=reihe))
            wechsel = _wechsel_zahl(self._werkzeugfolge(reihe))
            werte = {
                "folge": self._folge_text(reihe),
                "wechsel": (
                    tr("ba.frage.wechsel.eins")
                    if wechsel == 1
                    else tr("ba.frage.wechsel", n=wechsel)
                ),
            }
            if weg == "schruppen":
                satz = tr("ba.frage.reihenfolge.schruppen.satz", **werte)
            else:
                satz = tr("ba.frage.reihenfolge.vorgeschlagen.satz", **werte)
            frage.satz_setzen(weg, satz)

    def _folge_text(self, reihe):
        """Die Folge als Text: „Planfräsen T1 → Vorbohren T24 → Räumen T1 → …“."""
        teile = []
        for block in reihe:
            for kennung in _bohrer_von(getattr(block.vorschau, "vorbohren", None)):
                bohrer = next(
                    (w for w in getattr(self.bibliothek, "werkzeuge", []) if w.kennung == kennung),
                    None,
                )
                teile.append(tr("ba.frage.reihenfolge.vorbohren", t=self._nummer(bohrer)))
            teile.append(f"{block.s.titel()} {self._nummer(block.fraeser())}".strip())
        return " → ".join(teile)

    def _nummer(self, werkzeug):
        """„T3“ – die Nummer im Magazin der Maschine, sonst in der Werkzeugverwaltung."""
        if werkzeug is None:
            return ""
        magazin = self.magazin()
        return mg.genannt(werkzeug, magazin) if magazin else wz.nummer_text(werkzeug)

    def _frage_passt(self, frage, widget, passt):
        """Zeigt die Frage, wenn sie passt – sonst weg, mit ihrer Vorschau im 3D."""
        widget.widget.setVisible(passt)
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        if not passt and gezeigt is not None and gezeigt[0] == frage:
            self._bahnvorschau.weg()
            self._vorschau_knoepfe_setzen()

    def _gezeigten_weg_erneuern(self, frage, woraus):
        """Zeigte das 3D einen Weg der Frage, die neu gerechneten Wege."""
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        if gezeigt is not None and gezeigt[0] == frage:
            eintrag = self._wege.get(gezeigt)
            if eintrag is not None and eintrag[2] == woraus and eintrag[1]:
                self._bahnvorschau.zeigen(gezeigt, eintrag[1], self._job_zum_teil())

    def _waende_schritte(self, form):
        """Die Frage „Wände unter dem Rand“: zeigen, wenn es um solche Wände geht; die Zeit des
        gewählten Wegs aus den Blöcken, den anderen im Nebenrechner dazu (grob wie die
        Vorschau)."""
        frage = self.frage_waende
        passt = self.zu_aendern is None and bool(self._waende_unter_rand(form))
        self._frage_passt("waende", frage, passt)
        if not passt:
            return
        woraus = self._waende_woraus()
        jetzt = self._weg["waende"]
        bloecke = (self.flanke, self.schlichten3d)
        reihen = {weg: self._reihe_mit(form, "waende", weg) for weg in frage.knoepfe}
        if all(b.vorschau is not None and b.zeit is not None for b in bloecke):
            zeit = sum(b.zeit for b in bloecke)
            self._wege[("waende", jetzt)] = (zeit, [b.vorschau for b in bloecke], woraus)
        else:
            self._wege[("waende", jetzt)] = (False, [], woraus)  # einer der Blöcke steht rot
        for weg in frage.knoepfe:
            eintrag = self._wege.get(("waende", weg))
            gilt = eintrag is not None and eintrag[2] == woraus
            gesamt = self._gesamt(eintrag[0], bloecke, reihe=reihen[weg]) if gilt else None
            frage.zeit_setzen(weg, gesamt)
        for weg in frage.knoepfe:
            eintrag = self._wege.get(("waende", weg))
            if weg == jetzt or (eintrag is not None and eintrag[2] == woraus):
                continue
            gerechnet = yield from self._weg_rechnen(form, "waende", weg)
            if gerechnet is None:
                gerechnet = (False, [])
            self._wege[("waende", weg)] = (*gerechnet, woraus)
            frage.zeit_setzen(weg, self._gesamt(gerechnet[0], bloecke, reihe=reihen[weg]))
        self._gezeigten_weg_erneuern("waende", woraus)

    def _weg_rechnen(self, form, frage, weg):
        """(Minuten, [Vorschau je Block]) der Blöcke der Frage, gerechnet, als wäre `weg` gewählt
        – im Nebenrechner, wenn es geht (Schritte: ein Auftrag je Block); None, wenn es nicht
        geht."""
        bahnen, zeit = [], 0.0
        for block in (self.flanke, self.schlichten3d):
            werkzeug, einsatz = block.fraeser(), block.einsatz()
            if werkzeug is None or einsatz is None:
                return None
            _n, vorschub, senkrecht = js.werte_im_job(werkzeug, einsatz, self.job)
            alt, self._weg[frage] = self._weg[frage], weg
            try:
                # Das 3D-Schlichten mit der Flanke dieses Wegs (Vorschlichten: ihr Keil).
                zusatz = self._zusatz(block, form, flanke=bahnen[0] if bahnen else None)
                werte = dict(block.werte(), vorschub=vorschub, eintauchen=senkrecht,
                             **(zusatz or {}))  # fmt: skip
                flaechen = self._flaechen(block, form)
            finally:
                self._weg[frage] = alt
            auftrag = block._im_hintergrund(
                self.job, werkzeug, werte, flaechen, vorschub, senkrecht
            )
            if auftrag is not None:
                yield auftrag
                gerechnet = _aus_dem_hintergrund(auftrag)
                if gerechnet is None or gerechnet[0] != "ok":
                    return None
                bahn = gerechnet[1][0]
            else:
                try:
                    bahn = block.s.vorschau(self.job, werkzeug, werte, flaechen)
                except (ValueError, RuntimeError):
                    return None
                yield
            bahnen.append(bahn)
            if vorschub > 0:
                zeit += block.s.zeit(bahn, vorschub, senkrecht)
        return zeit, bahnen

    def _tauch_block(self):
        return next((b for b in self.bloecke if b.s.kennung == "tauchfraesen"), None)

    def _eintauchen_waehlen(self, weg):
        """Die Frage „Eintauchen“: „Vorbohren“ bei Räumen und Nut an oder ab (die Haken bei ihren
        Einstellungen sagen dasselbe), dann neu rechnen. „Tauchfräsen“ hakt das Tauchfräsen an
        (haken_geklickt nimmt dem Räumen den Haken), die anderen Wege das Räumen wieder."""
        tauch = self._tauch_block()
        if weg == "tauchen":
            if tauch is not None and not tauch.aktiv():
                tauch.haken.setChecked(True)
            return
        if tauch is not None and tauch.aktiv():
            self._fuellt = True  # das Räumen kommt gleich mit seinem Haken
            try:
                tauch.haken.setChecked(False)
                tauch.von_hand = True
                tauch.zustand_zeigen()
            finally:
                self._fuellt = False
            self.raeumen.haken.setChecked(True)  # haken_geklickt rechnet neu
        an = weg == "vorbohren"
        for block in (self.raeumen, self.nut):
            haken = block.haken_felder.get("vorbohren")
            if haken is not None and haken.isEnabled() and haken.isChecked() != an:
                haken.blockSignals(True)
                haken.setChecked(an)
                haken.blockSignals(False)
        self.vorschau_starten()

    def _eintauchen_bloecke(self):
        """Räumen und Nut, angehakt und gerechnet, die ins Volle eintauchen und vorbohren könnten
        (ihr Haken „Vorbohren“ geht – ein Bohrer im Magazin): vorgebohrt, oder „Vorbohren“ ist
        abgehakt und es gibt Stellen, an denen sie eintauchen."""
        bloecke = []
        for block in (self.raeumen, self.nut):
            haken = block.haken_felder.get("vorbohren")
            bahn = block.vorschau
            if not block.aktiv() or bahn is None or block.zeit is None:
                continue
            if haken is None or not haken.isEnabled():
                continue
            if getattr(bahn, "vorbohren", None) is not None:
                bloecke.append(block)
            elif not haken.isChecked():
                if block is self.nut:
                    taucht_ein = any(not e[5] for e in (getattr(bahn, "eintauchen", None) or []))
                else:
                    taucht_ein = bool(ra.vorbohr_stellen(bahn))
                if taucht_ein:
                    bloecke.append(block)
        return bloecke

    def _eintauchen_woraus(self, bloecke, form):
        """Woraus die Wege der Frage „Eintauchen“ gerechnet sind – alles außer dem Haken
        „Vorbohren“ selbst (so gilt der andere Weg nach dem Wählen weiter, solange die Blöcke
        dieselben Flächen haben)."""
        teile = [tuple(self.gewaehlte)]
        for block in bloecke:
            werte = {k: v for k, v in block.werte().items() if k != "vorbohren"}
            zusatz = getattr(block, "zusatz_zuletzt", {})
            teile.append(
                (
                    block.s.kennung,
                    tuple(self._flaechen(block, form)),
                    getattr(block.fraeser(), "kennung", None),
                    repr(block.einsatz()),
                    repr(sorted(werte.items())),
                    repr(sorted((k, repr(v)) for k, v in zusatz.items() if k != "materialstand")),
                    getattr(zusatz.get("materialstand"), "kennung", None),
                )
            )
        return repr(teile)

    def _eintauchen_schritte(self, form):
        """Die Frage „Eintauchen“: zeigen, wenn Räumen oder Nut ins Volle eintauchen und
        vorbohren könnten – oder das Tauchfräsen statt des Räumens angehakt ist. Ohne Vorbohren aus
        den Blöcken (vorgebohrt haben sie den Weg ohne mitgerechnet: raeumen.Vorbohren.ohne_punkte),
        mit Vorbohren aus ihnen, wenn sie vorgebohrt haben, sonst im Nebenrechner dazu. Der Weg
        „Tauchfräsen“ (nur, wenn es allein ums Räumen geht und ein Werkzeug dafür passt): aus dem
        Block, wenn er angehakt ist, sonst nachgerechnet; ist er angehakt, kommen die Wege des
        Räumens aus dem Gemerkten oder nachgerechnet."""
        frage = self.frage_eintauchen
        tauch = self._tauch_block()
        getaucht = self.zu_aendern is None and tauch is not None and tauch.aktiv()
        if getaucht:
            bloecke = [self.raeumen]  # davor räumte es dieselben Böden
        else:
            bloecke = self._eintauchen_bloecke() if self.zu_aendern is None else []
        self._frage_passt("eintauchen", frage, bool(bloecke))
        if not bloecke:
            return
        kann_tauchen = (
            tauch is not None and bloecke == [self.raeumen] and tauch.fraeser() is not None
        )
        frage.weg_zeigen("tauchen", kann_tauchen)
        if getaucht:
            frage.waehlen("tauchen")
        else:
            an = any(b.haken_felder["vorbohren"].isChecked() for b in bloecke)
            frage.waehlen("vorbohren" if an else "helix")
        woraus = self._eintauchen_woraus(bloecke, form)
        woraus_tauchen = None
        if kann_tauchen:  # mit seinem eigenen Haken „Vorbohren“
            woraus_tauchen = woraus + repr(
                (
                    getattr(tauch.fraeser(), "kennung", None),
                    repr(tauch.einsatz()),
                    repr(sorted(tauch.werte().items())),
                    tuple(self._flaechen(tauch, form)),
                )
            )
        if not getaucht:
            zeit, bahnen = 0.0, []
            for block in bloecke:
                gebohrt = getattr(block.vorschau, "vorbohren", None)
                if gebohrt is None:
                    zeit += block.zeit
                    bahnen.append(block.vorschau)
                elif gebohrt.ohne_frei is not None and gebohrt.ohne_punkte:
                    zeit += gebohrt.ohne_frei
                    bahnen.append(types.SimpleNamespace(punkte=gebohrt.ohne_punkte))
                else:
                    zeit, bahnen = False, []
                    break
            self._wege[("eintauchen", "helix")] = (zeit, bahnen, woraus)
            if all(getattr(b.vorschau, "vorbohren", None) is not None for b in bloecke):
                zeit, bahnen = 0.0, []
                for block in bloecke:
                    zeit += block.zeit + block.vorschau.vorbohren.zeit
                    bahnen += [_Bohrlinien(block.vorschau.vorbohren, block), block.vorschau]
                self._wege[("eintauchen", "vorbohren")] = (zeit, bahnen, woraus)
        elif tauch.vorschau is not None and tauch.zeit is not None:
            self._wege[("eintauchen", "tauchen")] = (
                *self._mit_vorbohren(tauch, tauch.vorschau, tauch.zeit),
                woraus_tauchen,
            )
        ersetzt = list(bloecke) + ([tauch] if tauch is not None else [])

        def gilt(weg):
            eintrag = self._wege.get(("eintauchen", weg))
            soll = woraus_tauchen if weg == "tauchen" else woraus
            return eintrag if eintrag is not None and eintrag[2] == soll else None

        def gesamt(weg):
            eintrag = gilt(weg)
            if eintrag is None:
                return None
            bohrer = {b: [] for b in ersetzt}
            for bahn in eintrag[1]:
                if isinstance(bahn, _Bohrlinien) and bahn.block in bohrer:
                    bohrer[bahn.block] += _bohrer_von(bahn.gebohrt)
            return self._gesamt(eintrag[0], ersetzt, bohrer)

        wege = [w for w in frage.knoepfe if w != "tauchen" or kann_tauchen]
        for weg in wege:
            frage.zeit_setzen(weg, gesamt(weg))
        for weg in wege:
            if gilt(weg) is not None:
                continue
            if weg == "tauchen":
                gerechnet = yield from self._nachrechnen(
                    tauch, form, zusatz=self._zusatz(tauch, form)
                )
                if gerechnet is not None:
                    gerechnet = self._mit_vorbohren(tauch, gerechnet[1], gerechnet[0])
                self._wege[("eintauchen", weg)] = (*(gerechnet or (False, [])), woraus_tauchen)
            elif weg == "vorbohren" and not getaucht:
                gerechnet = yield from self._vorgebohrt_rechnen(form, bloecke)
                self._wege[("eintauchen", weg)] = (*(gerechnet or (False, [])), woraus)
            else:  # getaucht: das Räumen, wie es mit diesem Weg räumte
                gerechnet = yield from self._nachrechnen(
                    self.raeumen, form, dazu={"vorbohren": weg == "vorbohren"}
                )
                if gerechnet is not None:
                    gerechnet = self._mit_vorbohren(self.raeumen, gerechnet[1], gerechnet[0])
                self._wege[("eintauchen", weg)] = (*(gerechnet or (False, [])), woraus)
            frage.zeit_setzen(weg, gesamt(weg))
        eintrag = gilt("vorbohren")
        frage.satz_setzen("vorbohren", *self._vorbohren_satz(eintrag[1] if eintrag else []))
        if kann_tauchen:
            frage.satz_setzen("tauchen", *self._tauchen_satz(tauch))
        self._gezeigten_weg_erneuern("eintauchen", woraus)
        self._gezeigten_weg_erneuern("eintauchen", woraus_tauchen)

    def _mit_vorbohren(self, block, bahn, minuten):
        """(Minuten, [Vorschau]) einer Bahn mit ihrem Vorbohren (Zeit und Bohrlinien)."""
        gebohrt = getattr(bahn, "vorbohren", None)
        if gebohrt is None:
            return minuten, [bahn]
        return minuten + gebohrt.zeit, [_Bohrlinien(gebohrt, block), bahn]

    def _tauchen_satz(self, tauch):
        """(Satz, das Kurze) zum Weg „Tauchfräsen“, mit dem Werkzeug: „… mit T4 WPB 16 …“."""
        werkzeug = tauch.fraeser()
        name = f"{self._nummer(werkzeug)} {getattr(werkzeug, 'name', '')}".strip()
        return (
            tr("ba.frage.eintauchen.tauchen.mit", werkzeug=name),
            tr("ba.frage.eintauchen.tauchen.kurz.mit", werkzeug=name),
        )

    def _nachrechnen(self, block, form, dazu=None, zusatz=None):
        """(Minuten, Vorschau) des Blocks, gerechnet mit seinen Werten, dem `zusatz` (ohne: was der
        Assistent ihm zuletzt gab) und `dazu` – im Nebenrechner, wenn es geht. None, wenn es nicht
        geht (ein Generator: `yield` je Schritt)."""
        werkzeug, einsatz = block.fraeser(), block.einsatz()
        if werkzeug is None or einsatz is None:
            return None
        _n, vorschub, senkrecht = js.werte_im_job(werkzeug, einsatz, self.job)
        werte = dict(block.werte(), vorschub=vorschub, eintauchen=senkrecht)
        werte.update(getattr(block, "zusatz_zuletzt", {}) if zusatz is None else zusatz)
        werte.update(dazu or {})
        flaechen = self._flaechen(block, form)
        if not flaechen:
            return None
        auftrag = block._im_hintergrund(self.job, werkzeug, werte, flaechen, vorschub, senkrecht)
        frei = None
        if auftrag is not None:
            yield auftrag
            gerechnet = _aus_dem_hintergrund(auftrag)
            if gerechnet is None or gerechnet[0] != "ok":
                return None
            bahn, frei = gerechnet[1]
        else:
            try:
                bahn = block.s.vorschau(self.job, werkzeug, werte, flaechen)
            except (ValueError, RuntimeError):
                return None
            yield
        if frei is None and block.s.kennung in IM_FREIEN_SCHNELL:
            frei = _zeit_im_freien(self.job, werkzeug, werte, bahn, vorschub, senkrecht)
        if frei is not None:
            return frei, bahn
        return (block.s.zeit(bahn, vorschub, senkrecht) if vorschub > 0 else 0.0), bahn

    def _vorgebohrt_rechnen(self, form, bloecke):
        """(Minuten, [Vorschau]) des Wegs „vorbohren“: Blöcke, die schon vorgebohrt haben, wie sie
        sind; die anderen mit „Vorbohren“ gerechnet – im Nebenrechner, wenn es geht, mit dem, was
        der Assistent ihnen zuletzt gab (Materialstand, Bohrer). None, wenn es nicht geht oder
        nirgends vorgebohrt würde."""
        zeit, bahnen = 0.0, []
        for block in bloecke:
            bahn = block.vorschau
            minuten = block.zeit
            if getattr(bahn, "vorbohren", None) is None:
                gerechnet = yield from self._nachrechnen(block, form, dazu={"vorbohren": True})
                if gerechnet is None:
                    return None
                minuten, bahn = gerechnet
            gebohrt = getattr(bahn, "vorbohren", None)
            if gebohrt is not None:
                minuten += gebohrt.zeit
                bahnen.append(_Bohrlinien(gebohrt, block))
            zeit += minuten
            bahnen.append(bahn)
        if not any(isinstance(b, _Bohrlinien) for b in bahnen):
            return None
        return zeit, bahnen

    def _wechsel_minuten(self):
        """Ein Werkzeugwechsel an der gewählten Maschine (min) – ohne Angabe die Vorgabe
        (W-040; Manuel, 2026-10-25: „Je Maschine, vorbelegt 10 s“)."""
        return msp.wechselzeit_von(self.maschine()) / 60.0

    def _wechsel_dazu(self, block, gruppe):
        """Der Werkzeugwechsel, den der Block in den Job bringt (min) – keiner, wenn sein Werkzeug
        schon ein anderer angehakter Block außerhalb der `gruppe` nimmt (W-040: der Wettbewerb
        zählt die Wechsel mit)."""
        werkzeug = block.fraeser()
        if werkzeug is None:
            return 0.0
        for anderer in self.aktive_bloecke():
            if anderer in gruppe:
                continue
            w = anderer.fraeser()
            if w is not None and w.kennung == werkzeug.kennung:
                return 0.0
        return self._wechsel_minuten()

    def _vorbohren_satz(self, bahnen):
        """(Satz, das Kurze) zum Weg „vorbohren“: wie viele Löcher, welcher Ø, wie tief – ohne
        gerechnete Löcher der allgemeine."""
        gebohrt = [b.gebohrt for b in bahnen if isinstance(b, _Bohrlinien)]
        loecher = [lo for g in gebohrt for lo in g.je_loch()]
        if not loecher:
            return tr("ba.frage.eintauchen.vorbohren.satz"), tr(
                "ba.frage.eintauchen.vorbohren.kurz"
            )
        durchmesser = " / ".join(
            f"Ø {groesse_zeigen(d, einheiten.LAENGE, 1) or '0'}"
            for d in sorted({round(float(lo[3]), 2) for lo in loecher}, reverse=True)
        )
        werte = {
            "n": len(loecher),
            "d": durchmesser,
            "tiefe": groesse_zeigen(max(g.tiefe for g in gebohrt), einheiten.LAENGE, 0) or "0",
        }
        if len(loecher) == 1:
            satz = tr("ba.frage.eintauchen.vorbohren.ein_loch", **werte)
            kurz = tr("ba.frage.eintauchen.vorbohren.kurz.ein_loch", **werte)
        else:
            satz = tr("ba.frage.eintauchen.vorbohren.loecher", **werte)
            kurz = tr("ba.frage.eintauchen.vorbohren.kurz.loecher", **werte)
        if any(not g.loecher and g.geholfen <= 0 for g in gebohrt):  # das Räumen, adaptiv
            satz += " " + tr("ba.frage.eintauchen.vorbohren.adaptiv")
        if any(g.zu_kurz for g in gebohrt):
            # Der Bohrer reicht nicht bis unten: Das muss man sehen, nicht erst im Tooltip.
            kurz += " · " + tr("ba.raeumen.vorbohren.zu_kurz")
            satz += " " + tr("ba.raeumen.vorbohren.zu_kurz")
        return satz, kurz

    # --- Das Teil muss herauskommen (Grundsatz 0) -------------------------------------------

    def _kontur_fertig(self, form):
        """Die Wände der Kontur ohne die Bohrungen, in die ihr Fräser nicht hineinpasst: Um die
        fährt sie nicht. Bis 0.397.2 zählten sie als fertig – am Gehäuse mit der Tasche standen
        vier Kernlöcher Ø 4,2 (Ø 12 in der Kontur) nirgends, kein „Bohrer Ø 4,2 anlegen“, und das
        Prüfen fand 11 mm Rest (Alltagsteile, 2026-11-27)."""
        flaechen = self._flaechen(self.kontur, form)
        werkzeug = self.kontur.fraeser()
        if werkzeug is None or not flaechen:
            return flaechen
        try:
            eng = {
                n
                for b in bb.bohrungen(form, flaechen)
                if 2.0 * b.radius < float(werkzeug.durchmesser) - 1e-6
                for n in (b.name, *b.teile)
            }
        except Exception:  # noqa: BLE001 – keine Form mit Bohrungen: alle wie bisher
            return flaechen
        return [f for f in flaechen if f not in eng]

    def _fertige_flaechen(self, block, form):
        """Die gewählten Flächen, die der Block mit seinen Werten genau fertig macht – so, wie
        sie gezeichnet sind: ohne Aufmaß, mit seinem Haken „Schlichten“. Schruppen mit Aufmaß
        (Räumen an Wänden, 3D-Schruppen, Rest räumen an Wänden) zählt nicht, auch nicht, was
        nur Ecken (Restmaterial), Kehlen (Bleistift) oder Anbohrungen (Zentrieren) macht."""
        werte = block.werte()
        if block is self.plan:
            if float(werte.get("aufmass", 0.0)):
                return []
            eng = set(self._unerreicht(block, form))
            return [f for f in self._flaechen(block, form) if f not in eng]
        if block in (self.raeumen, self.restraeumen):
            if float(werte.get("aufmass_boden", 0.0)):
                return []
            if block is self.restraeumen:
                return self._flaechen(block, form)
            # Wohin sein Fräser oder seine Bahn nicht kommt (eine Nut enger als er), ist nicht
            # fertig – und Wände, unter denen es bis durch räumt, nur ohne Aufmaß an den Wänden.
            eng = set(self._unerreicht(block, form))
            if float(werte.get("aufmass", 0.0)):
                eng |= {f for f in self._raeumt(form) if ra.durchgehend(form, f)}
            return [f for f in self._raeumt(form) if f not in eng]
        if block.s.kennung == "tauchfraesen":
            # Ohne Aufmaß am Boden taucht es bis auf ihn, wie das Räumen: die Böden, über denen
            # es Stellen fand (Tauchbahn.namen).
            if float(werte.get("aufmass_boden", 0.0)):
                return []
            return list(getattr(block.vorschau, "namen", None) or [])
        if block is self.schlichten_danach:
            zusatz = self._schlichten_danach_zusatz(form)
            flaechen = list(zusatz.get("boden_flaechen", ())) if werte.get("boden") else []
            if werte.get("waende"):
                flaechen += list(zusatz.get("wand_flaechen", ()))
                flaechen += list(zusatz.get("nut_ring_waende", ()))
            return flaechen
        if block in (self.nut, self.kontur, self.bohrung):
            if werte.get("schlichten") or not float(werte.get("aufmass", 0.0)):
                if block is self.bohrung:
                    # Nicht die, die kleiner sind als der Fräser (Bohrbahn.zu_klein).
                    zu_klein = set(getattr(block.vorschau, "zu_klein", ()) or ())
                    return [f for f in self._flaechen(block, form) if f not in zu_klein]
                if block is self.kontur:
                    return self._kontur_fertig(form)
                return self._flaechen(block, form)
            if block is self.nut:
                # Das Aufmaß bleibt an den Wänden – der Grund ist auf Tiefe (an der Ringnut des
                # Messspitzenhalters hieß es sonst „Nicht fertig: Face7“).
                return [f for f in self._flaechen(block, form) if nb.ist_grund(form, f)]
            return []
        if block in (
            self.bohren,
            self.gewinde,
            self.gewindefraesen,
            self.entgraten,
            self.entgraten3d,
            self.fase,
            self.senken,
            self.reiben,
            self.schlichten3d,
            self.restschlichten,
        ):
            return self._flaechen(block, form)
        if block is self.flanke:
            return self._flaechen(block, form) if not float(werte.get("aufmass", 0.0)) else []
        if block is self.ringnut:
            # Alle Flächen der Nuten, die ihr Werkzeug kann (Ringnutbahn.namen) – mit dem Kreis
            # auf Maß; ohne ihn bleibt der Rest stehen. Ohne Vorschau die gewählten.
            if not werte.get("schlichten", True):
                return []
            if block.vorschau is not None:
                return list(getattr(block.vorschau, "namen", ()) or ())
            return [f for n in rnb.ringnuten(form, self._flaechen(block, form)) for f in n.flaechen]
        if block is self.schraeg_fertig:
            # Die Wand der schrägen Bohrung – nicht, wenn das Werkzeug nicht unter den Rand reicht
            # (rot mit Zahl, sbb.reicht_nicht_text).
            return [] if block.hinweis.text() else self._flaechen(block, form)
        if block is self.hobeln:
            # Der Grund der Nuten, die es hobelt (Hobelvorschau.namen) – die Wände nicht; nur, was
            # ein Block davor bis auf den Rest fräst (sonst tauchte die Klinge in volles Material).
            if not self._hobeln_vorfraesen():
                # Aus dem Vollen: die ganze Nut, Grund und Wände.
                if block.vorschau is not None:
                    gruende = set(getattr(block.vorschau, "namen", ()) or ())
                    return [f for n in self._hobelnuten(form) if n.name in gruende
                            for f in n.flaechen]  # fmt: skip
                return sorted(self._aus_dem_vollen(form))
            vorgefraest = self._hobel_vorgefraest(form)
            if block.vorschau is not None:
                namen_ = list(getattr(block.vorschau, "namen", ()) or ())
            else:
                namen_ = [n for n, _r in self._hobel_reste(form)]
            return [n for n in namen_ if n in vorgefraest]
        return []

    def _unfertige(self, form):
        """[(Fläche, [Blöcke, die sie fertig machten])] für jede gewählte Fläche, die am Ende
        keine genaue Bahn hätte – ohne die, mit denen keine Strategie etwas anfangen kann (die
        stehen rot in der Liste)."""
        if self.zu_aendern is not None:
            # Beim Ändern einer Operation sind die anderen des Jobs nicht im Fenster: „keine
            # angehakte Strategie fährt sie am Ende genau“ wäre ein falscher Alarm (gesehen
            # 2026-11-11 beim Ändern von „Räumen“, daneben lag „Wände schlichten“ im Job).
            return []
        bloecke = self.bloecke
        stl = self._ist_stl()
        if stl:
            # Ein STL: nur Freiform (wie _wahl) – sonst fragte es jedes Dreieck Kontur, Nut, Wand …
            # (am Geist an der 5-Achs-Fräse 25.577 Dreiecke, das Fenster stand 32 s).
            bloecke = [b for b in bloecke if b.s.kennung in FREIFORM_STRATEGIEN]
        je_block = {
            b: set(self._fertige_flaechen(b, form)) for b in bloecke if b.aktiv() or b.moeglich
        }
        fertig = set().union(*(je_block[b] for b in self.aktive_bloecke()))
        fertig |= set(self._geschwenkt(form))  # die kommen in ihrer Ebene oder Aufspannung dran
        if fertig and not stl:  # ein STL hat keine Bohrungen (nur Dreiecke)
            fertig |= {
                n
                for n in self.gewaehlte
                if n not in fertig and bb.bohrung_ueber_boden(form, n) in fertig
            }
        ergebnis = []
        for name in self.gewaehlte:
            if name in fertig or not any(b.s.passt(form, name) for b in bloecke):
                continue
            if not stl and kb.waende(form, [name]) and self._ohne_rohteil(form, name):
                continue  # kein Rohteil vor der Wand: schon fertig (die Stange im Fertigmaß)
            # Entgraten bricht nur die Kanten: Angehakt zählt die Fläche als bearbeitet, als
            # Vorschlag, sie fertig zu machen, taugt es nicht (an der Stirn einer Welle stand
            # sonst „Dafür anhaken: „Entgraten 3D““). Auch keiner, der eben „nichts zu tun“ fand und
            # den Haken abgab (am Geist in einer Ebene der Kette: „Dafür anhaken: „3D-Schlichten““
            # unter dessen „Auf den gewählten Flächen gibt es nichts zu fräsen“).
            koennten = [
                b
                for b in bloecke
                if not b.aktiv()
                and not b.schon_weg
                and name in je_block.get(b, ())
                and b not in (self.entgraten, self.entgraten3d)
                # Ohne Werkzeug führte „Dafür anhaken“ in eine Sackgasse: „Restschlichten“
                # angehakt, kein Fräser, „Anlegen“ grau (Alltagsteil Leiste mit Kehlnut R 5).
                and b.fraeser() is not None
            ]
            ergebnis.append((name, koennten))
        return ergebnis

    def _unfertig_ohne(self):
        """Kennungen, die „Dafür anhaken“ nicht nennt – in den Schritten, was die Übersicht unter
        „Nicht dabei“ mit seinem Grund zeigt (anhaken hülfe dort nicht)."""
        return ()

    def _unfertig_zeigen(self, form):
        """Rot über den Blöcken, welche gewählte Fläche am Ende keine genaue Bahn hätte – ein
        Zapfen aus dem Räumen wäre ein Vieleck im Aufmaß – und welcher Haken sie fertig macht."""
        unfertig = self._unfertige(form) if self.job is not None else []
        self._unfertig_liste = unfertig  # die Schritte färben sie im Teil (gui_bearbeitung_beta)
        if not unfertig:
            self.unfertig.hide()
            # Eine Dichtnut ist gewählt, aber kein Stoßwerkzeug da: Der Knopf, der eins anlegt,
            # steht hier auch, wenn sonst alles fertig wird – Hobeln ist ein Angebot, kein Muss.
            angebot = self._hobeln_angebot(form) if self.job is not None else None
            if angebot is None:
                self._unfertig_aktion = None
                self.unfertig_angebot.hide()
            else:
                satz, knopf_text, self._unfertig_aktion = angebot
                self.unfertig_satz.setText(satz)
                self.unfertig_knopf.setText(knopf_text)
                self.unfertig_knopf.setToolTip(tr("ba.hobeln.anlegen.tooltip"))
                self.unfertig_angebot.show()
            return
        namen = [name for name, _k in unfertig]
        angebot = self._senken_angebot(form, namen)
        if angebot is None:
            angebot = self._ringnut_angebot(form, namen)
        if angebot is None:
            angebot = self._schraeg_angebot(form, namen)
        tipp = ""
        nut_flaechen = {f for n in self._hobelnuten(form) for f in n.flaechen}
        if angebot is None and set(namen) & nut_flaechen and self.job is not None:
            # Eine Dichtnut wird so nicht fertig (der Fräser passt nicht hinein): Hobeln macht sie
            # aus dem Vollen – der Knopf, der ein Stoßwerkzeug anlegt.
            angebot = self._hobeln_angebot(form)
            tipp = tr("ba.hobeln.anlegen.tooltip") if angebot is not None else ""
        if angebot is None:
            angebot = self._bohrer_angebot_unfertig(namen)
        if angebot is None:
            self._unfertig_aktion = None
            self.unfertig_angebot.hide()
        else:
            satz, knopf_text, self._unfertig_aktion = angebot
            self.unfertig_satz.setText(satz)
            self.unfertig_knopf.setText(knopf_text)
            self.unfertig_knopf.setToolTip(tipp)
            self.unfertig_angebot.show()
        flaechen = ", ".join(namen[:4]) + (" …" if len(namen) > 4 else "")
        bloecke = []
        for _name, koennten in unfertig:
            for block in koennten:
                if block not in bloecke:
                    bloecke.append(block)
        ohne = self._unfertig_ohne()
        woanders = [b for b in bloecke if b.s.kennung in ohne]
        bloecke = [b for b in bloecke if b.s.kennung not in ohne]
        if bloecke:
            titel = ", ".join(f"„{b.s.titel()}“" for b in bloecke)
            text = tr("ba.unfertig", flaechen=flaechen, bloecke=titel)
        elif woanders:
            text = tr("ba.unfertig.nicht_dabei", flaechen=flaechen)
        elif angebot is not None:
            text = tr("ba.unfertig.mit_angebot", flaechen=flaechen)  # der Knopf darunter
        else:
            text = tr("ba.unfertig.keiner", flaechen=flaechen)
        # Warum: Planfräsen oder Räumen ist angehakt, erreicht die Fläche aber nicht ganz.
        for block in (self.plan, self.raeumen):
            if not block.aktiv():
                continue
            unerreicht = {n: a for n, a in self._unerreicht(block, form).items() if n in namen}
            if unerreicht:
                name, anteil = min(unerreicht.items(), key=lambda e: e[1])
                text += " " + tr(
                    "ba.unfertig.erreicht",
                    block=block.s.titel(),
                    flaeche=name,
                    anteil=int(round(100.0 * anteil)),
                    werkzeug=_ziel_werkzeug(block.fraeser()),
                )
        self.unfertig.setText(dezimal(text))
        self.unfertig.show()

    def _block_rechnen(self, block, form, boeden, gerechnet, nur_anders=False):
        """_block_schritte am Stück (wartet auf Nebenrechner); gibt zurück, ob er gerechnet hat."""
        lauf = self._block_schritte(block, form, boeden, gerechnet, nur_anders)
        while True:
            try:
                schritt = next(lauf)
            except StopIteration as ende:
                return ende.value
            _abwarten(schritt)

    def _block_schritte(self, block, form, boeden, gerechnet, nur_anders=False):
        """Die Vorschau eines Blocks, wenn er angehakt ist oder im Wettbewerb steht; sonst leer.
        `gerechnet` merkt je Block, woraus sie gerechnet ist – seine Flächen, was der Assistent
        ihm vorgibt, sein Materialstand. Mit `nur_anders` (nach dem Wettbewerb) rechnet er nur,
        wenn sich daran etwas geändert hat. Gibt zurück, ob er gerechnet hat."""
        if nur_anders and boeden is not None and block in (self.plan, self.raeumen):
            return False  # die Folge (_folge) hat beide gerechnet, mit ihren Sätzen
        dabei = self._dabei(block)
        if block is self.raeumen and boeden is not None and dabei:
            yield from self._folge_schritte(form, boeden)  # setzt die Haken selbst
            return False
        if block is self.restraeumen:
            yield from self._restraeumen_schritte(form)  # nach dem Räumen: was es ausließ
            dabei = block.aktiv() or self._im_wettbewerb(block)
        if block is self.schlichten_danach:
            self._schlichten_danach_einrichten(form)  # mit dem Räumen oder der Nut
            dabei = block.aktiv()
        if not dabei:
            # Nach dem Wettbewerb bleibt stehen, was er dem Verlierer hingeschrieben hat – nur
            # „Rest räumen“ und „Schlichten danach“ ohne Räumen davor haben nichts mehr zu sagen.
            if not nur_anders or block in (self.restraeumen, self.schlichten_danach):
                block.leeren()
                gerechnet.pop(block, None)
            return False
        eigen = zusatz = self._zusatz(block, form)
        stand = None
        if block in (
            self.plan, self.nut, self.raeumen, self.kontur, self.schruppen3d, self.fase,
            self.bohrung,
        ):  # fmt: skip
            stand = yield from self._materialstand_schritte(block, form)
            zusatz = dict(zusatz or {}, materialstand=stand)
        elif block in (self.restraeumen, self.schlichten_danach, self.zentrieren, self.rest):
            # Nach dem Räumen (Restmaterial auch nach der Kontur) derselben Flächen – sie treten
            # nicht gegen es an.
            stand = yield from self._materialstand_schritte(block, form, flaechen=())
            zusatz = dict(zusatz or {}, materialstand=stand)
        flaechen = self._flaechen(block, form)
        woraus = (tuple(flaechen), eigen, getattr(stand, "kennung", None))
        if nur_anders and gerechnet.get(block) == woraus:
            return False
        if (
            block is self.raeumen
            and not flaechen
            and self.nut.aktiv()
            and self._eigene(block, form)
        ):
            # Alle seine Gründe fräst die angehakte Nut (die Ringnut am Messspitzenhalter, „Alles
            # aus dieser Aufspannung“): Ohne eigene Fläche räumte es sonst die Oberseite – „steht
            # nichts“, und „Anlegen“ ging nicht. Es gibt den Haken ab (_schon_weg_abhaken).
            block.leeren()
            block.hinweis.setText(tr("ba.raeumen.bei_nut"))
            block.schon_weg = block.gerechnet = True
            self._raeumen_bei_nut = True
            gerechnet[block] = woraus
            return True
        if block is self.kontur and not flaechen and self._eigene(block, form):
            # Ihre Wände räumt das Räumen bis durch, oder vor ihnen steht kein Rohteil – nichts zu
            # tun: Sie gibt den Haken ab wie nach dem Materialstand (_schon_weg_abhaken).
            block.leeren()
            if set(self._eigene(block, form)) & set(self._durch_waende(form)):
                block.hinweis.setText(tr("ba.kontur.beim_raeumen"))
            elif eng := self._kontur_zu_breit(form):
                block.hinweis.setText(tr("ba.kontur.zu_breit", d=eng))
            else:
                block.hinweis.setText(tr("ba.kontur.kein_rohteil"))
            block.schon_weg = block.gerechnet = True
            gerechnet[block] = woraus
            return True
        yield from block.vorschau_schritte(self.job, flaechen, zusatz)
        gerechnet[block] = woraus
        if block is self.raeumen and block.vorschau is None and self._raeumen_umsonst(form):
            # „Steht nichts“ – und alles, was es hätte, ist ein Grund der Nut oder eine Wand ohne
            # Rohteil davor (der Mantel der Stange im Fertigmaß, Manuels Messspitzenhalter): Es
            # gibt den Haken ab wie nach dem Materialstand, statt rot angehakt zu bleiben.
            block.leeren()
            block.hinweis.setText(tr("ba.raeumen.umsonst"))
            block.schon_weg = True
            if self.nut.aktiv():
                # Dann schlichtet „Schlichten danach“ nach der Nut, mit ihrem Fräser – sonst folgte
                # es dem Räumen, bis es den Haken abgab, und blieb mit dessen Ø 12 stehen
                # („Alles aus dieser Aufspannung“ am Messspitzenhalter; die Wände der Ringnut
                # blieben mit Aufmaß).
                self._raeumen_bei_nut = True
        if block is self.kontur:
            self._kontur_text(form, eigen)
        if block is self.flanke and eigen and block.ergebnis_basis:
            aufmass = groesse_zeigen(eigen["aufmass"], einheiten.LAENGE, 2) or "0"
            block.ergebnis.setText(
                tr("ba.fl.vor_spirale", text=block.ergebnis_basis, aufmass=aufmass)
            )
        if block is self.bohren and (zusatz or {}).get("reiben") and block.ergebnis_basis:
            d = groesse_zeigen(block.fraeser().durchmesser, einheiten.LAENGE) or "0"
            block.ergebnis.setText(tr("ba.bohren.vorbohren", text=block.ergebnis_basis, d=d))
        return True

    def _dabei(self, block):
        """Rechnet der Block mit – angehakt oder im Wettbewerb?"""
        return block.aktiv() or self._im_wettbewerb(block)

    def _raeumt(self, form):
        """Die Flächen, die das Räumen wirklich räumt: seine Flächen ohne die Böden der Taschen,
        in die sein Fräser nicht passt (B-007; raeumen_bahn.Raeumbahn.ausgelassen)."""
        ausgelassen = set(getattr(self.raeumen.vorschau, "ausgelassen", None) or [])
        rest = self.restraeumen
        if rest.aktiv() and rest.vorschau is not None:
            # Was „Rest räumen“ mit dem kleineren Fräser nachholt, ist geräumt.
            ausgelassen &= set(getattr(rest.vorschau, "ausgelassen", None) or [])
        return set(self._flaechen(self.raeumen, form)) - ausgelassen

    def _raeumen_ausgelassen_zeigen(self):
        """Hinter das Ergebnis des Räumens, in welche Taschen sein Fräser nicht passt (B-007,
        Manuels Testteil: die dreieckige Tasche und der Ø 12) – sie bleiben stehen; bisher fiel
        das ohne ein Wort aus."""
        block = self.raeumen
        ausgelassen = list(getattr(block.vorschau, "ausgelassen", None) or [])
        text = block.ergebnis.roh()  # mit der Naht zur Begründung – sie wird wieder gesetzt
        if not ausgelassen or not text or block.fraeser() is None:
            return
        d = groesse_zeigen(block.fraeser().durchmesser, einheiten.LAENGE) or "0"
        flaechen = ", ".join(ausgelassen)
        rest = self.restraeumen
        form = vr.modell(self.job).Shape if self.job is not None else None
        if form is not None and not any(hf.ebenen_oben(form, [n]) for n in ausgelassen):
            # Nur Wände: ein Gebiet bis durch hinter einer Engstelle (W-034), keine Tasche.
            if rest.aktiv() and rest.vorschau is not None:
                werkzeug = mg.genannt(rest.fraeser(), self.magazin())
                neu = tr("ba.raeumen.eng.rest", text=text, flaechen=flaechen, d=d, t=werkzeug)
            else:
                neu = tr("ba.raeumen.eng", text=text, flaechen=flaechen, d=d)
            block.ergebnis.setText(neu)
            return
        if rest.aktiv() and rest.vorschau is not None:
            werkzeug = mg.genannt(rest.fraeser(), self.magazin())
            if len(ausgelassen) == 1:
                neu = tr(
                    "ba.raeumen.ausgelassen.rest", text=text, flaeche=flaechen, d=d, t=werkzeug
                )
            else:
                neu = tr(
                    "ba.raeumen.ausgelassen.rest.mehrere", text=text, flaechen=flaechen, d=d,
                    t=werkzeug,
                )  # fmt: skip
        elif len(ausgelassen) == 1:
            neu = tr("ba.raeumen.ausgelassen", text=text, flaeche=flaechen, d=d)
        else:
            neu = tr("ba.raeumen.ausgelassen.mehrere", text=text, flaechen=flaechen, d=d)
        block.ergebnis.setText(neu)

    def _restraeumen_einrichten(self, form):
        """_restraeumen_schritte am Stück (wartet auf die Nebenrechner)."""
        for schritt in self._restraeumen_schritte(form):
            _abwarten(schritt)

    def _restraeumen_schritte(self, form):
        """„Rest räumen“ nach der Vorschau des Räumens (W-013 T3; Manuel: „auch mit mehreren
        Arbeitsschritten“): Lässt das Räumen eine Tasche aus, weil sein Fräser nicht hineinpasst,
        und passt ein kleinerer aus der Werkzeugverwaltung, wird der Block möglich, bekommt den
        größten, der passt, und – solange niemand ihn von Hand gesetzt hat – den Haken. Sonst
        steht er bei dem, was nicht zur Wahl passt. Fährt die Kontur die Wände einer solchen
        Tasche, bekommt auch „Restmaterial“ den Haken: Ihr Fräser kommt dort nicht überall hin.
        Ein Generator wie _block_schritte: Er liefert die Aufträge, auf die er wartet."""
        rest, gross = self.restraeumen, self.raeumen
        ausgelassen = []
        if gross.aktiv() and gross.fraeser() is not None and self.zu_aendern is None:
            ausgelassen = list(getattr(gross.vorschau, "ausgelassen", None) or [])
        passend = None
        if ausgelassen:
            passend = yield from self._restraeumfraeser_schritte(form, ausgelassen)
        moeglich = passend is not None
        geaendert = moeglich != rest.moeglich
        self._fuellt = self._ruhig = True
        try:
            rest.moeglich = moeglich
            rest.haken.setEnabled(moeglich)
            rest.erklaerung.setText(rest.s.text() if moeglich else rest.s.unmoeglich_text())
            if not moeglich:
                rest.haken.setChecked(False)
            elif not rest.von_hand:
                rest.haken.setChecked(True)
            # Der größte, der passt – ein kleinerer, von Hand gewählt, bleibt.
            jetzt = rest.fraeser()
            zu_gross = jetzt is None or (
                moeglich and float(jetzt.durchmesser) > float(passend.durchmesser) + 1e-6
            )
            if moeglich and zu_gross:
                self._fuellt = False  # die Einsätze des neuen Fräsers füllen
                rest.fraeser_setzen(passend)
                self._fuellt = True
            rest.zustand_zeigen()
            wand = self.rest
            an_der_wand = set(_waende_um(form, ausgelassen)) & set(
                self._flaechen(self.kontur, form)
            )
            dazu = rest.aktiv() and self.kontur.aktiv() and bool(an_der_wand)
            if dazu and wand.moeglich and not wand.von_hand:
                wand.haken.setChecked(True)
                wand.zustand_zeigen()
        finally:
            self._fuellt = self._ruhig = False
        if geaendert:
            self._bloecke_ordnen()

    def _nur_eng(self):
        """Was „Rest räumen“ vom Räumen übernimmt: Lässt es enge Gebiete aus, nur sie –
        {"nur_eng": Radius seines Fräsers}; sonst None (die ausgelassenen Taschen ganz)."""
        gross = self.raeumen.fraeser()
        if not self.raeumen.aktiv() or gross is None or not self._kleinerer_raeumfraeser():
            return None
        return {"nur_eng": float(gross.durchmesser) / 2.0}

    def _kleinerer_raeumfraeser(self):
        """Hat „Rest räumen“ einen Fräser, deutlich kleiner als der des Räumens (höchstens drei
        Viertel)? Dann lässt das Räumen enge Gebiete aus (_zusatz, W-034)."""
        gross = self.raeumen.fraeser()
        if gross is None or float(gross.durchmesser) <= 0:
            return False
        grenze = 0.75 * float(gross.durchmesser) + 1e-6
        return any(float(w.durchmesser) <= grenze for w in self.restraeumen._fraeser)

    def _restraeumfraeser_schritte(self, form, ausgelassen):
        """Der größte Fräser der Werkzeugverwaltung, kleiner als der des Räumens, der in alle
        Taschen passt, die es ausließ – None, wenn keiner (ein Generator: Er liefert die Aufträge,
        auf die er wartet). Probiert wird mit der Vorschau, vom größten her; das Ergebnis je Wahl
        gemerkt. Die Vorschauen der Kandidaten rechnen gleichzeitig auf den Nebenrechnern (am
        C-Ring stand das Fenster sonst 1,8 s, unter Last 3,8 s); gewählt wird wie nacheinander."""
        rest, gross = self.restraeumen, self.raeumen
        gross_d = float(gross.fraeser().durchmesser)
        werte = gross.werte()
        schluessel = (
            tuple(ausgelassen),
            round(gross_d, 6),
            round(float(werte["aufmass"]), 6),
            tuple(w.kennung for w in rest._fraeser),
            self.werkstoff(),
        )
        gemerkt = getattr(self, "_restraeumfraeser_gemerkt", None)
        if gemerkt is not None and gemerkt[0] == schluessel:
            return gemerkt[1]
        kandidaten = []
        for werkzeug in sorted(
            (w for w in rest._fraeser if float(w.durchmesser) < gross_d - 1e-6),
            key=lambda w: -float(w.durchmesser),
        ):
            einsaetze = rest._passende_einsaetze(werkzeug, self.werkstoff())
            arten = [e.art for e in einsaetze]
            einsatz = next(
                (einsaetze[arten.index(a)] for a in rest.s.einsatz_reihenfolge if a in arten),
                einsaetze[0] if einsaetze else None,
            )
            if einsatz is not None:
                kandidaten.append((werkzeug, einsatz))
        passend = None
        # Erst einer, der überall bequem hinkommt – ein Gebiet hinter einer Engstelle von außen
        # mit höchstens halb so breitem Fräser (W-034) –, sonst der größte, der überhaupt passt.
        for bequem in (True, False):
            argumente = [
                self._restraeumen_argumente(werkzeug, einsatz, ausgelassen, bequem, werte)
                for werkzeug, einsatz in kandidaten
            ]
            auftraege = [self._restraeumen_auftrag(*a) for a in argumente]
            try:
                for (werkzeug, _einsatz), a, auftrag in zip(
                    kandidaten, argumente, auftraege, strict=True
                ):
                    bahn = None
                    if auftrag is not None:
                        yield auftrag
                        ergebnis = _aus_dem_hintergrund(auftrag)
                        if ergebnis is not None and ergebnis[0] == "fehler":
                            continue  # passt auch nicht
                        if ergebnis is not None:
                            bahn = ergebnis[1][0]
                    if bahn is None:
                        try:
                            bahn = ra.vorschau(self.job, self.job.Model.Group, *a[0], **a[1])
                        except (ValueError, RuntimeError):
                            continue  # passt auch nicht
                    if not bahn.ausgelassen:
                        passend = werkzeug
                        break
            finally:
                _wartende_zurueck(auftraege)
            if passend is not None:
                break
        self._restraeumfraeser_gemerkt = (schluessel, passend)
        return passend

    def _restraeumen_argumente(self, werkzeug, einsatz, ausgelassen, bequem, werte):
        """(Argumente, Schlüsselwörter) für raeumen.vorschau nach Job und Modell – ein Kandidat
        für „Rest räumen“ (_restraeumfraeser_schritte)."""
        rest = self.restraeumen
        return (
            (
                ff.von_werkzeug(werkzeug),
                rest.s.vorschlag("zustellung", werkzeug, einsatz),
                rest.s.vorschlag("zeilenabstand", werkzeug, einsatz),
                float(werte["aufmass"]),
                list(ausgelassen),
            ),
            {
                "schneidenlaenge": float(werkzeug.schneidenlaenge or 0.0),
                "eintauchwinkel": _eintauchwinkel(werkzeug),
                "eng_lassen": bequem,
                "nur_eng": (self._nur_eng() or {}).get("nur_eng", 0.0),
            },
        )

    def _restraeumen_auftrag(self, argumente, weiter):
        """Die Vorschau eines Kandidaten für „Rest räumen“ als Auftrag an einen Nebenrechner
        (bearbeitung_vorschau.strategie) – None ohne Nebenrechner, dann rechnet sie hier."""
        from . import nebenrechner as nr

        try:
            pool = nr.pool()
            if not pool.verfuegbar():
                return None
            kopie = pool.kopie(self.job.Document, wiederverwenden=True)
            return pool.auftrag(
                "bearbeitung_vorschau", "strategie", kopie, self.job.Name, "raeumen",
                argumente, weiter, None,
            )  # fmt: skip
        except Exception as fehler:  # noqa: BLE001 – dann rechnet sie hier, wie bisher
            FreeCAD.Console.PrintLog(f"CAM-Addon: Rest räumen im Nebenrechner: {fehler}\n")
            return None

    def _schlichten_danach_einrichten(self, form):
        """„Schlichten danach“ geht, sobald das Räumen angehakt ist und gerechnet hat (nicht beim
        Ändern). Wird es möglich, ist der Fräser des Räumens vorgewählt – mit seinem Einsatz
        „Schlichten“ (einsatz_reihenfolge); einen anderen wählt man von Hand. Angehakt wird es nur
        von Hand: Ob nach dem Räumen geschlichtet wird, entscheidet, wer fräst – außer das Räumen
        räumt bis durch, wo sonst die Kontur die Wände fertig gemacht hätte (Frage 4: „Schlichten
        danach“ macht die Wände)."""
        block = self.schlichten_danach
        # Gibt das Räumen der Nut alle Gründe ab, schlichtet es nach der Nut – mit ihrem Fräser
        # (sonst blieb der Ø 12 des Räumens, der nicht in die Ringnut passt).
        raeumt = self.raeumen.aktiv() and not getattr(self, "_raeumen_bei_nut", False)
        gross = self.raeumen if raeumt else self.nut
        if raeumt and self._nut_eng_fuer(self.raeumen.fraeser(), form):
            # Die Nut, die die angehakte Nut mit Aufmaß lässt, ist für den Fräser des Räumens zu
            # schmal (der Hals der T-Nut 12 breit nach dem Ø 8, das Räumen mit Ø 12): Er schnitte
            # dort in voller Breite, der Leergang läge nicht beim Aufmaß (Szenario nut_wege) – dann
            # der Fräser der Nut; er ist kleiner, passt also auch, wo das Räumen räumte.
            gross = self.nut
        moeglich = self.zu_aendern is None and (raeumt or self._nut_laesst_aufmass())
        geaendert = moeglich != block.moeglich
        self._fuellt = self._ruhig = True
        try:
            block.moeglich = moeglich
            block.haken.setEnabled(moeglich)
            block.erklaerung.setText(block.s.text() if moeglich else block.s.unmoeglich_text())
            if not moeglich:
                block.haken.setChecked(False)
            elif not block.von_hand and gross.fraeser() is not None:
                jetzt = block.fraeser()
                if jetzt is None or jetzt.kennung != gross.fraeser().kennung:
                    self._fuellt = False  # die Einsätze des Fräsers füllen
                    block.fraeser_setzen(gross.fraeser())
                    self._fuellt = True
                waende = set(self._schlichten_danach_zusatz(form).get("wand_flaechen", ()))
                durch = bool(waende & set(self._durch_waende(form)))
                nut = self._nut_laesst_aufmass()
                if (durch or nut) and not block.haken.isChecked():
                    block.haken.setChecked(True)
                    self._danach_wegen_nut = nut and not durch
                    geaendert = True
                stopp = block.haken_felder["messstopp"]
                if nut and block.haken.isChecked() and not stopp.isChecked():
                    if not getattr(self, "_stopp_wegen_nut", False):
                        # Nach der Nut von sich aus mit Messstopp: Schruppen, messen, schlichten
                        # (Manuel, 2026-10-17) – auch neben dem Räumen bis durch (sonst blieben
                        # die Nutwände mit Aufmaß stehen, Gegenleser zu P-41; W-034). Einmal je
                        # Nut mit Aufmaß: Wer ihn abhakt, bleibt dabei.
                        stopp.setChecked(True)
                        self._stopp_wegen_nut = True
                elif not nut and getattr(self, "_stopp_wegen_nut", False):
                    # „Wie soll die Nut werden?“ → „passend“: Die Nut lässt kein Aufmaß mehr. Was
                    # nur sie angehakt hatte, geht wieder weg – sonst blieben Leergang und
                    # Messstopp an den Außenwänden, die das Räumen bis durch räumt (Szenario
                    # nut_wege), und ohne sie fuhr „Wände schlichten“ 929 mm am Teil entlang.
                    stopp.setChecked(False)
                    self._stopp_wegen_nut = False
                    if getattr(self, "_danach_wegen_nut", False) and not durch:
                        block.haken.setChecked(False)
                    self._danach_wegen_nut = False
                    geaendert = True
            block.zustand_zeigen()
        finally:
            self._fuellt = self._ruhig = False
        if geaendert:
            self._bloecke_ordnen()

    def _nut_eng_fuer(self, werkzeug, form):
        """Lässt die angehakte Nut Aufmaß an einer Nut, in der `werkzeug` nicht an einer Wand
        entlang schlichten kann, ohne die andere zu nehmen (nut_bahn.verfahren: „zu_schmal“ oder
        „vollnut“ mit dem Aufmaß der Nut)?"""
        if werkzeug is None or not self._nut_laesst_aufmass():
            return False
        aufmass = float(self.nut.werte().get("aufmass") or 0.0)
        r = float(werkzeug.durchmesser) / 2
        try:
            nuten = nb.nuten(form, self._flaechen(self.nut, form))
        except Exception:  # noqa: BLE001 – OCC: dann wie bisher
            return False
        return any(nb.verfahren(n, r, aufmass) in ("zu_schmal", "vollnut") for n in nuten)

    def _durch_waende(self, form):
        """Die Wände, unter denen das Räumen bis durch räumt (raeumen.durch_ebenen) – leer, wenn
        es nicht angehakt ist."""
        if not self.raeumen.aktiv() or self.raeumen.schon_weg:
            return []  # ohne Räumen – oder es gibt den Haken ab (nichts zu tun)
        return [f for f in self._eigene(self.raeumen, form) if ra.durchgehend(form, f)]

    def _schlichtzug_zeit(self, form):
        """Minuten, die „Schlichten danach“ an den Wänden braucht, unter denen das Räumen bis
        durch räumt – gerechnet, sobald der Block seine Vorschau hat (Auftrag 4, Fable-Aufträge),
        bis dahin geschätzt (_durch_schlichtzug). Gemerkt je Wände, Fräser und Aufmaß: Verliert
        das Räumen mit der gerechneten Zeit, ist der Block nicht mehr möglich und hätte keine –
        mit der Schätzung gewänne das Räumen wieder, der Haken spränge hin und her."""
        durch = tuple(
            sorted(f for f in self._eigene(self.raeumen, form) if ra.durchgehend(form, f))
        )
        werkzeug = self.raeumen.fraeser()
        if not durch or werkzeug is None:
            return 0.0
        schluessel = (durch, werkzeug.kennung, float(self.raeumen.werte().get("aufmass") or 0.0))
        merk = getattr(self, "_schlichtzug_merk", None)
        if merk is None:
            merk = self._schlichtzug_merk = {}
        block = self.schlichten_danach
        zeit = block.zeit if block.aktiv() and block.vorschau is not None else None
        if zeit is not None and zeit > 0 and block.werte().get("waende"):
            zusatz = self._schlichten_danach_zusatz(form)
            waende = tuple(sorted(zusatz.get("wand_flaechen") or ()))
            # Nur die Wände (ein Boden dazu zählte mit): dann ist es die Zeit dieser Wände.
            if waende == durch and not zusatz.get("boden_flaechen"):
                merk[schluessel] = float(zeit)
        if schluessel in merk:
            return merk[schluessel]
        return self._durch_schlichtzug(form)

    def _durch_schlichtzug(self, form):
        """Minuten, die „Schlichten danach“ an den Wänden braucht, unter denen das Räumen bis
        durch räumt – geschätzt: ein Zug an jeder ihrer Unterkanten im Vorschub des Räumens. Im
        Wettbewerb gegen eine Kontur, die selbst schlichtet, kommt das zum Räumen dazu (sonst
        verglich er Schruppen gegen Schruppen und Schlichten). 0 ohne solche Wände."""
        durch = [f for f in self._eigene(self.raeumen, form) if ra.durchgehend(form, f)]
        werkzeug, einsatz = self.raeumen.fraeser(), self.raeumen.einsatz()
        if not durch or werkzeug is None or einsatz is None:
            return 0.0
        _n, vorschub, _senkrecht = js.werte_im_job(werkzeug, einsatz, self.job)
        if vorschub <= 0:
            return 0.0
        laenge = sum(k.Length for w in kb.waende(form, durch) for k in w.kanten)
        return laenge / vorschub

    def _nut_laesst_aufmass(self):
        """Lässt die Nut an ihren Wänden das Aufmaß stehen (angehakt, Aufmaß, kein Schlichtgang
        im selben Durchgang) – dann macht „Schlichten danach“ die Wände fertig?"""
        nut = self.nut
        if not nut.aktiv():
            return False
        werte = nut.werte()
        return float(werte.get("aufmass") or 0.0) > 0 and not werte.get("schlichten")

    def _schlichten_danach_zusatz(self, form):
        """Was „Schlichten danach“ vom Räumen übernimmt: die Böden, die es räumt, die Wände um sie –
        ohne die, die die Kontur schon fährt –, seine Aufmaße und den Gleichlauf. Ohne Räumen von
        der Nut: ihre Wände mit ihrem Aufmaß (der Grund ist auf Tiefe)."""
        raeumen = self.raeumen
        nut_waende, nut_aufmass = [], 0.0
        ringe, ring_waende = [], []
        enge, enge_waende = [], []
        if self._nut_laesst_aufmass():
            werte_nut = self.nut.werte()
            schlicht = self.schlichten_danach.fraeser()
            r_s = float(getattr(schlicht, "durchmesser", 0.0) or 0.0) / 2
            for name in self._flaechen(self.nut, form):
                for n in nb.nuten(form, [name]):
                    if r_s > 0 and nb.verfahren(n, r_s) == "zu_schmal":
                        # Der Fräser des Schlichtens passt nicht hinein: Die Kontur führe an der
                        # einen Wand durch die andere (am C-Ring Ø 12 in der 10 mm breiten Nut,
                        # beide Stege 5 mm tief weg, W-029) – die Wände schlichtet eine Nut „nur
                        # schlichten“ mit dem Fräser der Nut.
                        if name not in enge:
                            enge.append(name)
                        enge_waende += [w for w in n.waende if w not in enge_waende]
                    elif n.ring or n.bogen is not None:
                        # Die Ringnut schlichtet eine Nut „nur schlichten“ – beide Wände, auch
                        # eine Fase außen (die Kontur führe nur die senkrechte). Ebenso die
                        # Bogennut (die C-Nut des C-Rings): An ihren gebogenen Wänden fuhr die
                        # Kontur fast nichts – seit „Schlichten danach“ dort den Ø 6 der Nut nimmt
                        # (0.413.0), blieben beide Wände auf Aufmaß (szenario_bearbeitung_cring_alles).
                        if name not in ringe:
                            ringe.append(name)
                        ring_waende += [w for w in n.waende if w not in ring_waende]
                    else:
                        nut_waende += [w for w in n.waende if w not in nut_waende]
            nut_aufmass = float(werte_nut["aufmass"])
        ring_zusatz = {"nut_ringe": ringe, "nut_ring_waende": ring_waende} if ringe else {}
        if enge:
            nf = self.nut.fraeser()
            ring_zusatz.update(
                nut_eng=enge,
                nut_eng_waende=enge_waende,
                nut_eng_radius=float(nf.durchmesser) / 2,
                nut_eng_schneide=float(getattr(nf, "schneidenlaenge", 0.0) or 0.0),
                nut_eng_winkel=_eintauchwinkel(nf),
            )
        if not raeumen.aktiv() or getattr(self, "_raeumen_bei_nut", False):
            if not nut_waende and not ringe and not enge:
                return {}
            return {
                "boden_flaechen": [],
                "wand_flaechen": nut_waende,
                "aufmass_wand": nut_aufmass,
                "aufmass_boden": 0.0,
                "gleichlauf": bool(self.nut.werte()["gleichlauf"]),
                **ring_zusatz,
            }
        werte = raeumen.werte()
        geraeumt = sorted(self._raeumt(form))
        # Wände, unter denen das Räumen bis durch räumt (raeumen.durch_ebenen): selbst Wände.
        durch = [f for f in geraeumt if ra.durchgehend(form, f)]
        boeden = [f for f in geraeumt if f not in durch]
        kontur = set(self._flaechen(self.kontur, form)) if self.kontur.aktiv() else set()
        # Räumen und Nut zusammen (Gegenleser zu P-41): die Wände der Nut dazu, das größere Aufmaß
        # – die Kontur nimmt so viel weg und macht beide auf Maß.
        waende = [w for w in _waende_um(form, boeden) + durch + nut_waende if w not in kontur]
        # Nicht die Wände, vor denen kein Rohteil steht (der Mantel im Rundmaterial, W-034).
        waende = [w for w in dict.fromkeys(waende) if not self._ohne_rohteil(form, w)]
        waende = [w for w in waende if w not in ring_waende and w not in enge_waende]
        # Der Leergang nur an der Nut – gemessen wird sie (_messmerkmal); an der Leiste mit T-Nut
        # fuhr er sonst auch die Außenwände, 1711 mm mehr (Durchsicht 2026-11-28).
        leergang = [w for w in nut_waende if w in waende]
        return {
            "boden_flaechen": boeden,
            "wand_flaechen": waende,
            "aufmass_wand": max(float(werte["aufmass"]), nut_aufmass),
            "aufmass_boden": float(werte["aufmass_boden"]),
            "gleichlauf": bool(werte["gleichlauf"]),
            **({"leergang_waende": leergang} if leergang else {}),
            **ring_zusatz,
        }

    def _schon_weg_abhaken(self):
        """Wer „Hier ist nichts mehr zu tun“ sagt (Materialstand, W-012), verliert den Haken –
        solange ihn niemand von Hand gesetzt hat; sonst stünde dort ein Haken, und „Anlegen“
        ginge nicht."""
        weg = [b for b in self.bloecke if b.aktiv() and b.schon_weg and not b.von_hand]
        if not weg:
            return
        self._fuellt = True
        try:
            for block in weg:
                block.haken.setChecked(False)
                block.zustand_zeigen()
        finally:
            self._fuellt = False
        self.nichts_angehakt.setVisible(not self.aktive_bloecke())

    def _ziel_zeigen(self, form):
        """Wie viel weg muss und wie lange der Fräser des Räumens (sonst des Planfräsens, der
        Kontur) mit seinen Werten dafür mindestens braucht – mit dem ap, das jede Stelle hergibt
        – und welcher Fräser der Werkzeugkiste schneller wäre (zielzeit; Manuel, 2026-10-02)."""
        self.ziel_text.setText("")
        self._schneller = None
        self.knopf_schneller.hide()
        material = self._ziel_material(form)
        if material is None or material.volumen <= 0:
            return
        volumen = groesse_fest(material.volumen / 1000.0, einheiten.VOLUMEN, 1)
        saetze = [
            tr("ba.ziel.volumen", volumen=f"{volumen} {einheiten.einheit(einheiten.VOLUMEN)}")
        ]
        eigene = None
        # Die angehakten zuerst: Nach „Übernehmen“ räumt oft das Planfräsen allein, und das
        # Räumen behält nur den Fräser für den Rest.
        bloecke = (self.raeumen, self.plan, self.kontur, self.nut)
        for block in sorted(bloecke, key=lambda b: not b.aktiv()):
            werkzeug, einsatz = block.fraeser(), block.einsatz()
            werte = zz.werte(werkzeug, einsatz) if werkzeug and einsatz else None
            if werte is not None and werkzeug.art in zz.WEGNEHMER:
                eigene = (werkzeug, zz.ziel(material, werkzeug.durchmesser / 2, *werte))
                break
        if eigene is not None:
            werkzeug, ziel = eigene
            ap = groesse_zeigen(ziel.ap_wirksam, einheiten.LAENGE, 1) or "0"
            saetze.append(
                tr(
                    "ba.ziel.mit",
                    werkzeug=_ziel_werkzeug(werkzeug),
                    zeit=_ziel_minuten(ziel.zeit),
                    ap=f"{ap} {einheiten.einheit(einheiten.LAENGE)}",
                    anteil=int(round(100.0 * ziel.ap_wirksam / ziel.ap)),
                )
            )
            if ziel.rest > 0.02 * material.volumen:
                rest = groesse_fest(ziel.rest / 1000.0, einheiten.VOLUMEN, 1)
                saetze.append(
                    tr("ba.ziel.rest", rest=f"{rest} {einheiten.einheit(einheiten.VOLUMEN)}")
                )
        angebote = []
        if self.bibliothek is not None:
            # An der Stange der Drehmaschine nur die Fräser, die von vorn gehen (axial, W-025).
            werkzeuge = [w for w in self.bibliothek.werkzeuge if self.von_vorn_moeglich(w)]
            angebote = zz.vergleiche(material, werkzeuge, self.werkstoff())
            # Keiner, der nicht in die gewählten Flächen kommt (_flaechenfraeser_waehlen).
            angebote = [a for a in angebote if self._passt_angebot(form, a)]
        if angebote:
            beste = angebote[0]
            vergleich = None
            if eigene is not None:
                gleich = [a for a in angebote if a.werkzeug.kennung == eigene[0].kennung]
                vergleich = gleich[0].zeit if gleich else eigene[1].zeit
            # Schon in den angehakten Strategien (übernommen): kein Angebot mehr.
            genutzt = {
                b.fraeser().kennung
                for b in (self.plan, self.raeumen, self.kontur, self.rest, self.nut)
                if b.aktiv() and b.fraeser() is not None
            }
            schon = beste.werkzeug.kennung in genutzt and (
                beste.danach is None or beste.danach.werkzeug.kennung in genutzt
            )
            if not schon and (
                eigene is None
                or (beste.werkzeug.kennung != eigene[0].kennung and beste.zeit < 0.8 * vergleich)
            ):
                wer = _ziel_werkzeug(beste.werkzeug)
                if beste.danach is not None:
                    wer = tr(
                        "ba.ziel.danach", werkzeug=wer, rest=_ziel_werkzeug(beste.danach.werkzeug)
                    )
                saetze.append(tr("ba.ziel.schneller", werkzeug=wer, zeit=_ziel_minuten(beste.zeit)))
                if self.zu_aendern is None:
                    self._schneller = beste
                    self.knopf_schneller.show()
        self._passt_zeigen()
        self.ziel_text.setText(" ".join(saetze))
        self._ziel_je_block(form, material)

    def schneller_uebernehmen(self):
        """„Übernehmen“ unter der Ziel-Zeile: die schnelleren Fräser in die Strategien – ein
        Planfräser ins Planfräsen und der für den Rest ins Räumen (das Räumen nimmt dann nur
        die Taschenböden, _folge), ein Schaftfräser ins Räumen und der für den Rest ins
        Restmaterial. Gibt zurück, ob sich etwas geändert hat."""
        angebot = self._schneller
        if angebot is None or self.job is None:
            return False
        erster = angebot.werkzeug
        rest = angebot.danach.werkzeug if angebot.danach is not None else None
        if erster.art == wz.PLANFRAESER:
            paare = ((self.plan, erster), (self.raeumen, rest))
        else:
            paare = ((self.raeumen, erster), (self.rest, rest))
        geaendert = False
        for block, werkzeug in paare:
            if werkzeug is not None and block.fraeser_setzen(werkzeug):
                geaendert = True
        if geaendert:
            self.knopf_schneller.hide()
            self.vorschau_starten()
        return geaendert

    def _ziel_je_block(self, form, material):
        """Hinter die Zeit von Planfräsen und Räumen, wie gut ihr Weg ist (Manuel, 2026-10-02:
        „Ist diese Wegestrategie wirklich gut?“): ihre Zeit geteilt durch die Zielzeit ihres
        Fräsers mit ihren Werten für das, was bis zu ihren Flächen weg muss – „1,03 × Ziel“.
        Räumt das Räumen nach dem Planfräsen nur die Taschenböden, zählt nur die Tasche."""
        for block in (self.plan, self.raeumen):
            werkzeug, einsatz, basis = block.fraeser(), block.einsatz(), block.ergebnis_basis
            text = block.ergebnis.roh()  # wie basis mit der Naht zur Begründung
            if None in (block.zeit, werkzeug, einsatz) or not basis or not text.startswith(basis):
                continue
            ebenen = hf.ebenen_oben(form, self._flaechen(block, form))
            if not ebenen:
                continue
            oben = None
            if block is self.raeumen and self._raeumen_boeden is not None:
                plan = hf.ebenen_oben(form, self._flaechen(self.plan, form))
                oben = min(e.z for e in plan) if plan else None
            werte = block.werte()
            try:
                ae, ap = float(werte["zeilenabstand"]), float(werte["zustellung"])
            except (TypeError, ValueError):
                continue
            ziel = zz.ziel(
                material.bis(min(e.z for e in ebenen), oben),
                werkzeug.durchmesser / 2,
                ae,
                ap,
                js.werte_im_job(werkzeug, einsatz, self.job)[1],
            )
            if not (0 < ziel.zeit < math.inf):
                continue
            # Gleich hinter die Zeit – was danach steht (Zeilenrichtung, Vergleich, Folge), bleibt.
            zeit = _zeit_text(block.zeit)
            ende = basis.find(zeit) + len(zeit)
            if ende < len(zeit):
                continue
            faktor = dezimal(f"{block.zeit / ziel.zeit:.2f}")
            neu = tr("ba.ziel.faktor", text=basis[:ende], faktor=faktor)
            if not text.startswith(neu):
                block.ergebnis.setText(neu + text[ende:])

    def _ziel_material(self, form):
        """Das Material zwischen Rohteil (Kasten des Jobs) und Teil (zielzeit.Material) – einmal
        gerechnet je Teil und Rohteil –, darin, was nach den Operationen im Job noch steht (der
        Materialstand, W-012; beim Ändern vor der Operation): Was eine Operation davor schon
        weggenommen hat, muss nicht mehr weg."""
        rohteil = getattr(self.job, "Stock", None)
        if rohteil is None or getattr(rohteil, "Shape", None) is None or rohteil.Shape.isNull():
            return None
        kasten, teil = rohteil.Shape.BoundBox, form.BoundBox
        schluessel = tuple(
            round(w, 6)
            for w in (kasten.XMin, kasten.XMax, kasten.YMin, kasten.YMax, kasten.ZMax)
            + (teil.XMin, teil.XMax, teil.YMin, teil.YMax, teil.ZMin, teil.ZMax, _volumen(form))
        )
        gemerkt = getattr(self, "_ziel_gemerkt", None)
        if gemerkt is not None and gemerkt[0] == schluessel:
            material = gemerkt[1]
        else:
            try:
                material = zz.material(
                    form, (kasten.XMin, kasten.XMax, kasten.YMin, kasten.YMax), kasten.ZMax
                )
            except Exception:  # ein Teil, das sich nicht vernetzen lässt: ohne Ziel
                material = None
            self._ziel_gemerkt = (schluessel, material)
        stand = mst.fuer(self.job, vor=self.zu_aendern) if material is not None else None
        if stand is None:
            return material
        gemerkt = getattr(self, "_ziel_stand", None)
        if gemerkt is None or gemerkt[0] != (schluessel, stand.kennung):
            gemerkt = (
                (schluessel, stand.kennung),
                material.unter(stand.hoehen_an(material.x, material.y)),
            )
            self._ziel_stand = gemerkt
        return gemerkt[1]

    def _kontur_text(self, form, zusatz):
        """Der Satz der Kontur, wenn ein anderer Block vor ihr neben den Wänden räumt."""
        if not zusatz or not self.kontur.ergebnis_basis:
            return
        davor = self._kontur_davor(form)
        if davor == "planen":
            text = tr("ba.kontur.nach_planen", text=self.kontur.ergebnis_basis)
        elif davor == "raeumen":
            text = tr("ba.kontur.nach_raeumen_boden", text=self.kontur.ergebnis_basis)
        else:
            text = tr("ba.kontur.nach_raeumen", text=self.kontur.ergebnis_basis)
        self.kontur.ergebnis.setText(text)

    def _in_anlege_reihe(self, bloecke, form=None):
        """`bloecke` in der Reihenfolge, in der sie in den Job kommen: „Schlichten danach“ hinter
        der Nut gleich nach ihr (und nach dem Räumen, wenn es angehakt ist) – Nut, Messstopp, Nut
        schlichten (P-2026-10-17-41). Dieselbe Reihenfolge gilt für den Materialstand der
        Vorschau (P-2026-10-18-64: sonst stand „Schlichten danach“ vor der Nut, nahm ihr alles weg,
        und die Nut verlor bei jeder Änderung den Haken – „Hier ist nichts mehr zu tun“). Bei
        „Flanke grob, Spirale fertig“ (W-039, mit `form`) die Flanke vor das 3D-Schlichten – in
        STRATEGIEN steht es davor, und die Spirale schlichtete die Wände, bevor die Flanke sie
        schruppt (P-2026-10-25-61). In der Frage „Reihenfolge“ „Erst alles schruppen“ gewählt: je
        Block sein Abschnitt (SCHRUPPEN_ZUERST)."""
        reihe = list(bloecke)
        schruppen_zuerst = self._weg.get("reihenfolge") == "schruppen"
        if schruppen_zuerst:  # stabil: in jedem Abschnitt die Folge von vorher
            reihe.sort(key=lambda b: SCHRUPPEN_ZUERST.get(b.s.kennung, 2))
        if (
            form is not None
            and self.flanke in reihe
            and self.schlichten3d in reihe
            and self._spirale_nach_flanke(form)
        ):
            reihe.remove(self.flanke)
            reihe.insert(reihe.index(self.schlichten3d), self.flanke)
        danach = self.schlichten_danach
        if danach not in reihe or not danach.aktiv() or schruppen_zuerst:
            return reihe  # schruppen zuerst: es steht schon am Anfang des Schlichtens
        # Schruppen – messen – schlichten (Manuel, 2026-10-17): hinter alles, was Wände schruppt –
        # auch hinter die Kontur (am C-Ring kam sie nach Messstopp und Schlichten, W-034).
        # Auch hinter eine Nut ohne Aufmaß („passender Fräser“, seit 0.413.0 vorbelegt): Sie schruppt
        # in voller Breite – davor stand „Wände schlichten“ vor der Nut (szenario_ring_vorn).
        quellen = [self.raeumen, self.restraeumen, self.kontur]
        if self.nut.aktiv():
            quellen.append(self.nut)
        quellen = [b for b in quellen if b in reihe and b.aktiv()]
        if quellen:
            reihe.remove(danach)
            reihe.insert(max(reihe.index(b) for b in quellen) + 1, danach)
        return reihe

    def _materialstand(self, block, form, flaechen=None, mit=()):
        """_materialstand_schritte am Stück."""
        return rw.zu_ende(self._materialstand_schritte(block, form, flaechen, mit))

    def _materialstand_schritte(self, block, form, flaechen=None, mit=()):
        """Der Materialstand vor dem Block (W-012): das Rohteil, die Operationen, die im Job
        schon stehen – beim Ändern die vor der Operation –, dazu die Vorschauen der angehakten
        Blöcke davor in diesem Lauf (sie werden vor ihm angelegt; die in `mit` auch ohne Haken).
        Wer dieselben Flächen hat (`flaechen`, ohne: die des Blocks), tritt gegen ihn an und
        kommt nicht davor (Räumen und Planfräsen am Grund der Nut). None ohne Materialstand."""
        if self.zu_aendern is not None:
            return (yield from mst.fuer_schritte(self.job, vor=self.zu_aendern))
        eigene = set(self._flaechen(block, form) if flaechen is None else flaechen)
        dazu = []
        for anderer in self._in_anlege_reihe(self.bloecke, form):
            if anderer is block:
                break
            werkzeug = anderer.fraeser()
            dabei = anderer.aktiv() or anderer in mit
            if not dabei or anderer.vorschau is None or werkzeug is None:
                continue
            if anderer in (self.ringnut, self.hobeln):
                # Die Ringnut unter dem Rand: von oben nimmt sie nichts weg (materialstand). Das
                # Hobeln nimmt nur den Rest am Grund – die Blöcke danach (Kanten) stört er nicht.
                continue
            if eigene & set(self._flaechen(anderer, form)):
                continue
            teile = getattr(anderer.vorschau, "teile", None)
            if teile:
                # „Bohrung fräsen“ mit mehreren Werkzeugen (_bohrteile): je Teil sein Werkzeug.
                for punkte, teil_werkzeug in teile:
                    fraeser = ff.von_werkzeug(teil_werkzeug)
                    if fraeser is not None:
                        dazu.append((anderer.s.titel(), punkte, fraeser))
                continue
            fraeser = ff.von_werkzeug(werkzeug)
            if fraeser is not None:
                dazu.append((anderer.s.titel(), anderer.vorschau.punkte, fraeser))
        return (yield from mst.fuer_schritte(self.job, dazu=dazu))

    def _zusatz(self, block, form, flanke=None):
        """_zusatz_ohne_rinne, dazu was die Frage „Wie soll die Rinne werden?“ den 3D-Blöcken
        vorgibt (_rinne_verteilen) – sonst rechnete der Block nach einer anderen Antwort nicht
        neu (seine Werte und Flächen bleiben dieselben: am Szenario stand nach „durchfahren“ noch
        das 3D-Schruppen in Höhenlagen da)."""
        zusatz = self._zusatz_ohne_rinne(block, form, flanke)
        if block is self.schruppen3d and block.s.rinne_vor:
            return dict(zusatz or {}, rinne_vor=True)
        if block is self.schlichten3d and block.s.ohne_stufen:
            dazu = {"ohne_stufen": True}
            if self.schruppen3d.s.rinne_vor:
                rinne_ = self._rinne(form)
                if rinne_ is not None:
                    dazu["rinne_rest"] = self._rinne_rest(rinne_)
            return dict(zusatz or {}, **dazu)
        return zusatz

    def _zusatz_ohne_rinne(self, block, form, flanke=None):
        """Was der Assistent einem Block vorgibt: Räumt das Räumen den Boden einer Tasche, deren
        Wände die Kontur fährt, und ist die Breite der Kontur leer, dann steht neben den Wänden
        nur noch das Aufmaß des Räumens – die Kontur schlichtet nur noch (Räumen + Kontur mit
        Breite = Aufmaß, die schnellste Folge in der Tasche; Spezifikation Abschnitt 11). Fräst
        das Planfräsen die Böden vor allen Wänden (ein Absatz), steht dort höchstens sein Rest
        an der Wand (P-2026-10-02-17). `flanke`: die Bahn der Flanke für das Vorschlichten des
        3D-Schlichtens (_vorschlichten_zusatz) – ohne: ihre Vorschau."""
        if block is self.gewindefraesen:
            return {"werkzeug": block.fraeser()}  # Steigung und Zähne kennt CAM nicht
        if block is self.zentrieren:
            # Was „Bohrung fräsen“ erst danach öffnet: Ohne Materialstand gilt nur das als zu.
            danach = self._flaechen(self.bohrung, form) if self.bohrung.aktiv() else ()
            return {"danach": tuple(danach)}
        if block is self.plan and self.hobeln.s.skizze:
            # Fläche hobeln: Fräst das Planfräsen die Fläche unter der Skizze, lässt es den Rest
            # darauf stehen (Manuel, 2026-12-01: „auf der Fläche sind jetzt natürlich da erstmal
            # 2 Zehntel Aufmaß“).
            reste = dict(self._hobel_reste(form))
            if set(reste) & set(self._eigene(block, form)):
                aufmass = float(block.werte().get("aufmass", 0.0) or 0.0)
                return {"aufmass": max(aufmass, max(reste.values()))}
            return None
        if block is self.raeumen:
            # Enge Gebiete lässt es dem kleineren Fräser von „Rest räumen“ (W-034) – nur, wenn die
            # Kiste einen hat; sonst räumt es sie selbst (wie bisher, mit Helix). Dazu der Bohrer
            # fürs Vorbohren, wenn einer passt (_vorbohrer).
            zusatz = {"eng_lassen": True} if self._kleinerer_raeumfraeser() else {}
            bohrer = self._vorbohrer(block.fraeser())
            if bohrer is not None:
                zusatz["vorbohrer"] = bohrer
            reste = self._hobel_reste(form)
            if reste:  # der Grund der Dichtnut bleibt fürs Hobeln stehen
                zusatz["boden_rest"] = reste
            return zusatz or None
        if block is self.hobeln:
            dreh = self._hobel_drehmaschine()  # an der Stirn der Drehmaschine: welcher Weg
            if not self._hobeln_vorfraesen():
                return {"oben": self._hobel_oben(form), "drehmaschine": dreh}  # aus dem Vollen
            return {
                "drehmaschine": dreh,
                "wand_aufmass": self._hobel_wand_aufmass(form),
                "vorgefraest": tuple(sorted(self._hobel_vorgefraest(form))),
                "oben": self._hobel_oben(form),
            }
        if block is self.nut:
            liste = self._vorbohrer_liste(block.fraeser())
            return {"vorbohrer_liste": liste} if liste else None
        if block.s.kennung == "tauchfraesen":
            werkzeug = block.fraeser()
            if werkzeug is not None and werkzeug.art == wz.BOHRER:
                # Der Wendeplattenbohrer bohrt selbst; an überlappenden Stellen weniger Vorschub.
                ok = brillenbohrer(werkzeug)
                return {"anteil": tfr.BRILLE_ANTEIL if ok else tfr.BRILLE_UNGEPRUEFT}
            bohrer = self._tauch_vorbohrer(werkzeug)
            return {"vorbohrer": bohrer} if bohrer else None
        if block is self.restraeumen:
            reste = self._hobel_reste(form)
            if reste:  # wie das Räumen: der Grund der Dichtnut bleibt fürs Hobeln stehen
                return dict(self._nur_eng() or {}, boden_rest=reste)
            return self._nur_eng()
        if block is self.bohren:
            zusatz = {"reiben": True} if self._gerieben(form) else {}
            neben = self._nebenbohrer_zusatz(form)
            if neben:
                zusatz["nebenbohrer"] = neben
            return zusatz or None
        if block is self.fase:
            # „Schnell – Fasenfräser“: die großen Schrägen, die der Fase-Block mitnimmt.
            return {"gross": tuple(sorted(block.s.gross))} if block.s.gross else None
        if block is self.bohrung:
            zusatz = {}
            teile = self._bohrteile(form)
            if teile:
                zusatz["bohrteile"] = teile
            vorbohren = self._passung_vorbohren(form)
            if vorbohren:
                zusatz["passung_vorbohren"] = vorbohren
            return zusatz or None
        if block is self.rest:
            if self.rest.felder["davor"].text().strip():
                return None  # von Hand eingetragen
            davor = self._davor_durchmesser()
            return {"davor": davor} if davor else None
        if block is self.restschlichten:
            return self._davor_3d(self.restschlichten, self.schlichten3d)
        if block is self.schlichten3d:
            return self._vorschlichten_zusatz(form, flanke)
        if block is self.flanke:
            if self.flanke.felder["aufmass"].text().strip():
                return None  # von Hand eingetragen
            if self._spirale_nach_flanke(form):
                return {"aufmass": FLANKE_VOR_SPIRALE}
            return None
        if block is self.schlichten_danach:
            zusatz = self._schlichten_danach_zusatz(form)
            reste = self._hobel_reste(form)
            if reste and zusatz:
                # Boden und Wände der Dichtnut: der Rest am Grund bleibt fürs Hobeln (ein Ø 3 an
                # beiden Wänden der 3,6 breiten Nut nähme sonst den ganzen Grund mit).
                rest = dict(reste)
                waende = [w for n in self._hobelnuten(form) if n.name in rest for w in n.flaechen
                          if w != n.name]  # fmt: skip
                zusatz = dict(
                    zusatz,
                    boden_rest=reste,
                    waende_rest=tuple((w, max(rest.values())) for w in waende),
                )
            return zusatz
        if block is self.restschruppen:
            return self._davor_3d(self.restschruppen, self.schruppen3d)
        if block is not self.kontur or self.kontur.felder["breite"].text().strip():
            return None  # die Breite von Hand eingetragen
        davor = self._kontur_davor(form)
        if davor in ("tasche", "raeumen"):
            return {"breite": max(float(self.raeumen.werte()["aufmass"]), 0.01)}
        if davor == "planen":
            return {"breite": pfb.rest_an_der_wand(float(self.plan.werte()["zeilenabstand"]))}
        return None

    def _kontur_davor(self, form):
        """Wer vor der Kontur neben ihren Wänden räumt: „tasche“ – das Räumen den Boden einer
        Tasche, deren Wände sie fährt; „raeumen“, „planen“ – das Räumen, das Planfräsen die Böden
        vor allen ihren Wänden (ein Absatz, ein Zapfen); sonst None. An einem Absatz fuhr die
        Kontur sonst alle Bahnen vom Rohteil her noch einmal, durch Luft (P-2026-10-02-17)."""
        if self.raeumen.aktiv():
            waende = self.kontur.s.flaechen_fuer(form, self.gewaehlte)
            boeden = set(rb.taschenboeden(form, waende))
            # Nur, wenn das Räumen jede dieser Taschen auch räumt: In eine, in die sein Fräser
            # nicht passt, führe die Kontur sonst mit „nur das Aufmaß“ ins Volle (B-007) – dann
            # sieht sie selbst nach, was noch steht (Materialstand).
            if boeden and boeden <= self._raeumt(form):
                return "tasche"
            if boeden & set(self._flaechen(self.raeumen, form)):
                return None
        vor = kb.boeden_vor(form, self._flaechen(self.kontur, form))
        if vor:
            if self.raeumen.aktiv() and vor <= self._raeumt(form):
                return "raeumen"
            if self.plan.aktiv() and vor <= set(self._flaechen(self.plan, form)):
                return "planen"
        return None

    def _davor_durchmesser(self):
        """Der Ø des Fräsers vor dem Restmaterial: eingetragen, sonst der der Kontur, sonst der
        des Räumens in diesem Fenster – None, wenn keiner da ist."""
        text = self.rest.felder["davor"].text().strip()
        if text:
            try:
                return groesse_lesen(text, einheiten.LAENGE)
            except ValueError:
                return None
        for gross in (self.kontur, self.raeumen):
            if gross.aktiv() and gross.fraeser() is not None:
                return float(gross.fraeser().durchmesser)
        return None

    def _davor_3d(self, rest, gross):
        """{"davor": Ø, "davor_eck": Eckenradius} des Fräsers vor dem Block `rest`
        (Restschlichten, Restschruppen): ist das Feld leer, der des Blocks `gross` in diesem
        Fenster (mit seiner Form); beim Ändern der Eckenradius der Operation, solange ihr Ø im
        Feld steht – sonst None (von Hand eingetragen: eine Kugel beim Restschlichten, ein
        Schaftfräser beim Restschruppen)."""
        text = rest.felder["davor"].text().strip()
        if not text:
            werkzeug = gross.fraeser() if gross.aktiv() else None
            form = ff.von_werkzeug(werkzeug) if werkzeug is not None else None
            if form is None:
                return None
            return {"davor": float(werkzeug.durchmesser), "davor_eck": s3op.eckenradius(form)}
        op = self.zu_aendern
        if op is None or not rest.s.ist(op):
            return None
        try:
            durchmesser = groesse_lesen(text, einheiten.LAENGE)
        except ValueError:
            return None
        if abs(durchmesser - float(op.DurchmesserDavor)) > 1e-6:
            return None
        return {"davor_eck": float(op.EckenradiusDavor)}

    def _restschlichtfraeser_waehlen(self):
        """Wählt in den Blöcken Restschlichten und Restschruppen den größten Fräser, der kleiner
        ist als der davor – wenn der gewählte es nicht ist."""
        for rest, gross in (
            (self.restschlichten, self.schlichten3d),
            (self.restschruppen, self.schruppen3d),
        ):
            davor = (self._davor_3d(rest, gross) or {}).get("davor")
            if davor is None:
                text = rest.felder["davor"].text().strip()
                try:
                    davor = groesse_lesen(text, einheiten.LAENGE) if text else None
                except ValueError:
                    davor = None
            if not davor:
                continue
            jetzt = rest.fraeser()
            if jetzt is not None and jetzt.durchmesser < davor - 1e-6:
                continue
            kleiner = [
                (w.durchmesser, i)
                for i, w in enumerate(rest._fraeser)
                if w.durchmesser < davor - 1e-6
            ]
            if kleiner:
                rest.wahl_fraeser.setCurrentIndex(max(kleiner)[1])

    def _fase_fasenfraeser(self, form):
        """[Fasenfräser] in der Auswahl des Blocks „Fase“, deren Kegel zu allen angeklickten
        Fasen passt."""
        block = self.fase
        if not block.moeglich:
            return []
        fasen = fb.fasen(form, block.s.flaechen_fuer(form, self._wahl(block)), block.s.gross)
        if not fasen:
            return []
        return [
            w
            for w in block._fraeser
            if w.art in wz.FASEND and all(fb.kegel_passt(f, wf.kegel(w)[2]) for f in fasen)
        ]

    def _fase_fraeser_waehlen(self, form):
        """Der Fräser im Block „Fase“ (W-037; Manuel, 2026-10-24: „A wenns einen gibt … wenn in der
        werkzeugverwaltung ein fasenfräser ist .. sollte man fragen .. hey willst du den haben ?“):
        Steht ein Fasenfräser ihres Winkels im Magazin der Maschine, ist er gewählt – eine Runde.
        Sonst ein Schaftfräser in Stufen, der an die Fase herankommt (_fase_schaftfraeser); steht
        ein Fasenfräser nur in der Werkzeugverwaltung, fragt der Satz darunter, ob man ihn will.
        Von Hand gewählt bleibt, was gewählt ist, beim Ändern der der Operation."""
        block = self.fase
        passende = self._fase_fasenfraeser(form) if block.aktiv() else []
        # Beim Ändern bleibt der Fräser der Operation (er stand nicht im Magazin – der Assistent
        # hätte den Fasenfräser sonst gegen einen Schaftfräser getauscht).
        if block.aktiv() and not block.fraeser_von_hand and self.zu_aendern is None:
            magazin = self.magazin() if passende else None
            im_magazin = [
                w
                for w in (passende if magazin is not None else [])
                if mg.rang(w, magazin) != mg.NICHT_IM_MAGAZIN
            ]
            ziel = im_magazin[0] if im_magazin else self._fase_schaftfraeser(form)
            jetzt = block.fraeser()
            if ziel is not None and (jetzt is None or ziel.kennung != jetzt.kennung):
                block._setzt_selbst = True
                try:
                    block.fraeser_setzen(ziel)
                finally:
                    block._setzt_selbst = False
        self._fase_angebot(passende)

    def _fase_schaftfraeser(self, form):
        """Der Schaftfräser für die Fase: von den Fräsern der angehakten Blöcke davor der größte,
        der an sie herankommt (fase_bahn.fraeser_passt – am Messspitzenhalter der der Nut, kein
        Werkzeugwechsel); sonst der vorgewählte, wenn er passt; sonst der größte, der passt. None,
        wenn keiner passt (dann bleibt der vorgewählte, und der Satz bietet den kleineren an)."""
        block = self.fase
        fasen = fb.fasen(form, block.s.flaechen_fuer(form, self._wahl(block)), block.s.gross)
        schaft = [w for w in block._fraeser if w.art not in wz.FASEND]
        if not fasen or not schaft:
            return None
        kennungen = {w.kennung for w in schaft}
        im_job = {}
        for anderer in self._in_anlege_reihe(self.bloecke, form):
            if anderer is block:
                break
            werkzeug = anderer.fraeser() if anderer.aktiv() else None
            if werkzeug is not None and werkzeug.kennung in kennungen:
                im_job[werkzeug.kennung] = werkzeug

        def passt(w):
            return fb.fraeser_passt(form, fasen, float(w.durchmesser) / 2)

        jetzt = block.fraeser()
        reihe = sorted(im_job.values(), key=lambda w: -w.durchmesser)
        if jetzt is not None and jetzt.art not in wz.FASEND:
            reihe.append(jetzt)
        reihe += sorted(schaft, key=lambda w: -w.durchmesser)
        return next((w for w in reihe if passt(w)), None)

    def _fase_angebot(self, passende=None):
        """Der Satz mit Knöpfen im Block „Fase“: Kommt der Schaftfräser nicht an die Fase (die
        Vorschau sagt es rot), der nächstkleinere – „T4 nehmen“ (genommen erst auf Klick, wie bei
        Planfräsen und Räumen); steht ein passender Fasenfräser in der Werkzeugverwaltung und ist
        nicht schon einer gewählt, „In der Werkzeugverwaltung steht T6 … Nehmen?“."""
        block = self.fase
        if passende is None:
            if self.job is None or not block.aktiv():
                passende = []
            else:
                passende = self._fase_fasenfraeser(vr.modell(self.job).Shape)
        jetzt = block.fraeser()
        saetze, knoepfe = [], []
        gescheitert = (
            block.aktiv()
            and block.vorschau is None
            and not block.schon_weg
            and bool(block.hinweis.text())
        )
        if gescheitert and jetzt is not None and jetzt.art not in wz.FASEND:
            kleinere = [
                w
                for w in block._fraeser
                if w.art not in wz.FASEND and w.durchmesser < jetzt.durchmesser - 1e-6
            ]
            if kleinere:
                kleiner = max(kleinere, key=lambda w: w.durchmesser)
                saetze.append(
                    tr(
                        "ba.fase.kleiner",
                        werkzeug=_ziel_werkzeug(jetzt),
                        kleiner=_ziel_werkzeug(kleiner),
                    )
                )
                knoepfe.append(
                    (
                        tr("ba.fase.angebot.knopf", nummer=wz.nummer_text(kleiner)),
                        lambda: self._fase_fraeser_nehmen(kleiner),
                    )
                )
        if passende and (jetzt is None or jetzt.art not in wz.FASEND):
            werkzeug = passende[0]
            winkel = f"{round(wf.kegel(werkzeug)[2], 1):g}"
            saetze.append(tr("ba.fase.angebot", werkzeug=_ziel_werkzeug(werkzeug), winkel=winkel))
            knoepfe.append(
                (
                    tr("ba.fase.angebot.knopf", nummer=wz.nummer_text(werkzeug)),
                    lambda: self._fase_fraeser_nehmen(werkzeug),
                )
            )
        neu = None
        if not passende and block.aktiv() and (jetzt is None or jetzt.art not in wz.FASEND):
            neu = self._fasenfraeser_vorschlag()
        if neu is not None:
            # Kein Fasenfräser mit ihrem Winkel da: Der Schaftfräser macht die Fase in Stufen – an
            # der Platte 80 × 60 mit 2-mm-Fase ringsum 41 Lagen, 13,6 min statt einer Runde
            # (szenario_fasen_dabei, 2026-11-27). Der nächste Schritt als Knopf: ihn anlegen.
            spitzenwinkel, durchmesser = neu
            saetze.append(tr("ba.fase.fasenfraeser_fehlt", winkel=f"{spitzenwinkel:g}"))
            knoepfe.append(
                (
                    tr(
                        "ba.fase.fasenfraeser_anlegen",
                        winkel=f"{spitzenwinkel:g}",
                        d=groesse_zeigen(durchmesser, einheiten.LAENGE, 1) or "0",
                    ),
                    lambda: self._fasenfraeser_anlegen(spitzenwinkel, durchmesser),
                )
            )
        if saetze:
            block.angebot.zeigen(dezimal(" ".join(saetze)), knoepfe)
        else:
            block.angebot.leeren()

    def _fasenfraeser_vorschlag(self):
        """(Spitzenwinkel, Ø) eines Fasenfräsers aus FASENFRAESER_REIHE für die gewählten Fasen
        des Blocks „Fase“ – alle mit einem Winkel, breit genug für die breiteste; None, wenn keiner
        passt, keine Werkzeugverwaltung da ist oder sie schon einen Fasenfräser dieses Winkels hat
        (dann bietet der Satz ihn an bzw. fehlen ihm Schnittwerte)."""
        if self.job is None or self.bibliothek is None:
            return None
        try:
            form = vr.modell(self.job).Shape
            fasen = fb.fasen(
                form, self.fase.s.flaechen_fuer(form, self._wahl(self.fase)), self.fase.s.gross
            )
        except Exception:  # noqa: BLE001 – keine Fasen zu finden: kein Angebot
            return None
        if not fasen:
            return None
        spitzenwinkel = round(2 * fasen[0].winkel)
        if not all(fb.kegel_passt(f, spitzenwinkel) for f in fasen):
            return None
        if any(
            w.art in wz.FASEND and fb.kegel_passt(fasen[0], wf.kegel(w)[2])
            for w in self.bibliothek.werkzeuge
        ):
            return None
        breite = max(f.breite for f in fasen)
        for durchmesser in FASENFRAESER_REIHE:
            if (durchmesser - FASENFRAESER_SPITZE) / 2 >= breite + 1.0:
                return spitzenwinkel, durchmesser
        return None

    def _fasenfraeser_anlegen(self, spitzenwinkel, durchmesser):
        """„Fasenfräser 90° Ø 12 anlegen“ (_fase_angebot): VHM, zwei Schneiden, mit Richtwerten in
        die Werkzeugverwaltung und ins Magazin; dann nimmt ihn der Block „Fase“ (eine Runde)."""
        if self.bibliothek is None:
            return
        werkzeug = wz.Werkzeug(
            nummer=self.bibliothek.naechste_nummer(),
            name=tr("ba.fase.fasenfraeser_name", winkel=f"{spitzenwinkel:g}", d=f"{durchmesser:g}"),
            art=wz.FASENFRAESER,
            durchmesser=float(durchmesser),
            schneiden=2,
            schneidenlaenge=float(durchmesser) / 2,
            spitzenwinkel=float(spitzenwinkel),
            spitzen_d=FASENFRAESER_SPITZE,
            schaft=float(durchmesser),
            schneidstoff=wz.VHM,
        )
        self._werkzeug_anlegen(werkzeug)
        block = self.fase
        block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        if block.fraeser_setzen(werkzeug):
            block.fraeser_von_hand = True
        block.angebot.leeren()
        self.vorschau_starten()

    def _fase_fraeser_nehmen(self, werkzeug):
        """„T6 nehmen“: dieser Fräser im Block „Fase“ – der Fasenfräser (eine Runde statt der
        Stufen) oder der kleinere Schaftfräser."""
        block = self.fase
        if block.fraeser_setzen(werkzeug):
            block.fraeser_von_hand = True
            block.angebot.leeren()
            self.vorschau_starten()

    def _bohrfraeser_waehlen(self, form):
        """Wählt für „Bohrung fräsen“ den größten Fräser, der in die kleinste gewählte Bohrung
        passt – wenn der gewählte zu groß ist. Sonst stand dort rot „Die Bohrung Ø 8 ist kleiner
        als der Fräser“, obwohl ein Ø 6 in der Liste war (gesehen 2026-11-11 am Weg eines neuen
        Nutzers), und „Anlegen“ ging nicht."""
        block = self.bohrung
        if not block.moeglich or not block._fraeser:
            return
        # Nur die Bohrungen, die der Block fräst – die gebohrten nicht (_flaechen): Am Flansch
        # fräste der Ø 6 sonst auch die Ø 50 und die Senkungen Ø 18, weil die gebohrten Ø 11 die
        # engsten waren (12,8 min statt …, Manuel 2026-11-28: „durchmesser 11 wird gebohrt“).
        waende = self._flaechen(block, form) or block.s.flaechen_fuer(form, self.gewaehlte)
        liste = bb.bohrungen(form, waende)
        if not liste:
            return
        if not block.fraeser_von_hand and self.zu_aendern is None:
            # Je Bohrung ihr Fräser (_bohrfraeser_je_bohrung): Der Block nimmt den der engsten,
            # die ein Fräser kann – die anderen Größen bekommen ihren eigenen (_bohrteile).
            je = self._bohrfraeser_je_bohrung(form, liste)
            gefraest = [b for b in liste if je.get(b.name) is not None]
            if gefraest:
                engste = min(gefraest, key=lambda b: b.radius)
                if block.fraeser_setzen_selbst(je[engste.name]):
                    return
        radien = [float(b.radius) for b in liste]
        # Mit Platz für die Helix (bohrung_bahn.passt) – sonst tauchte der Ø 6 in die Ø 6,6.
        grenze = bb.groesster_durchmesser(min(radien)) - 1e-6
        jetzt = block.fraeser()
        if jetzt is not None and float(jetzt.durchmesser) <= grenze:
            return
        passend = [
            (float(w.durchmesser), i)
            for i, w in enumerate(block._fraeser)
            if float(w.durchmesser) <= grenze
        ]
        if passend:
            block._setzt_selbst = True
            try:
                block.wahl_fraeser.setCurrentIndex(max(passend)[1])
            finally:
                block._setzt_selbst = False

    def _bohrfraeser_aufmass(self):
        """Das Aufmaß an der Wand, mit dem „Bohrung fräsen“ schruppt (0 ohne Schlichtzug)."""
        werte = self.bohrung.werte()
        return float(werte.get("aufmass", 0.0) or 0.0) if werte.get("schlichten") else 0.0

    def _bohrfraeser_kandidaten(self):
        """Die Fräser von „Bohrung fräsen“, die für eine Bohrung in Frage kommen: im Magazin der
        Maschine (ohne Magazin alle), mit Schnittwerten für den Werkstoff."""
        block = self.bohrung
        magazin = self.magazin()
        werkstoff = self.werkstoff()
        return [
            w
            for w in block._fraeser
            if w.durchmesser > 0
            and (magazin is None or mg.rang(w, magazin) != mg.NICHT_IM_MAGAZIN)
            and block._passende_einsaetze(w, werkstoff)
        ]

    def _bohrfraeser_je_bohrung(self, form, liste):
        """{Fläche der Bohrung: Werkzeug oder None} – je Bohrung der Fräser, mit dem sie gefräst
        wird (bohrung_bahn.fraeser_fuer: der größte bis 0,75 × ihr Ø, mit dem die Wendel geht)."""
        kandidaten = self._bohrfraeser_kandidaten()
        aufmass = self._bohrfraeser_aufmass()
        ergebnis = {}
        for b in liste:
            d = bb.fraeser_fuer(b, [float(w.durchmesser) for w in kandidaten], aufmass)
            passende = [w for w in kandidaten if d is not None and abs(w.durchmesser - d) < 1e-9]
            ergebnis[b.name] = passende[0] if passende else None
        return ergebnis

    def _bohrteile(self, form):
        """Je Bohrungsgröße ein Fräser (Manuel, 2026-11-28: „die 11er und die 18er … mit nem 8er
        oder 10er fräser … und die grosse mit nem 16 fräser“): [{werkzeug, flaechen, einsatz,
        zustellung, zeilenabstand, vorschub, eintauchen}] in der Reihenfolge, in der sie
        angelegt werden – `werkzeug` None ist der Fräser des Blocks mit seinen Werten. Zuerst
        der Fräser, den die Operation davor hat (kein Wechsel), dann die großen Bohrungen vor den
        kleinen (eine Senkung vor der Bohrung darunter). [] ohne Aufteilung: ein Fräser von Hand
        gilt für alle wie bisher, ebenso beim Ändern einer Operation."""
        block = self.bohrung
        haupt = block.fraeser()
        if haupt is None or block.fraeser_von_hand or self.zu_aendern is not None:
            return []
        flaechen = self._flaechen(block, form)
        liste = bb.bohrungen(form, flaechen) if flaechen else []
        if len(liste) < 2:
            return []
        je = self._bohrfraeser_je_bohrung(form, liste)
        gruppen = OrderedDict()  # Kennung → [Werkzeug, Flächen, größter Ø]
        rest = []
        for b in liste:
            eigene = [n for n in (b.name, *b.teile) if n in flaechen] or [b.name]
            w = je.get(b.name)
            if w is None or w.kennung == haupt.kennung:
                rest.append((b, eigene))
                continue
            gruppe = gruppen.setdefault(w.kennung, [w, [], 0.0])
            gruppe[1] += eigene
            gruppe[2] = max(gruppe[2], 2 * b.radius)
        if not gruppen:
            return []
        werkstoff = self.werkstoff()
        teile = []
        if rest:
            teile.append(
                {
                    "werkzeug": None,
                    "flaechen": [n for _b, namen in rest for n in namen],
                    "gross": max(2 * b.radius for b, _n in rest),
                    "kennung": haupt.kennung,
                }
            )
        for w, namen, gross in gruppen.values():
            einsaetze = block._passende_einsaetze(w, werkstoff)
            einsatz = next(
                (e for art in block.s.einsatz_reihenfolge for e in einsaetze if e.art == art),
                einsaetze[0],
            )
            _n, vorschub, senkrecht = js.werte_im_job(w, einsatz, self.job)
            teile.append(
                {
                    "werkzeug": w,
                    "flaechen": namen,
                    "einsatz": einsatz,
                    "zustellung": block.s.vorschlag("zustellung", w, einsatz),
                    "zeilenabstand": block.s.vorschlag("zeilenabstand", w, einsatz),
                    "vorschub": vorschub,
                    "eintauchen": senkrecht,
                    "gross": gross,
                    "kennung": w.kennung,
                }
            )
        if not rest:
            # Der Block selbst hat keine Bohrung mehr: Sein Fräser wird der des ersten Teils.
            return []
        davor = self._fraeser_davor(block, form)
        teile.sort(key=lambda t: (t["kennung"] != davor, -t["gross"]))
        for t in teile:
            del t["gross"], t["kennung"]
        return teile

    def _fraeser_davor(self, block, form):
        """Die Kennung des Werkzeugs der angehakten Operation, die vor `block` angelegt wird – None
        ohne."""
        reihe = self._in_anlege_reihe([b for b in self.bloecke if b.aktiv() or b is block], form)
        davor = None
        for anderer in reihe:
            if anderer is block:
                break
            if anderer.fraeser() is not None:
                davor = anderer.fraeser().kennung
        return davor

    def _passung(self):
        """Ist bei „Bohrung fräsen“ „Passung“ angehakt (und kann der Block etwas)?"""
        haken = self.bohrung.haken_felder.get("passung")
        return bool(haken is not None and haken.isChecked() and self.bohrung.moeglich)

    def _passung_vorbohren(self, form):
        """Bei „Passung“: je Bohrung der größte Bohrer im Magazin, der unter ihrem Ø minus dem
        Aufmaß bleibt (und lang genug ist) – [{werkzeug, vorschub, stellen [(x, y, z)]}] je
        Bohrer. Ohne passenden Bohrer fräst „Bohrung fräsen“ sie aus dem Vollen wie bisher. Nur,
        wo der Bohrer nirgends das Teil trifft (über der Bohrung, unter einer durchgehenden):
        Das Fertigteil wird nie beschädigt."""
        import Part

        if not self._passung():
            return []
        flaechen = self._flaechen(self.bohrung, form)
        liste = bb.bohrungen(form, flaechen) if flaechen else []
        if not liste:
            return []
        magazin = self.magazin()
        werkstoff = self.werkstoff()
        bohrer = [
            w
            for w in self.bohren._fraeser
            if w.art == wz.BOHRER
            and w.durchmesser > 0
            and (magazin is None or mg.rang(w, magazin) != mg.NICHT_IM_MAGAZIN)
            and self.bohren._passende_einsaetze(w, werkstoff)
        ]
        if not bohrer:
            return []
        aufmass = self._bohrfraeser_aufmass()
        *_rohteil, oben = pf.rohteil_von_oben(self.job)
        gruppen = OrderedDict()
        for b in liste:
            grenze = 2.0 * b.radius - 2.0 * max(aufmass, 0.0) - bh.GLEICH_D
            for w in sorted(bohrer, key=lambda w: -w.durchmesser):
                d = float(w.durchmesser)
                if d > grenze or d < VORBOHREN_AB * 2.0 * b.radius:
                    continue
                spitze = bh.spitze(d, float(w.spitzenwinkel or bh.SPITZENWINKEL))
                z = bb.vorbohr_tiefe(b, d, spitze)
                if z is None:
                    break
                if w.schneidenlaenge and w.schneidenlaenge < oben - (z - spitze) - 1e-6:
                    continue  # zu kurz für diese Tiefe
                hoehe = oben + 1.0 - (z - spitze)
                zyl = Part.makeCylinder(
                    d / 2.0, hoehe, FreeCAD.Vector(b.mitte[0], b.mitte[1], z - spitze)
                )
                try:
                    trifft = form.common(zyl).Volume > 1e-3
                except Exception:  # noqa: BLE001 – lässt es sich nicht prüfen: kein Vorbohren
                    trifft = True
                if trifft:
                    break
                gruppe = gruppen.get(w.kennung)
                if gruppe is None:
                    einsaetze = self.bohren._passende_einsaetze(w, werkstoff)
                    vorschub = float(js.werte_im_job(w, einsaetze[0], self.job)[1])
                    gruppe = {"werkzeug": w, "vorschub": vorschub, "stellen": []}
                    gruppen[w.kennung] = gruppe
                gruppe["stellen"].append((b.mitte[0], b.mitte[1], round(z, 4)))
                break
        return list(gruppen.values())

    def _ringnut_ueber(self, form):
        """ringnut_bahn.ueber_der_kante je Nut – für Wahl und Angebot."""
        return lambda nut: rnb.ueber_der_kante(form, nut)

    def _ringnut_halter(self, werkzeug):
        """(Halter, Länge ab Spindelnase) des Nutenfräsers aus der Werkzeugverwaltung."""
        if self.bibliothek is None:
            return None, 0.0
        return rnop.halter_und_laenge(werkzeug, self.bibliothek)

    def _ringnutfraeser_waehlen(self, form):
        """Wählt für „Ringnut fräsen“ den Nutenfräser, der die meisten gewählten Nuten kann, von
        denen den größten (ringnut_bahn.waehlen) – solange keiner von Hand gewählt ist."""
        block = self.ringnut
        if not block.moeglich or not block._fraeser or block.fraeser_von_hand:
            return
        nuten = rnb.ringnuten(form, block.s.flaechen_fuer(form, self.gewaehlte))
        if not nuten:
            return
        beste, _gruende = rnb.waehlen(
            nuten, block._fraeser, self._ringnut_halter, self._ringnut_ueber(form)
        )
        jetzt = block.fraeser()
        if beste is None or (jetzt is not None and jetzt.kennung == beste.kennung):
            return
        block._setzt_selbst = True
        try:
            block.fraeser_setzen(beste)
        finally:
            block._setzt_selbst = False

    def _ringnut_angebot(self, form, namen):
        """(Satz, Knopf, Aktion) unter „Nicht fertig“ – oder None: Sind darunter Ringnuten, die kein
        Nutenfräser der Werkzeugverwaltung kann: womit es ginge (ringnut_bahn.grenzen), ein
        passender aus dem Katalog der Hersteller, wenn er gelesen ist, und der Knopf, der einen
        Scheibenfräser mit diesen Maßen anlegt (ringnut_bahn.vorschlag_werkzeug)."""
        from . import werkzeugwahl as ww

        nuten = rnb.ringnuten(form, [n for n in namen if _ringnut_flaeche(form, n)])
        if not nuten or self.bibliothek is None:
            return None
        ueber = self._ringnut_ueber(form)
        vorhandene = [w for w in self.bibliothek.werkzeuge if w.art == wz.NUTENFRAESER]
        offen = [
            n
            for n in nuten
            if not any(
                not rnb.werkzeug_pruefen(n, w, *self._ringnut_halter(w), ueber(n))
                for w in vorhandene
            )
        ]
        if not offen:
            return None
        # Ein Nutenfräser ist da, ihm fehlt nur ein Maß (Halslänge, Breite der Scheibe): Der Knopf
        # öffnet ihn – kein zweiter Fräser (der nächste Schritt ist ein Knopf).
        for w in vorhandene:
            grund = rnb.mass_fehlt(offen[0], w, *self._ringnut_halter(w), ueber(offen[0]))
            if grund and w.nummer > 0:
                knopf_text = tr("rw.werkzeug_oeffnen", werkzeug=f"T{w.nummer}")
                return dezimal(grund), knopf_text, lambda n=w.nummer: self.werkzeugverwaltung(n)
        vorschlag = rnb.vorschlag_werkzeug(offen, ueber) or rnb.vorschlag_werkzeug(offen[:1], ueber)
        grenzen = rnb.grenzen(offen, ueber)
        satz = grenzen.text() if grenzen is not None else tr("rn.fehlt.keiner")
        if ww.katalog_bereit():
            aus_katalog = rnb.aus_dem_katalog(offen, ww.katalog_werkzeuge(), ueber)
            if aus_katalog:
                from .gui_bearbeitung_beta import _werkzeug_text

                satz += " " + tr(
                    "rn.katalog", namen=", ".join(_werkzeug_text(w) for w in aus_katalog)
                )
        else:
            ww.katalog_laden_im_hintergrund()
            QtCore.QTimer.singleShot(KATALOG_NACHSEHEN_MS, self._nach_katalog)
        if vorschlag is None:
            return dezimal(satz), tr("va.werkzeugverwaltung"), self.werkzeugverwaltung
        knopf_text = tr(
            "rn.anlegen",
            d=groesse_zeigen(vorschlag.durchmesser, einheiten.LAENGE, 1) or "0",
            b=groesse_zeigen(vorschlag.schneidenbreite, einheiten.LAENGE, 2) or "0",
        )
        return dezimal(satz), knopf_text, lambda: self._ringnutfraeser_anlegen(vorschlag)

    def _ringnutfraeser_anlegen(self, vorschlag):
        """„Scheibenfräser Ø 19 × 2,15 anlegen“ (_ringnut_angebot): mit Richtwerten in die
        Werkzeugverwaltung (und ins Magazin), dann die Haken neu – „Ringnut fräsen“ fräst."""
        if self.bibliothek is None:
            return
        werkzeug = wz.Werkzeug.aus_dict(vorschlag.als_dict())
        werkzeug.nummer = self.bibliothek.naechste_nummer()
        self._werkzeug_anlegen(werkzeug)
        self.unfertig_angebot.hide()
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    # --- Schräge Bohrung (3 Achsen; Manuel, 2026-11-27) ---------------------------------------

    def _schraege_bohrungen_der_wahl(self, form):
        """Alle gewählten schrägen Bohrungen (schraege_bohrung_bahn) – [] ohne."""
        return sbb.schraege_bohrungen(
            form, self.schraeg_fertig.s.flaechen_fuer(form, self.gewaehlte)
        )

    def _schraeg_geraeumt(self):
        """(Ø des Vorbohrens oder 0, Aufmaß des Vorarbeitens oder None): was vor dem
        Fertigfräsen frei ist – angehakt, mit Werkzeug, und das Vorarbeiten nur, wenn es nötig
        ist (sonst legt es nichts an)."""
        bohren = self.schraeg_vorbohren
        bohrer = bohren.fraeser() if bohren.aktiv() else None
        d = float(bohrer.durchmesser) if bohrer is not None else 0.0
        arbeit = self.schraeg_vorarbeiten
        if not arbeit.aktiv() or arbeit.fraeser() is None:
            return d, None
        aufmass = arbeit.wert("aufmass") if "aufmass" in arbeit.felder else sbb.AUFMASS_VOR
        if self.job is not None:
            liste = self._schraege_bohrungen_der_wahl(vr.modell(self.job).Shape)
            if liste and not sbb.vorarbeiten_noetig(
                liste, d, aufmass, self._schraeg_ueberstand(liste)
            ):
                return d, None
        return d, aufmass

    def _schraeg_ueberstand(self, liste):
        """Der Überstand (mm) des Werkzeugs im Block „Schräge Bohrung fertig“ – oder None."""
        block = self.schraeg_fertig
        werkzeug = block.fraeser() if block.moeglich else None
        if werkzeug is None or not liste:
            return None
        umriss, _lang = sbb.umriss_fuer(liste, werkzeug, *self._ringnut_halter(werkzeug))
        return umriss.ueberstand if umriss is not None else None

    def _schraeg_werkzeuge_waehlen(self, form):
        """Wählt fürs Vorbohren den größten Bohrer, der hineinpasst (schraege_bohrung_bahn.
        vorbohrer), und fürs Fertigfräsen das Werkzeug, das unter den Rand reicht und die
        Kammhöhe in der kürzesten Zeit schafft (schraege_bohrung_bahn.waehlen) – solange keiner
        von Hand gewählt ist. Die anderen bleiben wählbar."""
        liste = self._schraege_bohrungen_der_wahl(form)
        if not liste:
            return
        block = self.schraeg_vorbohren
        if block.moeglich and block._fraeser and not block.fraeser_von_hand:
            aufmass = block.wert("aufmass") if "aufmass" in block.felder else sbb.AUFMASS_VOR
            self._selbst_setzen(block, sbb.vorbohrer(liste, block._fraeser, aufmass))
        self._schraeg_ohne_bohrer(liste)
        block = self.schraeg_fertig
        if block.moeglich and block._fraeser and not block.fraeser_von_hand:
            self._selbst_setzen(block, self._schraeg_beste(liste, block))

    def _schraeg_ohne_bohrer(self, liste):
        """Ohne Bohrer, der in die schräge Bohrung passt, ist „vorbohren“ nicht angehakt: Der
        Schaftfräser fräst dann aus dem Vollen vor, mit Wendel (Manuel, 2026-11-27: „ich will ja
        auch ohne vorbohren heist ein fräser muss da vorfräsen und dann eben das fertigmachen“).
        Angehakt ohne Bohrer stand der Block rot da und sperrte „Anlegen“."""
        block = self.schraeg_vorbohren
        aufmass = block.wert("aufmass") if "aufmass" in block.felder else sbb.AUFMASS_VOR
        bohrer = [w for w in (block._fraeser or ()) if w.art == wz.BOHRER]
        if sbb.vorbohrer(liste, bohrer, aufmass) is None and block.haken.isChecked():
            block.haken.setChecked(False)

    def _selbst_setzen(self, block, werkzeug):
        """Wählt `werkzeug` im Block, ohne dass es als „von Hand“ zählt."""
        jetzt = block.fraeser()
        if werkzeug is None or (jetzt is not None and jetzt.kennung == werkzeug.kennung):
            return
        block._setzt_selbst = True
        try:
            block.fraeser_setzen(werkzeug)
        finally:
            block._setzt_selbst = False

    def _schraeg_beste(self, liste, block):
        """Das beste Werkzeug fürs Fertigfräsen (schraege_bohrung_bahn.waehlen) – gemerkt je
        Bohrungen, Werkzeugen und Werkstoff: Jedes rechnet eine grobe Bahn (am Testteil 0,1 s).
        Was Vorbohren und Vorarbeiten frei machen, zählt mit: ein Werkzeug mit kleinem Überstand
        führe sonst ins Volle (Zweifler 2026-11-27)."""
        werkstoff = self.werkstoff()
        kammhoehe = block.wert("kammhoehe") if "kammhoehe" in block.felder else sbb.KAMMHOEHE
        bohren = self.schraeg_vorbohren
        bohrer = bohren.fraeser() if bohren.aktiv() else None
        arbeit = self.schraeg_vorarbeiten
        if arbeit.aktiv() and arbeit.fraeser() is not None:
            aufmass = arbeit.wert("aufmass") if "aufmass" in arbeit.felder else sbb.AUFMASS_VOR
        else:
            aufmass = None
        geraeumt = sbb.Geraeumt(float(bohrer.durchmesser) if bohrer is not None else 0.0, aufmass)
        schluessel = (tuple(liste), tuple(w.kennung for w in block._fraeser), werkstoff,
                      kammhoehe, geraeumt)  # fmt: skip
        gemerkt = self.__dict__.setdefault("_schraeg_gemerkt", {})
        if schluessel in gemerkt:
            return gemerkt[schluessel]

        def vorschub_von(w):
            einsaetze = block._passende_einsaetze(w, werkstoff)
            arten = [e.art for e in einsaetze]
            wahl = next((arten.index(a) for a in block.s.einsatz_reihenfolge if a in arten), 0)
            if not einsaetze:
                return 0.0
            return js.werte_im_job(w, einsaetze[wahl], self.job)[1]

        beste, _gruende = sbb.waehlen(
            liste, block._fraeser, self._ringnut_halter, vorschub_von, kammhoehe, geraeumt
        )
        gemerkt[schluessel] = beste
        return beste

    def _schraeg_angebot(self, form, namen):
        """(Satz, Knopf, Aktion) unter „Nicht fertig“ – oder None: Ist darunter eine schräge
        Bohrung, unter deren Überhang kein Werkzeug der Werkzeugverwaltung reicht: wie weit sie
        überhängt und der Knopf, der die Vollradius-Platte Simtek simmill PX aus der Werkzeugkiste
        der Hersteller anlegt (mit einem Hals so lang, wie die Bohrung tief ist) – reicht auch
        die nicht, die Werkzeugverwaltung."""
        liste = sbb.schraege_bohrungen(form, list(namen))
        if not liste or self.bibliothek is None:
            return None
        angebot = self._schraeg_vorarbeit_angebot(liste)
        if angebot is not None:
            return angebot
        b = max(liste, key=lambda x: x.hinterschnitt)
        satz = tr(
            "ba.sb.fehlt",
            ueberhang=groesse_zeigen(b.hinterschnitt, einheiten.LAENGE, 2) or "0",
        )
        vorschlag = sbb.vorschlag_werkzeug(liste)
        if vorschlag is None:
            return dezimal(satz), tr("va.werkzeugverwaltung"), self.werkzeugverwaltung
        knopf_text = tr("ba.sb.anlegen", name=vorschlag.name)
        return dezimal(satz), knopf_text, lambda: self._schraeg_werkzeug_anlegen(vorschlag)

    def _schraeg_vorarbeit_angebot(self, liste):
        """(Satz, Knopf, Aktion) – oder None: Ist ein Werkzeug fürs Fertigfräsen da, aber
        Vorbohren oder Vorarbeiten abgehakt (es führe ins Volle, schraege_bohrung_bahn.
        vorarbeit_grund), der Satz mit dem Knopf, der beide wieder anhakt."""
        block = self.schraeg_fertig
        werkzeug = block.fraeser() if block.aktiv() else None
        if werkzeug is None:
            return None
        umriss, _lang = sbb.umriss_fuer(liste, werkzeug, *self._ringnut_halter(werkzeug))
        grund = sbb.vorarbeit_grund(liste, umriss, sbb.Geraeumt(*self._schraeg_geraeumt()))
        if not grund:
            return None
        # Der Grund mit Zahlen steht rot am Block; hier nur, was der Knopf tut.
        satz = tr("ba.sb.vorarbeit_fehlt")
        return satz, tr("ba.sb.vorarbeit_anhaken"), self._schraeg_vorarbeit_anhaken

    def _schraeg_vorarbeit_anhaken(self):
        """„Vorbohren und vorarbeiten anhaken“ (_schraeg_vorarbeit_angebot)."""
        for block in (self.schraeg_vorbohren, self.schraeg_vorarbeiten):
            if block.moeglich and not block.haken.isChecked():
                block.haken.setChecked(True)
                block.von_hand = True
        self.unfertig_angebot.hide()
        self.vorschau_starten()

    def _schraeg_werkzeug_anlegen(self, vorschlag):
        """„Simtek simmill PX R 1 anlegen“ (_schraeg_angebot): in die Werkzeugverwaltung (und ins
        Magazin), dann die Haken neu – „Schräge Bohrung fertig“ fräst die Wand."""
        if self.bibliothek is None:
            return
        werkzeug = wz.Werkzeug.aus_dict(vorschlag.als_dict())
        werkzeug.nummer = self.bibliothek.naechste_nummer()
        self._werkzeug_anlegen(werkzeug)
        self.unfertig_angebot.hide()
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    # --- Dichtnut hobeln (Spezifikation Strategien 13.10) -------------------------------------

    def _hobelnuten(self, form):
        """Die gewählten umlaufenden Nuten, deren Grund sich hobeln ließe (hobeln_bahn)."""
        eigene = self._eigene(self.hobeln, form)
        return hbn.hobelnuten(form, eigene) if eigene else []

    def _hobel_wand_aufmass(self, form):
        """So viel steht an den Wänden der Dichtnut über dem Rest noch vor, wenn das Hobeln
        beginnt: nach „Schlichten danach“ (mit Wänden) dessen Rest, nach einer Kontur an ihren
        Wänden deren Aufmaß (0 mit Schlichten), sonst das Aufmaß an der Wand des Räumens."""
        danach = self.schlichten_danach
        if danach.aktiv() and danach.werte().get("waende"):
            return max(float(danach.werte().get("aufmass", 0.0) or 0.0), 0.0)
        waende = {w for n in self._hobelnuten(form) for w in n.flaechen if w != n.name}
        if self.kontur.aktiv() and waende & set(self._eigene(self.kontur, form)):
            werte = self.kontur.werte()
            return 0.0 if werte.get("schlichten") else max(float(werte.get("aufmass", 0.0)), 0.0)
        aufmass = 0.0
        for block in (self.raeumen, self.restraeumen):
            if block.aktiv():
                aufmass = max(aufmass, float(block.werte().get("aufmass", 0.0) or 0.0))
        return aufmass

    def _hobeln_wand_unten(self, tc, werte, gruende, eintauchwinkel=None):
        """[Kontur] nach dem Hobeln: die Wände der gehobelten Nuten unten, im Rest – bis
        ho.WAND_UNTEN über den Grund. Die Klinge kommt nicht ganz an die Wand (SPIEL, ihr Schwenk
        in der Kurve, WINKEL_FEHLER): Am Deckel blieb je Seite ein Streifen bis 0,05 breit und
        so hoch wie der Rest (0,2) stehen, eine Stufe in der O-Ring-Nut; das Wandschlichten davor
        endet über dem Rest (bis auf den Grund nähme ein Ø 3 in der 3,6 breiten Nut den ganzen
        Grund mit). Danach fährt derselbe Fräser die Wände nur im Rest nach – über dem gehobelten
        Grund, ohne ihn zu berühren."""
        if not gruende or self.job is None:
            return []
        form = vr.modell(self.job).Shape
        waende = [w for n in hbn.hobelnuten(form, list(gruende)) if n.name in gruende
                  for w in n.flaechen if w != n.name]  # fmt: skip
        if not waende:
            return []
        rest = float(werte.get("rest", hop.REST) or 0.0)
        z_boden = min(n.z_boden for n in hbn.hobelnuten(form, list(gruende)))
        op = ko.lege_an(
            self.job, tc, rest + hop.WAND_UNTEN, hop.WAND_UNTEN_BREITE, 0.0, True,
            hop.WAND_UNTEN_BREITE, tr("ho.wand_unten_name", werkzeug=f"T{tc.ToolNumber}"),
            flaechen=waende, waende_rest=tuple((w, hop.WAND_UNTEN) for w in waende),
            eintauchwinkel=eintauchwinkel,
        )  # fmt: skip
        op.setExpression("StartDepth", None)
        op.StartDepth = z_boden + rest + hop.WAND_UNTEN
        mds.start_from_floor(op)
        self.doc.recompute()
        return [op]

    def _hobeln_vorfraesen(self):
        """Ist „Vorher fräsen, Rest hobeln“ am Block „Dichtnut hobeln“ angehakt?"""
        kasten = self.hobeln.haken_felder.get("vorfraesen")
        return kasten is not None and kasten.isChecked()

    def _hobel_drehmaschine(self):
        """An der Stirn der Drehmaschine (W-025, hobeln_drehmaschine): {rahmen, haupt, werkzeug} –
        der Rahmen von X und Y (stirnseite.Rahmen) und die Namen der Hauptspindel und des
        Werkzeugantriebs („C4“, „C1“) für die Zeile, welcher Weg die Nut fährt. None an der Fräse.
        Je Maschinendatei einmal gerechnet (die Kinematik dauert)."""
        if self.job is None or not stangen_job(self.job) or not drehmaschine_stirn(self.job):
            return None
        datei = rw.gemerkte_maschine(self.job)
        gemerkt = getattr(self, "_hobel_dreh_gemerkt", {})
        if datei not in gemerkt:
            try:
                info = pp.maschineninfo(self.job)
            except Exception:  # noqa: BLE001 – ohne lesbare Maschine: keine Zeile
                info = None
            gemerkt[datei] = info
            self._hobel_dreh_gemerkt = gemerkt
        info = gemerkt[datei]
        if info is None or info.stirn is None:
            return None
        werkzeug = self.hobeln.fraeser()
        antrieb = info.angetrieben.get(int(getattr(werkzeug, "nummer", 0) or 0), "")
        if not antrieb and info.antrieb_c:
            antrieb = sorted(info.antrieb_c)[0]
        return {
            "rahmen": info.stirn,
            "haupt": info.rundachsen.get("C", "C"),
            "werkzeug": info.antrieb_c.get(antrieb, "C"),
        }

    def _hobel_oben(self, form):
        """Die Oberkante des Materials über den Dichtnuten: die Oberkante der Wände, wenn das
        Planfräsen davor die Oberseite fräst, sonst das Rohteil."""
        nuten = self._hobelnuten(form)
        if self.plan.aktiv() and nuten:
            return max(n.z_oben for n in nuten)
        return float(pf.rohteil_von_oben(self.job)[4]) if self.job is not None else None

    def _hobel_tiefe(self, form, nut):
        """So tief muss die Klinge in die Nut `nut` reichen: ab der Oberkante des Materials."""
        oben = self._hobel_oben(form)
        return max(oben if oben is not None else nut.z_oben, nut.z_oben) - nut.z_boden

    def _aus_dem_vollen(self, form):
        """{Grund und Wände} der Dichtnuten, die „Dichtnut hobeln“ aus dem Vollen macht – angehakt,
        ohne „Vorher fräsen“, mit einer Klinge, die passt und tief genug reicht. Räumen, „Schlichten
        danach“, Kontur und Nut lassen sie aus (Manuel, 2026-11-14: „Also das ja Sinn der Sache
        das man es nicht fräst“). Leer ohne Hobeln – dann ändert sich nichts."""
        block = self.hobeln
        werkzeug = block.fraeser()
        if not block.aktiv() or werkzeug is None or self._hobeln_vorfraesen():
            return set()
        oben = self._hobel_oben(form)
        if oben is None:
            return set()
        return {
            f
            for n in self._hobelnuten(form)
            if not hop.klinge_grund(n, werkzeug, 0.0, max(oben, n.z_oben) - n.z_boden)
            for f in n.flaechen
        }

    def _hobel_vorgefraest(self, form):
        """{Grund} der gewählten Dichtnuten, die ein angehakter Block davor bis auf den Rest fräst
        (Räumen, Rest räumen, Tauchfräsen, der Boden von „Schlichten danach“: was sie fertig machen
        – dort fahren sie um den Rest höher; am Deckel macht das Räumen mit Ø 3 den Grund der
        3,6 breiten Nut nicht ganz, erst der Boden von „Schlichten danach“). Nur dort darf gehobelt werden: Mit dem Ø 12 der Testkiste kommt das Räumen
        nicht in die 3,6 breite Nut, die Klinge stieße bei stehender Spindel 2,5 mm in volles
        Material (Zweifler 14.11.)."""
        gruende = {n.name for n in self._hobelnuten(form)}
        if self.hobeln.s.skizze:  # Fläche hobeln: die Fläche unter der Skizze
            gruende = set(self._eigene(self.hobeln, form))
        if not gruende:
            return set()
        fertig = set()
        for block in self.bloecke:
            davor = block is self.schlichten_danach or block.s.kennung in (
                "raeumen",
                "restraeumen",
                "tauchfraesen",
            )
            if davor and block.aktiv():
                fertig |= set(self._fertige_flaechen(block, form))
        return gruende & fertig

    def _hobel_reste(self, form):
        """((Grund, Rest) …) der Dichtnuten, die „Dichtnut hobeln“ hobelt – angehakt, mit einer
        Klinge, die hineinpasst: Dort lässt das Fräsen davor den Rest am Grund stehen
        (raeumen_bahn.Raeumwerte.boden_rest). Leer ohne Hobeln – dann ändert sich nichts."""
        block = self.hobeln
        werkzeug = block.fraeser()
        if not block.aktiv() or werkzeug is None or not self._hobeln_vorfraesen():
            return ()
        rest = float(block.wert("rest"))
        if rest <= 0:
            return ()
        if block.s.skizze:  # Fläche hobeln: auf der ganzen Fläche unter der Skizze
            return tuple((name, rest) for name in self._eigene(block, form))
        aufmass = self._hobel_wand_aufmass(form)
        return tuple(
            (n.name, rest)
            for n in self._hobelnuten(form)
            if not hop.klinge_grund(n, werkzeug, aufmass, self._hobel_tiefe(form, n))
        )

    def _hobeln_angebot_flaeche(self, form):
        """_hobeln_angebot für „Fläche hobeln“: Ist kein Stoßwerkzeug in der Werkzeugverwaltung,
        der Knopf, der eins anlegt (hobeln.werkzeug_vorschlag_flaeche: b 4)."""
        if not self._eigene(self.hobeln, form) or self.hobeln._fraeser:
            return None
        vorhandene = [w for w in self.bibliothek.werkzeuge if w.art == wz.STOSSWERKZEUG]
        for w in vorhandene:
            if w.nummer > 0:  # da, aber ohne Schnittwerte („Hobeln“): öffnen
                return (
                    tr("ba.hobeln.ohne_werte", werkzeug=f"T{w.nummer}"),
                    tr("rw.werkzeug_oeffnen", werkzeug=f"T{w.nummer}"),
                    lambda n=w.nummer: self.werkzeugverwaltung(n),
                )
        vorschlag = hop.werkzeug_vorschlag_flaeche(float(self.hobeln.wert("rest") or hop.REST))
        b = groesse_zeigen(vorschlag.schneidenbreite, einheiten.LAENGE, 2) or "0"
        laenge = groesse_zeigen(vorschlag.klingenlaenge, einheiten.LAENGE, 2) or "0"
        return (
            tr("ba.hobeln_flaeche.angebot"),
            tr("ba.hobeln.anlegen", b=b, l=laenge),
            lambda: self._stosswerkzeug_anlegen(vorschlag),
        )

    def _hobelwerkzeug_waehlen(self, form):
        """Wählt für „Dichtnut hobeln“ das Stoßwerkzeug, das die meisten gewählten Nuten kann, von
        denen das mit der breitesten Klinge (weniger Spuren) – solange keins von Hand gewählt
        ist."""
        block = self.hobeln
        if not block.moeglich or not block._fraeser or block.fraeser_von_hand:
            return
        nuten = self._hobelnuten(form)
        if not nuten:
            return
        beste = max(
            block._fraeser,
            key=lambda w: (
                sum(not hop.klinge_grund(n, w, 0.0, self._hobel_tiefe(form, n)) for n in nuten),
                float(w.schneidenbreite),
            ),
        )
        jetzt = block.fraeser()
        if jetzt is not None and jetzt.kennung == beste.kennung:
            return
        block._setzt_selbst = True
        try:
            block.fraeser_setzen(beste)
        finally:
            block._setzt_selbst = False

    def _hobeln_angebot(self, form):
        """(Satz, Knopf, Aktion) unter „Nicht fertig“ – oder None: Ist eine Dichtnut gewählt, die
        kein Stoßwerkzeug der Werkzeugverwaltung hobeln kann: ein Stoßwerkzeug, dem nur die
        Schnittwerte fehlen, zum Öffnen – sonst der Knopf, der eins mit passender Klinge anlegt
        (hobeln.werkzeug_vorschlag)."""
        if self.bibliothek is None or self.zu_aendern is not None:
            return None
        if self.hobeln.s.skizze:
            return self._hobeln_angebot_flaeche(form)
        nuten = self._hobelnuten(form)
        if not nuten:
            return None
        if self.hobeln._fraeser and any(
            not hop.klinge_grund(n, w, 0.0, self._hobel_tiefe(form, n))
            for n in nuten
            for w in self.hobeln._fraeser
        ):
            return None  # eins ist da und passt – angehakt hobelt es
        vorhandene = [w for w in self.bibliothek.werkzeuge if w.art == wz.STOSSWERKZEUG]
        for w in vorhandene:
            if w.nummer > 0 and any(
                not hop.klinge_grund(n, w, 0.0, self._hobel_tiefe(form, n)) for n in nuten
            ):
                # Es passt, hat aber keine Schnittwerte („Hobeln“): öffnen, nicht ein zweites.
                return (
                    tr("ba.hobeln.ohne_werte", werkzeug=f"T{w.nummer}"),
                    tr("rw.werkzeug_oeffnen", werkzeug=f"T{w.nummer}"),
                    lambda n=w.nummer: self.werkzeugverwaltung(n),
                )
        vorschlag = hop.werkzeug_vorschlag(nuten, max(self._hobel_tiefe(form, n) for n in nuten))
        if vorschlag is None:
            return tr("ba.hobeln.keins_passt"), tr("va.werkzeugverwaltung"), self.werkzeugverwaltung
        b = groesse_zeigen(vorschlag.schneidenbreite, einheiten.LAENGE, 2) or "0"
        laenge = groesse_zeigen(vorschlag.klingenlaenge, einheiten.LAENGE, 2) or "0"
        satz = tr("ba.hobeln.angebot")
        knopf_text = tr("ba.hobeln.anlegen", b=b, l=laenge)
        return dezimal(satz), dezimal(knopf_text), lambda: self._stosswerkzeug_anlegen(vorschlag)

    def _stosswerkzeug_anlegen(self, vorschlag):
        """„Stoßwerkzeug b 3,5 × 1,1 anlegen“ (_hobeln_angebot): mit Richtwerten in die
        Werkzeugverwaltung (und ins Magazin), dann die Blöcke neu und „Dichtnut hobeln“ angehakt:
        Wer den Knopf drückt, will hobeln (von sich aus hakt es der Assistent nie an)."""
        if self.bibliothek is None:
            return
        werkzeug = wz.Werkzeug.aus_dict(vorschlag.als_dict())
        werkzeug.nummer = self.bibliothek.naechste_nummer()
        self._werkzeug_anlegen(werkzeug)
        self.unfertig_angebot.hide()
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        block = self.hobeln
        if block.moeglich and not block.aktiv():
            # Wer den Knopf drückt, will hobeln – der Haken wie von Hand (wie bei der Ringnut).
            self._fuellt = True
            try:
                block.haken.setChecked(True)
            finally:
                self._fuellt = False
            block.von_hand = True
            block.zustand_zeigen()
            if self.job is not None:
                # Angehakt fräsen Räumen und Kontur nicht mehr in der Nut (_aus_dem_vollen).
                self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    def _restfraeser_waehlen(self):
        """Wählt im Block Restmaterial den größten Fräser, der kleiner ist als der davor – wenn
        der gewählte es nicht ist."""
        davor = self._davor_durchmesser()
        if not davor:
            return
        jetzt = self.rest.fraeser()
        if jetzt is not None and jetzt.durchmesser < davor - 1e-6:
            return
        kleiner = [
            (w.durchmesser, i)
            for i, w in enumerate(self.rest._fraeser)
            if w.durchmesser < davor - 1e-6
        ]
        if kleiner:
            self.rest.wahl_fraeser.setCurrentIndex(max(kleiner)[1])

    def _rest_vorschlagen(self, form):
        """Der Haken bei „Restmaterial“, wenn die Kontur gezeichnete Rundungen innen fährt, die
        kleiner sind als ihr Fräser, und ein kleinerer da ist (Manuel, 2026-10-02: „Ja“) – sonst
        blieb in einer Ecke R 4 nach dem Ø 12 R 6 stehen. Von Hand gesetzt bleibt er, wie er ist."""
        rest = self.rest
        klein = rest.fraeser()
        if rest.von_hand or not rest.moeglich or klein is None or not self.kontur.aktiv():
            return
        gross = self.kontur.fraeser()
        if gross is None or float(klein.durchmesser) >= float(gross.durchmesser) - 1e-6:
            return
        waende = rest.s.flaechen_fuer(form, self.gewaehlte)
        # Mit den anderen Stücken einer Wand aus Halbzylindern (STEP, Bohrung.teile) – sonst
        # galt die zweite Hälfte als Rundung kleiner als der Fräser.
        bohrungen = {n for b in bb.bohrungen(form, waende) for n in (b.name, *b.teile)}
        radius = float(gross.durchmesser) / 2
        if any(
            r < radius - 1e-6 and name not in bohrungen
            for name, r in kb.innenrundungen(form, waende)
        ):
            self._fuellt = True
            try:
                rest.haken.setChecked(True)
                rest.zustand_zeigen()
            finally:
                self._fuellt = False

    def _flaechen(self, block, form):
        """Die Flächen des Blocks (_flaechen_ohne_hobeln) – ohne die der Dichtnuten, die „Dichtnut
        hobeln“ aus dem Vollen macht (Grund und Wände: _aus_dem_vollen)."""
        flaechen = self._flaechen_ohne_hobeln(block, form)
        if block is self.hobeln:
            return flaechen
        weg = self._aus_dem_vollen(form)
        return [f for f in flaechen if f not in weg] if weg else flaechen

    def _flaechen_ohne_hobeln(self, block, form):
        """Die Flächen des Blocks – beim Räumen ohne die, die das Planfräsen schon fräst
        (_folge: dann nur die Taschenböden); beim Bohrungsfräsen ohne die, die das Bohren
        bohrt, wenn beide nicht um dieselben Bohrungen wetteifern (ein Flansch: der Bohrer die
        Lochkreisbohrungen, der Fräser die große in der Mitte; P-2026-10-02-12)."""
        flaechen = self._eigene(block, form)
        if block is self.raeumen:
            # Die Gründe der Nuten fräst die Nut, wenn sie angehakt ist und nicht um genau dieselben
            # Flächen wetteifert (W-034, wie die Kontur ihre Wände auslässt).
            weg = set()
            if self.nut.aktiv() and not self._gleiche_flaechen(block, form, self.nut):
                weg = {f for f in self._eigene(self.nut, form) if nb.ist_grund(form, f)}
            if self._raeumen_boeden is not None:
                return [f for f in self._raeumen_boeden if f not in weg]
            return [f for f in flaechen if f not in weg]
        if block is self.restraeumen:
            # Nur die Taschen, die das Räumen ausließ (Raeumbahn.ausgelassen) – ohne die Gründe der
            # Nuten, die die angehakte Nut fräst (wie beim Räumen). Bis 0.398.0 räumte „Rest
            # räumen“ die Passfedernut 10 × 55 mit T3 (sein Satz: „Bruchgefahr“), danach fuhr die
            # Nut mit T3 723 mm ganz in der Luft (Alltagsteile Runde 2, 2026-11-28).
            if not self.raeumen.aktiv():
                return []
            ausgelassen = list(getattr(self.raeumen.vorschau, "ausgelassen", None) or [])
            if ausgelassen and self.nut.aktiv():
                nut = {f for f in self._eigene(self.nut, form) if nb.ist_grund(form, f)}
                ausgelassen = [f for f in ausgelassen if f not in nut]
            return ausgelassen
        if block is self.schlichten_danach:
            # Die Böden, die das Räumen räumt (die Wände um sie: _schlichten_danach_zusatz).
            return sorted(self._raeumt(form)) if self.raeumen.aktiv() else []
        if (
            block is self.bohrung
            and self.bohren.aktiv()
            and not self._gleiche_flaechen(block, form, self.bohren)
        ):
            gebohrt = set(self._eigene(self.bohren, form))
            return [f for f in flaechen if f not in gebohrt]
        if block is self.kontur:
            weg = set()
            if self._gerieben(form):
                weg |= set(self.reiben.s.flaechen_fuer(form, self.gewaehlte))
            # Was ein anderer angehakter Block macht, fährt die Kontur nicht nach – außer er
            # wetteifert mit ihr um genau dieselben Flächen (ein Lagerbock: die gebohrten Ø 9
            # unter den Senkungen nicht, P-2026-10-02-15).
            for anderer in (self.bohren, self.bohrung, self.nut):
                if anderer.aktiv() and not self._gleiche_flaechen(block, form, anderer):
                    weg |= set(self._eigene(anderer, form))
            # Die Wände, unter denen das Räumen bis durch räumt – außer es wetteifert mit ihr um
            # genau dieselben Wände (nur Wände gewählt, Frage 4) –, und die, vor denen kein
            # Rohteil steht (Grundsatz 5; W-033/W-034).
            if self.raeumen.aktiv() and not self._gleiche_flaechen(block, form, self.raeumen):
                weg |= set(self._durch_waende(form))
            weg |= {f for f in flaechen if f not in weg and self._ohne_rohteil(form, f)}
            # Und die, an deren Kontur ihr Fräser nirgends herankommt (die Buchstaben einer
            # Gravur, kb.zugaenglich): Sie bleiben „nicht fertig“, statt neben ihnen ins Teil.
            werkzeug = block.fraeser()
            rest = [f for f in flaechen if f not in weg]
            if werkzeug is not None and rest:
                weg |= kb.unzugaengliche_waende(form, rest, float(werkzeug.durchmesser) / 2)
            return [f for f in flaechen if f not in weg]
        if block is self.rest:
            # Die Wände der Bohrungen, die ein angehakter Block bohrt, fräst, reibt oder schneidet,
            # fährt das Restmaterial nicht nach: An der Platte mit vier Ø 7 aus Halbzylindern lief
            # es nach „Bohrer Ø 7 anlegen“ zu 100 % durch die Luft (52 mm, Alltagsteile
            # 2026-11-27). Wie bei der Kontur – außer einer wetteifert um genau dieselben Flächen.
            weg = set()
            # Ebenso die Wände der Nut, die die angehakte Nut mit ihrem Schlichten fertig macht (an
            # der Passfedernut lief das Restmaterial danach 114 mm ganz in der Luft).
            for anderer in (self.bohren, self.bohrung, self.reiben, self.gewinde, self.nut):
                if anderer.aktiv() and not self._gleiche_flaechen(block, form, anderer):
                    weg |= set(self._eigene(anderer, form))
            return [f for f in flaechen if f not in weg] if weg else flaechen
        if block is self.schlichten3d and self._spirale_nach_flanke(form):
            # Die Flanke schruppt die Wände unter dem Rand mit Aufmaß, die Spirale macht sie fertig.
            return flaechen + [f for f in self._spirale_nach_flanke(form) if f not in flaechen]
        if (
            block is self.schlichten3d
            and self.flanke.aktiv()
            and not self._gleiche_flaechen(block, form, self.flanke)
        ):
            # Die schrägen Wände fräst die Flanke – das 3D-Schlichten den Rest (eine Kuppel).
            flanke = set(self._eigene(self.flanke, form))
            return [f for f in flaechen if f not in flanke]
        return flaechen

    def _vorschlichten_zusatz(self, form, flanke=None):
        """{"vorschlichten_bis": z} für das 3D-Schlichten bei „Flanke grob, Spirale fertig“: bis
        dort hinauf lässt die Flanke (`flanke`, ohne: ihre Vorschau) an der Wand mehr als
        schlichten3d.VORSCHLICHTEN_AB – Aufmaß und Keil, wo sie weiter angestellt ist (Manuel,
        2026-10-30, Frage 1: „vorschlichten“). Sonst None."""
        if not self._spirale_nach_flanke(form):
            return None
        bahn = flanke if flanke is not None else self.flanke.vorschau
        if not getattr(bahn, "keil_stellen", None):
            return None
        werte = dict(self.flanke.werte(), **(self._zusatz(self.flanke, form) or {}))
        bis = flb.vorschlichten_bis(bahn, float(werte.get("aufmass", 0.0)), s3op.VORSCHLICHTEN_AB)
        return {"vorschlichten_bis": round(bis, 1)} if bis is not None else None

    def _spirale_nach_flanke(self, form):
        """Die Wände der Flanke, die danach das 3D-Schlichten als Spirale unter dem Rand fertig
        macht – die Flanke schruppt sie dann mit FLANKE_VOR_SPIRALE (Manuel, 2026-10-25, Frage 7:
        „Flanke grob, Spirale fertig“, dann: „bau einfach beides .. und lass den user entscheiden“):
        nur, wenn in der Frage dieser Weg gewählt ist (_weg) – sonst []."""
        if self._weg.get("waende") != "spirale":
            return []
        return self._waende_unter_rand(form)

    def _waende_unter_rand(self, form):
        """Die Wände der Flanke, um die es in der Frage „Wände unter dem Rand“ geht: beide
        angehakt, das 3D-Schlichten mit einer Kugel „Unter dem Rand“ und „als Spirale“, und alle
        Wände der Flanke liegen unter dem Rand (hinterschnitt_bahn.ueberdeckte) – sonst []."""
        if not (self.flanke.aktiv() and self.schlichten3d.aktiv()):
            return []
        werte = self.schlichten3d.werte()
        if not (werte.get("hinterschnitt") and werte.get("spirale")):
            return []
        kugel = (
            ff.von_werkzeug(self.schlichten3d.fraeser()) if self.schlichten3d.fraeser() else None
        )
        if kugel is None or not kugel.nur_kugel:
            return []
        waende = list(self._eigene(self.flanke, form))
        if not waende or not set(waende) <= set(s3op.hb.ueberdeckte(form, waende)):
            return []
        return waende

    def _kontur_zu_breit(self, form):
        """Der Durchmesser des Konturfräsers als Text, wenn er an Wände, vor denen noch Rohteil
        steht, nirgends herankommt (die Tasche ist schmaler als er) – sonst ""."""
        werkzeug = self.kontur.fraeser()
        rest = [f for f in self._eigene(self.kontur, form) if not self._ohne_rohteil(form, f)]
        if werkzeug is None or not rest:
            return ""
        if not kb.unzugaengliche_waende(form, rest, float(werkzeug.durchmesser) / 2):
            return ""
        return einheiten.text(float(werkzeug.durchmesser), einheiten.LAENGE)

    def _ohne_rohteil(self, form, name):
        """wand_ohne_rohteil mit dem Rohteil des Jobs – je Rohteil, Teil und Fläche gemerkt."""
        rohteil = getattr(getattr(self.job, "Stock", None), "Shape", None)
        if rohteil is None or rohteil.isNull():
            return False
        bb = rohteil.BoundBox
        schluessel = (
            name,
            round(_volumen(rohteil), 3),
            tuple(round(w, 3) for w in (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax)),
            round(_volumen(form), 3),
        )
        merk = self.__dict__.setdefault("_ohne_rohteil_merk", {})
        if schluessel not in merk:
            merk[schluessel] = wand_ohne_rohteil(form, name, rohteil)
        return merk[schluessel]

    def _bohrer_da(self, form, gerieben=False):
        """Hat die Werkzeugverwaltung einen Bohrer, der wenigstens eine der gewählten Bohrungen
        bohrt – durchgehend oder mit seiner Spitze darunter, mit seinem Durchmesser (`gerieben`:
        um die Reibzugabe kleiner)? Die anderen fräst „Bohrung fräsen“ (P-2026-10-02-12)."""
        return any(self._bohrbare(form, w, gerieben) for w in self.bohren._fraeser)

    def _bohrbare(self, form, werkzeug=None, gerieben=False):
        """Die gewählten Bohrungen, die der Bohrer `werkzeug` – ohne: der im Block Bohren –
        bohrt (bohren.kann)."""
        werkzeug = werkzeug or self.bohren.fraeser()
        if werkzeug is None:
            return []
        winkel = werkzeug.spitzenwinkel or bh.SPITZENWINKEL
        passung = self._passung_bohrungen(form)
        ergebnis = []
        for name in self.gewaehlte:
            if name in passung or not bb.ist_bohrung(form, name):
                continue
            liste = bb.bohrungen(form, [name])
            if liste and all(
                bh.kann(b, werkzeug.durchmesser, winkel, gerieben)
                and _bohrer_lang_genug(werkzeug, b)
                for b in liste
            ):
                ergebnis.append(name)
        return ergebnis

    def _passung_bohrungen(self, form):
        """Die Bohrungen, die bei „Passung“ „Bohrung fräsen“ macht (vorbohren, dann fräsen) – ohne
        Passung keine: Dann bohrt „Bohren“, wofür ein Bohrer da ist. Nur die, die ein Fräser
        wirklich fräsen kann (_fraeser_kann): Bis 0.401 nahm „Passung“ dem Bohren alle weg, auch
        eine Ø 3, in die kein Fräser der Starterkiste passt – sie blieb ganz ohne Bearbeitung
        („Bohren“ abgehakt, „kleiner als der Fräser, für den Bohrer: Face9, Face11“)."""
        if not self._passung():
            return set()
        namen = list(self.bohrung.s.flaechen_fuer(form, self.gewaehlte))
        if not namen:
            return set()
        ergebnis = set()
        for b in bb.bohrungen(form, namen):
            if self._fraeser_kann(b):
                ergebnis |= {n for n in (b.name, *b.teile) if n in namen} or {b.name}
        return ergebnis

    def _fraeser_kann(self, b):
        """Ob „Bohrung fräsen“ die Bohrung `b` fräsen kann: mit dem Fräser von Hand, sonst mit
        einem Fräser im Magazin (ohne Magazin: irgendeinem; bohrung_bahn.fraeser_fuer)."""
        aufmass = self._bohrfraeser_aufmass()
        block = self.bohrung
        if block.fraeser_von_hand and block.fraeser() is not None:
            return bb.passt(b, float(block.fraeser().durchmesser) / 2.0, aufmass)
        wahl = getattr(self, "wahl_maschine", None)
        schluessel = (
            tuple(w.kennung for w in block._fraeser),
            (wahl.currentData() or "") if wahl is not None else "",
            self._magazin_kennung(),
            repr(self.werkstoff()),
        )
        merk = self.__dict__.setdefault("_fraeser_kann_merk", {})
        if merk.get("schluessel") != schluessel:
            merk["kandidaten"] = [float(w.durchmesser) for w in self._bohrfraeser_kandidaten()]
            merk["schluessel"] = schluessel
        return bb.fraeser_fuer(b, merk["kandidaten"], aufmass) is not None

    def _nebenbohrer(self, form, haupt=None):
        """{Fläche: Bohrer} – gewählte Bohrungen, die der Bohrer von „Bohren“ nicht bohrt, in die
        der Fräser von „Bohrung fräsen“ nicht kommt, und die ein anderer Bohrer des Blocks bohrt
        (der mit dem nächsten Ø). Sonst blieben sie rot bei „Bohrung fräsen“ stehen, und
        „Anlegen“ ging nicht (Manuels Federhalter umgedreht: Ø 3,2 mit T5, die Ø 6,5 mit T21 aus
        der Werkzeugverwaltung). Wo der Fräser hineinkommt, bleibt es beim Wettbewerb. `haupt`:
        statt des Bohrers im Block (_bohrer_waehlen zählt so je Bohrer)."""
        haupt = haupt or self.bohren.fraeser()
        if haupt is None or not self.gewaehlte:
            return {}
        fraeser = self.bohrung.fraeser()
        werte = self.bohrung.werte()
        aufmass = float(werte.get("aufmass", 0.0) or 0.0) if werte.get("schlichten") else 0.0
        schluessel = (
            shape_caches.number(form),
            tuple(self.gewaehlte),
            haupt.kennung,
            getattr(fraeser, "kennung", None),
            aufmass,
            tuple(w.kennung for w in self.bohren._fraeser),
            self._passung(),
            self._magazin_kennung(),
            bool(self.bohrung.fraeser_von_hand),
        )
        merk = self.__dict__.setdefault("_nebenbohrer_merk", {})
        if schluessel in merk:
            return dict(merk[schluessel])
        ergebnis = {}
        eigene = set(self._bohrbare(form, haupt, gerieben=self._gerieben(form)))
        andere = [w for w in self.bohren._fraeser if w.kennung != haupt.kennung]
        passung = self._passung_bohrungen(form)
        magazin = self.magazin()
        for name in self.gewaehlte if eigene and andere else ():
            if name in eigene or name in passung or not bb.ist_bohrung(form, name):
                continue
            liste = bb.bohrungen(form, [name])
            if not liste:
                continue
            # Gebohrt wird, wofür ein Bohrer da ist – auch, wo der Fräser hineinkäme (Manuel,
            # 2026-11-28: „durchmesser 11 wird gebohrt“, „bohren, wofür ein Bohrer da ist, und
            # nur den Rest fräsen?“ – „ja auf jeden fall“). Bis 0.398 nur die, in die er nicht kam.
            passende = [
                w
                for w in andere
                if all(
                    bh.kann(b, w.durchmesser, w.spitzenwinkel or bh.SPITZENWINKEL, False)
                    and _bohrer_lang_genug(w, b)
                    for b in liste
                )
            ]
            # „Gibt es im Magazin einen Bohrer“ (Auftrag A1): Einer, der nur in der
            # Werkzeugverwaltung steht, bohrt nur, was kein Fräser aus dem Magazin fräsen kann –
            # wie bis 0.398 (Federhalter: die Ø 6,5 mit T21 aus der Werkzeugverwaltung).
            if magazin is not None:
                drin = [w for w in passende if mg.rang(w, magazin) != mg.NICHT_IM_MAGAZIN]
                if drin:
                    passende = drin
                elif any(self._fraeser_kann(b) for b in liste):
                    passende = []
            if passende:
                d = 2.0 * liste[0].radius
                ergebnis[name] = min(passende, key=lambda w, d=d: abs(w.durchmesser - d))
        if len(merk) > 32:
            merk.clear()
        merk[schluessel] = dict(ergebnis)
        return ergebnis

    def _nebenbohrer_zusatz(self, form):
        """Für die Vorschau von „Bohren“: [{werkzeug, vorschub, flaechen}] je weiterem Bohrer."""
        gruppen = {}
        for name, werkzeug in self._nebenbohrer(form).items():
            gruppe = gruppen.get(werkzeug.kennung)
            if gruppe is None:
                einsaetze = self.bohren._passende_einsaetze(werkzeug, self.werkstoff())
                vorschub = float(js.werte(werkzeug, einsaetze[0])[1]) if einsaetze else 0.0
                gruppe = {"werkzeug": werkzeug, "vorschub": vorschub, "flaechen": []}
                gruppen[werkzeug.kennung] = gruppe
            gruppe["flaechen"].append(name)
        return list(gruppen.values())

    def _eigene(self, block, form):
        """Die Flächen, mit denen der Block bei dieser Wahl arbeitet: beim Bohren nur die
        Bohrungen, die sein Bohrer bohrt, sonst alle, mit denen er etwas anfangen kann."""
        if block is self.bohren:
            eigene = self._bohrbare(form, gerieben=self._gerieben(form))
            return eigene + [n for n in self._nebenbohrer(form) if n not in eigene]
        merk = getattr(self, "_flaechen_merk", None)
        if merk is None:
            return block.s.flaechen_fuer(form, self._wahl(block))
        if id(block) not in merk:
            merk[id(block)] = list(block.s.flaechen_fuer(form, self._wahl(block)))
        return list(merk[id(block)])

    def _gerieben(self, form):
        """Wird gerieben – Reiben angehakt, und eine Reibahle passt zu den gewählten Bohrungen?"""
        return self.reiben.haken.isChecked() and self._reibahle_da(form)

    def _reibahle_da(self, form):
        """Hat die Werkzeugverwaltung eine Reibahle für alle gewählten Bohrungen?"""
        liste = bb.bohrungen(form, [n for n in self.gewaehlte if bb.ist_bohrung(form, n)] or [""])
        return bool(liste) and any(
            all(rbn.kann(b, w.durchmesser) for b in liste) for w in self.reiben._fraeser
        )

    def _reibahle_waehlen(self, form):
        """Wählt im Block Reiben die Reibahle mit dem Durchmesser der gewählten Bohrungen – wenn
        die gewählte nicht passt."""
        liste = bb.bohrungen(form, [n for n in self.gewaehlte if bb.ist_bohrung(form, n)] or [""])
        if not liste:
            return
        jetzt = self.reiben.fraeser()
        if jetzt is not None and all(rbn.kann(b, jetzt.durchmesser) for b in liste):
            return
        for i, w in enumerate(self.reiben._fraeser):
            if all(rbn.kann(b, w.durchmesser) for b in liste):
                self.reiben.wahl_fraeser.setCurrentIndex(i)
                return

    def _im_katalog_zeile(self, block, form):
        """Fehlt für die gewählten Bohrungen der Bohrer oder Gewindebohrer: welche der Katalog
        der Hersteller hat, mit Link (Gedächtnis „Empfehlen über das Magazin hinaus“) – „“, wenn
        er keine hat oder noch nicht gelesen ist (dann liest ihn ein Faden, und die Haken kommen
        danach noch einmal)."""
        from . import werkzeugwahl as ww

        d = self._bohrungs_durchmesser(form)
        if d is None:
            return ""
        if not ww.katalog_bereit():
            ww.katalog_laden_im_hintergrund()
            QtCore.QTimer.singleShot(KATALOG_NACHSEHEN_MS, self._nach_katalog)
            return ""
        katalog = ww.katalog_werkzeuge()
        if block is self.gewindefraesen:
            namen = [n for n in self.gewaehlte if bb.ist_bohrung(form, n)]
            tiefe = max(
                (b.z_oben - b.z_unten for b in bb.bohrungen(form, namen or [""])), default=0.0
            )
            fraeser = ww.gewindefraeser_im_katalog(d, tiefe, katalog)
            if not fraeser:
                return _keins_reicht(tiefe, ww.gewindefraeser_im_katalog(d, 0.0, katalog, 1))
            from .gui_bearbeitung_beta import _werkzeug_text

            teile = [f"{_werkzeug_text(w)} – {html.escape(g.name)}" for w, g in fraeser]
            return tr("ba.katalog.gewindefraeser", namen=", ".join(teile))
        if block is self.gewinde:
            gefunden = ww.gewindebohrer_im_katalog(d, katalog)
        else:
            namen = [n for n in self.gewaehlte if bb.ist_bohrung(form, n)]
            tiefe = max(
                (b.z_oben - b.z_unten for b in bb.bohrungen(form, namen or [""])), default=0.0
            )
            art = wz.REIBAHLE if block is self.reiben else wz.BOHRER
            gefunden = ww.bohrer_im_katalog(d, tiefe, katalog, art=art)
            if not gefunden:
                return _keins_reicht(tiefe, ww.bohrer_im_katalog(d, 0.0, katalog, 1, art))
        if not gefunden:
            return ""
        from .gui_bearbeitung_beta import _werkzeug_text

        if block is self.gewinde:
            return tr(
                "ba.katalog.gewindebohrer", namen=", ".join(_gewinde_text(w) for w in gefunden)
            )
        namen = ", ".join(_werkzeug_text(w) for w in gefunden)
        if block is self.reiben:
            return tr("ba.katalog.reibahle", namen=namen)
        return tr("ba.katalog.bohrer", namen=namen)

    def _bohrfraeser_aus_katalog(self, block):
        """Ist der Fräser von „Bohrung fräsen“ für die gewählte Bohrung zu dick: welche der
        Katalog hätte (werkzeugwahl.fraeser_fuer_bohrung), mit Link – „“ sonst oder solange der
        Katalog noch gelesen wird."""
        from . import werkzeugwahl as ww

        werkzeug = block.fraeser()
        if self.job is None or werkzeug is None:
            return ""
        form = vr.modell(self.job).Shape
        d = self._bohrungs_durchmesser(form)
        if d is None or werkzeug.durchmesser < d - 1e-6:
            return ""
        if not ww.katalog_bereit():
            ww.katalog_laden_im_hintergrund()
            QtCore.QTimer.singleShot(KATALOG_NACHSEHEN_MS, self._nach_katalog)
            return ""
        namen = [n for n in self.gewaehlte if bb.ist_bohrung(form, n)]
        tiefe = max((b.z_oben - b.z_unten for b in bb.bohrungen(form, namen or [""])), default=0.0)
        gefunden = ww.fraeser_fuer_bohrung(d, tiefe, ww.katalog_werkzeuge())
        if not gefunden:
            return _keins_reicht(tiefe, ww.fraeser_fuer_bohrung(d, 0.0, ww.katalog_werkzeuge(), 1))
        from .gui_bearbeitung_beta import _werkzeug_text

        return tr("ba.katalog.bohrfraeser", namen=", ".join(_werkzeug_text(w) for w in gefunden))

    def _nach_katalog(self):
        """Ist der Katalog gelesen, die Sätze „passt nicht“ noch einmal (mit den Vorschlägen) –
        sonst gleich wieder nachsehen."""
        from . import werkzeugwahl as ww

        if self.geschlossen or self.job is None:
            return
        if not ww.katalog_bereit():
            ww.katalog_laden_im_hintergrund()  # nach dem Nebenrechner: jetzt der Faden
            QtCore.QTimer.singleShot(KATALOG_NACHSEHEN_MS, self._nach_katalog)
            return
        form = vr.modell(self.job).Shape
        for block in (self.bohren, self.gewinde, self.reiben, self.gewindefraesen):
            if not block.moeglich and not getattr(block, "katalog_zeile", ""):
                block.katalog_zeile = self._im_katalog_zeile(block, form)
                block.zustand_zeigen()
        # Der rote Satz von „Bohrung fräsen“ entstand vielleicht, bevor der Katalog da war.
        alt = self.bohrung.hinweis.text()
        if alt and "<br>" not in alt:
            dazu = self._bohrfraeser_aus_katalog(self.bohrung)
            if dazu:
                self.bohrung.hinweis.setText(f"{alt}<br>{dazu}")

    def _bohrungs_durchmesser(self, form):
        """Der Durchmesser der gewählten Bohrungen – None, wenn keine oder verschiedene."""
        namen = [n for n in self.gewaehlte if bb.ist_bohrung(form, n)]
        durchmesser = {round(2 * b.radius, 3) for b in bb.bohrungen(form, namen or [""])}
        return durchmesser.pop() if len(durchmesser) == 1 else None

    def _gewindebohrer_da(self, form):
        """Hat die Werkzeugverwaltung einen Gewindebohrer, dessen Kernloch alle gewählten
        Bohrungen haben?"""
        d = self._bohrungs_durchmesser(form)
        return d is not None and any(gw.kernloch_passt(w, d) for w in self.gewinde._fraeser)

    def _gewindebohrer_waehlen(self, form):
        """Wählt im Block Gewinde den Gewindebohrer, dessen Kernloch die gewählten Bohrungen
        haben – wenn der gewählte nicht passt; das metrische Regelgewinde zuerst (gewinde.rang)."""
        d = self._bohrungs_durchmesser(form)
        if d is None:
            return
        jetzt = self.gewinde.fraeser()
        if jetzt is not None and gw.kernloch_passt(jetzt, d):
            return
        passend = [
            (gw.rang(w, d), i)
            for i, w in enumerate(self.gewinde._fraeser)
            if gw.kernloch_passt(w, d)
        ]
        if passend:
            self.gewinde.wahl_fraeser.setCurrentIndex(min(passend)[1])

    def _gewindefraeser_passt(self, werkzeug, liste):
        """Fräst `werkzeug` in alle Bohrungen `liste` ein Gewinde (gewinde_bahn.stelle)?"""
        werte = gf.aus_werkzeug(werkzeug)
        w = gfb.Gewindewerte(
            fraeser_radius=werte["fraeser_radius"],
            steigung=float(werkzeug.steigung or 0.0),
            oben=max((b.z_oben for b in liste), default=0.0),
            sicher=0.0,
            zaehne=gf.zaehne_von(werkzeug),
            flankenwinkel=werte["flankenwinkel"],
            spitze=werte["spitze"],
            hals_radius=werte["hals_radius"],
            reichweite=werte["reichweite"],
        )
        if w.steigung <= 0:
            return False
        try:
            for b in liste:
                gfb.stelle(b, w)
        except ValueError:
            return False
        return True

    def _gewindefraeser_liste(self, form):
        namen = [n for n in self.gewaehlte if bb.ist_bohrung(form, n)]
        return bb.bohrungen(form, namen) if namen else []

    def _gewindefraeser_da(self, form):
        """Hat die Werkzeugverwaltung einen Gewindefräser, der in alle gewählten Bohrungen ein
        Gewinde fräst – seine Steigung zu ihrem Kernloch, klein genug?"""
        liste = self._gewindefraeser_liste(form)
        return bool(liste) and any(
            self._gewindefraeser_passt(w, liste) for w in self.gewindefraesen._fraeser
        )

    def _gewindefraeser_waehlen(self, form):
        """Wählt im Block Gewinde fräsen einen Gewindefräser, der zu den gewählten Bohrungen
        passt – wenn der gewählte es nicht tut."""
        liste = self._gewindefraeser_liste(form)
        if not liste:
            return
        jetzt = self.gewindefraesen.fraeser()
        if jetzt is not None and self._gewindefraeser_passt(jetzt, liste):
            return
        for i, w in enumerate(self.gewindefraesen._fraeser):
            if self._gewindefraeser_passt(w, liste):
                self.gewindefraesen.wahl_fraeser.setCurrentIndex(i)
                return

    @staticmethod
    def _entgrat_passt(werkzeug, fasen_):
        """Fräst `werkzeug` alle gezeichneten Fasen und Rundungen `fasen_` – ein Fasenfräser mit
        ihrem Winkel, ein Radienfräser mit ihrem Radius?"""
        for f in fasen_:
            if f.radius > 0:
                if werkzeug.art != wz.RADIENFRAESER:
                    return False
                profil, _spitze, _hoehe = wf.radienprofil(werkzeug)
                if abs(profil - f.radius) > eb.RADIUS_GLEICH:
                    return False
            else:
                if werkzeug.art not in wz.FASEND:
                    return False
                _spitze, _hoehe, winkel = wf.kegel(werkzeug)
                if abs(winkel / 2 - f.winkel) > eb.FASE_WINKEL:
                    return False
        return True

    def _entgratfraeser_waehlen(self, form):
        """Wählt im Block Entgraten den Fräser für die gezeichneten Fasen und Rundungen der Wahl
        – wenn der gewählte sie nicht kann."""
        fasen_ = eb._gewaehlte_fasen(form, self.gewaehlte)
        if not fasen_:
            return
        jetzt = self.entgraten.fraeser()
        if jetzt is not None and self._entgrat_passt(jetzt, fasen_):
            return
        for i, w in enumerate(self.entgraten._fraeser):
            if self._entgrat_passt(w, fasen_):
                self.entgraten.wahl_fraeser.setCurrentIndex(i)
                return

    def _senker_passt(self, werkzeug, liste, form):
        winkel = float(werkzeug.spitzenwinkel or sk.SPITZENWINKEL)
        spitze = float(werkzeug.spitzen_d or 0.0)
        return all(
            abs(s.winkel - winkel) <= sk.GLEICH_WINKEL
            and s.durchmesser <= werkzeug.durchmesser + sk.GLEICH_D
            and (s.unten <= 0 or spitze <= s.unten + sk.GLEICH_D)
            and sk.platz_ueber(form, s, float(werkzeug.durchmesser), winkel) is None
            for s in liste
        )

    def _senken_angebot(self, form, namen):
        """(Satz, Knopf, Aktion) unter „Nicht fertig“ – oder None: Sind darunter Senkungen, für die
        kein Kegelsenker in der Werkzeugverwaltung steht, aber ein Fasenfräser mit ihrem Winkel,
        dessen Spitze in die Bohrung passt (_senker_passt): „… T6 kann sie senken. Nehmen?“."""
        block = self.senken
        if block.s.mit_fasenfraeser or self.bibliothek is None:
            return None
        senkungen = [n for n in namen if sk.ist_senkung(form, n)]
        if not senkungen or self._senker_da(form):
            return None
        liste = sk.senkungen(form, senkungen)
        werkstoff = self.werkstoff()
        passende = [
            w
            for w in mg.sortiert(self.bibliothek.werkzeuge, self.magazin(), self.bibliothek)
            if w.art in wz.FASEND
            and self._senker_passt(w, liste, form)
            and block._passende_einsaetze(w, werkstoff)
        ]
        if not passende:
            # Auch kein Fasenfräser: sagen, was fehlt, und ihn anlegen (Manuel: der nächste
            # Schritt als Knopf) – an seinem Messspitzenhalter stand nur „nicht fertig“.
            unten = min((x.unten for x in liste if x.unten > 0), default=0.0)
            winkel = round(liste[0].winkel, 1)
            satz = tr(
                "ba.senken.fehlt",
                d=groesse_zeigen(max(x.durchmesser for x in liste), einheiten.LAENGE),
                winkel=f"{winkel:g}",
                spitze=groesse_zeigen(unten, einheiten.LAENGE),
            )
            groesster = [
                sk.platz_ueber(form, x, 2 * sk.SENKUNG_HOECHSTENS, x.winkel) for x in liste
            ]
            groesster = min((2 * r for r in groesster if r is not None), default=None)
            if groesster is not None:
                platz = groesse_zeigen(math.floor(groesster * 10 + 1e-6) / 10, einheiten.LAENGE)
                satz = f"{satz} {tr('ba.senken.platz', hoechstens=platz)}"
            senker = self._senker_fuer(liste, unten, groesster)
            if senker is None:
                return dezimal(satz), tr("va.werkzeugverwaltung"), self.werkzeugverwaltung
            knopf_text = tr(
                "ba.senken.senker_anlegen",
                winkel=f"{winkel:g}",
                d=groesse_zeigen(senker[0], einheiten.LAENGE, 1) or "0",
            )
            return dezimal(satz), knopf_text, lambda: self._senker_anlegen(*senker, winkel)
        werkzeug = passende[0]
        satz = tr(
            "ba.senken.angebot",
            werkzeug=_ziel_werkzeug(werkzeug),
            winkel=f"{float(werkzeug.spitzenwinkel or sk.SPITZENWINKEL):g}",
        )
        knopf_text = tr("ba.fase.angebot.knopf", nummer=wz.nummer_text(werkzeug))
        return dezimal(satz), knopf_text, lambda: self._senken_mit_fasenfraeser(werkzeug)

    def _senker_fuer(self, liste, unten, groesster=None):
        """(Ø, Ø der Spitze, Schaft-Ø) des kleinsten Kegelsenkers aus KEGELSENKER_REIHE, der alle
        Senkungen der `liste` abdeckt, dessen Spitze in die engste Bohrung (`unten`, 0: keine)
        passt und der neben die Wand darüber passt (`groesster` Ø; None: keine Wand) – None, wenn
        keiner der Reihe das kann."""
        groesste = max(x.durchmesser for x in liste)
        for d, spitze, schaft in KEGELSENKER_REIHE:
            if d + sk.GLEICH_D < groesste:
                continue
            if unten > 0 and spitze > unten + sk.GLEICH_D:
                continue
            if groesster is not None and d > groesster + sk.GLEICH_D:
                continue
            return d, spitze, schaft
        return None

    def _senker_anlegen(self, durchmesser, spitze, schaft, winkel):
        """„Kegelsenker 90° Ø 6,3 anlegen“ (_senken_angebot): HSS, drei Schneiden, mit
        Richtwerten in die Werkzeugverwaltung und ins Magazin; dann die Haken neu – „Senken“
        senkt (wie „T6 nehmen“)."""
        if self.bibliothek is None:
            return
        senker = wz.Werkzeug(
            nummer=self.bibliothek.naechste_nummer(),
            name=tr("ba.senken.senker_name", winkel=f"{winkel:g}", d=f"{durchmesser:g}"),
            art=wz.KEGELSENKER,
            durchmesser=float(durchmesser),
            schneiden=3,
            spitzenwinkel=float(winkel),
            spitzen_d=float(spitze),
            schaft=float(schaft),
            schneidstoff=wz.HSS,
        )
        self._werkzeug_anlegen(senker)
        self.unfertig_angebot.hide()
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    def _senken_mit_fasenfraeser(self, werkzeug):
        """„T6 nehmen“: der Block „Senken“ nimmt auch Fasenfräser, dieser ist gewählt, der Haken
        an – dann rechnet die Vorschau neu."""
        block = self.senken
        block.s.mit_fasenfraeser = True
        block.fraeser_fuellen(self.bibliothek, self.werkstoff())
        if block.fraeser_setzen(werkzeug):
            block.fraeser_von_hand = True
        self.unfertig_angebot.hide()
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    def _unfertig_angebot_nehmen(self):
        if self._unfertig_aktion is not None:
            self._unfertig_aktion()

    def _senker_da(self, form):
        """Hat die Werkzeugverwaltung einen Kegelsenker für alle gewählten Senkungen – ihr
        Winkel, mindestens ihr Ø?"""
        liste = sk.senkungen(form, [n for n in self.gewaehlte if sk.ist_senkung(form, n)] or [""])
        return bool(liste) and any(self._senker_passt(w, liste, form) for w in self.senken._fraeser)

    def _senker_waehlen(self, form):
        """Wählt im Block Senken den Kegelsenker, der zu den gewählten Senkungen passt – den
        kleinsten, wenn der gewählte nicht passt."""
        liste = sk.senkungen(form, [n for n in self.gewaehlte if sk.ist_senkung(form, n)] or [""])
        if not liste:
            return
        jetzt = self.senken.fraeser()
        if jetzt is not None and self._senker_passt(jetzt, liste, form):
            return
        passend = [
            (w.durchmesser, i)
            for i, w in enumerate(self.senken._fraeser)
            if self._senker_passt(w, liste, form)
        ]
        if passend:
            self.senken.wahl_fraeser.setCurrentIndex(min(passend)[1])

    def _bohrer_waehlen(self, form, gerieben=False):
        """Wählt im Block Bohren den Bohrer mit dem Durchmesser der gewählten Bohrungen – wenn
        der gewählte nicht passt; `gerieben`: den größten, der um die Reibzugabe kleiner ist."""

        def bohrt(w):  # mit den weiteren Bohrern dazu (_nebenbohrer)
            return len(self._bohrbare(form, w, gerieben)) + len(self._nebenbohrer(form, w))

        anzahl = [bohrt(w) for w in self.bohren._fraeser]
        if not anzahl or max(anzahl) == 0:
            return
        # Bohrt ein Bohrer im Magazin etwas, wetteifern nur die im Magazin (Auftrag A1: „Gibt es
        # im Magazin einen Bohrer …“) – einer nur aus der Werkzeugverwaltung kommt dann nicht
        # an die erste Stelle, nur weil er mehr Bohrungen hat.
        magazin = self.magazin()
        if magazin is not None:
            drin = [
                i
                for i, w in enumerate(self.bohren._fraeser)
                if anzahl[i] > 0 and mg.rang(w, magazin) != mg.NICHT_IM_MAGAZIN
            ]
            if drin:
                anzahl = [n if i in drin else 0 for i, n in enumerate(anzahl)]
        jetzt = self.bohren.fraeser()
        kennungen = [w.kennung for w in self.bohren._fraeser]
        if (
            jetzt is not None
            and jetzt.kennung in kennungen
            and anzahl[kennungen.index(jetzt.kennung)] == max(anzahl)
        ):
            return
        passend = [i for i, n in enumerate(anzahl) if n == max(anzahl)]
        wahl = max(passend, key=lambda i: self.bohren._fraeser[i].durchmesser)
        self.bohren.wahl_fraeser.setCurrentIndex(wahl if gerieben else passend[0])

    def _planeinsatz_waehlen(self, form):
        """Wählt im Planfräsen den Einsatz, mit dem der Fräser schneller ist (Grundsatz 0;
        P-2026-10-02-54): „Planen“ – großes ae bei kleinem ap – für eine dünne Schicht,
        „Schruppen“ mit der ganzen Schneide für tiefes Material. Je Einsatz die Zielzeit bis zu
        seinen Flächen (zielzeit.ziel), die kürzere gewinnt. Neu gewählt wird nur, wenn sich das
        ändert – sonst bleibt, was von Hand gewählt ist."""
        block = self.plan
        werkzeug = block.fraeser()
        material = self._ziel_material(form) if werkzeug is not None else None
        ebenen = hf.ebenen_oben(form, self._flaechen(block, form)) if material is not None else []
        if not ebenen:
            return
        bis = material.bis(min(e.z for e in ebenen))
        zeiten = {}
        for einsatz in block._einsaetze:
            werte = zz.werte(werkzeug, einsatz) if einsatz.art in zz.WEGNEHMEN else None
            if werte is not None and einsatz.art in (wz.PLANEN, wz.SCHRUPPEN):
                zeit = zz.ziel(bis, werkzeug.durchmesser / 2, *werte).zeit
                zeiten[einsatz.art] = min(zeit, zeiten.get(einsatz.art, math.inf))
        if len(zeiten) < 2:
            return
        tief = zeiten[wz.SCHRUPPEN] < zeiten[wz.PLANEN]
        if tief != block.s.tief:
            block.s.tief = tief
            block.einsatz_fuellen(self.werkstoff())

    def _flaechenzellen(self, form, namen):
        """{Fläche: (z, Maske)} – die ebenen Flächen nach oben unter `namen` auf dem Raster der
        Zielzeit (_ziel_material, zielzeit.zellen_der_flaeche), je Teil und Rohteil gemerkt."""
        material = self._ziel_material(form)
        if material is None:
            return None, {}
        gemerkt = getattr(self, "_zellen_gemerkt", None)
        if gemerkt is None or gemerkt[0] is not material.boden:
            gemerkt = (material.boden, {}, {})  # Boden, Zellen je Fläche, Stirn je Radius
            self._zellen_gemerkt = gemerkt
        zellen = gemerkt[1]
        fehlen = [n for n in namen if n not in zellen]
        if fehlen:
            ebenen = {e.name: e for e in hf.ebenen_oben(form, fehlen)}
            for name in fehlen:
                ebene = ebenen.get(name)
                if ebene is None:
                    zellen[name] = None
                    continue
                try:
                    flaeche = form.getElement(name)
                    zellen[name] = (ebene.z, zz.zellen_der_flaeche(material, flaeche, ebene.z))
                except Exception:  # eine Fläche, die sich nicht prüfen lässt: gilt als erreicht
                    zellen[name] = None
        return material, {n: zellen[n] for n in namen if zellen.get(n) is not None}

    def _erreicht(self, form, namen, werkzeug, spiel=0.0):
        """{Fläche: Anteil, den `werkzeug` von ihr erreicht} – für die ebenen Flächen nach oben
        unter `namen` (zielzeit.anteile_erreicht); leer ohne Ziel-Material."""
        if werkzeug is None or werkzeug.durchmesser <= 0:
            return {}
        material, zellen = self._flaechenzellen(form, list(namen))
        if material is None or not zellen:
            return {}
        radius = werkzeug.durchmesser / 2 + spiel
        stirnen = self._zellen_gemerkt[2]
        if radius not in stirnen:
            stirnen[radius] = zz.stirn(material, radius)
        return zz.anteile_erreicht(material, radius, zellen, stirn=stirnen[radius])

    def _zu_eng(self, block, form, werkzeug=None):
        """Die Flächen des Blocks, in die sein Fräser (oder `werkzeug`) nicht hineinkommt: Er
        erreicht weniger als ZU_ENG von ihnen – nur Planfräsen und Räumen."""
        if block not in (self.plan, self.raeumen) or self.job is None:
            return []
        werkzeug = werkzeug or block.fraeser()
        anteile = self._erreicht(form, self._flaechen(block, form), werkzeug)
        return [name for name, anteil in anteile.items() if anteil < ZU_ENG]

    def _unerreicht(self, block, form):
        """{Fläche: Anteil, den der Block von ihr erreicht} für die gewählten ebenen Flächen, die
        er nicht fertig macht – Planfräsen und Räumen: sein Fräser kommt nicht hinein (_zu_eng),
        oder seine Bahn (die Vorschau) überstreicht in ihrer Höhe weniger als PASST von ihr; was
        davor schon weg ist (der Materialstand), zählt als erreicht. Manuel (2026-10-16): Am
        C-Ring räumte das Räumen mit Ø 6 nur zwei Drittel der 10 mm breiten Ringnut – im Raster
        ist der Streifen für die Mitte keine zwei Zellen breit – und galt als „die schnellste“.
        „Bohrung fräsen“: die Bohrungen, in die sein Fräser nicht kommt (Bohrbahn.zu_klein) – es
        war nur schneller, weil es sie liegen ließ (Manuels Messspitzenhalter von unten: die Ø 2,5
        bekamen gar keine Operation)."""
        if block is self.bohrung:
            zu_klein = getattr(block.vorschau, "zu_klein", None) if block.vorschau else None
            return dict.fromkeys(zu_klein or (), 0.0)
        if block not in (self.plan, self.raeumen) or self.job is None:
            return {}
        werkzeug = block.fraeser()
        namen = self._flaechen(block, form)
        # Ein gewolltes Aufmaß am Boden: Die Bahn fährt um so viel höher – erreicht ist die Fläche
        # trotzdem (szenario_raeumen_schlichten: 0,5 am Boden, „Schlichten danach“ macht ihn fertig).
        werte = block.werte()
        hoeher = float(
            werte.get("aufmass_boden" if block is self.raeumen else "aufmass", 0.0) or 0.0
        )
        ergebnis = {}
        for name, anteil in self._erreicht(form, namen, werkzeug).items():
            if anteil < ZU_ENG:
                ergebnis[name] = anteil
        # Am Grund einer Nut, die gehobelt wird, fährt das Räumen um den Rest höher (boden_rest):
        # erreicht ist er trotzdem.
        reste = dict(self._hobel_reste(form)) if block is self.raeumen else {}
        vorschau = block.vorschau
        punkte = getattr(vorschau, "punkte", None) if vorschau is not None else None
        if not punkte or werkzeug is None:
            return ergebnis
        material, zellen = self._flaechenzellen(form, namen)
        if material is None:
            return ergebnis
        merk = getattr(self, "_ueberstrichen_merk", None)
        if merk is None or merk[0] is not vorschau or merk[1] is not material.boden:
            merk = (vorschau, material.boden, {})
            self._ueberstrichen_merk = merk
        for name, (z, maske) in zellen.items():
            if name in ergebnis or not maske.any():
                continue
            if name not in merk[2]:
                hoch = z + hoeher + reste.get(name, 0.0) + 0.05
                strecken = [
                    (a.x, a.y, b.x, b.y)
                    for a, b in zip(punkte, punkte[1:], strict=False)
                    if not b.eilgang and a.z <= hoch and b.z <= hoch
                ]
                ueber = zz.ueberstrichen(material, strecken, werkzeug.durchmesser / 2)
                # Ohne den Rand der Fläche: An der Wand bleibt das Aufmaß, und dort misst das
                # Raster auf eine Zelle ungenau (an der offenen Nut 16 breit sonst nur 88 %).
                kern = zz.innen(maske)
                merk[2][name] = zz.anteil_frei(material, ueber, z, kern if kern.any() else maske)
            if merk[2][name] < PASST:
                ergebnis[name] = merk[2][name]
        return ergebnis

    def _flaechenfraeser_waehlen(self, form):
        """Planfräsen und Räumen: Kommt ihr Fräser in eine gewählte ebene Fläche nicht hinein
        (_zu_eng – eine Nut, enger als er), bieten sie den größten ihrer Fräser an, der mit
        PASST_SPIEL Luft je Seite überall hinkommt (_passt_zeigen, „… übernehmen“) – genommen wird
        er erst auf Klick (Manuel, 2026-10-17; bis dahin tauschten sie selbst). Manuel
        (2026-10-16) an zwei Teilen: Ø 12 in 10 mm breiten Nuten – das Planfräsen gewann ohne ein
        Wort, der Nutgrund blieb stehen. Merkt sich je Block, was getauscht wurde
        (_getauscht) und was ganz ohne passenden Fräser bleibt."""
        self._getauscht = {}
        for block in (self.plan, self.raeumen):
            jetzt = block.fraeser()
            eng = self._zu_eng(block, form, jetzt)
            if not eng:
                continue
            passen = []
            for i, werkzeug in enumerate(block._fraeser):
                if werkzeug.durchmesser >= jetzt.durchmesser:
                    continue
                anteile = self._erreicht(form, eng, werkzeug, PASST_SPIEL)
                if anteile and min(anteile.values()) >= PASST:
                    passen.append(i)
            if not passen:
                self._getauscht[block] = (jetzt, None, eng)
                continue
            wahl = max(passen, key=lambda i: (block._fraeser[i].durchmesser, -i))
            self._getauscht[block] = (jetzt, block._fraeser[wahl], eng)  # nur angeboten
        self._bohrungsfraeser_anbieten(form)

    def _bohrungsfraeser_anbieten(self, form):
        """„Bohrung fräsen“: Kommt sein Fräser in keine der gewählten Bohrungen, bietet die Zeile
        wie bei Planfräsen und Räumen den größten seiner Fräser an, der in wenigstens eine passt
        („… übernehmen“) – die kleineren nennt seine Zeile dann für den Bohrer (Bohrbahn.zu_klein).
        Manuels Messspitzenhalter (2026-10-23): T3 Ø 12 in der Ø 8,5 und den Ø 2,5 – rot, ohne
        Weg; der T4 Ø 6 fräst die Ø 8,5."""
        block = self.bohrung  # angehakt oder nicht: Das filtern _getauscht_text und das Angebot
        jetzt = block.fraeser()
        namen = self._flaechen(block, form)
        liste = bb.bohrungen(form, namen) if namen and jetzt is not None else []
        if not liste:
            return
        werte = block.werte()
        aufmass = float(werte.get("aufmass", 0.0) or 0.0) if werte.get("schlichten") else 0.0

        def passt_in(werkzeug, bohrung):
            # Wie die Bahn (bohrung_bahn.passt): mit Platz für die Helix – sonst bot das Fenster
            # „„T3 Ø 6“ übernehmen“ am Kernloch Ø 6,8 an, und danach hieß es wieder „zu eng“.
            return bb.passt(bohrung, werkzeug.durchmesser / 2, aufmass)

        if any(passt_in(jetzt, b) for b in liste):
            return
        eng = [b.name for b in liste]
        passen = [
            i
            for i, w in enumerate(block._fraeser)
            if w.durchmesser > 0
            and w.durchmesser < jetzt.durchmesser
            and any(passt_in(w, b) for b in liste)
        ]
        if not passen:
            self._getauscht[block] = (jetzt, None, eng)
            return
        wahl = max(passen, key=lambda i: (block._fraeser[i].durchmesser, -i))
        self._getauscht[block] = (jetzt, block._fraeser[wahl], eng)  # nur angeboten

    def _passt_zeigen(self):
        """Der rote Satz zu den Fräsern, die nicht hineinkommen (_getauscht_text), und der Knopf
        „„T3 …“ übernehmen“, wenn ein kleinerer passt."""
        text = self._getauscht_text() if self.zu_aendern is None else ""
        self.passt_text.setText(text)
        self.passt_text.setVisible(bool(text))
        angebot = self._passendes_angebot()
        if angebot is not None:
            self.knopf_passt.setText(tr("ba.passt.knopf", werkzeug=_ziel_werkzeug(angebot)))
        self.knopf_passt.setVisible(angebot is not None)

    def _passendes_angebot(self):
        """Der kleinere Fräser, der passt (bei Planfräsen und Räumen derselbe: der erste) – None."""
        if self.zu_aendern is not None:
            return None
        bedeckt = self._von_aktiven_bedeckt()
        for block, (_vorher, nachher, eng) in getattr(self, "_getauscht", {}).items():
            if not block.aktiv() and eng and set(eng) <= bedeckt:
                continue
            if nachher is not None and (block.aktiv() or block.moeglich):
                return nachher
        return None

    def _raeumen_umsonst(self, form):
        """Hat das Räumen nichts zu tun, das nicht schon andere tun oder fertig ist: Jede seiner
        Flächen ist ein Grund, den die angehakte Nut fräst, oder eine Wand ohne Rohteil davor
        (wand_ohne_rohteil)? Nur, wenn sein Satz „steht nichts“ sagt."""
        if tr("ra.fehler.nichts") not in self.raeumen.hinweis.text():
            return False
        eigene = self._eigene(self.raeumen, form)
        if not eigene:
            return False
        nut = set()
        if self.nut.aktiv():
            nut = {f for f in self._eigene(self.nut, form) if nb.ist_grund(form, f)}
        return all(f in nut or self._ohne_rohteil(form, f) for f in eigene)

    def _von_aktiven_bedeckt(self):
        """Die gewählten Flächen, die angehakte Blöcke schon nehmen – leer ohne Job."""
        if self.job is None:
            return set()
        try:
            form = vr.modell(self.job).Shape
        except (AttributeError, IndexError):
            return set()
        bedeckt = set()
        for block in self.aktive_bloecke():
            try:
                bedeckt |= set(self._flaechen(block, form))
            except Exception:  # noqa: BLE001 – ein Block ohne Flächen: nichts
                continue
        return bedeckt

    def _fehlende_bohrer(self, block, flaechen):
        """[(Ø, Spitzenwinkel, Tiefe, [Flächen])] der Bohrungen unter `flaechen`, in die der
        Fräser von `block` („Bohrung fräsen“) nicht hineinkommt (wie _bohrungsfraeser_anbieten)
        und die kein Bohrer der Werkzeugverwaltung bohrt (bohren.kann: Ø, bei einer Sackbohrung
        auch die Spitze – Manuels Federhalter von unten: Ø 6,5 mit 140°); je Ø und Winkel einmal,
        die tiefste zählt. Ein ebener Grund braucht keinen Bohrer."""
        fraeser = block.fraeser()
        if fraeser is None or not flaechen or self.bibliothek is None or self.job is None:
            return []
        try:
            liste = bb.bohrungen(vr.modell(self.job).Shape, list(flaechen))
        except Exception:  # noqa: BLE001 – ohne Bohrungen nichts anzubieten
            return []
        werte = block.werte()
        aufmass = float(werte.get("aufmass", 0.0) or 0.0) if werte.get("schlichten") else 0.0
        bohrer = [
            (float(w.durchmesser), float(w.spitzenwinkel or bh.SPITZENWINKEL))
            for w in self.bibliothek.werkzeuge
            if w.art == wz.BOHRER
        ]
        fehlend = {}
        for b in liste:
            if b.radius - fraeser.durchmesser / 2 - aufmass >= -1e-3:
                continue  # die fräst er
            if not b.durch and b.spitze <= 0:
                continue  # ein ebener Grund: kein Bohrer
            if any(bh.kann(b, d, winkel) for d, winkel in bohrer):
                continue
            d = round(2.0 * b.radius, 3)
            winkel = float(bh.SPITZENWINKEL if b.durch else round(b.spitze))
            tiefe = b.z_oben - b.z_unten + bh.spitze(d, winkel)
            vorher = fehlend.get((d, winkel), (0.0, []))
            fehlend[(d, winkel)] = (max(vorher[0], tiefe), [*vorher[1], b.name])
        return [
            (d, winkel, tiefe, namen) for (d, winkel), (tiefe, namen) in sorted(fehlend.items())
        ]

    def _bohrer_angebot_unfertig(self, namen):
        """(Satz, Knopf, Aktion) unter „Nicht fertig“ – oder None: Sind unter den unfertigen
        Flächen Bohrungen, in die der Fräser von „Bohrung fräsen“ nicht kommt und die kein Bohrer
        der Werkzeugverwaltung bohrt (_fehlende_bohrer), der Knopf „Bohrer Ø … anlegen“. Unter dem
        Block „Bohrung fräsen“ stand er schon – wer über „Alles vorschlagen“ in der Übersicht
        landet, sah ihn nicht (Manuels Lagerschild: 52 Flächen „nicht fertig“, darunter 34
        Bohrungen Ø 6 bis 11, ohne Knopf)."""
        fehlend = self._fehlende_bohrer(self.bohrung, namen)
        if not fehlend:
            return None
        flaechen = [n for _d, _w, _t, liste in fehlend for n in liste]
        durchmesser = [
            f"Ø {groesse_zeigen(d, einheiten.LAENGE, 2) or '0'}"
            + ("" if abs(winkel - bh.SPITZENWINKEL) <= bh.GLEICH_WINKEL else f" {winkel:g}°")
            for d, winkel, _t, _n in fehlend
        ]
        satz = tr(
            "ba.bohrung.bohrer_fehlt",
            flaechen=", ".join(flaechen[:4]) + (" …" if len(flaechen) > 4 else ""),
        )
        knopf_text = tr("ba.bohrer_anlegen.knopf", d=", ".join(durchmesser))
        return satz, knopf_text, lambda: self._bohrer_anlegen(fehlend)

    def _bohrer_anlegen(self, fehlend):
        """„Bohrer Ø … anlegen“ unter „Bohrung fräsen“: je Durchmesser aus _fehlende_bohrer ein
        Bohrer wie fürs Vorbohren (_vorbohrer_anlegen); dann die Haken neu – „Bohren“ übernimmt
        die Bohrungen (wie „T6 nehmen“)."""
        for d, winkel, tiefe, _namen in fehlend:
            self._vorbohrer_anlegen(d, tiefe, winkel)
        if self.job is not None:
            self._haken_vorschlagen(vr.modell(self.job).Shape)
        self.vorschau_starten()

    def passenden_uebernehmen(self):
        """„„T3 …“ übernehmen“: der angebotene Fräser in Planfräsen und Räumen, wo er dort steht.
        Gibt zurück, ob sich etwas geändert hat."""
        geaendert = False
        for block, (_vorher, nachher, _eng) in list(getattr(self, "_getauscht", {}).items()):
            if nachher is not None and block.fraeser_setzen(nachher):
                geaendert = True
        if geaendert:
            self._getauscht = {}
            self.passt_text.hide()
            self.knopf_passt.hide()
            self._flaechen_zeigen()
            self.vorschau_starten()
        return geaendert

    def _getauscht_text(self):
        """Der Satz zur Ziel-Zeile, wenn ein Fräser nicht in die gewählten Flächen kam
        (_flaechenfraeser_waehlen) – Planfräsen und Räumen mit demselben Tausch in einem Satz;
        sonst ""."""
        gruppen = {}
        bedeckt = self._von_aktiven_bedeckt()
        for block, (vorher, nachher, eng) in getattr(self, "_getauscht", {}).items():
            if not block.aktiv() and not block.moeglich:
                continue
            if not block.aktiv() and eng and set(eng) <= bedeckt:
                continue  # angehakte nehmen die Flächen schon (die Ringnut: die Nut mit T4)
            schluessel = (vorher.kennung, nachher.kennung if nachher else None, tuple(eng))
            gruppen.setdefault(schluessel, (vorher, nachher, eng, []))[3].append(block.s.titel())
        saetze = []
        for vorher, nachher, eng, titel in gruppen.values():
            flaechen = ", ".join(eng[:3]) + (" …" if len(eng) > 3 else "")
            werte = {
                "werkzeug": _ziel_werkzeug(vorher),
                "flaechen": flaechen,
                "block": (
                    tr("ba.passt.und", erster=titel[0], zweiter=titel[1])
                    if len(titel) > 1
                    else titel[0]
                ),
            }
            if nachher is None:
                saetze.append(tr("ba.passt.keiner", **werte))
            else:
                saetze.append(tr("ba.passt.angebot", neu=_ziel_werkzeug(nachher), **werte))
        return " ".join(saetze)

    def _passt_angebot(self, form, angebot):
        """Kommt der erste Fräser eines Angebots der Ziel-Zeile in die Flächen des Blocks, in den
        „Übernehmen“ ihn setzt (ein Planfräser ins Planfräsen, sonst ins Räumen)?"""
        block = self.plan if angebot.werkzeug.art == wz.PLANFRAESER else self.raeumen
        if (
            block is self.raeumen
            and self.nut.aktiv()
            and (
                getattr(self, "_raeumen_bei_nut", False)
                or (self._eigene(block, form) and not self._flaechen(block, form))
            )
        ):
            # Die Nut nimmt dem Räumen alle Gründe (oder es gibt den Haken ab, weil vor den Wänden
            # kein Rohteil steht): dort hätte er nichts zu tun.
            return False
        return not self._zu_eng(block, form, angebot.werkzeug)

    def _nutfraeser_waehlen(self, form):
        """Wählt im Block Nut einen Fräser, der in die gewählten Nuten passt, wenn der gewählte es
        nicht tut – am liebsten den größten, der Bögen fährt, sonst den größten, der hineinpasst;
        und den Einsatz dazu: „Vollnut“ zuerst, wenn er sie in voller Breite fräst."""
        namen = [n for n in self.gewaehlte if nb.ist_nut(form, n)]
        liste = nb.nuten(form, namen) if namen else []
        if not liste:
            return
        block = self.nut
        aufmass = block.wert("aufmass")

        def arten(w):
            return {nb.verfahren(n, w.durchmesser / 2, aufmass) for n in liste}

        geht = {"boegen", "vollnut"}
        wahl = block.wahl_fraeser.currentIndex()
        jetzt = block.fraeser()
        if jetzt is None or not arten(jetzt) <= geht:
            boegen = [i for i, w in enumerate(block._fraeser) if arten(w) == {"boegen"}]
            passen = [i for i, w in enumerate(block._fraeser) if arten(w) <= geht]
            if boegen or passen:
                wahl = max(boegen or passen, key=lambda i: block._fraeser[i].durchmesser)
        if not 0 <= wahl < len(block._fraeser):
            return
        vollnut = "vollnut" in arten(block._fraeser[wahl])
        anders = vollnut != block.s.vollnut
        block.s.vollnut = vollnut
        if wahl != block.wahl_fraeser.currentIndex():
            block.wahl_fraeser.setCurrentIndex(wahl)  # füllt die Einsätze neu
        elif anders:
            block.einsatz_fuellen(self.werkstoff())

    def _von_raeumen_geraeumt(self, form):
        """Räumt das Räumen die Böden aller gewählten Bohrungen (Sackbohrungen, deren Wände
        gewählt sind – rb.taschenboeden)? Dann ist dort Räumen und danach die Kontur mit dem
        Aufmaß die Folge (Spezifikation Abschnitt 11), und „Bohrung fräsen“ tritt nicht an –
        es würde die ganze Bohrung fräsen, die Kontur nur das Aufmaß (auf Manuels Platte:
        „Bohrung fräsen wäre 1741 % langsamer“)."""
        if not self.raeumen.aktiv():
            return False
        bohrungen = self.bohrung.s.flaechen_fuer(form, self.gewaehlte)
        if not bohrungen:
            return False
        geraeumt = set(self._flaechen(self.raeumen, form))
        for name in bohrungen:
            boeden = rb.taschenboeden(form, [name])
            if not boeden or not set(boeden) <= geraeumt:
                return False
        return True

    def _gleiche_flaechen(self, block, form, andere=None):
        """Löst `andere` – ohne: einer der Gegner des Blocks (_gegner) – dieselbe Aufgabe, genau
        dieselben Flächen?"""
        eigene = set(self._eigene(block, form))
        gegner = [andere] if andere is not None else self._gegner(block)
        return any(set(self._eigene(g, form)) == eigene for g in gegner)

    def _nur_boeden(self, form):
        """Die Taschenböden, die nur das Räumen kann – wenn außer ihnen auch ebene Flächen
        gewählt sind, die das Planfräsen könnte; sonst None."""
        if self.zu_aendern is not None or not self.plan.moeglich or not self.raeumen.moeglich:
            return None
        flach = self.plan.s.flaechen_fuer(form, self.gewaehlte)
        alle = self.raeumen.s.flaechen_fuer(form, self.gewaehlte)
        if not flach or not set(flach) < set(alle):
            return None
        # Die Gründe, die die angehakte Nut fräst, nicht: An Manuels Klemmung waren alle drei
        # Taschen Nuten – das Räumen rechnete sie trotzdem vor („3 Lagen, etwa 6 min“) und legte
        # dann eine leere Operation an („Hier ist nichts mehr zu tun“).
        nut = set()
        if self.nut.aktiv():
            nut = {f for f in self._eigene(self.nut, form) if nb.ist_grund(form, f)}
        boeden = [f for f in alle if f not in flach and f not in nut]
        return boeden or None

    def _folge(self, form, boeden):
        """Ebene Flächen und Taschenböden gewählt: Entweder räumt das Räumen alles, oder das
        Planfräsen fräst die ebenen Flächen und das Räumen nur die Böden – die schnellere Folge
        bekommt die Haken (Grundsatz 0), solange niemand sie von Hand gesetzt hat. Sind beide
        angehakt, räumt das Räumen nur die Böden: keine Fläche zweimal."""
        for schritt in self._folge_schritte(form, boeden):
            _abwarten(schritt)

    def _folge_schritte(self, form, boeden):
        """_folge als Schritte (ein Generator): nach jeder der bis zu drei Vorschauen ein `yield` –
        im Takt (_vorschau_im_takt) wäre die Folge am Stück einer der längsten Schritte."""
        plan, raeumen = self.plan, self.raeumen
        flaechen = raeumen.s.flaechen_fuer(form, self.gewaehlte)

        def mit_stand(eigene, mit=()):  # der Materialstand vor dem Räumen dieser Flächen
            stand = self._materialstand(raeumen, form, eigene, mit)
            return dict(self._zusatz(raeumen, form) or {}, materialstand=stand)

        if not plan.aktiv() and (plan.von_hand or not plan.moeglich):
            yield from raeumen.vorschau_schritte(self.job, flaechen, mit_stand(flaechen))
            return
        if plan.vorschau is None:
            eben = plan.s.flaechen_fuer(form, self.gewaehlte)
            yield from plan.vorschau_schritte(
                self.job, eben, {"materialstand": self._materialstand(plan, form, eben)}
            )
            yield
        yield from raeumen.vorschau_schritte(self.job, flaechen, mit_stand(flaechen))
        # Mit „schon weg“: Sonst behielte das Räumen den Merker des zweiten Laufs – am C-Ring
        # („Alles aus dieser Aufspannung“, W-034) ging der mit dem Ø 12 nicht in die Ringnut, und
        # _schon_weg_abhaken nahm dem Räumen über alles den Haken.
        alles = (raeumen.vorschau, raeumen.zeit, raeumen.ergebnis_basis, raeumen.hinweis.text())
        alles_weg = raeumen.schon_weg
        yield
        # Nur die Böden: Das Planfräsen fräst davor die ebenen Flächen – es gehört dazu.
        yield from raeumen.vorschau_schritte(self.job, boeden, mit_stand(boeden, (plan,)))
        nur = (raeumen.vorschau, raeumen.zeit, raeumen.ergebnis_basis, raeumen.hinweis.text())
        nur_weg = raeumen.schon_weg
        if nur[0] is None and alles[0] is not None:
            # Die Böden allein gehen nicht (der Fräser passt nicht in die Tasche – am Testteil T1
            # in der dreieckigen): keine Folge, das Räumen nimmt alles wie ohne sie. Sonst stand
            # das Räumen angehakt ohne Bahn da, und der Assistent wartete auf sie.
            if not plan.von_hand:
                self._fuellt = True
                try:
                    plan.haken.setChecked(False)
                    plan.zustand_zeigen()
                finally:
                    self._fuellt = False
            raeumen.vorschau, raeumen.zeit, raeumen.ergebnis_basis, hinweis = alles
            raeumen.schon_weg = alles_weg
            raeumen.ergebnis.setText(raeumen.ergebnis_basis)
            raeumen.material.setText(_material_text(raeumen.vorschau))
            raeumen.hinweis.setText(hinweis)
            return
        zeiten = (plan.zeit, alles[1], nur[1])
        # Bringt das Planfräsen ein eigenes Werkzeug, zählt sein Wechsel zur Folge (W-040).
        gleich = getattr(plan.fraeser(), "kennung", None) == getattr(
            raeumen.fraeser(), "kennung", None
        )
        wechsel = 0.0 if gleich else self._wechsel_dazu(plan, (plan, raeumen))
        if not (plan.von_hand or raeumen.von_hand) and all(z and z > 0 for z in zeiten):
            folge_schneller = plan.zeit + nur[1] + wechsel < alles[1]
            self._fuellt = True
            try:
                plan.haken.setChecked(folge_schneller)
                raeumen.haken.setChecked(True)
                plan.zustand_zeigen()
                raeumen.zustand_zeigen()
            finally:
                self._fuellt = False
        if plan.aktiv():
            self._raeumen_boeden = list(boeden)
            raeumen.vorschau, raeumen.zeit, raeumen.ergebnis_basis, hinweis = nur
            raeumen.schon_weg = nur_weg
        else:
            raeumen.vorschau, raeumen.zeit, raeumen.ergebnis_basis, hinweis = alles
            raeumen.schon_weg = alles_weg
        raeumen.ergebnis.setText(raeumen.ergebnis_basis)
        raeumen.material.setText(_material_text(raeumen.vorschau))
        raeumen.hinweis.setText(hinweis)
        if not all(z and z > 0 for z in zeiten):
            return
        folge, ganz = plan.zeit + nur[1] + wechsel, alles[1]
        prozent = int(round((max(folge, ganz) / min(folge, ganz) - 1.0) * 100.0))
        mal = _mal_so_lang(prozent)
        basis = plan.ergebnis_basis
        if plan.aktiv():
            plan.ergebnis.setText(
                tr("ba.wettbewerb.folge.mal", text=basis, mal=mal)
                if mal
                else tr("ba.wettbewerb.folge", text=basis, prozent=prozent)
            )
            raeumen.ergebnis.setText(tr("ba.wettbewerb.nur_boeden", text=nur[2]))
        else:
            plan.ergebnis.setText(
                tr("ba.wettbewerb.folge_langsamer.mal", text=basis, mal=mal)
                if mal
                else tr("ba.wettbewerb.folge_langsamer", text=basis, prozent=prozent)
            )
            raeumen.ergebnis.setText(
                tr("ba.wettbewerb.alles.mal", text=alles[2], mal=mal)
                if mal
                else tr("ba.wettbewerb.alles", text=alles[2], prozent=prozent)
            )

    def _gruppen(self):
        """Die Strategien, die dieselbe Aufgabe lösen: Planfräsen, Räumen und Nut auf ebenen
        Flächen (dem Grund einer Nut); Bohren, Bohrung fräsen, Kontur, Nut und Räumen an Wänden
        (Räumen an solchen, die durch das Teil gehen: bis durch). Nut und Räumen stehen in beiden
        – sie treten dort an, wo ihre Flächen dieselben sind."""
        return (
            (self.plan, self.raeumen, self.nut),
            (self.bohren, self.bohrung, self.kontur, self.nut, self.raeumen),
            (self.schlichten3d, self.flanke),
        )

    def _gegner(self, block):
        """Die Strategien, die dieselbe Aufgabe lösen wie `block` – aus allen seinen Gruppen."""
        gegner = []
        for gruppe in self._gruppen():
            if block in gruppe:
                gegner.extend(b for b in gruppe if b is not block and b not in gegner)
        return gegner

    def _im_wettbewerb(self, block):
        """Rechnet der Block mit, obwohl er nicht angehakt ist – weil sein Gegner auf denselben
        Flächen angehakt ist und niemand seinen Haken von Hand genommen hat (Grundsatz 0: die
        Zeit entscheidet)?"""
        if self.zu_aendern is not None or not block.moeglich or block.von_hand:
            return False
        gegner = [g for g in self._gegner(block) if g.aktiv()]
        if not gegner:
            return False
        form = vr.modell(self.job).Shape
        if block is self.raeumen and self._nur_boeden(form) is not None:
            return True  # die Folge mit den Taschenböden (_folge)
        if block is self.bohrung and self._von_raeumen_geraeumt(form):
            return False
        return any(self._gleiche_flaechen(block, form, g) for g in gegner)

    def _wettbewerb(self, form, nur_bohrung=False):
        """Je Gruppe (_gruppen: Planfräsen gegen Räumen; Bohren, Bohrung fräsen und Kontur) auf
        denselben Flächen: die schnellste bekommt den Haken, jede Zeile sagt, um wie viel –
        solange niemand einen Haken der Gruppe von Hand gesetzt hat. `nur_bohrung`: die erste
        Gruppe rechnet die Folge (_folge)."""
        if self.zu_aendern is not None:
            return
        for gruppe in self._gruppen():
            if nur_bohrung and self.plan in gruppe:
                continue
            self._wettbewerb_gruppe(form, gruppe)

    def _wettbewerb_flaechen(self, block, form):
        """Die Flächen, um die der Block antritt: seine eigenen – beim Räumen ohne die Gründe, die
        die angehakte Nut fräst (die räumt es nicht; Manuels Klemmung: sonst traten Planfräsen
        und Räumen auf denselben ebenen Flächen nicht gegeneinander an, beide blieben angehakt,
        und das Räumen legte eine leere Operation an)."""
        eigene = self._eigene(block, form)
        if block is not self.raeumen or not self.nut.aktiv():
            return eigene
        if self._gleiche_flaechen(block, form, self.nut):
            return eigene
        nut = {f for f in self._eigene(self.nut, form) if nb.ist_grund(form, f)}
        return [f for f in eigene if f not in nut] or eigene

    def _wettbewerb_gruppe(self, form, gruppe):
        """Die schnellste der Gruppe bekommt den Haken; wer nicht geht (rot), verliert ihn, wenn
        eine andere auf denselben Flächen geht – sonst ginge „Anlegen“ nicht (ein Ø 12 passt
        nicht in die Bohrung Ø 8,5, die der Bohrer bohrt)."""
        mit = [b for b in gruppe if b.zeit is not None and b.zeit > 0 and b.moeglich]
        if not mit:
            return
        teile = {}
        for b in gruppe:
            eigene = frozenset(self._wettbewerb_flaechen(b, form))
            if eigene:
                teile.setdefault(eigene, []).append(b)
        if len(teile) > 1:
            # Verschiedene Flächen (ein Flansch: der Bohrer die kleinen Bohrungen, der Fräser
            # alle; ein Deckel: die Kontur auch die Wände der Tasche) – je gleiche Flächen ein
            # eigener Wettbewerb; wer allein steht, bleibt; wer dort rot ist, verliert den Haken.
            for teil in teile.values():
                if len(teil) > 1:
                    self._wettbewerb_gruppe(form, teil)
            return
        # Auf dem Grund einer Nut schnitten Planfräsen und Räumen zuerst in voller Breite – mehr
        # als ae, nur scheinbar schneller (an der offenen Nut 0,19 statt 0,85 min, mit Eilgang
        # ins Material). Kann die Nut sie fräsen, treten sie nicht an (P-2026-10-01-47).
        # Hält das Räumen die Last auch in der Nut („adaptiv“ in einer breiten, seit 0.126.0),
        # tritt es an wie jede andere, die Zeit entscheidet.
        voll = []
        if self.nut in mit and self._nur_nutgruende(form):
            bahn = self.raeumen.vorschau
            haelt = getattr(bahn, "variante", "") in ("adaptiv", rb.STICHE) and getattr(
                bahn, "haelt", False
            )
            voll = [b for b in mit if b is self.plan or (b is self.raeumen and not haelt)]
            for b in voll:
                b.ergebnis.setText(tr("ba.wettbewerb.vollschnitt", text=b.ergebnis_basis))
            mit = [b for b in mit if b not in voll]
        # Schließen die Wände eine offene Tasche ein (die Kehlnut auf der Seite liegend), fährt die
        # Kontur sie in Ringen von innen her: der erste schneidet in voller Breite (Rinne R 10,
        # Ø 12: 17 mm voll bei 20 mm Tiefe, 36 % Luft, 57 mm doppelt), und die Gegenprüfung
        # (2026-11-28) fand 0,6 mm im Freivorschub durch 20 mm Material – nur scheinbar schneller.
        # Das Räumen schneidet dort auch voll (72 mm), aber mit dem Vorschub für den Vollschnitt
        # und ohne Luft und Doppeltes; es tritt allein an. Der Satz sagt nur, was die Kontur tun müsste.
        if (
            self.kontur in mit
            and self.raeumen in mit
            and _offene_tasche(form, self._wahl(self.kontur))
        ):
            self.kontur.ergebnis.setText(
                tr("ba.wettbewerb.kontur_tasche", text=self.kontur.ergebnis_basis)
            )
            voll.append(self.kontur)
            mit = [b for b in mit if b is not self.kontur]
        # Wer die Flächen nicht erreicht (_unerreicht: der Fräser passt nicht hinein, die Bahn
        # überstreicht sie nicht), ist nur scheinbar schneller – er tritt nicht an, wenn ein
        # anderer sie erreicht (Manuel, 2026-10-16, C-Ring: Räumen „die schnellste“ mit einem
        # Drittel der Ringnut).
        luecke = {b: self._unerreicht(b, form) for b in mit}
        if any(luecke.values()) and not all(luecke.values()):
            for b in [b for b in mit if luecke[b]]:
                name, anteil = min(luecke[b].items(), key=lambda e: e[1])
                b.ergebnis.setText(
                    tr(
                        "ba.wettbewerb.erreicht_nicht",
                        text=b.ergebnis_basis,
                        flaeche=name,
                        anteil=int(round(100.0 * anteil)),
                    )
                )
                voll.append(b)
            mit = [b for b in mit if not luecke[b]]
        zusatz = 0.0
        if self.raeumen in mit and self.kontur in mit and self.kontur.werte().get("schlichten"):
            zusatz = self._schlichtzug_zeit(form)
        zusatz_nut = 0.0
        if self.nut in mit and self.kontur in mit and self.kontur.werte().get("schlichten"):
            # Die Nut lässt das Aufmaß stehen, „Schlichten danach“ macht die Wand (P-2026-10-17-41)
            # – gegen die Kontur, die gleich schlichtet, zählt seine Zeit dazu.
            block = self.schlichten_danach
            if block.aktiv() and block.vorschau is not None and self._nut_laesst_aufmass():
                # Neben dem Räumen teilt die Nut sich den Block mit ihm: grob seine ganze Zeit.
                zusatz_nut = block.zeit
        zeit = {
            b: b.zeit
            + (zusatz if b is self.raeumen else zusatz_nut if b is self.nut else 0.0)
            + self._wechsel_dazu(b, gruppe)
            for b in mit
        }
        mit.sort(key=lambda b: zeit[b])
        rot = [
            b
            for b in gruppe
            if b not in mit
            and b.aktiv()
            and b.hinweis.text()
            and self._gleiche_flaechen(mit[0], form, b)
        ]
        if len(mit) < 2:
            if rot or voll:  # allein in dieser Gruppe – entschieden wird, wo sie Gegner hat
                self._haken_setzen(gruppe, mit[0], rot + voll)
            return
        schnellste, zweite = mit[0], mit[1]

        def prozent(block):
            return int(round((zeit[block] / zeit[schnellste] - 1.0) * 100.0))

        # Unter 1 % nicht „0 % langsamer“, sondern „weniger als 1 %“ – den Haken hat trotzdem die
        # schnellere (P-2026-10-02-53: die Nut in Bögen und die Kontur liegen oft gleichauf).
        basis, andere = schnellste.ergebnis_basis, zweite.s.titel()
        if prozent(zweite) < 1:
            text = tr("ba.wettbewerb.schnellste_knapp", text=basis, andere=andere)
        elif _mal_so_lang(prozent(zweite)):
            mal = _mal_so_lang(prozent(zweite))
            text = tr("ba.wettbewerb.schnellste.mal", text=basis, andere=andere, mal=mal)
        else:
            text = tr(
                "ba.wettbewerb.schnellste", text=basis, andere=andere, prozent=prozent(zweite)
            )
        schnellste.ergebnis.setText(text)
        for langsamer in mit[1:]:
            basis, andere = langsamer.ergebnis_basis, schnellste.s.titel()
            if prozent(langsamer) < 1:
                text = tr("ba.wettbewerb.langsamer_knapp", text=basis, andere=andere)
            elif _mal_so_lang(prozent(langsamer)):
                mal = _mal_so_lang(prozent(langsamer))
                text = tr("ba.wettbewerb.langsamer.mal", text=basis, andere=andere, mal=mal)
            else:
                text = tr(
                    "ba.wettbewerb.langsamer", text=basis, andere=andere, prozent=prozent(langsamer)
                )
            langsamer.ergebnis.setText(text)
        self._haken_setzen(gruppe, schnellste, mit[1:] + rot + voll)

    def _nur_nutgruende(self, form):
        """Sind die Flächen der Nut in dieser Wahl nur Gründe von Nuten (keine Wand)?"""
        flaechen = self.nut.s.flaechen_fuer(form, self.gewaehlte)
        return bool(flaechen) and all(
            nb.ist_grund(form, n) and nb.ist_nut(form, n) for n in flaechen
        )

    def _haken_setzen(self, gruppe, schnellste, andere):
        """Der Haken bei `schnellste`, nicht bei `andere` – solange niemand einen Haken der
        Gruppe von Hand gesetzt hat."""
        if any(b.von_hand for b in gruppe):
            return
        self._fuellt = True
        try:
            for b in [schnellste, *andere]:
                b.haken.setChecked(b is schnellste)
                b.zustand_zeigen()
        finally:
            self._fuellt = False

    def _auffrischen(self):
        self._knoepfe_beschriften()

    # --- Anlegen und Ändern -----------------------------------------------------------------

    def _genau_abholen(self, bloecke):
        """Was die Nebenrechner für die angehakten Räumen-Blöcke schon genau gerechnet haben
        (_Block._genau_starten): Rechnen sie noch, wartet es (das Fenster zeichnet dabei neu) –
        so lange rechnete „Anlegen“ es sonst selbst; die Ergebnisse des Adaptiv-Kerns kommen in
        dessen Merker (raeumen_bahn.adaptiv_merken), das Räumen trifft sie. Alle: Welcher passt,
        weiß erst die Operation (am Testteil rechnete die Folge danach noch Planfräsen und Räumen
        der Böden – angelegt wurde das Räumen über alles, der erste)."""
        from . import nebenrechner as nr

        auftraege = [a for b in bloecke for a in getattr(b, "genau", []) if not a.abgebrochen]
        if not auftraege:
            return
        offen = [a for a in auftraege if not a.erledigt]
        if offen:
            with contextlib.suppress(nr.Fehler):
                nr.pool().warten(offen, zwischendurch=nr.ereignisse_ohne_eingaben)
        for auftrag in auftraege:
            if auftrag.fertig and auftrag.fehler is None and not auftrag.abgebrochen:
                if isinstance(auftrag.ergebnis, hsb.Bahn):  # unter dem Rand (_genau_unter_dem_rand)
                    hsb.geplant_merken(auftrag.ergebnis)
                elif isinstance(auftrag.ergebnis, dict):
                    rb.adaptiv_merken(auftrag.ergebnis)

    def _genau_beenden(self):
        """Beim Schließen: Was an genauen Bahnen (_Block._genau_starten) noch wartet, fällt weg;
        was schon rechnet, rechnet zu Ende (abbrechen beendete seinen Arbeiter)."""
        from . import nebenrechner as nr

        for block in getattr(self, "bloecke", []):
            for auftrag in getattr(block, "genau", []):
                if not auftrag.erledigt and getattr(auftrag, "arbeiter", None) is None:
                    with contextlib.suppress(Exception):
                        nr.pool().abbrechen(auftrag)
            block.genau = []

    def _nur_diese_anlegen(self, aktive):
        """Welche der angehakten Blöcke „Anlegen“ wirklich anlegt – hier alle; die Beta
        (gui_bearbeitung_beta) nur die der Schritte, die man gesehen hat."""
        return aktive

    def _anlegen(self):
        """Werkzeug-Controller und die angehakten Operationen in den Job – ein eigener Schritt
        Rückgängig, in einem Befehl (_im_befehl). Geht es nicht, steht der Grund rot im
        Fenster: False."""
        self._genau_abholen(self.aktive_bloecke())
        form = vr.modell(self.job).Shape
        aktive = self._nur_diese_anlegen(self._in_anlege_reihe(self.aktive_bloecke(), form))
        if self.raeumen in aktive and not self._flaechen(self.raeumen, form):
            # Alle seine Flächen nimmt schon ein anderer (die Gründe der Nut) – ohne Fläche
            # räumte die Operation das ganze Teil.
            aktive.remove(self.raeumen)

        folge = []  # die weiteren Operationen eines Blocks (Schlichten danach: Boden und Wände)

        def anlegen():
            self.doc.openTransaction(tr("ba.transaktion.anlegen"))
            ops = []
            try:
                ue.uebergeben(self.bibliothek)
                if not self._job_dazu:  # im vorhandenen Job bleibt, was dort steht
                    fremde = js.unbenutzte_fremde_controller(self.job, self.bibliothek)
                    js.controller_weg(self.doc, fremde)
                tc_davor = None
                # Der Fräser an den Wänden der Dichtnut (_hobeln_wand_unten) und sein Eintauchwinkel
                tc_wand = winkel_wand = None
                # Derselbe Fräser mit demselben Einsatz: ein Controller (am C-Ring legten Räumen T3
                # und Nut T3 je einen „T3 VHM 6 – Schruppen“ an).
                controller = {}

                def controller_fuer(werkzeug, einsatz, kuehlung=""):
                    schluessel = (
                        getattr(werkzeug, "kennung", None),
                        getattr(werkzeug, "magazin_nummer", None),  # sein Platz (je_platz)
                        repr(einsatz),
                        self.werkstoff(),
                        kuehlung,  # eine andere Kühlart: ein eigener Controller
                    )
                    tc = controller.get(schluessel)
                    if tc is None:
                        tc = js.controller_ohne_transaktion(
                            self.doc, self.job, werkzeug, einsatz, self.werkstoff()
                        )
                        if kuehlung:
                            kl.setze([tc], kuehlung)
                        if schluessel[0] is not None:
                            controller[schluessel] = tc
                    return tc

                for block in aktive:
                    tc = controller_fuer(block.fraeser(), block.einsatz(), block.kuehlung())
                    flaechen = self._flaechen(block, form)
                    werte = dict(block.werte(), **(self._zusatz(block, form) or {}))
                    werte["eintauchwinkel"] = _eintauchwinkel(block.fraeser())
                    if block is self.hobeln and block.vorschau is not None:
                        # Nur die Gründe, die die Vorschau hobelt: Bekäme die Operation auch die,
                        # die nicht gehen, hätte sie ganz ohne Bahn – und das Räumen ließ an der,
                        # die geht, den Rest stehen (Zweifler 14.11.).
                        flaechen = list(getattr(block.vorschau, "namen", ()) or ())
                    if block is self.schlichten_danach:
                        neue = self._schlichten_danach_anlegen(tc, tc_davor or tc, werte)
                        ops.append(neue[0])
                        folge.extend(neue[1:])
                    elif block is self.bohrung:
                        neue_op, weitere = self._bohrung_anlegen(
                            tc, werte, flaechen, controller_fuer
                        )
                        au.setze(neue_op, werte.get("aufloesung", 0.0))
                        ops.append(neue_op)
                        folge.extend(weitere)
                    else:
                        if block in (self.raeumen, self.nut) or block.s.kennung == "tauchfraesen":
                            folge.extend(self._vorbohren_anlegen(block, werte))
                        neue_op = block.s.lege_an(self.job, tc, werte, flaechen)
                        au.setze(neue_op, werte.get("aufloesung", 0.0))
                        ops.append(neue_op)
                        if block is self.bohren:
                            folge.extend(self._nebenbohrer_anlegen(werte))
                        if block is self.hobeln and tc_wand is not None and werte.get("vorfraesen"):
                            self.doc.recompute()
                            folge.extend(
                                self._hobeln_wand_unten(tc_wand, werte, flaechen, winkel_wand)
                            )
                    if block is self.schlichten_danach or (
                        block in (self.raeumen, self.restraeumen)
                        and not self.schlichten_danach.aktiv()
                    ):
                        tc_wand, winkel_wand = tc, werte["eintauchwinkel"]
                    tc_davor = tc
                    uhren.atmen()
                    # Gleich rechnen: Die nächste rechnet mit dem Material, das diese lässt
                    # (Materialstand, W-012) – FreeCAD rechnete sie sonst in beliebiger Folge.
                    self.doc.recompute()
                self.doc.recompute()
                # Was nach dem Rechnen nichts fräst – ein 3D-Schruppen, dem das genaue Räumen
                # keinen Rest ließ (W-038) –, kommt nicht in den Job: Unnötiges weg.
                for liste in (ops, folge):
                    for k, op in enumerate(liste):
                        if op is not None and pp.ohne_arbeit(op):
                            weg.append(op.Label)
                            self.doc.removeObject(op.Name)
                            liste[k] = None
                folge[:] = [op for op in folge if op is not None]
            except Exception:
                self.doc.abortTransaction()
                raise
            self.doc.commitTransaction()
            return ops

        weg = []  # die Operationen, die nichts fräsen – wieder entfernt
        try:
            self.operationen = _im_befehl(anlegen)
        except Exception as fehler:  # CAM meldet vieles nur als Ausnahme
            FreeCAD.Console.PrintError(f"Bearbeitung: {fehler}\n{traceback.format_exc()}")
            self.operationen = []
            self.operation = None
            self.hinweis.setText(tr("ba.fehler.anlegen", fehler=str(fehler)))
            self._knoepfe_beschriften()
            return False
        for block, op in zip(aktive, self.operationen, strict=False):
            block.operation = op
        self.operationen = [op for op in self.operationen if op is not None]
        self.operation = self.operationen[0] if self.operationen else None
        self.operationen += folge
        if weg:
            FreeCAD.Console.PrintMessage(tr("ba.leer_weg", namen=", ".join(weg)) + "\n")
        return True

    def _bohrung_anlegen(self, tc, werte, flaechen, controller_fuer):
        """„Bohrung fräsen“: bei „Passung“ erst das Vorbohren (je Bohrer FreeCADs Bohren), dann je
        Teil (_bohrteile) eine Operation mit seinem Fräser, in dieser Reihenfolge – jede rechnet
        mit dem Material, das die davor lassen (der Ø 11 unter der Senkung Ø 18 erst nach ihr).
        In der Transaktion von _anlegen; gibt (die Operation des Blocks, [die weiteren]) zurück."""
        block = self.bohrung
        weitere = []
        vorbohren = getattr(block.vorschau, "vorbohren_passung", None)
        if vorbohren is None:
            vorbohren = [(g["werkzeug"], g["stellen"]) for g in werte.get("passung_vorbohren", [])]
        for bohrer, stellen in vorbohren:
            einsaetze = self.bohren._passende_einsaetze(bohrer, self.werkstoff())
            tc_bohrer = controller_fuer(bohrer, einsaetze[0] if einsaetze else None)
            weitere += bh.an_stellen_anlegen(
                self.job,
                tc_bohrer,
                stellen,
                tr("ba.bohrung.vorbohren.name", werkzeug=f"T{tc_bohrer.ToolNumber}"),
            )
        if weitere:
            self.doc.recompute()  # die Bohrung rechnet mit den Vorlöchern (Materialstand)
        teile = werte.get("bohrteile") or [{"werkzeug": None, "flaechen": list(flaechen)}]
        haupt = None
        for teil in teile:
            werkzeug = teil["werkzeug"]
            if werkzeug is None:
                op = block.s.lege_an(self.job, tc, werte, teil["flaechen"])
                haupt = op
            else:
                eigene = dict(
                    werte,
                    zustellung=teil["zustellung"],
                    zeilenabstand=teil["zeilenabstand"],
                    eintauchwinkel=_eintauchwinkel(werkzeug),
                )
                tc_teil = controller_fuer(werkzeug, teil["einsatz"])
                op = block.s.lege_an(self.job, tc_teil, eigene, teil["flaechen"])
                weitere.append(op)
            if len(teile) > 1:
                self.doc.recompute()  # der nächste Teil rechnet mit dem Material, das er lässt
        if haupt is None:  # kann nicht sein (_bohrteile hat immer den Teil des Blocks)
            haupt = weitere.pop(0)
        return haupt, weitere

    def _nebenbohrer_anlegen(self, werte):
        """Nach „Bohren“ die Bohrungen der weiteren Bohrer (_nebenbohrer): je Bohrer FreeCADs
        Bohren mit eigenem Controller. In der Transaktion von _anlegen; gibt die neuen
        Operationen zurück."""
        ops = []
        for gruppe in werte.get("nebenbohrer") or []:
            werkzeug = gruppe["werkzeug"]
            einsaetze = self.bohren._passende_einsaetze(werkzeug, self.werkstoff())
            tc = js.controller_ohne_transaktion(
                self.doc, self.job, werkzeug, einsaetze[0] if einsaetze else None, self.werkstoff()
            )
            ops.append(bh.lege_an(self.job, tc, gruppe["flaechen"], werte["hub"]))
        return ops

    def _vorbohren_anlegen(self, block, werte):
        """Vor dem Räumen oder der Nut das Vorbohren: FreeCADs Bohren an den Stellen, an denen ihre
        Vorschau ins Volle eintauchte (raeumen.Vorbohren.je_loch) – je Bohrer eine Operation (die
        Nuten verschieden breit: verschiedene Bohrer). Danach rechnen sie mit den Löchern
        (Materialstand) und tauchen dort senkrecht ein. In der Transaktion von _anlegen; gibt die
        neuen Operationen zurück."""
        vorbohren = getattr(block.vorschau, "vorbohren", None)
        if not werte.get("vorbohren") or vorbohren is None:
            return []
        vorgabe = (werte.get("vorbohrer") or {}).get("kennung", "")
        je_bohrer = {}
        for x, y, z, _d, kennung in vorbohren.je_loch():
            je_bohrer.setdefault(kennung or vorgabe, []).append((x, y, z))
        ops = []
        for kennung, stellen in je_bohrer.items():
            werkzeug = next((w for w in self.bibliothek.werkzeuge if w.kennung == kennung), None)
            if werkzeug is None:
                continue
            einsaetze = self.bohren._passende_einsaetze(werkzeug, self.werkstoff())
            tc = js.controller_ohne_transaktion(
                self.doc, self.job, werkzeug, einsaetze[0] if einsaetze else None, self.werkstoff()
            )
            ops += bh.an_stellen_anlegen(
                self.job, tc, stellen, tr("ba.raeumen.vorbohren.name", werkzeug=f"T{tc.ToolNumber}")
            )
        if ops:
            self.doc.recompute()  # das Räumen und die Nut rechnen mit den Löchern
        return ops

    def _vorbohrer_liste(self, fraeser):
        """Die Bohrer fürs Vorbohren der Nut – [{kennung, durchmesser, spitzenwinkel,
        schneidenlaenge, vorschub}]: im Magazin der Maschine (ohne Magazin aus der
        Werkzeugverwaltung), mit Schnittwerten, Ø zwischen dem Fräser und doppelt so groß; welcher
        in welche Nut passt, sagt ihre Vorschau (nut.vorschau)."""
        if fraeser is None or self.bibliothek is None or fraeser.durchmesser <= 0:
            return []
        d = float(fraeser.durchmesser)
        magazin = self.magazin()
        liste = []
        for w in self.bibliothek.werkzeuge:
            if w.art != wz.BOHRER or not d - 1e-6 <= w.durchmesser <= 2.0 * d:
                continue
            if magazin is not None and mg.rang(w, magazin) == mg.NICHT_IM_MAGAZIN:
                continue
            einsaetze = self.bohren._passende_einsaetze(w, self.werkstoff())
            if einsaetze:
                liste.append(
                    {
                        "kennung": w.kennung,
                        "durchmesser": float(w.durchmesser),
                        "spitzenwinkel": float(w.spitzenwinkel or wz.SPITZENWINKEL_BOHRER),
                        "schneidenlaenge": float(w.schneidenlaenge or 0.0),
                        "vorschub": float(js.werte(w, einsaetze[0])[1]),
                    }
                )
        return sorted(liste, key=lambda b: b["durchmesser"])

    def _vorbohrer_anlegen(self, durchmesser, tiefe, winkel=None):
        """„Bohrer Ø … anlegen und vorbohren“: ein Bohrer (HSS, 118°, Schneide mindestens 8 × D und
        5 mm mehr als `tiefe`) mit Richtwerten in die Werkzeugverwaltung – steht eine Maschine mit
        Magazin da, auch ins Magazin –, gespeichert; der Assistent liest es neu, das Vorbohren
        geht."""
        if self.bibliothek is None:
            return
        # Eine andere Spitze als 118° (`winkel`, eine Sackbohrung): ab 130° ein VHM-Bohrer – 140°
        # ist ihre übliche Spitze.
        winkel = float(winkel or wz.SPITZENWINKEL_BOHRER)
        name = tr("ba.raeumen.vorbohren.bohrer_name", d=f"{durchmesser:g}")
        if abs(winkel - wz.SPITZENWINKEL_BOHRER) > bh.GLEICH_WINKEL:
            name = f"{name} {winkel:g}°"
        bohrer = wz.Werkzeug(
            nummer=self.bibliothek.naechste_nummer(),
            name=name,
            art=wz.BOHRER,
            durchmesser=float(durchmesser),
            schneiden=2,
            schneidenlaenge=float(math.ceil(max(8.0 * durchmesser, tiefe + 5.0))),
            spitzenwinkel=winkel,
            schneidstoff=wz.VHM if winkel >= 130.0 else wz.HSS,
        )
        self._werkzeug_anlegen(bohrer)

    def _werkzeug_anlegen(self, werkzeug):
        """Ein Werkzeug, das ein Knopf anbietet, mit Richtwerten in die Werkzeugverwaltung – steht
        eine Maschine mit Magazin da, auch ins Magazin –, gespeichert; der Assistent liest es
        neu."""
        from . import werkzeugkiste as wk

        wk.richtwerte_eintragen(werkzeug)
        self.bibliothek.werkzeuge.append(werkzeug)
        magazin = self.magazin()
        if magazin is not None:
            mg.uebernehmen(self.bibliothek, magazin, werkzeug, self.job)  # speichert
        else:
            self.bibliothek.speichern()
        self._werkzeuge_gespeichert()

    def _messmerkmal(self, aufmass, waende=None):
        """Das Messmerkmal der gewählten Flächen (messen.merkmal) nach einem Gang mit `aufmass` –
        ergeben sie keins, das der Wände `waende` (eine Nut); None, wenn auch die keins ergeben
        (dann hält der Messstopp wie bisher)."""
        from . import messen

        form = vr.modell(self.job).Shape
        m = None
        # Zuerst die Nut der Wände, die hier fertig werden – „Alles vorschlagen“ wählt das ganze
        # Teil, daraus läse merkmal() höchstens ein Rechteck aus Außenwänden.
        versuche = ((messen.nut_merkmal, waende), (messen.merkmal, self.gewaehlte))
        versuche += ((messen.merkmal, waende),)
        for lesen, namen in versuche:
            if not namen:
                continue
            try:
                m = lesen(form, list(namen))
            except Exception:  # Part.OCCError: ein Name passt nicht mehr zum Modell
                m = None
            if m is not None:
                break
        return messen.soll(m, float(aufmass or 0.0)) if m is not None else None

    def _tauch_vorbohrer(self, fraeser):
        """Der Bohrer fürs Vorbohren beim Tauchfräsen (Manuel: „grösten bohrer den man hat bohrt
        mittig ein loch“): der größte, der nicht größer ist als der Fräser – im Magazin der
        Maschine (ohne Magazin aus der Werkzeugverwaltung), mit Schnittwerten; None ohne."""
        if fraeser is None or self.bibliothek is None or fraeser.durchmesser <= 0:
            return None
        magazin = self.magazin()
        kandidaten = []
        for w in self.bibliothek.werkzeuge:
            if w.art != wz.BOHRER or not 0 < w.durchmesser <= float(fraeser.durchmesser) + 1e-6:
                continue
            if magazin is not None and mg.rang(w, magazin) == mg.NICHT_IM_MAGAZIN:
                continue
            einsaetze = self.bohren._passende_einsaetze(w, self.werkstoff())
            if einsaetze:
                kandidaten.append((w, js.werte(w, einsaetze[0])[1]))
        if not kandidaten:
            return None
        w, vorschub = max(kandidaten, key=lambda k: k[0].durchmesser)
        return {
            "kennung": w.kennung,
            "durchmesser": float(w.durchmesser),
            "spitzenwinkel": float(w.spitzenwinkel or wz.SPITZENWINKEL_BOHRER),
            "schneidenlaenge": float(w.schneidenlaenge or 0.0),
            "vorschub": float(vorschub),
        }

    def _vorbohrer(self, fraeser):
        """Der Bohrer fürs Vorbohren zum Räumfräser `fraeser` – {kennung, durchmesser,
        spitzenwinkel, schneidenlaenge, vorschub} – oder None: ein Bohrer zwischen dem Fräser und
        VORBOHRER_HOECHSTENS mal ihm, im Magazin der Maschine (ohne Magazin aus der
        Werkzeugverwaltung), mit Schnittwerten; am liebsten VORBOHRER_LUFT größer, dann der
        kleinste."""
        if fraeser is None or self.bibliothek is None or fraeser.durchmesser <= 0:
            return None
        d = float(fraeser.durchmesser)
        magazin = self.magazin()
        kandidaten = []
        for w in self.bibliothek.werkzeuge:
            if w.art != wz.BOHRER or not d - 1e-6 <= w.durchmesser <= d * VORBOHRER_HOECHSTENS:
                continue
            if magazin is not None and mg.rang(w, magazin) == mg.NICHT_IM_MAGAZIN:
                continue
            einsaetze = self.bohren._passende_einsaetze(w, self.werkstoff())
            if einsaetze:
                kandidaten.append((w, js.werte(w, einsaetze[0])[1]))
        if not kandidaten:
            return None
        w, vorschub = min(
            kandidaten, key=lambda k: (k[0].durchmesser < d + VORBOHRER_LUFT, k[0].durchmesser)
        )
        return {
            "kennung": w.kennung,
            "durchmesser": float(w.durchmesser),
            "spitzenwinkel": float(w.spitzenwinkel or wz.SPITZENWINKEL_BOHRER),
            "schneidenlaenge": float(w.schneidenlaenge or 0.0),
            "vorschub": float(vorschub),
        }

    def _schlichten_danach_anlegen(self, tc, tc_davor, werte):
        """Die Operationen von „Schlichten danach“ – auf Wunsch der Messstopp (mit dem Controller
        davor, `tc_davor`), dann der Boden (ein Räumen ohne Aufmaß am Boden), dann die Wände (eine
        Kontur mit Breite = Aufmaß, nur der Zug an der Wand) – so viel davon, wie die Vorschau
        fand. In der Transaktion von _anlegen; gibt die neuen Operationen zurück."""
        bahn = self.schlichten_danach.vorschau
        werkzeug = f"T{tc.ToolNumber}"
        winkel = werte.get("eintauchwinkel")
        gang_rest = max(float(werte.get("aufmass", 0.0) or 0.0), 0.0)  # bleibt nach diesem Gang
        ops = []
        if getattr(bahn, "vor", None) is not None and getattr(bahn, "kontur_waende", None):
            # „Passung – erst vorfräsen“: die Wände auf das Aufmaß, vor dem Messstopp – gemessen
            # wird, was der Schlichtzug danach gleichmäßig nimmt.
            # Ohne Zeilenabstand der Fräserradius wie in der Vorschau (form.radius): Mit dem
            # Aufmaß rechnete die Operation an 1,3 mm Breite 5 Versätze, die Vorschau 1 (Zweifler).
            aufmass = werte["aufmass_wand"]
            ops.append(
                ko.lege_an(
                    self.job, tc, werte["zustellung"],
                    werte["zeilenabstand"] or float(tc.Tool.Diameter) / 2,
                    aufmass, False, bahn.vor_breite,
                    tr("ba.schlichten_danach.vor_name", werkzeug=werkzeug),
                    flaechen=bahn.kontur_waende, eintauchwinkel=winkel,
                )  # fmt: skip
            )
            self.doc.recompute()  # Boden und Wände rechnen mit dem, was es lässt
        if getattr(bahn, "leergang", None) is not None and getattr(bahn, "kontur_waende", None):
            # Der Leergang (_SchlichtenDanach.vorschau): eine Kontur mit Breite = Rest = Aufmaß –
            # nur ihr Schlichtzug, genau beim Maß, das der Messstopp danach misst.
            aufmass = werte["aufmass_wand"]
            ops.append(
                ko.lege_an(
                    self.job, tc, werte["zustellung"], aufmass, aufmass, True, aufmass,
                    tr("ba.schlichten_danach.leergang_name", werkzeug=werkzeug),
                    korrektur=bool(werte.get("korrektur")),
                    flaechen=getattr(bahn, "leergang_waende", None) or bahn.kontur_waende,
                    rest=aufmass, eintauchwinkel=winkel,
                )  # fmt: skip
            )
            self.doc.recompute()
        if werte.get("messstopp"):
            # Mit dem, was ein Taster dort messen würde (Plan C3b): die gewählte Tasche, Bohrung
            # oder der Zapfen, um das Aufmaß des Räumens an der Wand – sonst die Nut, deren Wände
            # hier fertig werden (an der Leiste mit T-Nut: „Alles vorschlagen“ wählt das ganze
            # Teil, gemessen wird der Hals).
            merkmal = self._messmerkmal(
                werte.get("aufmass_wand", 0.0),
                werte.get("leergang_waende") or getattr(bahn, "kontur_waende", None),
            )
            # Nach dem Leergang hält die Maschine mit dessen Fräser an.
            davor = tc if getattr(bahn, "leergang", None) is not None else tc_davor
            ops.append(ms.lege_an(self.job, davor, tc, merkmal))
        if getattr(bahn, "boden", None) is not None:
            ops.append(
                ra.lege_an(
                    self.job, tc, werte["zustellung"], werte["zeilenabstand"],
                    werte["aufmass_wand"], gang_rest, werte["gleichlauf"],
                    name=tr("ba.schlichten_danach.boden_name", werkzeug=werkzeug),
                    flaechen=werte["boden_flaechen"],
                    boden_rest=tuple(werte.get("boden_rest") or ()), eintauchwinkel=winkel,
                )  # fmt: skip
            )
            self.doc.recompute()  # die Wände rechnen mit dem fertigen Boden
        if getattr(bahn, "kontur_waende", None):
            aufmass = werte["aufmass_wand"]
            name = (
                tr("ba.raeumen.schlichten_name", werkzeug=werkzeug)
                if self.raeumen.aktiv()
                else tr("ba.nut.schlichten_name", werkzeug=werkzeug)
            )
            ops.append(
                ko.lege_an(
                    self.job, tc, werte["zustellung"], aufmass, aufmass, True, aufmass, name,
                    flaechen=bahn.kontur_waende, korrektur=bool(werte.get("korrektur")),
                    rest=gang_rest, waende_rest=tuple(werte.get("waende_rest") or ()),
                    eintauchwinkel=winkel,
                )  # fmt: skip
            )
        if getattr(bahn, "ring", None) is not None:
            ops.append(
                nu.lege_an(
                    self.job, tc, werte["zustellung"],
                    werte["zeilenabstand"] or tc.Tool.Diameter / 2, 0.0, schlichten=True,
                    gleichlauf=werte["gleichlauf"],
                    name=tr("ba.nut.schlichten_name", werkzeug=werkzeug),
                    flaechen=bahn.ringe, nur_schlichten=True, schlichtrest=gang_rest,
                    eintauchwinkel=winkel,
                )  # fmt: skip
            )
        if getattr(bahn, "eng", None) is not None:
            tc_eng = self._nut_schlichtcontroller()
            ops.append(
                nu.lege_an(
                    self.job, tc_eng, werte["zustellung"], tc_eng.Tool.Diameter / 2, 0.0,
                    schlichten=True, gleichlauf=werte["gleichlauf"],
                    name=tr("ba.nut.schlichten_name", werkzeug=f"T{tc_eng.ToolNumber}"),
                    flaechen=bahn.enge, nur_schlichten=True, schlichtrest=gang_rest,
                    eintauchwinkel=_eintauchwinkel(self.nut.fraeser()),
                )  # fmt: skip
            )
        if not ops or (len(ops) == 1 and werte.get("messstopp") and ms.ist_messstopp(ops[0])):
            raise ValueError(tr("ba.schlichten_danach.nichts"))
        return ops

    def _nut_schlichtcontroller(self):
        """Der Controller für das Schlichten der engen Nuten (_Schlichtbahn.eng): der Fräser der
        Nut mit seinem Einsatz fürs Schlichten – hat er keinen, mit dem der Nut. In der
        Transaktion von _anlegen."""
        werkzeug = self.nut.fraeser()
        einsaetze = self.nut._passende_einsaetze(werkzeug, self.werkstoff())
        einsatz = next((e for e in einsaetze if e.art == wz.SCHLICHTEN), None)
        return js.controller_ohne_transaktion(
            self.doc, self.job, werkzeug, einsatz or self.nut.einsatz(), self.werkstoff()
        )

    def _aendern(self):
        """Die Operation bekommt Fräser, Einsatz, Werte und Flächen aus ihrem Block – ein
        eigener Schritt Rückgängig; den alten Controller nimmt es heraus, wenn ihn keine
        Operation mehr benutzt. Geht es nicht, steht der Grund rot im Fenster: False."""
        op = self.zu_aendern
        block = self.block_zu_aendern
        self._genau_abholen([block])
        form = vr.modell(self.job).Shape
        flaechen = block.s.flaechen_fuer(form, self.gewaehlte)
        werte = block.werte()
        werte["eintauchwinkel"] = _eintauchwinkel(block.fraeser())
        if block is self.gewindefraesen:
            werte["werkzeug"] = block.fraeser()  # Steigung und Zähne kennt CAM nicht

        def aendern():
            self.doc.openTransaction(tr("ba.transaktion.aendern"))
            try:
                ue.uebergeben(self.bibliothek)
                bisher = op.ToolController
                tc = js.controller_fuer(
                    self.doc, self.job, block.fraeser(), block.einsatz(), self.werkstoff(), op
                )
                if block.kuehlung() or kl.gewaehlt(tc):
                    kl.setze([tc], block.kuehlung())  # die Kühlart am Werkzeug im Job
                block.s.aendere(op, tc, werte, flaechen)
                au.setze(op, werte.get("aufloesung", 0.0))
                frei = bisher is not None and not js.operationen_mit(bisher, self.job)
                if frei and bisher is not tc:
                    js.controller_weg(self.doc, [bisher])
                self.doc.recompute()
            except Exception:
                self.doc.abortTransaction()
                raise
            self.doc.commitTransaction()

        try:
            _im_befehl(aendern)
        except Exception as fehler:  # CAM meldet vieles nur als Ausnahme
            FreeCAD.Console.PrintError(f"Bearbeitung: {fehler}\n{traceback.format_exc()}")
            self.hinweis.setText(tr("ba.fehler.aendern", fehler=str(fehler)))
            self._knoepfe_beschriften()
            return False
        return True
