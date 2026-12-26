# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Bearbeitung in Schritten“ (Beta): derselbe Assistent, in einzelnen Schritten abgefragt.

Manuel, 2026-10-30: „Ich finde, dass das Gewachsene, dieses Bearbeitungsfenster, … zu groß
geworden ist. Ich finde, wir sollten die Einzelschritte besser abfragen, und zwar einzeln abfragen.
Immer mit einem Weiter und immer nur dann weiter, wenn auch wirklich alles ausgewählt ist und alles
klar ist.“ – und: „Vielleicht machst du noch einen Beta-Knopf rein …, dass wir erstmal das Alte
behalten, was jetzt jeder gewohnt ist“.

Die Schritte:
1. Aufspannung – worin gespannt wird (Spannmittel aus der Sammlung, die passenden zuerst) und wie
   tief, dann welche Fläche unten liegt (oder: wie im Modell). Weiter erst, wenn das klar ist.
2. Flächen – was bearbeitet wird. Weiter erst mit mindestens einer Fläche; gehören die gewählten
   zu einer Tasche, von der nur ein Teil gewählt ist (taschen_wahl), erst nach der Antwort:
   „Ganze Tasche nehmen“ oder „Nur diese Flächen – der Rest ist schon frei“.
3. Schruppen, 4. Löcher, 5. Schlichten, 6. Kanten – je Schritt nur seine Strategien
   (SCHRUPPEN_ZUERST) mit ihren Einstellungen darunter. Ein Schritt ohne passende Strategie wird
   übersprungen. „Anlegen“ geht ab dem Schruppen und legt nur an, was in den gesehenen Schritten
   angehakt ist; gerechnet wird trotzdem mit allem (das Schruppen lässt Aufmaß, wenn geschlichtet
   wird).
Danach „Weiter bearbeiten“ (Beta) am Job: dieselben Flächen, die Aufspannung fest, weiter mit dem
Schritt nach dem zuletzt angelegten.

Die Rechnerei ist die des Assistenten „Bearbeitung“ (gui_bearbeitung.BearbeitungPanel); hier
werden nur seine Teile auf die Schritte verteilt.
"""

import html

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import PARAMETER_PFAD, einheiten, farben, shape_caches, symbol
from . import kontur as ko
from . import reichweite as rw
from . import spannmittel as sm
from . import taschen_wahl as tw
from . import vierachs_rohteil as vr
from . import werkzeugwahl as ww
from .gui_bearbeitung import (
    FLAECHE_VERWEIS,
    SCHRUPPEN_ZUERST,
    BearbeitungPanel,
    BefehlBearbeitung,
    _grau,
    _klappknopf,
    mit_flaechen,
)
from .gui_teile import (
    akzent_karte_stil,
    job_waehlen,
    karte_stil,
    knopf,
    knopfleiste_beschriften,
    ohne_naht,
    primaer_knopf_stil,
    stil_setzen,
    weiter,
)
from .gui_teile import verweis as _verweis
from .gui_zahlen import Zahlenpruefer, dezimal, groesse_lesen, groesse_zeigen
from .job_operationen import operationen_von
from .sprache import tr

_KURZER_WEG = {
    "an": False
}  # „Alles vorschlagen“ geklickt: die Ebenen der Kette zeigen die Übersicht
WARUM_FARBE = f"color: {farben.GELB};"  # der Satz, warum „Weiter“ noch nicht geht
BETONT_MS = 1800  # so lange bleibt der Rahmen um das, was fehlt (_warum_betonen)
BETA_AN = "BetaZeigen"  # Parameter: die Beta-Befehle in Menü und Werkzeugleiste
SCHRUPPEN, LOECHER, SCHLICHTEN, KANTEN = 0, 1, 2, 3
ABSCHNITTE = (SCHRUPPEN, LOECHER, SCHLICHTEN, KANTEN)
ERSTER_ABSCHNITT = 2  # die Seite des Schruppens; davor Aufspannung und Flächen
UEBERSICHT = ERSTER_ABSCHNITT + len(ABSCHNITTE)  # die Seite nach den Schritten (alles_vorschlagen)
# Was am Job steht, damit „Weiter bearbeiten“ dort weitermacht.
EIGENSCHAFT_FLAECHEN = "CamAddonBetaFlaechen"
# Am Job einer umgespannten Aufspannung (_an_grundjob_haengen): die Fläche, die unten liegt.
EIGENSCHAFT_UNTEN = "CamAddonUmgespanntUnten"
EIGENSCHAFT_ABSCHNITT = "CamAddonBetaAbschnitt"
GRUPPE = "CAM-Addon Beta"
AUFMASS_STUFE = 1.0  # mm: so viel weniger Aufmaß schlägt „Weiter bearbeiten“ je Gang vor
ZWEI_AB = 1.0  # mm: steht davor höchstens so viel, sind „zwei gleiche Schnitte“ angehakt
TASCHE_REST = 1.0  # mm über einem Boden: so viel darf stehen, und die Tasche gilt als ausgeräumt
FERTIG_ZEIGEN = "BetaFertigZeigen"  # Parameter: nach „Anlegen“ das Fenster „Angelegt“ (an)
FERTIG_ZEILEN = 14  # so viele Operationen zeigt es ohne Blättern
MINUTEN_IM_NEBENRECHNER_AB = 20000  # Befehle – die Zeit einer Operation im FertigFenster
KATALOG_NACHSEHEN_MS = 150  # „Was gäbe es im Katalog?“: so oft sehen, ob der Faden fertig ist


ALTES_FENSTER = (
    "AltesFensterBearbeitung"  # Parameter: „Bearbeitung“ öffnet das Fenster auf einer Seite
)


def _strategie_karte_stil(aktiv):
    """Gerundete Karte mit linkem blauem Akzentrand für aktive Strategien im Bearbeitungs-Assistenten."""
    if not aktiv:
        return "QFrame#bfStratCard { background: transparent; border: none; }"
    return akzent_karte_stil("bfStratCard")


def beta_an():
    return FreeCAD.ParamGet(PARAMETER_PFAD).GetBool(BETA_AN, False)


def altes_fenster():
    """Öffnet „Bearbeitung“ das alte Fenster auf einer Seite statt der Schritte? Vorgabe: nein."""
    return FreeCAD.ParamGet(PARAMETER_PFAD).GetBool(ALTES_FENSTER, False)


def altes_fenster_setzen(an):
    FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(ALTES_FENSTER, bool(an))


def beta_setzen(an):
    FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(BETA_AN, bool(an))


def _abschnitt_namen():
    return (
        tr("beta.schritt.schruppen"),
        tr("beta.schritt.loecher"),
        tr("beta.schritt.schlichten"),
        tr("beta.schritt.kanten"),
    )


def abschnitt(block):
    return SCHRUPPEN_ZUERST.get(block.s.kennung, SCHLICHTEN)


def _aus_layout(layout, widget):
    """Nimmt `widget` aus `layout` oder einem seiner inneren Layouts – True, wenn es dort war."""
    if layout is None:
        return False
    for i in range(layout.count()):
        eintrag = layout.itemAt(i)
        if eintrag.widget() is widget:
            layout.takeAt(i)
            return True
        if eintrag.layout() is not None and _aus_layout(eintrag.layout(), widget):
            return True
    return False


def _umsetzen(widget, ziel, alt):
    _aus_layout(alt, widget)
    ziel.addWidget(widget)


class _Zeitbalken(QtGui.QWidget):
    """Die Zeit einer Strategie als Balken mit der Zahl daneben – so lang wie ihre Zeit gegen die
    längste des Schritts. Zeigen statt beschreiben (Manuel, 2026-11-11): Dass Planfräsen hier
    dreimal so lang braucht wie Räumen, sieht man, statt „319 % langsamer als Räumen“ zu lesen.
    Angehakt in der Farbe der Auswahl, sonst grau. Der graue Satz der Strategie ist der Tooltip."""

    BALKEN = 70  # Pixel für die längste Zeit

    def __init__(self):
        super().__init__()
        self._anteil, self._text, self._an = 0.0, "", True
        self.setFixedWidth(self.BALKEN + 78)
        self.setMinimumHeight(18)

    def setzen(self, minuten, groesste, an, farbe=None):
        """`minuten` der Strategie (None: keine), `groesste` des Schritts, `an`: angehakt.
        `farbe` („#rrggbb“): die Farbe ihrer Wege im Teil – der Balken ist ihre Legende."""
        self._farbe = farbe or BALKEN_FARBE
        if minuten is None:
            self._anteil, self._text = 0.0, ""
        else:
            self._anteil = min(1.0, minuten / groesste) if groesste > 0 else 0.0
            self._text = tr("beta.anlegen.minuten", min=_zehntel(minuten))
        self._an = bool(an)
        self.update()

    def text(self):
        return self._text

    def paintEvent(self, _ereignis):  # noqa: N802 – Qt-Name
        if not self._text:
            return
        maler = QtGui.QPainter(self)
        maler.setRenderHint(QtGui.QPainter.Antialiasing)
        palette = self.palette()
        dunkel = farben.dunkel()
        # Der Balken einer nicht angehakten Strategie ist blass, ihre Zeit aber Schrift: lesbar
        # grau.
        inaktiv = "#9ca3af" if dunkel else BLASS
        farbe = QtGui.QColor(getattr(self, "_farbe", BALKEN_FARBE) if self._an else inaktiv)
        hoehe = 8
        oben = (self.height() - hoehe) // 2
        maler.setPen(QtCore.Qt.NoPen)
        maler.setBrush(farbe)
        maler.drawRoundedRect(0, oben, max(4, int(self.BALKEN * self._anteil)), hoehe, 3, 3)
        if self._an:
            text_farbe = (
                QtGui.QColor(farben.schrift("#e2e8f0"))
                if dunkel
                else palette.color(QtGui.QPalette.WindowText)
            )
        else:
            text_farbe = QtGui.QColor(farben.GRAU)
        maler.setPen(text_farbe)
        flaeche = QtCore.QRect(self.BALKEN + 6, 0, self.width() - self.BALKEN - 6, self.height())
        maler.drawText(flaeche, QtCore.Qt.AlignVCenter | QtCore.Qt.AlignRight, self._text)
        maler.end()


class BetaPanel(BearbeitungPanel):
    """Der Assistent „Bearbeitung“ in Schritten (siehe oben). `ab`: der Abschnitt, mit dem
    „Weiter bearbeiten“ beginnt (0 Schruppen … 3 Kanten) – None: von vorn."""

    def __init__(self, dokument, wahl=None, ab=None, umspannen=False, **kwargs):
        self._beta_ab = ab
        # „Neue Aufspannung“: Das Teil liegt noch wie in der ersten – „Weiter“ bestätigte dieselbe
        # Lage noch einmal. Hier muss die Fläche gewählt werden, die jetzt unten liegt.
        self._beta_umspannen = umspannen
        self._beta_unten_klar = False
        self._beta_tasche_ok = set()  # Flächen-Wahlen, bei denen „Nur diese Flächen“ gilt
        self._beta_fehlende = []
        self._beta_voll = True  # steht in der Tasche noch Material (Plan C1)?
        self._beta_schlichten = None  # (die ganze Tasche, nur diese schlichten) – Plan C1
        self._beta_nachbarn = None  # (Form, taschen_wahl.nachbarn) – gerechnet einmal je Form
        self._beta_bis = None  # beim Anlegen: bis zu welchem Abschnitt
        self._beta_nicht_dabei = {}  # Kennung → (Titel, Satz): in der Übersicht abgehakt
        self._lathe_shown = False  # is step 1 shown as for a lathe (_lathe_step)?
        self._beta_vorbelegt = False  # der Schritt „Flächen“ ist schon einmal gefüllt worden
        self._tisch = None  # gui_tisch.Tisch: Schritt 1 zeigt, wie das Teil liegt
        self._beta_nur = None  # Übersicht: nur die Wege dieser Bearbeitung im Teil (Kennung)
        self._beta_wege_stand = None  # was die Übersicht gerade im Teil zeigt
        self._beta_spieler = None  # gui_bahnvorschau.Abspieler der Übersicht
        self._beta_bahnen = []  # [(Vorschau, Farbe, Kennung, Radius)] der Übersicht
        self._beta_farben = {}  # Kennung → Nummer der Farbe im gezeigten Schritt
        self._farben_basis = None  # (Flächen, Kanten) ohne das, was die Schritte dazu färben
        # Ohne Auswahl gestartet: der erste Klick ins Teil ist die Fläche, die unten liegt (Manuel:
        # „erstmal, wo ist die eingespannte Fläche, abfragen“) – damit entsteht auch der Job.
        self._beta_erster_klick_unten = wahl is None and kwargs.get("operation") is None
        super().__init__(dokument, wahl, **kwargs)
        self._nach_rohteil()
        self._weg["reihenfolge"] = "schruppen"  # die Schritte sind die Reihenfolge
        self._beta_start = 0  # vor diese Seite geht „Zurück“ nicht
        if ab is not None and self.job is not None:
            self._beta_unten_klar = True
            self._beta_tasche_ok.add(frozenset(self.gewaehlte))
            self._beta_start = self._abschnitt_seite(ab, vorwaerts=True)
            self.seite_zeigen(self._beta_start)
        elif self._ebene_der_kette():
            self._bei_der_ebene_beginnen()
        else:
            _KURZER_WEG["an"] = False  # ein neuer Anfang: der kurze Weg gilt erst mit seinem Knopf

    def _ebene_der_kette(self):
        """Ist das der Assistent einer Ebene, den „Anlegen“ davor geöffnet hat (3+2, oder „von
        oben“ an der waagerechten Spindel)? Nicht eine Aufspannung der N-Eck-Stange: Dort wird
        umgespannt, Schritt 1 sagt, wie."""
        from . import schwenken as sw

        return bool(self._folge) and self.job is not None and sw.ist_ebene(self.job)

    def _bei_der_ebene_beginnen(self):
        """Die Ebene einer Kette: Aufspannung, Maschine und Rohteil stehen fest, die Flächen hat der
        Assistent davor gewählt – Schritt 1 wäre eine Seite voller grauer Felder und „Flächen“
        fragte noch einmal nach der Tasche (Manuel, 2026-11-08, an der G550: „geendet bin ich hier
        bei der nächsten aufspannung oder was soll das nun sein ??“). Darum beginnt sie beim
        Schruppen, und über jedem Schritt steht, welche Ebene das ist; „Zurück“ geht zu den Flächen
        und zur Aufspannung."""
        self._beta_unten_klar = True
        kopf, strich, rest = str(self._folge).partition(
            " – "
        )  # „Ebene 1 von 2 aus der Aufspannung“
        self.folge_text.setText(f"<b>{html.escape(kopf)}</b>{html.escape(strich + rest)}")
        self.folge_text.show()
        self.dazu_text.setText(self.dazu_text.text().replace(f"{self._folge}\n", ""))
        if self.gewaehlte:
            self._beta_tasche_ok.add(frozenset(self.gewaehlte))
            # Wer den kurzen Weg genommen hat („Alles vorschlagen“), bekommt auch in der Ebene
            # gleich die Übersicht – sonst die Schritte ab dem Schruppen.
            kurz = _KURZER_WEG.get("an", False)
            self.seite_zeigen(UEBERSICHT if kurz else self._abschnitt_seite(SCHRUPPEN))
        else:
            self.seite_zeigen(1)

    # --- Aufbau ---------------------------------------------------------------------------

    def _baue(self):
        form = super()._baue()
        aufbau = form.layout()
        flaechen, alt_strategien = self.seiten[1], self.seiten[2]
        alt = flaechen.layout()
        # Auf der Seite „Flächen“ bleibt die Wahl; die Fragen und Strategien kommen auf ihre
        # Schritte. Darunter der Satz zur Tasche, mit zwei Knöpfen.
        self.tasche_box = QtGui.QFrame()
        self.tasche_box.setObjectName("bfTascheCard")
        self.tasche_box.setStyleSheet(akzent_karte_stil("bfTascheCard"))
        box = QtGui.QVBoxLayout(self.tasche_box)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(6)
        self.tasche_text = QtGui.QLabel()
        self.tasche_text.setWordWrap(True)
        self.tasche_text.setTextFormat(QtCore.Qt.RichText)
        box.addWidget(self.tasche_text)
        # Untereinander, jeder so breit wie die Karte: Nebeneinander passten die drei Texte nicht
        # ins Fenster, zu lesen war nur die Mitte („sche schruppen, diese Wände s“).
        zeile = QtGui.QVBoxLayout()
        zeile.setSpacing(4)
        self.knopf_ganze_tasche = knopf(
            tr("beta.tasche.ganz"), tr("beta.tasche.ganz.tooltip"), self.ganze_tasche
        )
        self.knopf_nur_diese = knopf(
            tr("beta.tasche.nur_diese"), tr("beta.tasche.nur_diese.tooltip"), self.nur_diese
        )
        self.knopf_tasche_schruppen = knopf(
            tr("beta.tasche.schruppen"),
            tr("beta.tasche.schruppen.tooltip"),
            self.tasche_schruppen_waende_schlichten,
        )
        zeile.addWidget(self.knopf_tasche_schruppen)
        zeile.addWidget(self.knopf_ganze_tasche)
        zeile.addWidget(self.knopf_nur_diese)
        self._tasche_zeile = zeile
        box.addLayout(zeile)
        self.tasche_box.hide()
        alt.insertWidget(alt.indexOf(self.flaechen_text) + 1, self.tasche_box)

        self._beta_seiten = {}
        self._beta_leer = {}
        self._beta_werte = {}  # Kennung → (Zeile mit Fräser und Klappknopf, Hülle, Klappknopf)
        self._beta_karten = {}  # Kennung → (QFrame, QVBoxLayout) je Strategieblock
        self._beta_balken = {}  # Kennung → _Zeitbalken neben dem Haken
        self._beta_grund = {}  # Kennung → grauer Halbsatz neben einem nicht angehakten Haken
        position = aufbau.indexOf(alt_strategien)
        for nummer, a in enumerate(ABSCHNITTE):
            seite = QtGui.QWidget()
            seiten_aufbau = QtGui.QVBoxLayout(seite)
            seiten_aufbau.setContentsMargins(0, 0, 0, 0)
            leer = _grau(tr("beta.abschnitt.leer"))
            seiten_aufbau.addWidget(leer)
            self._beta_leer[a] = leer
            aufbau.insertWidget(position + nummer, seite)
            self._beta_seiten[a] = seite
        schruppen = self._beta_seiten[SCHRUPPEN].layout()
        for widget in (self.ziel_text, self.passt_text, self.knopf_passt, self.knopf_schneller):
            _umsetzen(widget, schruppen, alt)
        _umsetzen(self.frage_eintauchen.widget, schruppen, alt)
        _umsetzen(self.frage_schraege.widget, schruppen, alt)  # „Wie soll die Schräge werden?“
        _umsetzen(self.frage_rinne.widget, schruppen, alt)  # „Wie soll die Rinne werden?“
        _umsetzen(self.frage_nut.widget, schruppen, alt)  # „Wie soll die Nut werden?“
        # Kommt Gewähltes in einer Ebene dran (schräg, oder von oben an der waagerechten Spindel),
        # sagt es der Schritt – sonst fiele das Schruppen hier still weg (Manuels Teil „tief“ an
        # der G550: der Boden wird in der Ebene „von oben“ geräumt).
        self.ebene_text = QtGui.QLabel()
        self.ebene_text.setWordWrap(True)
        self.ebene_text.hide()
        schruppen.addWidget(self.ebene_text)
        # Welche Werkzeuge für die Tasche passen – eigene und aus dem Katalog (Plan C2).
        self.werkzeuge_box = QtGui.QFrame()
        self.werkzeuge_box.setObjectName("bfWerkzeugCard")
        self.werkzeuge_box.setStyleSheet(karte_stil("bfWerkzeugCard"))
        box = QtGui.QVBoxLayout(self.werkzeuge_box)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(6)
        self.werkzeuge_text = QtGui.QLabel()
        self.werkzeuge_text.setWordWrap(True)
        self.werkzeuge_text.setTextFormat(QtCore.Qt.RichText)
        self.werkzeuge_text.setOpenExternalLinks(True)
        # Aus dem Katalog steht nur „Ø 32 Hoffmann“ da – der ganze Name unter der Maus.
        self._beta_katalog_namen = {}
        self.werkzeuge_text.linkHovered.connect(self._katalog_name_zeigen)
        box.addWidget(self.werkzeuge_text)
        self.knopf_katalog = knopf(
            tr("beta.werkzeuge.katalog"), tr("beta.werkzeuge.katalog.tooltip"), self.im_katalog
        )
        box.addWidget(self.knopf_katalog, 0, QtCore.Qt.AlignLeft)
        self.werkzeuge_box.hide()
        schruppen.addWidget(self.werkzeuge_box)
        self._beta_masse = None  # (Wahl, werkzeugwahl.Masse) der Tasche
        self._beta_katalog_an = False
        self._beta_geschwenkt = []
        _umsetzen(self.frage_waende.widget, self._beta_seiten[SCHLICHTEN].layout(), alt)
        _aus_layout(alt, self.frage_reihenfolge.widget)
        self.frage_reihenfolge.widget.hide()
        einstellungen = alt_strategien.layout()
        for block in self.bloecke:
            ziel = self._beta_seiten[abschnitt(block)].layout()
            karte = QtGui.QFrame()
            karte.setObjectName("bfStratCard")
            karte.setStyleSheet(_strategie_karte_stil(False))
            karte_aufbau = QtGui.QVBoxLayout(karte)
            karte_aufbau.setContentsMargins(4, 2, 4, 2)
            karte_aufbau.setSpacing(4)
            _aus_layout(self._block_aufbau, block.widget)
            karte_aufbau.addWidget(block.widget)
            _aus_layout(einstellungen, block.einstellungen)
            # Die Werte eingeklappt hinter „Werte ändern“ – sonst wird die Seite so lang wie der
            # alte Schritt „Einstellungen“ (Manuel: „das ist zu groß geworden“).
            klapp = _klappknopf(tr("beta.werte"), tr("beta.werte.tooltip"))
            klapp.setFont(QtGui.QLabel().font())
            huelle = QtGui.QWidget()
            huelle_aufbau = QtGui.QVBoxLayout(huelle)
            huelle_aufbau.setContentsMargins(16, 0, 0, 0)
            huelle_aufbau.addWidget(block.einstellungen)
            huelle.hide()
            klapp.toggled.connect(lambda offen, k=klapp, w=huelle: self._werte_klappen(k, w, offen))
            # Der Fräser gleich in der Zeile (Manuel: „Wie willst du schruppen? … welches
            # Werkzeug“): dieselbe Liste wie in den Werten (ein Modell), die Wahl hin und her.
            zeile = QtGui.QWidget()
            zeilen_aufbau = QtGui.QHBoxLayout(zeile)
            zeilen_aufbau.setContentsMargins(16, 0, 0, 0)
            zeilen_aufbau.addWidget(QtGui.QLabel(tr("va.fraeser")))
            fraeser = QtGui.QComboBox()
            fraeser.setModel(block.wahl_fraeser.model())
            fraeser.setToolTip(block.wahl_fraeser.toolTip())
            fraeser.setCurrentIndex(block.wahl_fraeser.currentIndex())
            fraeser.activated.connect(lambda i, b=block: b.wahl_fraeser.setCurrentIndex(i))
            # „Anderer Fräser …“: Die Liste des Blocks springt zurück – diese hier mit.
            fraeser.activated.connect(
                lambda i, b=block, f=fraeser: (
                    b.anderer_fraeser(i) if not b._fraeser else None,
                    f.setCurrentIndex(b.wahl_fraeser.currentIndex()),
                )
            )
            block.wahl_fraeser.currentIndexChanged.connect(
                lambda i, f=fraeser: f.setCurrentIndex(i) if f.currentIndex() != i else None
            )
            zeilen_aufbau.addWidget(fraeser, 1)
            zeilen_aufbau.addWidget(klapp)
            if hasattr(block, "wahl_strategie"):
                zeile = self._mit_strategie(block, zeile)
            karte_aufbau.addWidget(zeile)
            karte_aufbau.addWidget(huelle)
            ziel.addWidget(karte)
            self._beta_karten[block.s.kennung] = (karte, karte_aufbau)
            self._beta_werte[block.s.kennung] = (zeile, huelle, klapp)
            # Der graue Satz („→ 6 Lagen, 206 Zeilen … 319 % langsamer als Räumen“) und der zum
            # Material stehen bei den Werten und als Tooltip – in der Zeile steht die Zeit als
            # Balken.
            block.ergebnis.einklappen(True)
            block.material.einklappen(True)
            balken = _Zeitbalken()
            block.widget.layout().itemAt(0).layout().insertWidget(1, balken)
            self._beta_balken[block.s.kennung] = balken
            # Nicht angehakt, aber gerechnet (der Wettbewerb): kein Balken – seine Zeit allein
            # täuschte (Planfräsen 8,1 min neben Räumen 9,8 min, dabei braucht es das Räumen der
            # Böden dazu) –, sondern der eine Halbsatz, warum es nicht der Vorschlag ist.
            grund = _grau()
            grund.setWordWrap(True)  # beside the tick, in two lines where it is narrow
            grund.hide()
            block.widget.layout().itemAt(0).layout().insertWidget(2, grund, 2)
            self._beta_grund[block.s.kennung] = grund
        _aus_layout(self._block_aufbau, self.passt_nicht)
        self.passt_nicht.hide()
        self._reihe = []
        for seite in self._beta_seiten.values():
            seite.layout().addStretch()
        alt_strategien.hide()
        aufbau.removeWidget(alt_strategien)
        self.seiten = [self.seiten[0], flaechen] + [self._beta_seiten[a] for a in ABSCHNITTE]
        # Nach den Schritten die Übersicht: was der Assistent für die Aufspannung vorschlägt, je
        # Bearbeitung Werkzeug und Zeit – dorthin führt „Alles vorschlagen“ (alles_vorschlagen).
        self.uebersicht_seite = QtGui.QWidget()
        uebersicht_aussen = QtGui.QVBoxLayout(self.uebersicht_seite)
        uebersicht_aussen.setContentsMargins(0, 0, 0, 0)
        uebersicht_karte = QtGui.QFrame()
        uebersicht_karte.setObjectName("bfUebersichtCard")
        uebersicht_karte.setStyleSheet(karte_stil("bfUebersichtCard"))
        uebersicht = QtGui.QVBoxLayout(uebersicht_karte)
        uebersicht.setContentsMargins(12, 10, 12, 10)
        uebersicht.setSpacing(8)
        self.uebersicht_text = QtGui.QLabel()
        self.uebersicht_text.setWordWrap(True)
        self.uebersicht_text.setTextFormat(QtCore.Qt.RichText)
        self.uebersicht_text.linkActivated.connect(self._uebersicht_verweis)
        self.uebersicht_text.linkHovered.connect(
            lambda ziel: self.flaeche_hervorheben(
                ziel[len(FLAECHE_VERWEIS) :] if str(ziel).startswith(FLAECHE_VERWEIS) else ""
            )
        )
        uebersicht.addWidget(self.uebersicht_text)
        # „▶ Abspielen“: ein Werkzeug fährt die vorgeschlagenen Wege im Teil ab – zeigen statt
        # beschreiben. Nur Anzeige (gui_bahnvorschau.Abspieler).
        self.knopf_abspielen = knopf(
            tr("beta.uebersicht.abspielen"),
            tr("beta.uebersicht.abspielen.tooltip"),
            self.abspielen,
        )
        self.knopf_abspielen.hide()
        uebersicht.addWidget(self.knopf_abspielen, 0, QtCore.Qt.AlignLeft)
        uebersicht_aussen.addWidget(uebersicht_karte)
        uebersicht_aussen.addStretch()
        aufbau.insertWidget(aufbau.indexOf(self._beta_seiten[KANTEN]) + 1, self.uebersicht_seite)
        self.seiten.append(self.uebersicht_seite)
        self._spannmittel_bauen()
        # „Liegt so, wie modelliert“: macht Schritt 1 ohne Klick auf eine Fläche klar.
        self.knopf_wie_modell = knopf(
            tr("beta.unten.modell"), tr("beta.unten.modell.tooltip"), self.wie_modelliert
        )
        self.knopf_unten_waehlen.parentWidget().layout().addWidget(self.knopf_wie_modell)
        self.knopf_unten_modell.hide()  # „Wie modelliert“ – das macht jetzt „Liegt wie im Modell“
        # Steht das Teil hochkant (im STEP oft so), der Vorschlag, es hinzulegen (_hinlege_flaeche).
        self.knopf_hinlegen = knopf(tr("beta.unten.hinlegen"), "", self.hinlegen)
        self.knopf_hinlegen.hide()
        self.knopf_unten_waehlen.parentWidget().layout().addWidget(self.knopf_hinlegen)
        # Die Ebene einer Kette: über jedem Schritt, welche Ebene das ist (_bei_der_ebene_beginnen).
        self.folge_text = QtGui.QLabel()
        self.folge_text.setWordWrap(True)
        self.folge_text.setTextFormat(QtCore.Qt.RichText)
        self.folge_text.hide()
        aufbau.insertWidget(aufbau.indexOf(self.schritt_text), self.folge_text)
        # Unter dem Schritt grau die ganze Folge, der eigene fett.
        self.schrittleiste = _grau()
        self.schrittleiste.setTextFormat(QtCore.Qt.RichText)
        # Die Leiste tönt den Grund – ihre Schrift muss sich von diesem Ton abheben, nicht vom
        # Grund daneben (farben.schrift mit dem Schleier der Leiste, auch in _schrittleiste).
        schleier = LEISTE_SCHLEIER[1 if farben.dunkel() else 0]
        ton = "255, 255, 255" if farben.dunkel() else "0, 0, 0"
        leiste_bg = f"rgba({ton}, {schleier})"
        leiste_rand = "rgba(255, 255, 255, 26)" if farben.dunkel() else "rgba(0, 0, 0, 20)"
        self.schrittleiste.setStyleSheet(
            f"color: {farben.schrift(farben.GRAU, schleier)}; background-color: {leiste_bg};"
            f" border: 1px solid {leiste_rand}; border-radius: 5px; padding: 4px 8px;"
        )
        aufbau.insertWidget(aufbau.indexOf(self.schritt_text) + 1, self.schrittleiste)
        # Über den Knöpfen: warum „Weiter“ noch nicht geht – als nächster Schritt zum Lesen.
        self.warum_text = QtGui.QLabel()
        self.warum_text.setWordWrap(True)
        self.warum_text.setStyleSheet(WARUM_FARBE)
        zeile = self.knopf_weiter.parentWidget()
        aufbau.insertWidget(aufbau.indexOf(zeile), self.warum_text)
        # Neu installiert, noch kein Fräser in der Werkzeugverwaltung: Statt viermal rot „leg dort
        # einen an“ ein Knopf, der vier übliche Fräser mit Beispielwerten anlegt – damit steht der
        # Vorschlag sofort (der nächste Schritt ist ein Knopf, Arbeitsregeln Abschnitt 8).
        self.beispiel_box = QtGui.QWidget()
        kasten = QtGui.QVBoxLayout(self.beispiel_box)
        kasten.setContentsMargins(0, 4, 0, 4)
        satz = QtGui.QLabel(tr("beta.beispielwerkzeuge.text"))
        satz.setWordWrap(True)
        kasten.addWidget(satz)
        self.knopf_beispielwerkzeuge = knopf(
            tr("beta.beispielwerkzeuge"),
            tr("beta.beispielwerkzeuge.tooltip"),
            self.beispielwerkzeuge_anlegen,
        )
        kasten.addWidget(self.knopf_beispielwerkzeuge, 0, QtCore.Qt.AlignLeft)
        self.beispiel_box.hide()
        aufbau.insertWidget(aufbau.indexOf(self.warum_text), self.beispiel_box)
        # Der kurze Weg (Manuel, 2026-11-11: „ultra easy … ohne gross nachzudenken“): ein Klick
        # statt sechs Schritte – alles aus der Aufspannung, vorgeschlagen, mit Übersicht.
        self.knopf_alles = knopf(tr("beta.alles"), tr("beta.alles.tooltip"), self.alles_vorschlagen)
        zeile.layout().insertWidget(zeile.layout().indexOf(self.knopf_weiter), self.knopf_alles)
        # Der eine Knopf, der zum Ziel führt, fällt auf (Primärstil) – „Weiter“ ist der Weg für
        # den, der Schritt für Schritt entscheiden will.
        self.knopf_alles.setStyleSheet(primaer_knopf_stil())
        # Was „Anlegen“ in diesem Schritt anlegt – es legt ja nur bis hier an – und was danach
        # noch angehakt ist (kommt mit „Weiter bearbeiten“).
        self.anlegen_text = _grau()
        self.anlegen_text.setWordWrap(True)
        aufbau.insertWidget(aufbau.indexOf(zeile), self.anlegen_text)
        # Danach das Fenster „Angelegt“ (Konzept B6) – hier ab- und wieder anzuhaken.
        self.haken_fertig = QtGui.QCheckBox(tr("beta.fertig.zeigen"))
        self.haken_fertig.setToolTip(tr("beta.fertig.zeigen.tooltip"))
        self.haken_fertig.setChecked(fertig_zeigen_an())
        self.haken_fertig.toggled.connect(
            lambda an: FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(FERTIG_ZEIGEN, bool(an))
        )
        aufbau.insertWidget(aufbau.indexOf(zeile), self.haken_fertig)
        # Er steht im Fenster „Angelegt“ selbst und in den Einstellungen – in jedem Schritt war er
        # eine Zeile mehr zu lesen, die mit dem Schritt nichts zu tun hat.
        self.haken_fertig.hide()
        # Im letzten Schritt: anlegen und dasselbe Teil anders gespannt weiter (Plan C4).
        self.knopf_umspannen = knopf(
            tr("beta.umspannen"), tr("beta.umspannen.tooltip"), self.umspannen
        )
        self.knopf_umspannen.hide()
        aufbau.insertWidget(aufbau.indexOf(zeile), self.knopf_umspannen, 0, QtCore.Qt.AlignRight)
        # Schritt „Flächen“: Der Satz „ebene nach oben werden plan gefräst …“ und die Zeile zu
        # Maschine, Rohteil und Nullpunkt sind Tooltips (der Liste, der Schrittleiste) – nicht
        # Lesestoff über der Liste.
        self.flaechen_text.hide()
        self.rohteil_kurz.hide()
        self.unfertig.setStyleSheet("")  # der Satz trägt das Kästchen in der Farbe der Flächen
        self.unfertig.setTextFormat(QtCore.Qt.RichText)
        self._rohteil_einklappen()
        return form

    def _rohteil_einklappen(self):
        """Schritt 1: Rohteil und Nullpunkt als eine Zeile („Aufmaß 1 mm rundum · Nullpunkt: Mitte
        oben“) mit einem Knopf, der ihre Felder aufklappt. Sie sind vorbelegt und werden meist nur
        geprüft – offen machten ihre sieben Felder den ersten Schritt zur längsten Seite (Manuel,
        2026-10-30: das Fenster „zu groß geworden“). Offen bleiben sie, sobald etwas anderes als der
        Quader mit Aufmaß gewählt ist: Dann gibt es dort etwas einzutragen."""
        seite = self.seiten[0].layout()
        anfang = next(
            (
                i
                for i in range(seite.count())
                if isinstance(seite.itemAt(i).widget(), QtGui.QLabel)
                and seite.itemAt(i).widget().text() == tr("ba.rohteil")
            ),
            None,
        )
        if anfang is None:
            return
        self.rohteil_huelle = QtGui.QWidget()
        innen = QtGui.QVBoxLayout(self.rohteil_huelle)
        innen.setContentsMargins(0, 0, 0, 0)
        # Umhängen ohne takeAt: Das gäbe Python den Eintrag zu eigen – ein inneres Layout würde
        # dann zweimal freigegeben (Python und sein neues Eltern-Layout), FreeCAD stürzte beim
        # Schließen des Fensters ab (gesehen 2026-11-11 in szenario_beta_schritte).
        while seite.count() > anfang:
            eintrag = seite.itemAt(anfang)
            if eintrag.widget() is not None:
                widget = eintrag.widget()
                seite.removeWidget(widget)
                innen.addWidget(widget)
            elif eintrag.layout() is not None:
                inneres = eintrag.layout()
                seite.removeItem(inneres)
                innen.addLayout(inneres)
            else:
                seite.removeItem(eintrag)  # ein Abstandhalter
        zeile = QtGui.QWidget()
        self._rohteil_reihe = zeile
        reihe = QtGui.QHBoxLayout(zeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        self.knopf_rohteil_aendern = _klappknopf(
            tr("beta.rohteil.aendern"), tr("beta.rohteil.aendern.tooltip")
        )
        self.rohteil_zeile = _grau()
        self.rohteil_zeile.setWordWrap(True)
        reihe.addWidget(self.knopf_rohteil_aendern)
        reihe.addWidget(self.rohteil_zeile, 1)
        seite.addWidget(zeile)
        seite.addWidget(self.rohteil_huelle)
        seite.addStretch()
        self.knopf_rohteil_aendern.toggled.connect(lambda _an: self._rohteil_klappen())
        for wahl in (
            self.knopf_rohteil_quader,
            self.knopf_rohteil_masse,
            self.knopf_rohteil_zylinder,
            self.knopf_rohteil_teil,
        ):
            wahl.toggled.connect(lambda _an: self._rohteil_klappen())
        self._rohteil_klappen()

    def _rohteil_klappen(self):
        """Die Felder für Rohteil und Nullpunkt: offen auf Klick – und immer, wenn nicht der Quader
        mit Aufmaß gewählt ist."""
        if not hasattr(self, "rohteil_huelle"):
            return
        offen = self.knopf_rohteil_aendern.isChecked() or not self.knopf_rohteil_quader.isChecked()
        self.rohteil_huelle.setVisible(offen)
        self.rohteil_zeile.setVisible(not offen)
        self.knopf_rohteil_aendern.setArrowType(
            QtCore.Qt.DownArrow if offen else QtCore.Qt.RightArrow
        )

    def _rohteil_kurz_zeigen(self):
        super()._rohteil_kurz_zeigen()
        self._tisch_zeigen()
        if hasattr(self, "rohteil_zeile") and hasattr(self, "rohteil_kurz"):
            teile = self.rohteil_kurz.text().split(" · ")
            eintrag = self.maschine() if hasattr(self, "wahl_maschine") else None
            if eintrag is not None and len(teile) > 1:
                teile = teile[1:]  # die Maschine steht in Schritt 1 gleich darüber
            self.rohteil_zeile.setText(" · ".join(teile))

    def _spannmittel_bauen(self):
        """Oben in Schritt 1: „Worin gespannt?“ und die Spanntiefe – vor der Unterseite (Plan C5;
        Manuel, 2026-10-31: „die aufspannung sollte man … wählen ja am besten vor dem man die unten
        fläche auswählt und wie tief das teil eingespannt ist“)."""
        self._beta_sammlung = None
        self._beta_aufspannung = None  # gewählt, bevor es einen Job gibt
        box = QtGui.QFrame()
        box.setObjectName("bfSpannCard")
        box.setStyleSheet(karte_stil("bfSpannCard"))
        aufbau = QtGui.QVBoxLayout(box)
        aufbau.setContentsMargins(10, 8, 10, 8)
        aufbau.setSpacing(6)
        zeile = QtGui.QHBoxLayout()
        zeile.addWidget(QtGui.QLabel(tr("beta.spannmittel")))
        self.wahl_spannmittel = QtGui.QComboBox()
        self.wahl_spannmittel.setToolTip(tr("beta.spannmittel.tooltip"))
        self.wahl_spannmittel.activated.connect(lambda _i: self._spannmittel_gewaehlt())
        zeile.addWidget(self.wahl_spannmittel, 1)
        self.knopf_spannmittel = knopf(
            tr("beta.spannmittel.fenster"),
            tr("beta.spannmittel.fenster.tooltip"),
            self.spannmittel_fenster,
        )
        zeile.addWidget(self.knopf_spannmittel)
        aufbau.addLayout(zeile)
        self.spannmittel_text = _grau()
        self.spannmittel_text.setWordWrap(True)
        self.spannmittel_text.setTextFormat(QtCore.Qt.RichText)
        self.spannmittel_text.linkActivated.connect(self._katalog_spannmittel_nehmen)
        aufbau.addWidget(self.spannmittel_text)
        seite = self.seiten[0].layout()
        _aus_layout(seite, self.spannungfelder)  # die Spanntiefe gleich darunter
        gespannt = self.felder_spannung.get("gespannt")
        if gespannt is not None:
            gespannt.setMaximumWidth(96)
        aufbau.addWidget(self.spannungfelder)
        oben = self.knopf_unten_waehlen.parentWidget().parentWidget()
        seite.insertWidget(max(seite.indexOf(oben), 0), box)
        self.spannmittel_box = box
        self._spannmittel_anbieten()

    def _nach_rohteil(self):
        """Job oder Rohteil sind neu: eine vorher gewählte Aufspannung an den Job, die Auswahl
        neu sortiert (was passt, hängt am Rohteil)."""
        self._tisch_zeigen()
        if not hasattr(self, "wahl_spannmittel"):
            return
        if (
            self.job is not None
            and self._beta_aufspannung is not None
            and sm.aufspannung(self.job) is None
        ):
            self._aufspannung_setzen(self._beta_aufspannung)  # gewählt, bevor es den Job gab
        else:
            self._spannmittel_anbieten()

    def teil_waehlen(self, teil, flaeche=None):
        ergebnis = super().teil_waehlen(teil, flaeche)
        self._nach_rohteil()
        return ergebnis

    def _rohteil_anwenden(self):
        super()._rohteil_anwenden()
        self._nach_rohteil()

    def _sammlung(self):
        if self._beta_sammlung is None:
            try:
                self._beta_sammlung = sm.Sammlung.laden()
            except sm.BeschaedigteDatei:
                self._beta_sammlung = sm.Sammlung()
        return self._beta_sammlung

    def _rohteil_box(self):
        rohteil = getattr(getattr(self.job, "Stock", None), "Shape", None)
        return rohteil.BoundBox if rohteil is not None and not rohteil.isNull() else None

    def _jetzige_aufspannung(self):
        if self.job is not None:
            return sm.aufspannung(rw.grundjob_von(self.job))
        return getattr(self, "_beta_aufspannung", None)

    def _maschine_gewaehlt(self):
        """Ohne eigene Maschine sagt die Auswahl selbst, womit der Assistent rechnet („3-Achs-Fräse
        – keine eigene gewählt“) – die vier Zeilen dazu sind ihr Tooltip statt Lesestoff."""
        super()._maschine_gewaehlt()
        if getattr(self, "_maschinen_fuellt", False) or not hasattr(self, "maschine_hinweis"):
            return
        leer = self.wahl_maschine.findData("")
        if leer >= 0:
            self.wahl_maschine.setItemText(leer, tr("beta.maschine.standard"))
        ohne = self.maschine() is None
        self.wahl_maschine.setToolTip(ohne_naht(tr("ba.maschine.leer")) if ohne else "")
        if ohne:
            self.maschine_hinweis.hide()

    def _spannmittel_anbieten(self):
        """Die Auswahl: „keins (wie bisher)“, dann die Spannmittel der Sammlung – die, die das
        Rohteil nehmen, zuerst; bei den anderen steht, warum nicht. Darunter ein Satz."""
        if not hasattr(self, "wahl_spannmittel"):
            return
        box = self._rohteil_box()
        jetzt = self._jetzige_aufspannung()
        eintraege = []
        for s in self._sammlung().sortiert():
            if box is None:
                eintraege.append((1, s, None, ""))
                continue
            drehung, warum = sm.passt(s, box)
            eintraege.append((0 if drehung is not None else 2, s, drehung, " ".join(warum)))
        eintraege.sort(key=lambda e: e[0])
        self.wahl_spannmittel.blockSignals(True)
        self.wahl_spannmittel.clear()
        self.wahl_spannmittel.addItem(tr("beta.spannmittel.keins"), None)
        self._beta_lagen = {}
        for stufe, s, drehung, warum in eintraege:
            if stufe == 0:
                text = tr("beta.spannmittel.passt", name=s.text)
            elif stufe == 2:
                text = tr("beta.spannmittel.passt_nicht", name=s.text)
            else:
                text = s.text
            self.wahl_spannmittel.addItem(text, s.kennung)
            index = self.wahl_spannmittel.count() - 1
            self.wahl_spannmittel.setItemData(index, warum or s.bezeichnung, QtCore.Qt.ToolTipRole)
            self._beta_lagen[s.kennung] = drehung
        if jetzt is not None and self.wahl_spannmittel.findData(jetzt.spannmittel.kennung) < 0:
            self.wahl_spannmittel.addItem(
                tr("sm.auf.im_job", name=jetzt.spannmittel.text), jetzt.spannmittel.kennung
            )
        index = self.wahl_spannmittel.findData(jetzt.spannmittel.kennung) if jetzt else 0
        self.wahl_spannmittel.setCurrentIndex(max(index, 0))
        self.wahl_spannmittel.blockSignals(False)
        self.wahl_spannmittel.setEnabled(not self._aufspannung_fest())
        passend = sum(1 for e in eintraege if e[0] == 0)
        # Im Fenster steht nur, was gewählt ist oder sich anklicken lässt; „noch keine in der
        # Sammlung“ und „3 von 5 nehmen dieses Rohteil“ sind der Tooltip der Auswahl (die ✓ und ✗
        # stehen dort schon).
        satz, dazu = "", tr("beta.spannmittel.tooltip")
        if not self._sammlung().spannmittel:
            dazu = tr("beta.spannmittel.leer")
        elif jetzt is not None:
            satz = sm.beschreibung(jetzt)
            if box is not None and sm.hinweise(jetzt, box):
                satz += " – " + " ".join(sm.hinweise(jetzt, box))
        elif box is not None:
            dazu = tr("beta.spannmittel.anzahl", passend=passend, alle=len(eintraege))
        self.wahl_spannmittel.setToolTip(dazu)
        self._beta_katalog_spannmittel = []
        satz = html.escape(satz, quote=False)
        if box is not None and jetzt is None and not passend:
            # Ein rundes Rohteil (Zylinder) zuerst im Futter (Manuel: „vorschläge … wo das bauteil
            # reinpassen würde vom spannmitel her“).
            rund = getattr(getattr(self.job, "Stock", None), "Radius", None) is not None
            arten = (sm.FUTTER, sm.ZENTRISCH, sm.SCHRAUBSTOCK) if rund else None
            vorschlaege = sm.aus_dem_katalog(box, arten=arten) if arten else sm.aus_dem_katalog(box)
            self._beta_katalog_spannmittel = vorschlaege
            if vorschlaege:
                # Je Vorschlag ein Verweis: übernimmt ihn in die Sammlung und wählt ihn
                # (Gedächtnis „Nächster Schritt als Knopf“).
                namen = " · ".join(
                    _verweis(f"spannmittel:{i}", html.escape(v.text))
                    for i, v in enumerate(vorschlaege)
                )
                satz = html.escape(tr("beta.spannmittel.katalog_waehlen"), quote=False)
                satz += " " + namen
        elif box is None:
            # Noch kein Rohteil: Es gibt nichts zu sagen – der Satz „steht hier, sobald …“ war nur
            # Lesestoff. Er bleibt als Tooltip der Auswahl.
            satz = ""
            if self._sammlung().spannmittel:
                self.wahl_spannmittel.setToolTip(tr("beta.spannmittel.ohne_rohteil"))
        self.spannmittel_text.setText(satz)
        self.spannmittel_text.setVisible(bool(satz))

    def _katalog_spannmittel_nehmen(self, verweis):
        """Ein Vorschlag aus dem Katalog („spannmittel:<n>“): in die Sammlung (gespeichert, wie im
        Fenster „Spannmittel …“) und gleich gewählt – gibt es ihn dort schon, der vorhandene."""
        if not str(verweis).startswith("spannmittel:"):
            return
        try:
            s = self._beta_katalog_spannmittel[int(str(verweis).split(":", 1)[1])]
        except (ValueError, IndexError, AttributeError):
            return
        sammlung = self._sammlung()
        vorhanden = sammlung.gleiches(s)
        if vorhanden is None:
            vorhanden = sammlung.dazu(sm.Spannmittel.aus_dict(s.als_dict()))
            sammlung.speichern()
        self._spannmittel_anbieten()
        index = self.wahl_spannmittel.findData(vorhanden.kennung)
        if index >= 0:
            self.wahl_spannmittel.setCurrentIndex(index)
            # setCurrentIndex meldet kein „activated“: Der Vorschlag stand sonst nur in der Liste,
            # am Job galt er nicht (gesehen 2026-11-11 – das Spannmittel fehlte im 3D).
            self._spannmittel_gewaehlt()

    def _spannmittel_gewaehlt(self):
        """Die Wahl wird gleich die Aufspannung am Job (Lage: die, in der es passt, sonst die
        Vorgabe der Art; Spanntiefe: was im Feld steht, sonst die übliche)."""
        kennung = self.wahl_spannmittel.currentData()
        auf = None
        if kennung:
            s = self._sammlung().mit(kennung)
            jetzt = self._jetzige_aufspannung()
            if s is None and jetzt is not None and jetzt.spannmittel.kennung == kennung:
                s = jetzt.spannmittel
            if s is None:
                return
            drehung = self._beta_lagen.get(kennung)
            if drehung is None:
                drehung = sm.lagen(s.art)[0]
            tiefe = self._gespannt() if self.felder_spannung["gespannt"].text().strip() else -1.0
            auf = sm.Aufspannung(sm.Spannmittel.aus_dict(s.als_dict()), drehung=drehung)
            auf.spanntiefe = tiefe
        self._aufspannung_setzen(auf)

    def _aufspannung_setzen(self, auf):
        self._beta_aufspannung = auf
        if self.job is not None and not self._aufspannung_fest():
            grund = rw.grundjob_von(self.job)
            sm.setze(grund, auf)
            if auf is not None and auf.spannmittel.art in sm.MIT_BACKEN:
                self._fuellt = True
                self.felder_spannung["gespannt"].setText(dezimal(f"{auf.tiefe:g}"))
                self._fuellt = False
                self._rohteil_kurz_zeigen()
        elif (
            self.job is None
            and auf is not None
            and auf.spannmittel.art in sm.MIT_BACKEN
            and not self.felder_spannung["gespannt"].text().strip()
        ):
            # Noch ohne Job: Die übliche Spanntiefe steht schon im Feld – so tief steckt das Teil
            # im Bild in den Backen.
            self._fuellt = True
            self.felder_spannung["gespannt"].setText(dezimal(f"{auf.tiefe:g}"))
            self._fuellt = False
        self._spannmittel_anbieten()
        self._tisch_zeigen()  # das Spannmittel steht im 3D um das Rohteil

    def _spannung_geaendert(self):
        """Die Spanntiefe gilt auch für die Aufspannung (Backen und Nullpunkt)."""
        super()._spannung_geaendert()
        if not hasattr(self, "wahl_spannmittel"):
            return  # noch im Aufbau
        auf = self._jetzige_aufspannung()
        if self._fuellt or auf is None or getattr(self, "geschlossen", False):
            return
        auf.spanntiefe = self._gespannt()
        self._aufspannung_setzen(auf)

    def spannmittel_fenster(self):
        """„Spannmittel …“: die Sammlung bearbeiten; danach die Auswahl neu."""
        from . import gui_spannmittel

        job = rw.grundjob_von(self.job) if self.job is not None else None
        dialog = gui_spannmittel.oeffne(job)

        def danach():
            self._beta_sammlung = None
            if job is not None:
                self._beta_aufspannung = sm.aufspannung(job)
            self._spannmittel_anbieten()

        dialog.finished.connect(lambda _e: danach())
        return dialog

    def _mit_strategie(self, block, zeile):
        """Die Zeile mit dem Fräser, darunter die Auswahl „Strategie“ des 3D-Schruppens und der
        Satz zum gewählten Weg (Manuel, 2026-12-19: „schau das C der standart ist aber man andere
        sachen irgendwie auch auswählen kann“) – gleich in der Karte, nicht erst hinter „Werte
        ändern“: dieselbe Liste wie im Block (ein Modell), die Wahl hin und her. Die Zeile bei
        den Werten entfällt dafür."""
        gruppe = QtGui.QWidget()
        aufbau = QtGui.QVBoxLayout(gruppe)
        aufbau.setContentsMargins(0, 0, 0, 0)
        aufbau.setSpacing(4)
        aufbau.addWidget(zeile)
        wahl_zeile = QtGui.QWidget()
        wahl_aufbau = QtGui.QHBoxLayout(wahl_zeile)
        wahl_aufbau.setContentsMargins(16, 0, 0, 0)
        etikett = QtGui.QLabel(tr("ba.r3.strategie"))
        etikett.setToolTip(tr("ba.r3.strategie.tooltip"))
        wahl_aufbau.addWidget(etikett)
        wahl = QtGui.QComboBox()
        wahl.setModel(block.wahl_strategie.model())
        wahl.setToolTip(tr("ba.r3.strategie.tooltip"))
        wahl.setCurrentIndex(block.wahl_strategie.currentIndex())
        wahl.activated.connect(lambda i, b=block: b.wahl_strategie.setCurrentIndex(i))
        block.wahl_strategie.currentIndexChanged.connect(
            lambda i, w=wahl: w.setCurrentIndex(i) if w.currentIndex() != i else None
        )
        wahl_aufbau.addWidget(wahl, 1)
        aufbau.addWidget(wahl_zeile)
        satz = _grau()
        satz_zeile = QtGui.QHBoxLayout()
        satz_zeile.setContentsMargins(16, 0, 0, 0)
        satz_zeile.addWidget(satz)
        aufbau.addLayout(satz_zeile)
        block.strategie_karte = wahl
        block.strategie_satz_karte = satz
        for doppelt in (block.wahl_strategie, block.strategie_etikett, block.strategie_satz):
            doppelt.hide()
        block._strategie_zeigen()
        return gruppe

    def _werte_klappen(self, klapp, huelle, offen):
        klapp.setArrowType(QtCore.Qt.DownArrow if offen else QtCore.Qt.RightArrow)
        huelle.setVisible(offen)

    # --- Schritte -------------------------------------------------------------------------

    def _abschnitt_seite(self, a, vorwaerts=True):
        """Die Seite des Abschnitts `a` – oder der nächste mit passender Strategie."""
        reihe = ABSCHNITTE[a:] if vorwaerts else tuple(reversed(ABSCHNITTE[: a + 1]))
        for b in reihe:
            if self._abschnitt_hat_etwas(b):
                return ERSTER_ABSCHNITT + b
        return ERSTER_ABSCHNITT + a

    def _abschnitt_hat_etwas(self, a):
        if a == SCHRUPPEN and getattr(self, "_beta_geschwenkt", None):
            return True  # der Satz, dass es in der Ebene drankommt
        if a == SCHRUPPEN and self.job is not None and self._rinne(vr.modell(self.job).Shape):
            return True  # die Frage „Wie soll die Rinne werden?“ – auch wenn nichts schruppt
        if a == SCHRUPPEN and self.job is not None and self._nut_breit(vr.modell(self.job).Shape):
            return True  # die Frage „Wie soll die Nut werden?“
        return any(b.moeglich and abschnitt(b) == a for b in self.bloecke)

    def _aktueller_abschnitt(self):
        return self._seite - ERSTER_ABSCHNITT if self._seite >= ERSTER_ABSCHNITT else None

    def _vor_anlegen(self):
        """Angelegt wird nur in der Übersicht (Manuel, 2026-11-11: „wie kann man etwas anlegen das
        noch nicht durchgeklickt ist ??“ – „Anlegen“ in jedem Schritt las sich so; gewählt: nur in
        der Übersicht). Davor heißt der Knopf oben „Weiter“."""
        return getattr(self, "_seite", 0) < UEBERSICHT

    def _unten_fehlt(self):
        """„Neue Aufspannung“, und noch ist nicht gesagt, welche Fläche jetzt unten liegt."""
        return self._beta_umspannen and not self._beta_unten_klar

    def _anleitung_aufspannung(self):
        """Der eine Satz über Schritt 1."""
        if self.nur_vierachs():
            return tr("beta.anleitung.drehmaschine")
        if self._unten_fehlt():
            return tr("beta.anleitung.umspannen")
        if self.job is not None:
            return tr("beta.anleitung.aufspannung")
        if self._einziges_teil() is not None:
            return tr("beta.anleitung.ein_teil")
        return tr("beta.anleitung.teil")

    def _weiter_geht(self):
        """Ob „Weiter“ geht – und wenn nicht, warum (ein Satz)."""
        if self.nur_vierachs():
            return False, ""
        if self._seite == 0:
            if self._unten_fehlt():
                return False, tr("beta.anleitung.umspannen")
            # „Weiter“ bestätigt, was zu sehen ist (Manuel, 2026-11-11, Frage 1: „ja“): Das Teil
            # liegt im 3D auf der Platte, wie der Assistent es annimmt – wer es anders will, klickt
            # vorher die untere Fläche an. Ohne Job geht es mit dem einzigen Teil des Dokuments.
            return (self.job is not None or self._einziges_teil() is not None), ""
        if self.job is None:
            return False, ""
        if self._seite == 1:
            if not self.gewaehlte:
                return False, tr("beta.warum.flaechen")
            if self._beta_fehlende and frozenset(self.gewaehlte) not in self._beta_tasche_ok:
                return False, tr("beta.warum.tasche")
        return self._naechste_seite() is not None, ""

    def _naechste_seite(self):
        if self._seite < ERSTER_ABSCHNITT:
            if self._seite == 0:
                return 1
            return self._abschnitt_seite(SCHRUPPEN, vorwaerts=True)
        if self._seite >= UEBERSICHT:
            return None
        a = self._seite - ERSTER_ABSCHNITT
        for b in ABSCHNITTE[a + 1 :]:
            if self._abschnitt_hat_etwas(b):
                return ERSTER_ABSCHNITT + b
        # Jeder Weg endet in der Übersicht (Manuel, 2026-11-11, auf die Frage dazu: „ja“): die
        # Wege farbig im Teil, je Bearbeitung Werkzeug und Zeit – auch Schritt für Schritt.
        # „Anlegen“ bleibt in jedem Schritt.
        return UEBERSICHT

    def seite_zeigen(self, nummer):
        if not hasattr(self, "_beta_seiten"):  # noch im Aufbau (BearbeitungPanel.__init__)
            return super().seite_zeigen(min(int(nummer), 2))
        self._seite = max(0, min(int(nummer), len(self.seiten) - 1))
        vorwahl = getattr(self, "_beta_vorwahl", None)
        if self._seite == 1 and vorwahl and self.job is not None and not self.gewaehlte:
            # Umgespannt: die Flächen, die in der Aufspannung davor nicht gingen und jetzt von oben
            # gehen (die Rundungen am Boden einer Tasche „sieht“ der Zugang von oben nicht – nach
            # dem Umspannen hingen sie nach unten).
            self._beta_vorwahl = None
            jetzt = self._von_oben_erreichbar()
            self.gewaehlte = [n for n in vorwahl if n != self._unten and n in jetzt]
            if self.gewaehlte:
                self._flaechen_zeigen()
                self.vorschau_starten()
        for i, seite in enumerate(self.seiten):
            seite.setVisible(i == self._seite)
        self._spiel_anhalten()
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        if gezeigt and gezeigt[0] == "block":
            self._bahnvorschau.weg()  # die einzeln gezeigte Strategie gehört zu ihrem Schritt
        self._beta_nur = None
        self._uebersicht_wege([])  # jede Seite zeigt ihre eigenen Wege (_zeitbalken_setzen)
        if self._farben_basis is not None:
            self._farben_neu()  # die Übersicht färbt mehr als die Schritte
        namen = [tr("ba.schritt.aufspannung"), tr("beta.schritt.flaechen")]
        namen += [*_abschnitt_namen(), tr("beta.schritt.uebersicht")]
        self.schritt_text.setText(tr("beta.schritt", name=namen[self._seite]))
        # Eine Überschrift statt zwei: Der Name des Schritts steht oben neben „?“ – „Bearbeitung:
        # Teil im Quader oder Zylinder“ darüber sagte in jedem Schritt dasselbe (der Titel des
        # Fensters nennt „Bearbeitung“ schon).
        ueberschrift = self.kopf.findChild(QtGui.QLabel)
        if ueberschrift is not None:
            ueberschrift.setText(self.schritt_text.text())
            ueberschrift.setFont(self.schritt_text.font())
            self.schritt_text.hide()
        self.schrittleiste.setText(self._schrittleiste())
        if self.zu_aendern is None:
            anleitungen = [
                self._anleitung_aufspannung(),
                tr("beta.anleitung.flaechen"),
                tr("beta.anleitung.schruppen"),
                tr("beta.anleitung.loecher"),
                tr("beta.anleitung.schlichten"),
                tr("beta.anleitung.kanten"),
                tr("beta.anleitung.uebersicht"),
            ]
            self.anleitung.setText(anleitungen[self._seite])
            self.anleitung.setVisible(True)
        if self._seite == 0 and self.job is not None and not self._aufspannung_fest():
            # Gleich bereit: der nächste Klick ist die Fläche, die unten liegt.
            if not self._beta_unten_klar:
                self.knopf_unten_waehlen.setChecked(True)
        elif self.knopf_unten_waehlen.isChecked():
            self.knopf_unten_waehlen.setChecked(False)
        self._hinlegen_zeigen()
        if self._seite == ERSTER_ABSCHNITT + SCHRUPPEN:
            self._werkzeuge_zeigen()
        if self._seite == 0 and self.job is None:
            einziges = self._einziges_teil()
            if einziges is not None:
                self.teil_text.setText(einziges.Label)  # es gibt nur dieses – kein „anklicken“
        self._rohteil_kurz_zeigen()
        self._beta_knoepfe()
        self.nichts_angehakt.hide()

    def _tisch_zeigen(self):
        """Schritt 1 zeigt, wie das Teil liegt: eine Platte unter dem Rohteil (vor dem Job unter
        dem Teil, wie es modelliert ist) mit einem Pfeil nach +X – statt es in Worten zu fragen.
        Wer es sieht, klickt nur, wenn es nicht stimmt. Nicht an der Drehmaschine (dort ist es
        eine Stange im Futter), nicht beim Ändern und nicht in der Ebene einer Kette."""
        if not hasattr(self, "_beta_seiten"):
            return
        box = None
        if (
            getattr(self, "_seite", 0) == 0
            and not getattr(self, "geschlossen", False)
            and self.zu_aendern is None
            and not self.nur_vierachs()
            and not self._ebene_der_kette()
        ):
            box = self._tisch_kasten()
        if box is None:
            if self._tisch is not None:
                self._tisch.weg()
            return
        if self._tisch is None:
            from . import gui_tisch

            self._tisch = gui_tisch.Tisch(self.doc)
        # Mit gewähltem Spannmittel steht das Rohteil darin (sm.koerper_im_job, wie die Kollision
        # es nimmt) – sonst liegt es auf der Platte.
        auf = sm.aufspannung(self.job) if self.job is not None else None
        gewaehlt = getattr(self, "_beta_aufspannung", None)
        if auf is not None:
            job = self.job
            self._tisch.zeigen(box, repr(auf.als_dict()), lambda: sm.koerper_im_job(job))
        elif gewaehlt is not None and gewaehlt.spannmittel is not None:
            # Gewählt, bevor es den Job gibt: schon jetzt um das Teil, wie es liegt (Manuel,
            # 2026-11-28: „ich hab jetzt mal den schunk ausgewählt … bekommen wir das hin das der
            # angezeigt wird ??? und das das bauteil dann auch drinnen eingespannt ist“).
            self._tisch.zeigen(
                box, repr(gewaehlt.als_dict()), lambda: sm.koerper_am_kasten(gewaehlt, box)
            )
        else:
            self._tisch.zeigen(box)

    def _tisch_kasten(self):
        """(xmin, ymin, zmin, xmax, ymax, zmax) dessen, was auf dem Tisch liegt: das Rohteil des
        Jobs, sonst das einzige Teil des Dokuments – None ohne beides."""
        form = None
        if self.job is not None:
            form = getattr(getattr(self.job, "Stock", None), "Shape", None)
            if form is None or form.isNull():
                form = vr.modell(self.job).Shape
        else:
            teil = self._einziges_teil()
            form = teil.Shape if teil is not None else None
        if form is None or form.isNull() or not form.BoundBox.isValid():
            return None
        b = form.BoundBox
        return (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)

    def _vor_dem_schliessen(self):
        self._spiel_anhalten()
        if self._tisch is not None:
            self._tisch.weg()
        super()._vor_dem_schliessen()

    def _schrittleiste(self):
        """„✓ Aufspannung › **Flächen** › Schruppen …“ – ohne die Schritte, die nichts haben."""
        teile = []
        dunkel = farben.dunkel()
        schleier = LEISTE_SCHLEIER[1 if dunkel else 0]
        aktiv_farbe = farben.schrift("#60a5fa" if dunkel else "#1d4ed8", schleier)
        erledigt_farbe = farben.schrift(farben.GRUEN, schleier)
        kurz = [
            tr("ba.schritt.aufspannung"),
            tr("beta.schritt.flaechen"),
            *_abschnitt_namen(),
            tr("beta.schritt.uebersicht"),
        ]
        for i, name in enumerate(kurz):
            escaped = html.escape(name)
            if i == self._seite:
                teile.append(f'<b style="color: {aktiv_farbe};">{escaped}</b>')
                continue
            ohne = ERSTER_ABSCHNITT <= i < UEBERSICHT and self.job is not None
            if not ohne or self._abschnitt_hat_etwas(i - ERSTER_ABSCHNITT):
                if i < self._seite:
                    teile.append(f'<span style="color: {erledigt_farbe};">✓&nbsp;{escaped}</span>')
                else:
                    teile.append(escaped)
        return " › ".join(teile)

    def _beta_knoepfe(self):
        self._hinlegen_zeigen()
        geht, warum = self._weiter_geht()
        self.flaechen_liste.setToolTip(self.flaechen_text.text())
        self.schrittleiste.setToolTip(self.rohteil_kurz.text())
        self.knopf_zurueck.setVisible(self._seite > 0 and self._seite > self._erste_erlaubte())
        naechste = self._naechste_seite()
        lathe = self.nur_vierachs()
        weiter_da = (self._seite < ERSTER_ABSCHNITT or naechste is not None) and not lathe
        self.knopf_weiter.setVisible(weiter_da)
        am_ende = self._seite == UEBERSICHT  # dort stehen „Anlegen“ und „… Teil umspannen …“
        self.beispiel_box.setVisible(self._seite >= ERSTER_ABSCHNITT and self._ohne_fraeser())
        alles_da = (
            self._seite < ERSTER_ABSCHNITT
            and (self.job is not None or self._einziges_teil() is not None)
            and self.zu_aendern is None
            and self._beta_ab is None
            and not lathe
            and not self._ebene_der_kette()
        )
        self._lathe_step(lathe)
        self.knopf_alles.setVisible(alles_da)
        # Genau ein Primärknopf pro Schritt: „Alles vorschlagen →“ wenn sichtbar, sonst „Weiter →“
        # (und in der Übersicht „Anlegen“).
        stil_setzen(self.knopf_weiter, primaer_knopf_stil() if (weiter_da and not alles_da) else "")
        stil_setzen(self.knopf_fertig, primaer_knopf_stil() if am_ende else "")
        # Nicht grau, weil etwas fehlt (Arbeitsregeln, Abschnitt 8): Der Klick zeigt, was fehlt
        # (_warum_betonen). Grau nur ohne Teil – das sagt Schritt 1.
        self.knopf_weiter.setEnabled(geht or bool(warum))
        self.knopf_weiter.setToolTip(warum or tr("beta.weiter.tooltip"))
        if self._seite == 0 and self.zu_aendern is None:
            self.anleitung.setText(self._anleitung_aufspannung())
        self.warum_text.setText(warum)
        # Der Grund steht erst da, wenn „Weiter“ geklickt wurde und nicht ging (_warum_betonen) –
        # nicht als Mahnung von Anfang an: Die Frage zur Tasche steht mit ihren Knöpfen schon da.
        # Und nicht noch einmal in Orange, wenn er schon als Anleitung oben steht.
        gezeigt = bool(warum) and warum == getattr(self, "_beta_warum_gezeigt", None)
        self.warum_text.setVisible(gezeigt and warum != self.anleitung.text())
        for a, leer in self._beta_leer.items():
            leer.setVisible(not self._abschnitt_hat_etwas(a))
        for block in self.bloecke:
            zeile, huelle, klapp = self._beta_werte[block.s.kennung]
            karte, karte_aufbau = self._beta_karten[block.s.kennung]
            an = block.moeglich and block.aktiv()
            karte.setVisible(block.moeglich)
            stil_setzen(karte, _strategie_karte_stil(an))
            if an:
                karte_aufbau.setContentsMargins(9, 7, 9, 7)
            else:
                karte_aufbau.setContentsMargins(4, 2, 4, 2)
            zeile.setVisible(an)
            huelle.setVisible(an and klapp.isChecked())
        self.knopf_fertig.setVisible(self._seite == UEBERSICHT)
        self.knopf_umspannen.setVisible(
            am_ende and self.zu_aendern is None and self.job is not None and not self.nur_vierachs()
        )
        self._knoepfe_beschriften()

    def _lathe_step(self, lathe):
        """At a lathe the stock is a bar and the 4-axis assistant takes over: its button is the
        blue one, and what only counts on a table (vice, face at the bottom, X, stock) is not
        shown."""
        stil_setzen(self.knopf_vierachs, primaer_knopf_stil() if lathe else "")
        if lathe == self._lathe_shown:
            return
        self._lathe_shown = lathe
        self.spannmittel_box.setVisible(not lathe)
        self._rohteil_reihe.setVisible(not lathe)
        if lathe:
            self.rohteil_huelle.hide()
        else:
            self._rohteil_klappen()
        for feld in (self.knopf_unten_waehlen.parentWidget(), self.x_text.parentWidget()):
            raster = feld.parentWidget().layout()
            zeile = raster.getItemPosition(raster.indexOf(feld))[0]
            feld.setVisible(not lathe)
            raster.itemAtPosition(zeile, 0).widget().setVisible(not lathe)

    def _knoepfe_beschriften(self):
        super()._knoepfe_beschriften()
        # „Weiter“ oben geht, wann „Weiter“ unten geht (Manuel, 2026-11-28: „warum ist das obere
        # weiter ausgegraut und unten nicht ??“ – oben wartete es noch auf einen Job, den erst
        # „Weiter“ anlegt).
        oben = self.knopf_anlegen()
        if oben is not None and self.zu_aendern is None and self._vor_anlegen():
            geht, warum = self._weiter_geht()
            lathe = self.nur_vierachs()
            oben.setEnabled(geht or bool(warum) or lathe)
            if lathe:  # the same next step as the blue button (weiter)
                oben.setText(tr("ba.maschine.vierachs"))
                oben.setToolTip(tr("ba.maschine.vierachs.tooltip"))
        # „Anlegen und Teil umspannen …“ legt an wie „Anlegen“ – geht also, wann „Anlegen“ geht
        # (ohne Werkzeug war er als einziger noch zu klicken und legte nichts an).
        if hasattr(self, "knopf_umspannen") and hasattr(self, "knopf_fertig"):
            self.knopf_umspannen.setEnabled(self.knopf_fertig.isEnabled())
        if hasattr(self, "anlegen_text"):
            self._zeitbalken_setzen()
            self._anlegen_zeigen()

    def _zeitbalken_setzen(self):
        """Je Strategie ihre Zeit als Balken, gemessen an der längsten ihres Schritts; ihr grauer
        Satz (und beim Schruppen das Ziel) als Tooltip. Das Ziel selbst steht nicht mehr als Satz
        über dem Schritt."""
        self.ziel_text.hide()
        groesste = {}
        for block in self.bloecke:
            if block.moeglich and block.zeit is not None:
                a = abschnitt(block)
                groesste[a] = max(groesste.get(a, 0.0), block.zeit)
        ziel = _ohne_marken(self.ziel_text.text())
        # Im gezeigten Schritt hat jede angehakte Strategie ihre Farbe: Ihr Balken trägt sie, und
        # ihre Wege stehen in dieser Farbe im Teil (_schritt_wege) – der Schritt zeigt, was er tut.
        from . import gui_bahnvorschau as gb

        hier = self._aktueller_abschnitt()
        self._beta_farben, bahnen = {}, []
        if hier is not None and hier <= KANTEN:
            for block in self.bloecke:
                if abschnitt(block) == hier and block.moeglich and block.aktiv():
                    nummer = len(self._beta_farben)
                    self._beta_farben[block.s.kennung] = nummer
                    if block.vorschau is not None:
                        bahnen.append((block.vorschau, gb.farbe(nummer), block.s.kennung))
            self._schritt_wege(bahnen)
        for block in self.bloecke:
            balken = self._beta_balken.get(block.s.kennung)
            if balken is None:
                continue
            zeit = block.zeit if block.moeglich else None
            nummer = self._beta_farben.get(block.s.kennung)
            farbe = gb.farbe_hex(nummer) if nummer is not None else None
            balken.setzen(zeit, groesste.get(abschnitt(block), 0.0), block.aktiv(), farbe)
            saetze = [_ohne_marken(block.ergebnis.text()), _ohne_marken(block.material.text())]
            if abschnitt(block) == SCHRUPPEN:
                saetze.append(ziel)
            tooltip = "\n".join(s for s in saetze if s)
            balken.setToolTip(tooltip)
            an = block.aktiv()
            balken.setVisible(zeit is not None and an)
            grund = self._beta_grund[block.s.kennung]
            halbsatz = (
                saetze[0].rsplit(" – ", 1)[1] if zeit is not None and " – " in saetze[0] else ""
            )
            grund.setText(halbsatz)
            grund.setToolTip(tooltip)
            grund.setVisible(bool(halbsatz) and not an)

    def _anlegen_zeigen(self):
        """„Anlegen legt an: Räumen (T1, 2 min), Kontur (T1, 1 min) – zusammen etwa 3 min.
        Später: 3D-Schlichten.“ – nur ab dem Schruppen."""
        a = self._aktueller_abschnitt()
        if a is None or self.zu_aendern is not None:
            self.anlegen_text.hide()
            return
        von = self._beta_ab or 0
        jetzt, spaeter, zeit = [], [], 0.0
        for block in self._in_anlege_reihe(self.aktive_bloecke()):
            if not block.moeglich:
                continue
            if von <= abschnitt(block) <= a:
                fraeser = block.fraeser()
                nummer = getattr(fraeser, "nummer", None)
                teile = [f"T{nummer}"] if nummer is not None else []
                if block.zeit is not None:
                    teile.append(tr("beta.anlegen.minuten", min=_zehntel(block.zeit)))
                    zeit += block.zeit
                jetzt.append(
                    f"{self._name_im_job(block)} ({', '.join(teile)})"
                    if teile
                    else self._name_im_job(block)
                )
            elif abschnitt(block) > a:
                spaeter.append(block.s.titel())
        nur_ebene = not jetzt and bool(self._beta_geschwenkt)
        if nur_ebene:
            # Hier ist nichts angehakt, aber „Anlegen“ legt die Ebene an und öffnet ihren
            # Assistenten – der Satz „legt hier nichts an“ stand daneben und widersprach.
            text = tr("beta.anlegen.ebene")
            self.knopf_fertig.setText(tr("beta.anlegen.ebene.knopf"))
            self.knopf_fertig.setToolTip(tr("beta.anlegen.ebene"))
        elif not jetzt:
            text = tr("beta.anlegen.nichts")
        elif zeit > 0:
            text = tr("beta.anlegen.liste", liste=", ".join(jetzt), min=dezimal(f"{zeit:.1f}"))
        else:
            text = tr("beta.anlegen.liste_ohne_zeit", liste=", ".join(jetzt))
        if spaeter:
            text += " " + tr("beta.anlegen.spaeter", liste=", ".join(spaeter))
        self.anlegen_text.setToolTip(text)
        if jetzt and zeit > 0 and not nur_ebene:
            # Die Liste steht schon da – als Haken mit Zeitbalken. Hier nur die Summe.
            text = tr("beta.anlegen.kurz", min=dezimal(f"{zeit:.1f}"))
        self.anlegen_text.setText(text)
        self.anlegen_text.show()
        self.beispiel_box.setVisible(self._seite >= ERSTER_ABSCHNITT and self._ohne_fraeser())
        if self._seite == UEBERSICHT:
            self.anlegen_text.hide()  # dasselbe steht dort als Tabelle
            if not self.vorschau_laeuft() and not self._ohne_fraeser():
                self._nicht_machbares_abhaken()
            self._uebersicht_zeigen()

    def alles_vorschlagen(self):
        """Der kurze Weg: alles, was in dieser Aufspannung von oben geht (aus_der_aufspannung),
        mit den Strategien und Werkzeugen, die der Assistent auch in den Schritten vorschlägt –
        und gleich zur Übersicht. Ohne Antwort zur Lage gilt „Liegt wie im Modell“. Angelegt wird
        erst mit „Anlegen“; „Zurück“ führt in die Schritte."""
        if not self._mit_einzigem_teil_beginnen() or self.nur_vierachs():
            return
        if self._unten_fehlt():
            self._warum_betonen()  # umgespannt: erst die Fläche, die jetzt unten liegt
            return
        if not (self._beta_unten_klar or self._aufspannung_fest()):
            self.wie_modelliert()
        self._beta_nicht_dabei = {}
        self._beta_vorbelegt = True
        if not self._alles_waehlen():
            self.seite_zeigen(1)  # dort steht je Fläche, warum sie hier nicht geht
            return
        _KURZER_WEG["an"] = True  # gilt auch für die Ebenen, die „Anlegen“ danach öffnet
        self.seite_zeigen(UEBERSICHT)

    def _nicht_machbares_abhaken(self):
        """In der Übersicht: Was sich nicht anlegen lässt (kein passendes Werkzeug, zu kurz …),
        verliert den Haken und steht unter „Nicht dabei“ mit seinem Satz – „Anlegen“ geht für
        den Rest. Sonst sperrte eine einzige rote Zeile den ganzen Vorschlag."""
        von = self._beta_ab or 0
        raus = [
            b
            for b in self.aktive_bloecke()
            if b.moeglich
            and abschnitt(b) >= von
            and b.vorschau is None
            and b.hinweis.text()
            and not b.kann_anlegen()
        ]
        if not raus:
            return
        self._fuellt = True
        try:
            for block in raus:
                self._beta_nicht_dabei[block.s.kennung] = (block.s.titel(), block.hinweis.text())
                block.haken.setChecked(False)
                block.zustand_zeigen()
        finally:
            self._fuellt = False
        self.vorschau_starten()

    def _unfertig_ohne(self):
        return tuple(self._beta_nicht_dabei)

    def _nicht_dabei_offen(self):
        """„Nicht dabei“ ohne die Strategien, deren Flächen jetzt ein anderer angehakter Block
        fertig macht: Nach „Bohrer Ø 6,6 anlegen“ bohrt „Bohren“ die Löcher – rot „Bohrung fräsen:
        … kleiner als der Fräser“ stand trotzdem noch da, als fehle etwas (Alltagsteile Leiste,
        Prisma, Anschlussklotz, 2026-11-27).

        Gemerkt je Stand (Wahl, Haken, Vorschauen), und je Eintrag nur so viele Blöcke gefragt, bis
        seine Flächen gedeckt sind, die billigen zuerst: Jede Übersicht rechnete sonst
        _fertige_flaechen aller Blöcke neu – das Fenster stand 1,7 s (Leiste) bzw. 2,7 s
        (Beispiel dichtnut_deckel, _schlichten_danach_zusatz) statt 0,6 / 0,85 s (Zweifler
        2026-11-27)."""
        if not self._beta_nicht_dabei or self.job is None:
            return dict(self._beta_nicht_dabei)
        aktive = list(self.aktive_bloecke())
        stand = (
            id(self.job),
            tuple(self.gewaehlte),
            tuple(sorted(self._beta_nicht_dabei.items())),
            # Neue Werte rechnen eine neue Vorschau (eine neue id) – werte() selbst wäre teuer.
            tuple((b.s.kennung, id(b.vorschau), b.hinweis.text()) for b in aktive),
        )
        merk = getattr(self, "_nicht_dabei_merk", None)
        if merk is not None and merk[0] == stand:
            return dict(merk[1])
        try:
            form = vr.modell(self.job).Shape
            nach_kennung = {b.s.kennung: b for b in self.bloecke}
            teuer = {self.plan, self.raeumen, self.schlichten_danach}
            reihe = [b for b in aktive if b not in teuer] + [b for b in aktive if b in teuer]
            gefragt, fertig = set(), set()
            offen = {}
            for kennung, eintrag in self._beta_nicht_dabei.items():
                block = nach_kennung.get(kennung)
                flaechen = set(self._flaechen(block, form)) if block is not None else set()
                for anderer in reihe:
                    if not flaechen or flaechen <= fertig:
                        break
                    if anderer not in gefragt:
                        gefragt.add(anderer)
                        fertig |= set(self._fertige_flaechen(anderer, form))
                if not flaechen or not flaechen <= fertig:
                    offen[kennung] = eintrag
        except Exception:  # noqa: BLE001 – lässt sich nicht nachrechnen: alle, wie bisher
            offen = dict(self._beta_nicht_dabei)
        # Die Vorschauen mit gemerkt: Solange sie leben, bekommt keine neue ihre id.
        self._nicht_dabei_merk = (stand, dict(offen), [b.vorschau for b in aktive])
        return offen

    def _ohne_fraeser(self):
        """Hat die Werkzeugverwaltung für das, was angehakt ist, gar keinen Fräser (neu
        installiert)? Dann sagt es jede Strategie mit demselben Satz."""

        satz = tr("va.planfraeser.keiner")
        # Was räumen, planen, Konturen fräsen kann – nicht ein Senker, Gewindebohrer, Fasenfräser
        # (nach „Kegelsenker anlegen“ in einer leeren Verwaltung verschwand sonst der Kasten,
        # obwohl kein Fräser da war; Zweifler 2026-11-27).
        if self.bibliothek is not None and self.bibliothek.hat_fraeser():
            # Es gibt Fräser – nur keinen für diese Strategie (ein Kugelfräser für die Kehle):
            # „Beispiel-Werkzeuge anlegen“ legte sonst die Starterkiste ein zweites Mal an (T8–T11).
            return False
        return any(b.moeglich and b.aktiv() and satz in b.hinweis.text() for b in self.bloecke)

    def beispielwerkzeuge_anlegen(self):
        """Legt die vier Beispiel-Fräser (werkzeuge.starterkiste: Ø 12, Planfräser Ø 50, Ø 6, Ø 20 mit
        angenommenen Schnittwerten) in die Werkzeugverwaltung – auf freie Nummern, was schon da
        ist, bleibt – und rechnet den Vorschlag damit neu."""
        from . import werkzeuge as wz

        bibliothek = wz.Bibliothek.laden()
        bibliothek.beispiele_dazu(wz.starterkiste())
        bibliothek.speichern()
        self._beta_nicht_dabei = {}
        self._werkzeuge_gespeichert()
        if self.job is not None and self.gewaehlte:
            # Mit Werkzeugen neu vorschlagen: Haken und je Strategie der passende Fräser.
            self._haken_vorschlagen(vr.modell(self.job).Shape)
            self.vorschau_starten()
        self._beta_knoepfe()

    def _name_im_job(self, block):
        """What the operation of `block` will be called in the job, without its tool: the overview,
        the window after “Create” and the tree then show the same words."""
        if block is self.restraeumen:
            return tr("ra.name", werkzeug="").strip()
        bahn = block.vorschau
        if block is not self.schlichten_danach or bahn is None:
            return block.s.titel()
        namen = set()
        if getattr(bahn, "boden", None) is not None:
            namen.add(tr("ba.schlichten_danach.boden_name", werkzeug=""))
        if getattr(bahn, "kontur_waende", None) and self.raeumen.aktiv():
            namen.add(tr("ba.raeumen.schlichten_name", werkzeug=""))
        elif getattr(bahn, "kontur_waende", None):
            namen.add(tr("ba.nut.schlichten_name", werkzeug=""))
        if getattr(bahn, "ring", None) is not None or getattr(bahn, "eng", None) is not None:
            namen.add(tr("ba.nut.schlichten_name", werkzeug=""))
        return namen.pop().strip() if len(namen) == 1 else block.s.titel()

    def _uebersicht_zeigen(self):
        """Die Übersicht: je Bearbeitung, die „Anlegen“ anlegt, eine Zeile in der Farbe ihrer Wege
        im Teil, mit Werkzeug und Zeit, und die Summe. Ein Klick auf eine Zeile zeigt nur ihre
        Wege. Was nicht fertig wird oder von oben nicht geht, steht als Farbe im Teil – die Zeile
        dazu trägt dieselbe Farbe statt einer Liste „Face1, Face2 …“."""
        from . import gui_bahnvorschau as gb
        from . import werkzeuge as wz

        zeilen, summe, achtung, bahnen, spiel, dauern = [], 0.0, [], [], [], []
        schrift = self.uebersicht_text.palette().color(QtGui.QPalette.WindowText).name()
        von = self._beta_ab or 0  # „Weiter bearbeiten“: was davor liegt, ist schon angelegt
        for block in self._in_anlege_reihe(self.aktive_bloecke()):
            if not block.moeglich or abschnitt(block) < von:
                continue
            fraeser = block.fraeser()
            werkzeug = ""
            if fraeser is not None:
                nummer = getattr(fraeser, "nummer", None)
                werkzeug = (f"T{nummer} " if nummer is not None else "") + wz.anzeigename(fraeser)
            if block.zeit is not None:
                zeit = tr("beta.anlegen.minuten", min=_zehntel(block.zeit))
                summe += block.zeit
            else:
                zeit = "…"
            kennung, farbe = block.s.kennung, gb.farbe_hex(len(zeilen))
            if block.vorschau is not None:
                bahnen.append((block.vorschau, gb.farbe(len(zeilen)), kennung))
                radius = float(getattr(fraeser, "durchmesser", 0.0) or 0.0) / 2.0
                spiel.append((block.vorschau, gb.farbe(len(zeilen)), kennung, radius))
            blass = self._beta_nur not in (None, kennung)
            ziel = f"href='{ZEIGE}{kennung}' style='text-decoration: none; color: "
            # Die Zeit auch als Balken (BALKEN_ZEICHEN Zeichen für die längste): Was am längsten
            # dauert, sieht man. Der Platzhalter wird gefüllt, wenn alle Zeiten da sind.
            dauern.append(block.zeit or 0.0)
            zeilen.append(
                f"<tr><td><a {ziel}{BLASS if blass else farbe};'>■</a>&nbsp;</td>"
                f"<td><a {ziel}{farben.GRAU if blass else schrift};'>"
                f"<b>{html.escape(self._name_im_job(block))}</b></a>&nbsp;&nbsp;</td>"
                f"<td>{html.escape(werkzeug)}&nbsp;&nbsp;</td>"
                f"<td><span style='color: {BLASS if blass else farbe};'>"
                f"{{balken{len(dauern) - 1}}}</span>&nbsp;</td>"
                f"<td align='right'>{html.escape(zeit)}</td></tr>"
            )
            bahn = block.vorschau
            if bahn is not None and getattr(bahn, "haelt", True) is False:
                # Keine Bahn hält die Last (Räumen): Das stand nur in der Ergebniszeile des Blocks,
                # die Übersicht schwieg – angehakt, „Anlegen“ ging (Alltagsteil, 2026-11-27: bis
                # 8,2 ae am Ø 12, „Bruchgefahr“).
                last = (getattr(bahn, "ueberlastet", None) or {}).get(bahn.variante, 0.0)
                achtung.append(
                    html.escape(
                        tr(
                            "ra.warnung.last",
                            operation=block.s.titel(),
                            last=dezimal(f"{last:.1f}"),
                        )
                    )
                )
            if bahn is not None and block is self.rest:
                satz = ko.nicht_ueberall(bahn, float(self._davor_durchmesser() or 0.0) / 2)
                if satz:
                    achtung.append(f"<b>{html.escape(block.s.titel())}:</b> {html.escape(satz)}")
            hinweis = _ohne_marken(block.hinweis.text())
            if hinweis and tr("va.planfraeser.keiner") in block.hinweis.text():
                continue  # dafür steht der Knopf „Beispiel-Werkzeuge anlegen“ darunter
            if hinweis:
                achtung.append(f"<b>{html.escape(block.s.titel())}:</b> {html.escape(hinweis)}")
        laengste = max(dauern, default=0.0)
        for nummer, dauer in enumerate(dauern):
            zeichen = max(1, round(BALKEN_ZEICHEN * dauer / laengste)) if laengste > 0 else 0
            zeilen[nummer] = zeilen[nummer].replace(f"{{balken{nummer}}}", "▬" * zeichen)
        rest = self._uebersicht_rest()
        unterkante = self._uebersicht_unterkante()
        mit_ebene = bool(self._beta_geschwenkt and self.ebene_text.text())
        if zeilen:
            if self.vorschau_laeuft():
                zeilen.append(
                    f"<tr><td></td><td colspan='4'><i>"
                    f"{html.escape(tr('beta.uebersicht.rechnet'))}</i></td></tr>"
                )
            elif summe > 0:
                zeilen.append(
                    f"<tr><td></td><td colspan='3'>{html.escape(tr('beta.uebersicht.zusammen'))}"
                    f"</td><td align='right'><b>{html.escape(_minuten_text(summe))}</b></td></tr>"
                )
            teile = [f"<table cellspacing='2'>{''.join(zeilen)}</table>"]
            if mit_ebene:
                teile.append(self.ebene_text.text())
        elif mit_ebene:
            # Nichts in diesem Job – aber in einer Ebene, die „Anlegen“ gleich öffnet.
            teile = [self.ebene_text.text()]
        else:
            teile = [html.escape(tr("beta.uebersicht.nichts"))]
        if rest:
            teile.append(f"<span style='color: {REST_FARBE};'>■</span> {html.escape(rest)}")
        fasen = self._uebersicht_fasen()
        if fasen:
            teile.append(f"<span style='color: {UNFERTIG_FARBE};'>■</span> {fasen}")
        if unterkante:
            teile.append(f"<span style='color: {UNTERKANTE_FARBE};'>■</span> {unterkante}")
        nicht_dabei = self._nicht_dabei_offen()
        if nicht_dabei:
            # Der Satz der Strategie mit seinen Verweisen („T1 auf 51 mm ausspannen“, „So
            # einrichten“): Ein Klick hier behebt es, die Strategie kommt wieder dazu.
            nicht = "<br>".join(
                f"<b>{html.escape(titel)}:</b> {_kurz_mit_verweisen(kennung, satz)}"
                for kennung, (titel, satz) in nicht_dabei.items()
            )
            teile.append(
                f"<span style='color: {farben.ROT};'>{html.escape(tr('beta.uebersicht.nicht_dabei'))}"
                f"</span><br>{nicht}"
            )
        if achtung:
            teile.append(
                f"<span style='color: {farben.ROT};'>{html.escape(tr('beta.uebersicht.achtung'))}"
                f"<br>{'<br>'.join(achtung)}</span>"
            )
        # Die ganzen Sätze unter „Nicht dabei“ (dort steht nur der Grund und was ihn behebt).
        self.uebersicht_text.setToolTip(
            "\n\n".join(f"{titel}: {_ohne_marken(satz)}" for titel, satz in nicht_dabei.values())
        )
        # Nennt ein Satz eine Fläche („Face27“), leuchtet sie unter der Maus im Teil auf.
        self.uebersicht_text.setText(mit_flaechen("<br><br>".join(teile), schrift))
        if self._seite == UEBERSICHT and self.zu_aendern is None:
            # „Die Wege stehen farbig im Teil“ nur, wenn es Wege gibt (nicht, wenn hier alles in
            # einer Ebene drankommt).
            self.anleitung.setVisible(bool(bahnen))
        self._beta_bahnen = spiel
        self.knopf_abspielen.setVisible(bool(spiel) and not self.vorschau_laeuft())
        self._uebersicht_wege(bahnen)

    def abspielen(self):
        """„▶ Abspielen“ in der Übersicht: Ein Werkzeug fährt die Wege ab – alle, oder nur die der
        angeklickten Zeile. Noch ein Klick hält es an."""
        from . import gui_bahnvorschau as gb

        if self._beta_spieler is not None and self._beta_spieler.laeuft():
            self._beta_spieler.anhalten()
            return
        bahnen = [(b, f, r) for b, f, k, r in self._beta_bahnen if self._beta_nur in (None, k)]
        if self._beta_spieler is None:
            self._beta_spieler = gb.Abspieler(self.doc)

        def fertig():
            self.knopf_abspielen.setText(tr("beta.uebersicht.abspielen"))

        if self._beta_spieler.starten(bahnen, self._job_zum_teil(), fertig):
            self.knopf_abspielen.setText(tr("beta.uebersicht.anhalten"))

    def _spiel_anhalten(self):
        if self._beta_spieler is not None:
            self._beta_spieler.anhalten()

    def _schritt_wege(self, bahnen):
        """Die Wege der angehakten Strategien des gezeigten Schritts im Teil, jede in der Farbe
        ihres Balkens. Hat jemand mit „Vorschau“ eine einzelne Strategie oder den Weg einer Frage
        gewählt, bleibt das stehen. Während neu gerechnet wird, bleiben die alten Wege, bis die
        neuen da sind (sonst flackerte es bei jedem Tastendruck)."""
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        if gezeigt and gezeigt[0] != "uebersicht":
            return
        if not bahnen and self.vorschau_laeuft():
            return
        self._beta_nur = None
        self._uebersicht_wege(bahnen)

    def _block_zeigen(self, block):
        """„Vorschau“ neben einem Haken: nur die Wege dieser Strategie, in ihrer Farbe – noch ein
        Klick zeigt wieder alle des Schritts."""
        from . import gui_bahnvorschau as gb

        if self._bahnvorschau is None:
            self._bahnvorschau = gb.Bahnvorschau(self.doc)
        kennung = ("block", block.s.kennung)
        if self._bahnvorschau.kennung == kennung or block.vorschau is None:
            self._bahnvorschau.weg()
            self._beta_wege_stand = None
            self._vorschau_knoepfe_setzen()
            self._zeitbalken_setzen()
            return
        self._einzeln_zeigen(block)
        self._vorschau_knoepfe_setzen()

    def _einzeln_zeigen(self, block):
        from . import gui_bahnvorschau as gb

        nummer = getattr(self, "_beta_farben", {}).get(block.s.kennung)
        self._bahnvorschau.zeigen(
            ("block", block.s.kennung),
            [block.vorschau],
            self._job_zum_teil(),
            [gb.farbe(nummer)] if nummer is not None else None,
        )

    def _gezeigten_block_erneuern(self):
        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        if not gezeigt or gezeigt[0] != "block":
            return super()._gezeigten_block_erneuern()
        block = next((b for b in self.bloecke if b.s.kennung == gezeigt[1]), None)
        if block is None or block.vorschau is None or not block.aktiv():
            self._bahnvorschau.weg()
            self._beta_wege_stand = None
        else:
            self._einzeln_zeigen(block)
        self._vorschau_knoepfe_setzen()
        return None

    def _uebersicht_wege(self, bahnen):
        """Die Wege der Übersicht im Teil: je Bearbeitung in der Farbe ihrer Zeile – oder nur die
        der angeklickten Zeile (`_beta_nur`). `bahnen` ist [(Vorschau, Farbe, Kennung)]; leer nimmt
        sie weg. Neu gezeichnet wird nur, wenn sich etwas geändert hat."""
        from . import gui_bahnvorschau as gb

        gezeigt = getattr(self._bahnvorschau, "kennung", None)
        unsere = bool(gezeigt) and gezeigt[0] == "uebersicht"
        if self._beta_nur is not None and all(k != self._beta_nur for _b, _f, k in bahnen):
            self._beta_nur = None
        zeige = [(b, f) for b, f, k in bahnen if self._beta_nur in (None, k)]
        if not zeige:
            if unsere:
                self._bahnvorschau.weg()
                self._vorschau_knoepfe_setzen()
            self._beta_wege_stand = None
            return
        # Der Rest an der Unterkante als dicke rote Linie um ihn: der, der am Ende bleibt – oder,
        # ist nur eine Zeile gewählt, der ihrer Bahn.
        if self._beta_nur is None:
            unterkante = self._unterkante_bahn()[1]
            if not any(getattr(b, "unterkante", None) is unterkante for b, _f in zeige):
                unterkante = None
        else:
            unterkante = next((getattr(b, "unterkante", None) for b, _f in zeige), None)
        stand = tuple((id(b), f) for b, f in zeige) + (id(unterkante),)
        if unsere and stand == self._beta_wege_stand:
            return
        if self._bahnvorschau is None:
            self._bahnvorschau = gb.Bahnvorschau(self.doc)
        linien = _unterkante_linien(unterkante)
        rot = gb.farbe_aus_hex(UNTERKANTE_FARBE)
        self._bahnvorschau.zeigen(
            ("uebersicht", self._beta_nur),
            [b for b, _f in zeige] + linien,
            self._job_zum_teil(),
            [f for _b, f in zeige] + [rot] * len(linien),
        )
        self._beta_wege_stand = stand
        self._vorschau_knoepfe_setzen()

    # --- Zeigen statt beschreiben: Farben im Teil ---------------------------------------------

    def _farben_zeigen(self, farben, kanten=None):
        self._farben_basis = (dict(farben or {}), dict(kanten or {}))
        super()._farben_zeigen(self._mit_eigenen_farben(farben), kanten)

    def _farben_neu(self):
        """Färbt das Teil neu – nach dem Rechnen (was nicht fertig wird) und beim Seitenwechsel."""
        if self._farben_basis is not None and self.job is not None:
            flaechen, kanten = self._farben_basis
            super()._farben_zeigen(self._mit_eigenen_farben(flaechen), kanten)

    def _mit_eigenen_farben(self, farben):
        """`farben` (Nummer der Fläche → Farbe) und dazu: orange, was am Ende keine genaue Bahn
        hätte; in der Übersicht violett, was in dieser Aufspannung von oben nicht geht."""
        neu = dict(farben or {})
        if self.job is None or self._ist_stl():
            return neu
        eigene = []
        if getattr(self, "_seite", 0) == 1:
            # Schritt „Flächen“: was zur Tasche der Auswahl noch gehört (die Frage darunter).
            eigene += [(n, TASCHE_FARBE) for n in getattr(self, "_beta_fehlende", None) or ()]
        eigene += [(n, UNFERTIG_FARBE) for n, _k in getattr(self, "_unfertig_liste", None) or ()]
        if getattr(self, "_seite", 0) >= ERSTER_ABSCHNITT:
            # Was in einer eigenen Ebene drankommt (der Satz im Schruppen und in der Übersicht).
            eigene += [(n, EBENE_FARBE) for n in getattr(self, "_beta_geschwenkt", None) or ()]
        if getattr(self, "_seite", 0) == UEBERSICHT:
            eigene += [(n, REST_FARBE) for n in self._rest_flaechen()]
            eigene += [(n, UNFERTIG_FARBE) for n in self._ausgelassene_fasen()]
        for name, farbe in eigene:
            if name.startswith("Face") and name[4:].isdigit():
                neu[int(name[4:]) - 1] = farbe
        return neu

    def _unfertig_zeigen(self, form):
        """Wie im alten Fenster – aber gezeigt statt beschrieben: Die Flächen stehen orange im
        Teil, der Satz nennt nur ihre Zahl (der lange mit den Namen ist sein Tooltip), und der
        Haken, der sie fertig macht, ist ein Knopf."""
        super()._unfertig_zeigen(form)
        self._farben_neu()
        if self.unfertig.isHidden():
            return
        anzahl = len(self._unfertig_liste)
        self.unfertig.setToolTip(self.unfertig.text())
        if anzahl == 1:
            kurz = tr("beta.unfertig.kurz.eine")
        else:
            kurz = tr("beta.unfertig.kurz", anzahl=anzahl)
        self.unfertig.setText(
            f"<span style='color: {UNFERTIG_FARBE};'>■</span> {html.escape(kurz)}"
        )
        bloecke = self._unfertig_haken()
        # Nur, wenn „Nicht dabei“ auch dasteht (_nicht_dabei_offen) – sonst wies der Satz ins
        # Leere (Zweifler 2026-11-27, Anschlussklotz nach „Bohrer … anlegen“).
        if not bloecke and self.unfertig_angebot.isHidden() and self._nicht_dabei_offen():
            self.unfertig.setText(
                self.unfertig.text() + " " + html.escape(tr("beta.unfertig.siehe_nicht_dabei"))
            )
        if bloecke and self.unfertig_angebot.isHidden():
            titel = ", ".join(f"„{b.s.titel()}“" for b in bloecke)
            self.unfertig_satz.setText("")
            self.unfertig_knopf.setText(tr("beta.unfertig.anhaken", bloecke=titel))
            self.unfertig_knopf.setToolTip(tr("beta.unfertig.anhaken.tooltip"))
            self._unfertig_aktion = lambda b=tuple(bloecke): self._unfertige_anhaken(b)
            self.unfertig_angebot.show()

    def _unfertig_haken(self):
        """Die wenigsten Strategien, die alles Unfertige fertig machen – je Fläche die erste, die
        es kann, wenn nicht schon eine gewählte sie mitnimmt. Ohne die unter „Nicht dabei“."""
        wahl = []
        for _name, koennten in self._unfertig_liste:
            if any(b.s.kennung in self._beta_nicht_dabei for b in koennten):
                # Was diese Fläche fertig macht, steht unter „Nicht dabei“ mit dem Klick, der es
                # behebt – „Restschlichten anhaken“ daneben führte in die Irre.
                continue
            if koennten and not any(b in wahl for b in koennten):
                wahl.append(koennten[0])
        return wahl

    def _unfertige_anhaken(self, bloecke):
        for block in bloecke:
            block.haken.setChecked(True)  # wie von Hand: rechnet neu (haken_geklickt)
        self._beta_knoepfe()

    def _uebersicht_verweis(self, ziel):
        """Ein Verweis unter „Nicht dabei“ angeklickt: Die Strategie bekommt ihren Haken wieder und
        führt ihren Verweis aus (ausspannen, die Empfehlung einrichten) – danach rechnet die
        Vorschau neu; geht es dann, steht sie in der Tabelle."""
        if ziel.startswith(ZEIGE):
            # Eine Zeile angeklickt: nur ihre Wege im Teil – noch ein Klick zeigt wieder alle.
            kennung = ziel[len(ZEIGE) :]
            self._beta_nur = None if self._beta_nur == kennung else kennung
            self._uebersicht_zeigen()
            return
        if ziel == FASEN_DAZU:
            self.fasen_dazu()  # wählt sie, hakt „Fase“ an und rechnet neu
            self._beta_knoepfe()
            return
        if not ziel.startswith(VERWEIS_BLOCK):
            return
        _marke, kennung, rest = ziel.split("|", 2)
        block = next((b for b in self.bloecke if b.s.kennung == kennung), None)
        if block is None:
            return
        self._beta_nicht_dabei.pop(kennung, None)
        self._fuellt = True
        try:
            block.haken.setChecked(True)
            block.zustand_zeigen()
        finally:
            self._fuellt = False
        block._hinweis_verweis(rest)
        self.vorschau_starten()
        self._beta_knoepfe()

    def _rest_flaechen(self):
        """Die Flächen, die der kurze Weg nicht nimmt, weil sie in dieser Aufspannung von oben
        nicht zu erreichen sind (Wände unter einem Rand, die Unterseite)."""
        zugang = getattr(self, "_zugang", None)
        offen = set(getattr(zugang, "unerreichbar", None) or ()) - set(self.gewaehlte)
        return sorted((n for n in offen if n.startswith("Face")), key=lambda n: int(n[4:]))

    def _unterkante_bahn(self):
        """(Block, schlichten3d_bahn.Unterkante) – oder (None, None): Was am Ende an der Unterkante
        stehen bleibt, sagt die letzte angehakte Bearbeitung, die dort fräst (das Restschlichten
        nach dem 3D-Schlichten) – nur in der Aufspannung, die „Anlegen“ anlegt."""
        von = self._beta_ab or 0
        letzte = None
        for block in (self.schlichten3d, self.restschlichten):
            an = block.aktiv() and block.moeglich and abschnitt(block) >= von
            # Unter dem Rand (hinterschnitt_bahn) misst keiner die Unterkante – dann sagt es der
            # Block davor (Zweifler 2026-11-15: sonst verschwand die rote Linie, der Rest blieb).
            unter = getattr(block.vorschau, "hinterschnitt", False)
            if an and block.vorschau is not None and (not unter or letzte is None):
                letzte = block
        if letzte is None:
            return None, None
        return letzte, getattr(letzte.vorschau, "unterkante", None)

    def _empfehlung_da(self):
        """Die Empfehlung für die Unterkante ist da: in der Übersicht ihr Verweis."""
        if self._seite == UEBERSICHT and not self.geschlossen:
            self._uebersicht_zeigen()

    def _uebersicht_unterkante(self):
        """Der Satz zum Rest an der Unterkante (rot im Teil) mit dem Verweis, der ihn kleiner macht
        (Block.unterkante_verweis: „Restschlichten mit T… anhaken“) – „“ ohne Rest."""
        _block, unterkante = self._unterkante_bahn()
        if unterkante is None:
            return ""
        hoehe = einheiten.text(unterkante.hoehe, einheiten.LAENGE, 1)
        satz = html.escape(tr("beta.uebersicht.unterkante", hoehe=hoehe), quote=False)
        verweis = self.schlichten3d.unterkante_verweis()
        if verweis:
            satz += " " + _verweise_fuer(self.schlichten3d.s.kennung, verweis)
        return satz

    def _ausgelassene_fasen(self):
        """Die Fasen, die „Alles vorschlagen“ ausließ (Fasen nur angeklickt – Manuel, 2026-10-24)
        und die noch nicht gewählt sind."""
        gewaehlt = set(self.gewaehlte)
        return [n for n in getattr(self, "_ohne_fasen", None) or () if n not in gewaehlt]

    def _uebersicht_fasen(self):
        """Der Satz zu den ausgelassenen Fasen (orange im Teil) mit dem Verweis „Fasen dazu“ – „“
        ohne. Im alten Fenster stand die Zeile unter der Liste der Flächen; die Schritte springen
        nach „Alles vorschlagen“ gleich in die Übersicht, und dort fehlte sie: Am Deckel mit
        2-mm-Fase ringsum blieb die Fase stumm weg, das Prüfen fand 1,5 mm rot (Zweifler
        2026-11-27 – vorher stand sie violett da, weil die 3-Achs-Fräse sie für unerreichbar
        hielt)."""
        namen = self._ausgelassene_fasen()
        if not namen:
            return ""
        if len(namen) == 1:
            satz = tr("beta.uebersicht.fasen.eine")
        else:
            satz = tr("beta.uebersicht.fasen", anzahl=len(namen))
        verweis = html.escape(tr("ba.alles.fasen_dazu"))
        return f"{html.escape(satz)} {_verweis(FASEN_DAZU, verweis)}"

    def _uebersicht_rest(self):
        """Ein Satz zu diesen Flächen – sie stehen violett im Teil; „“ ohne."""
        namen = self._rest_flaechen()
        if not namen:
            return ""
        return tr("beta.uebersicht.rest", anzahl=len(namen))

    def _frage_passt(self, frage, widget, passt):
        # Die Schritte sind die Reihenfolge: Die Frage danach hängt hier in keinem Layout mehr –
        # eingeblendet läge sie quer über dem Schritt „Flächen“ (gesehen am Bild, 2026-11-11).
        super()._frage_passt(frage, widget, passt and frage != "reihenfolge")

    def _erste_erlaubte(self):
        """„Weiter bearbeiten“ beginnt hinter dem, was schon angelegt ist: nicht davor zurück."""
        return getattr(self, "_beta_start", 0)

    def weiter(self):
        if self.nur_vierachs():  # the button at the top, see _knoepfe_beschriften
            QtCore.QTimer.singleShot(0, self.zum_vierachs)
            return
        geht, warum = self._weiter_geht()
        if not geht:
            if warum:
                self._warum_betonen()
            return
        if self._seite == 0:
            if not (self._beta_unten_klar or self._aufspannung_fest()):
                self.wie_modelliert()  # die gezeigte Lage gilt
            if self.job is None:
                return
        naechste = self._naechste_seite()
        if naechste is None:
            return
        self.seite_zeigen(naechste)
        if naechste == 1 and not self._beta_vorbelegt and not (self.gewaehlte or self.kanten):
            # Der Schritt „Flächen“ beginnt mit allem, was in dieser Aufspannung von oben geht
            # (Manuel, 2026-11-11, Frage 2: „ja“) – man klickt heraus, was nicht soll. Einmal: Wer
            # die Auswahl leert und zurückgeht, bekommt sie nicht wieder gefüllt.
            self._beta_vorbelegt = True
            self._alles_waehlen()

    def _alles_waehlen(self):
        """Alles, was in dieser Aufspannung von oben geht (aus_der_aufspannung) – an der
        5-Achs-Maschine mit den Wänden der Taschen, auch unter einem Rand (wie „Ganze Tasche
        nehmen“: Der Assistent schlägt für sie Flanke oder 3D-Schlichten vor). Gibt zurück, ob
        etwas gewählt ist."""
        self.aus_der_aufspannung()
        davor = self._in_aufspannungen_davor()
        if davor:
            # Umgespannt: nicht noch einmal, was eine Aufspannung davor schon bearbeitet hat (am
            # Winkel bis 0.398.0 alles noch einmal: Räumen 16 min, die zwei Ø 9 doppelt).
            self.gewaehlte = [n for n in self.gewaehlte if n not in davor]
            self._flaechen_zeigen()
            self.vorschau_starten()
        if not self.gewaehlte:
            return False
        if self._fuenfachs():
            self._tasche_pruefen()
            if self._beta_fehlende:
                self.ganze_tasche()
        self._beta_tasche_ok.add(frozenset(self.gewaehlte))
        return True

    def _in_aufspannungen_davor(self):
        """Die Flächen, die in den Aufspannungen vor dieser (der Job hängt am ersten:
        _an_grundjob_haengen) gewählt und angelegt wurden – ohne die, die dort nicht gingen und
        deshalb hierher vorgewählt sind, und ohne die Wände, vor denen nach ihr noch Rohteil
        steht (materialstand.rest_neben_waenden): An der Platte mit Fase 1 unten ringsum endete
        die Kontur der ersten Aufspannung an der Fase, und ohne die Außenwände blieb in der
        zweiten ringsum ein Bund 1 × 1 mm stehen. Leer für jeden anderen Job."""
        from . import materialstand as mst
        from . import n_eck as ne
        from . import schwenken as sw

        if self.job is None or not sw.ist_umspannen(self.job) or ne.ist_n_eck(self.job):
            return set()
        schon = set()
        for davor in sw.folge_vor(self.job):
            dort = set(getattr(davor, EIGENSCHAFT_FLAECHEN, None) or ())
            schon |= dort - mst.rest_neben_waenden(davor, sorted(dort))
        return schon - set(getattr(self, "_beta_rest_davor", None) or ())

    def _warum_ziele(self):
        """Womit es in diesem Schritt weitergeht – die Knöpfe oder die Liste, die noch fehlen."""
        if self._seite == 0:
            return [self.knopf_unten_waehlen, self.knopf_wie_modell]
        if self._seite == 1 and self.tasche_box.isVisible():
            knoepfe = (self.knopf_tasche_schruppen, self.knopf_ganze_tasche, self.knopf_nur_diese)
            return [k for k in knoepfe if k.isVisible()]
        if self._seite == 1:
            return [self.flaechen_liste]
        return []

    def _warum_betonen(self):
        """„Weiter“ geklickt, aber etwas fehlt: der Satz darüber fett, und was zu tun ist, bekommt
        für einen Moment einen Rahmen – so führt der Knopf hin, statt grau zu sein."""
        self._beta_warum_gezeigt = self._weiter_geht()[1]
        self.warum_text.setText(self._beta_warum_gezeigt)
        self.warum_text.setVisible(
            bool(self._beta_warum_gezeigt) and self._beta_warum_gezeigt != self.anleitung.text()
        )
        self.warum_text.setStyleSheet(WARUM_FARBE + " font-weight: bold;")
        if not getattr(self, "_beta_stile", None):  # nicht noch einmal über den Rahmen von eben
            self._beta_stile = [(w, w.styleSheet()) for w in self._warum_ziele()]
            for w, stil in self._beta_stile:
                w.setStyleSheet(stil + f" border: 2px solid {farben.GELB};")
        self._beta_betont = getattr(self, "_beta_betont", 0) + 1
        nummer = self._beta_betont

        def zurueck():
            if self.geschlossen or nummer != self._beta_betont:
                return
            self.warum_text.setStyleSheet(WARUM_FARBE)
            for w, stil in self._beta_stile:
                w.setStyleSheet(stil)
            self._beta_stile = []

        QtCore.QTimer.singleShot(BETONT_MS, zurueck)

    def zurueck(self):
        if self._seite <= ERSTER_ABSCHNITT:
            self.seite_zeigen(self._seite - 1)
            return
        for b in reversed(ABSCHNITTE[: self._seite - ERSTER_ABSCHNITT]):
            if self._abschnitt_hat_etwas(b):
                self.seite_zeigen(ERSTER_ABSCHNITT + b)
                return
        self.seite_zeigen(1)

    def _bloecke_ordnen(self):
        """Je Schritt seine Blöcke – sichtbar, was zur Wahl passt; was nicht passt, bleibt weg
        (die Beta zeigt nur, was geht). Ein Schritt ohne passende Strategie sagt das."""
        if not hasattr(self, "_beta_seiten"):
            return super()._bloecke_ordnen()
        for block in self.bloecke:
            block.widget.setVisible(block.moeglich)
            if block.s.kennung in self._beta_karten:
                self._beta_karten[block.s.kennung][0].setVisible(block.moeglich)
        self.passt_nicht.hide()
        self.nichts_angehakt.hide()
        if hasattr(self, "_seite"):
            self._beta_knoepfe()

    def haken_geklickt(self, block):
        super().haken_geklickt(block)
        if hasattr(self, "_beta_seiten") and hasattr(self, "_seite"):
            self._beta_knoepfe()

    def _neues_fenster(self, dokument, wahl):
        flaechen = list(self.gewaehlte) or None
        return lambda: BetaPanel(dokument, wahl, neu=True, flaechen=flaechen)

    def _vorwahl_nehmen(self, form, flaeche):
        # „Weiter bearbeiten“: genau die Flächen von vorher – auch Rundungen, die allein keine
        # Strategie nähme (die Tasche wurde als Ganzes gewählt).
        if self._beta_ab is not None and self._vorwahl:
            return [n for n in self._vorwahl if n.startswith("Face")]
        return super()._vorwahl_nehmen(form, flaeche)

    # --- Schritt 1: was unten liegt ---------------------------------------------------------

    def _beginnen(self, wahl, angeklickt=None):
        if not getattr(self, "_beta_erster_klick_unten", False):
            return super()._beginnen(wahl, angeklickt)
        self._beta_erster_klick_unten = False
        teil, flaeche = wahl
        super()._beginnen((teil, None), angeklickt)
        if self.job is None or flaeche is None:
            return
        if self._aufspannung_fest():  # das Teil hat schon einen Job: die Fläche ist zu bearbeiten
            if flaeche not in self.gewaehlte:
                self.flaeche_umschalten(flaeche)
            return
        self.unten_waehlen(flaeche)

    def unten_waehlen(self, flaeche):
        super().unten_waehlen(flaeche)
        self._nach_rohteil()
        if flaeche is not None and self._unten == flaeche:
            self._beta_unten_klar = True
            self.knopf_unten_waehlen.setChecked(False)  # der nächste Klick wählt wieder Flächen
        if hasattr(self, "_beta_seiten"):
            self._beta_knoepfe()

    def _nullpunkt_setzen(self, job):
        super()._nullpunkt_setzen(job)
        self._an_grundjob_haengen(job)

    def _an_grundjob_haengen(self, job):
        """„Anlegen und Teil umspannen …“ / „Neue Aufspannung“: Der neue Job ist eine Aufspannung
        des ersten (schwenken.ist_umspannen – Grundjob und Lage darin, wie die gekippt gespannten),
        nach jeder Änderung der Lage neu. So beginnt sein Materialstand mit dem, was die
        Aufspannungen davor übrig ließen, und das Einrichtblatt des ersten führt ihn mit. Bis
        0.398.0 war es ein freier Job mit dem rohen Block: Am Winkel 80 × 60 × 60 räumte
        Aufspannung 2 alles noch einmal (Räumen 16 min, Prüfen rechnerisch 14 min, das Material
        war in Aufspannung 1 schon weg; Alltagsteile Runde 2, 2026-11-28)."""
        grund = getattr(self, "_beta_grundjob", None)
        if not self._beta_umspannen or grund is None or job is None or job is grund:
            return
        try:
            if grund.Document.getObject(grund.Name) is None:
                return
            from . import schwenken as sw

            # Die Verbindung ändert keine Bahn: Der Job soll danach nicht als „geändert“ dastehen
            # (wie _am_job_merken) – sonst wartete alles, was auf ein sauberes Dokument wartet.
            sauber = "Touched" not in job.State
            sw._eigenschaften(job)
            lage_grund = vr.modell(grund).Placement
            lage = vr.modell(job).Placement
            job.Grundjob = grund
            # Ein Punkt im Job, in den Grundjob abgebildet (schwenken.lage_im_grundjob).
            job.Ebene = lage_grund.multiply(lage.inverse())
            # Welche Fläche jetzt unten liegt – fürs Einrichtblatt („umgespannt, Face5 unten“);
            # „Flaeche“ meint bei den gekippt gespannten die Fläche oben.
            job.Flaeche = ""
            if EIGENSCHAFT_UNTEN not in job.PropertiesList:
                job.addProperty("App::PropertyString", EIGENSCHAFT_UNTEN, GRUPPE, "")
                job.setEditorMode(EIGENSCHAFT_UNTEN, 2)
            setattr(job, EIGENSCHAFT_UNTEN, self._unten or "")
            sw.umspannen_setzen(job)
            if sauber:
                job.purgeTouched()
        except Exception as fehler:  # noqa: BLE001 – dann ein freier Job wie bisher
            FreeCAD.Console.PrintWarning(f"Beta: Aufspannung nicht verbunden: {fehler}\n")

    def _hinlege_flaeche(self):
        """Die Fläche, auf die man das Teil legt, wenn es hochkant steht: Ist es (wie modelliert)
        mindestens so hoch wie lang und breit und dabei schmal, die größte ebene Fläche mit waagerechter Normale – None sonst.
        Am hochkant im STEP liegenden Halter (250 hoch) rechnete „Alles vorschlagen“ über 10 min
        ohne Ergebnis, ein stehender Ring Ø 300 bekam nichts angehakt, ein stehendes Teil
        Planfräsen in 63 Lagen (Alltagsteile Runde 1 und 2, 2026-11-28)."""
        teil = getattr(self, "teil", None)
        form = getattr(teil, "Shape", None)
        if form is None or form.isNull() or not form.Solids:
            return None
        merk = getattr(self, "_hinlege_merk", None)
        if merk is not None and merk[0] is form:
            return merk[1]
        bb = form.BoundBox
        ergebnis = None
        # Hochkant: mindestens so hoch wie lang und breit, und schmal (der Ring Ø 300 × 20 mit der
        # Achse längs Y; ein Würfel liegt so gut wie anders).
        if (
            bb.ZLength >= max(bb.XLength, bb.YLength) - 1e-6
            and min(bb.XLength, bb.YLength) < 0.5 * bb.ZLength
        ):
            beste = 0.0
            for i, flaeche in enumerate(form.Faces):
                if not vr.ist_eben(flaeche):
                    continue
                normale = vr.aussennormale(flaeche)
                if normale is None or abs(normale.z) > 1e-6 or flaeche.Area <= beste:
                    continue
                beste, ergebnis = flaeche.Area, f"Face{i + 1}"
        self._hinlege_merk = (form, ergebnis)
        return ergebnis

    def _hinlegen_zeigen(self):
        """Der Knopf „Hinlegen“ in Schritt 1 (welche Fläche unten liegt, sagt sein Tooltip) – nur, solange die Lage offen ist."""
        knopf_ = getattr(self, "knopf_hinlegen", None)
        if knopf_ is None:
            return
        name = None
        if (
            getattr(self, "_seite", 0) == 0
            and self.job is not None
            and not self._aufspannung_fest()
            and self._unten is None
            and not self._beta_unten_klar
        ):
            name = self._hinlege_flaeche()
        if name:
            knopf_.setToolTip(tr("beta.unten.hinlegen.tooltip", name=name))
        knopf_.setVisible(bool(name))

    def hinlegen(self):
        """Das Teil auf die Fläche legen, die _hinlege_flaeche vorschlägt."""
        name = self._hinlege_flaeche()
        if name and self.job is not None:
            self.unten_waehlen(name)
            self._hinlegen_zeigen()

    def _einziges_teil(self):
        """Das Teil des Dokuments, wenn es nur eines gibt: ein Körper mit Volumen, der zu nichts
        anderem gehört (kein Formelement eines Körpers, kein Rohteil oder Klon eines Jobs). Dann
        braucht der Assistent keinen Klick ins Teil, um zu wissen, worum es geht."""
        from .gui_vierachs import einziges_teil

        return einziges_teil(self.doc)

    def _mit_einzigem_teil_beginnen(self):
        """Noch kein Job, aber nur ein Teil im Dokument: mit ihm beginnen (der Job entsteht) –
        True, wenn es danach einen Job gibt."""
        if self.job is None:
            teil = self._einziges_teil()
            if teil is not None:
                self._beta_erster_klick_unten = False
                self._beginnen((teil, None), teil)
        return self.job is not None

    def wie_modelliert(self):
        if not self._mit_einzigem_teil_beginnen():
            return
        if self._unten is not None:
            super().unten_waehlen(None)
        self._beta_unten_klar = True
        self.knopf_unten_waehlen.setChecked(False)
        self._beta_knoepfe()

    # --- Schritt 2: die Flächen und die Tasche ----------------------------------------------

    def _flaechen_zeigen(self):
        super()._flaechen_zeigen()
        # In der Liste steht, was die Fläche ist („Wand, unten −13“), nicht wie FreeCAD sie nennt
        # („Face2“): Der Name sagt niemandem etwas – die Maus über der Zeile lässt die Fläche im
        # Teil aufleuchten, der Name ist der Tooltip.
        for i in range(self.flaechen_liste.count()):
            eintrag = self.flaechen_liste.item(i)
            name = str(eintrag.data(QtCore.Qt.UserRole) or "")
            text = eintrag.text()
            rest = text[len(name) :].lstrip(" :") if name and text.startswith(name) else ""
            if rest:
                eintrag.setText(rest[0].upper() + rest[1:])
                eintrag.setToolTip(name)
        if hasattr(self, "_beta_seiten"):
            self._tasche_pruefen()
            self._ebene_zeigen()
            self._beta_knoepfe()

    def _ebene_zeigen(self):
        """Im Schruppen: welche gewählten Flächen in einer Ebene drankommen – dort fragt nach
        „Anlegen“ der Assistent der Ebene nach dem Schruppen."""
        self._beta_geschwenkt = []
        if self.job is not None and self.gewaehlte and not self._ist_stl():
            try:
                self._beta_geschwenkt = list(self._geschwenkt(vr.modell(self.job).Shape))
            except Exception as fehler:
                FreeCAD.Console.PrintLog(f"Beta: Ebenen nicht geprüft: {fehler}\n")
        if not self._beta_geschwenkt:
            self.ebene_text.hide()
            self._farben_neu()
            return
        # Gezeigt statt aufgezählt: Die Flächen stehen türkis im Teil (_mit_eigenen_farben), der
        # Satz trägt das Kästchen in dieser Farbe; die Namen sind sein Tooltip.
        self.ebene_text.setTextFormat(QtCore.Qt.RichText)
        anzahl = len(self._beta_geschwenkt)
        # Eine Fläche: nicht „1 Flächen kommen …“ (gesehen an der Spannpratze, 2026-11-27).
        satz = tr("beta.ebene.satz.eine") if anzahl == 1 else tr("beta.ebene.satz", anzahl=anzahl)
        self.ebene_text.setText(
            f"<span style='color: {EBENE_FARBE};'>■</span> " + html.escape(satz, quote=False)
        )
        self.ebene_text.setToolTip(", ".join(self._beta_geschwenkt))
        self.ebene_text.show()
        self._farben_neu()

    def _tasche_pruefen(self):
        """Gehören die gewählten Flächen zu einer Tasche, von der nur ein Teil gewählt ist: ein Satz
        und die Wege dazu (Plan C1; Manuel, 2026-10-31: „wenn wir vorher keinerlei bearbeitung
        haben .. muss halt erstmal etwas rausgeschruppt werden … wenn vorher schon eine schrupp
        operation stattgefunden hat … vll will er wirklich nur die wände geschlichtet haben ... das
        muss irgendwie unterschieden werden“). Steht in der Tasche noch Material, ist der erste Weg
        „ganze Tasche schruppen, diese Wände schlichten“; ist sie schon ausgeräumt, „nur diese“."""
        self._beta_fehlende = []
        # In einer Ebene der Kette (nach „Anlegen“) sind die Flächen schon im ersten Fenster
        # gewählt – die Wände der Tasche bleiben dort im Grundjob, gefragt wird nicht noch einmal.
        kette = bool(getattr(self, "_folge", None))
        if (
            self._beta_schlichten is not None
            and frozenset(self.gewaehlte) == self._beta_schlichten[0]
        ):
            self._tasche_zeigen_entschieden()
            return
        self._beta_schlichten = None  # die Wahl ist eine andere geworden
        if self.job is None or not self.gewaehlte or self._ist_stl() or kette:
            self.tasche_box.hide()
            return
        try:
            form = vr.modell(self.job).Shape
            kennung = shape_caches.number(form)
            if self._beta_nachbarn is None or self._beta_nachbarn[0] != kennung:
                self._beta_nachbarn = (kennung, tw.nachbarn(form))
            self._beta_fehlende = tw.fehlende(form, self.gewaehlte, self._beta_nachbarn[1])
            if self._beta_fehlende:
                # Der Grund einer gewählten Bohrung (die Flachsenkung Ø 15 über der Ø 9) gehört zu
                # ihr – „Bohrung fräsen“ fräst ihn mit. Sonst blieb „Weiter“ auf „Flächen“ stehen,
                # bis eine der drei Antworten zur „Tasche“ geklickt war (Alltagsteil Klemmplatte,
                # Manuel: „ich will aber auch nur das loch herstellen“).
                from . import bohrung_bahn as bb

                gewaehlt = set(self.gewaehlte)
                self._beta_fehlende = [
                    f
                    for f in self._beta_fehlende
                    if bb.bohrung_ueber_boden(form, f) not in gewaehlt
                    and not _spitze_einer_bohrung(form, f, gewaehlt)
                ]
            if self._beta_fehlende:
                self._beta_voll, wer = self._tasche_voll(form, self.gewaehlte + self._beta_fehlende)
        except Exception as fehler:  # nie das Fenster sperren, weil die Prüfung scheitert
            FreeCAD.Console.PrintLog(f"Beta: Tasche nicht geprüft: {fehler}\n")
            self._beta_fehlende = []
        if not self._beta_fehlende:
            self.tasche_box.hide()
            self._farben_neu()
            return
        entschieden = frozenset(self.gewaehlte) in self._beta_tasche_ok
        anzahl = {"gewaehlt": len(self.gewaehlte), "fehlen": len(self._beta_fehlende)}
        if entschieden:
            self.tasche_text.setText(tr("beta.tasche.ok", **anzahl))
        elif self._beta_voll:
            self.tasche_text.setText(tr("beta.tasche.voll", **anzahl))
        else:
            von = tr("beta.tasche.von", wer=", ".join(wer)) if wer else ""
            self.tasche_text.setText(tr("beta.tasche.leer", von=von, **anzahl))
        # Gezeigt statt gezählt: Die übrigen Flächen der Tasche stehen blau im Teil
        # (_mit_eigenen_farben), der Satz trägt das Kästchen in derselben Farbe.
        self.tasche_text.setText(
            f"<span style='color: {TASCHE_FARBE};'>■</span> "
            + html.escape(self.tasche_text.text(), quote=False)
        )
        self.tasche_text.setStyleSheet("")
        self.knopf_nur_diese.setVisible(not entschieden)
        self.knopf_tasche_schruppen.setVisible(not entschieden and self._beta_voll)
        self.knopf_ganze_tasche.setVisible(True)
        # Der naheliegende Weg zuerst: voll – ausräumen; leer – nur diese Wände.
        zeile = self._tasche_zeile
        erster = self.knopf_tasche_schruppen if self._beta_voll else self.knopf_nur_diese
        zeile.removeWidget(erster)
        zeile.insertWidget(0, erster)
        self.tasche_box.show()
        self._farben_neu()

    def _tasche_voll(self, form, namen):
        """(Steht in der Tasche noch Material?, wer sie ausgeräumt hat). Ohne Operation im Job ist
        sie voll; sonst fragt es den Materialstand über den Böden der Tasche – mehr als
        TASCHE_REST über einem Boden heißt: noch zu."""
        job = rw.grundjob_von(self.job)
        if not operationen_von(job):
            return True, []
        from . import materialstand as mst
        from . import schwenken as sw

        if sw.ist_ebene(self.job):
            return True, []
        stand = mst.fuer(job)
        if stand is None:
            return True, []
        voll, wer = False, []
        for name in namen:
            flaeche = form.getElement(name)
            if flaeche.Surface.__class__.__name__ != "Plane":
                continue
            u0, u1, v0, v1 = flaeche.ParameterRange
            mitte = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
            if flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2).z < 0.7:
                continue  # nur die Böden
            hoehe = stand.hoehen_an([mitte.x], [mitte.y], naechste=True)[0][0]
            if hoehe > mitte.z + TASCHE_REST:
                voll = True
            maske = stand.maske_um((mitte.x, mitte.y), (mitte.x, mitte.y), 2 * stand.schritt)
            wer += [w for w in stand.wer(maske) if w not in wer]
        return voll, wer

    def _tasche_masse(self):
        """Die Maße der Tasche, zu der die gewählten Flächen gehören – None ohne Tasche."""
        wahl = frozenset(self.gewaehlte)
        if self._beta_masse is not None and self._beta_masse[0] == wahl:
            return self._beta_masse[1]
        masse = None
        if self.job is not None and self.gewaehlte and not self._ist_stl():
            try:
                form = vr.modell(self.job).Shape
                kennung = shape_caches.number(form)
                if self._beta_nachbarn is None or self._beta_nachbarn[0] != kennung:
                    self._beta_nachbarn = (kennung, tw.nachbarn(form))
                tasche = tw.vertiefung(form, self.gewaehlte, self._beta_nachbarn[1])
                if len(tasche) > 1:  # Boden und Wände: eine Tasche
                    masse = ww.masse(form, tasche)
            except Exception as fehler:  # nie das Fenster sperren
                FreeCAD.Console.PrintLog(f"Beta: Tasche nicht gemessen: {fehler}\n")
        self._beta_masse = (wahl, masse)
        return masse

    def _werkzeuge_zeigen(self):
        """Im Schruppen: je Weg das größte passende eigene Werkzeug; mit „Was gäbe es im
        Katalog?“ dazu größere aus dem Katalog der Hersteller."""
        masse = self._tasche_masse()
        # Ohne Tiefe keine Tasche: An der Leiste mit Rinne stand nach „Alles vorschlagen“
        # „Werkzeuge für diese Tasche (bis 0,0 mm tief, freier Kreis Ø 58)“.
        if masse is None or masse.frei <= 0 or masse.tiefe < TASCHE_REST:
            self.werkzeuge_box.hide()
            return
        from . import magazin as mg

        bibliothek = self.bibliothek if self.bibliothek is not None else mg.bibliothek_laden()
        eigene = list(getattr(bibliothek, "werkzeuge", []) or [])
        katalog = ww.katalog_werkzeuge() if self._beta_katalog_an else []
        zeilen = [
            tr(
                "beta.werkzeuge.tasche",
                tiefe=dezimal(f"{masse.tiefe:.1f}"),
                frei=dezimal(f"{masse.frei:.0f}"),
            )
        ]
        self._beta_katalog_namen = {}
        reihen = [
            _vorschlag_zeile(v, self._beta_katalog_namen)
            for v in ww.vorschlaege(masse, eigene, katalog)
        ]
        # Eine Tabelle: links der Weg mit seiner Grenze, rechts die Werkzeuge – untereinander
        # lesbar statt als Fließtext.
        zeilen.append('<table cellspacing="0" cellpadding="1">' + "".join(reihen) + "</table>")
        self.werkzeuge_text.setText("".join(zeilen))
        self.knopf_katalog.setVisible(not self._beta_katalog_an)
        self.werkzeuge_box.show()

    def _katalog_name_zeigen(self, ziel):
        """Die Maus steht über einem Werkzeug aus dem Katalog: sein ganzer Name als Tooltip."""
        name = self._beta_katalog_namen.get(ziel, "")
        if name:
            QtGui.QToolTip.showText(QtGui.QCursor.pos(), name, self.werkzeuge_text)
        else:
            QtGui.QToolTip.hideText()

    def im_katalog(self):
        """„Was gäbe es im Katalog?“ – den Katalog einmal lesen: in einem Faden, das Fenster bleibt
        frei (ohne Zwischenspeicher der Werkzeugkiste 7 s, sonst unter 1 s); danach die Vorschläge.
        """
        if ww.katalog_bereit():
            self._beta_katalog_an = True
            self._werkzeuge_zeigen()
            return
        self.knopf_katalog.setEnabled(False)
        self.knopf_katalog.setText(tr("beta.werkzeuge.katalog.liest"))
        ww.katalog_laden_im_hintergrund()

        def nachsehen():
            if self.geschlossen:
                return
            if not ww.katalog_bereit():
                ww.katalog_laden_im_hintergrund()  # nach dem Nebenrechner: jetzt der Faden
                QtCore.QTimer.singleShot(KATALOG_NACHSEHEN_MS, nachsehen)
                return
            self.knopf_katalog.setEnabled(True)
            self.knopf_katalog.setText(tr("beta.werkzeuge.katalog"))
            self._beta_katalog_an = True
            self._werkzeuge_zeigen()

        QtCore.QTimer.singleShot(KATALOG_NACHSEHEN_MS, nachsehen)

    def tasche_schruppen_waende_schlichten(self):
        """„Ganze Tasche schruppen, diese Wände schlichten“ (B1): das Schruppen bekommt die ganze
        Tasche, Schlichten und Kanten nur die gewählten Flächen (_wahl)."""
        nur = frozenset(self.gewaehlte)
        for name in list(self._beta_fehlende):
            if name not in self.gewaehlte:
                self.flaeche_umschalten(name)
        ganz = frozenset(self.gewaehlte)
        self._beta_schlichten = (ganz, nur)
        self._beta_tasche_ok.add(ganz)
        self._tasche_zeigen_entschieden()
        self._beta_knoepfe()

    def _tasche_zeigen_entschieden(self):
        ganz, nur = self._beta_schlichten
        self.tasche_text.setText(tr("beta.tasche.geteilt", ganz=len(ganz), nur=len(nur)))
        self.tasche_text.setStyleSheet("")
        for k in (self.knopf_tasche_schruppen, self.knopf_ganze_tasche, self.knopf_nur_diese):
            k.setVisible(False)
        self.tasche_box.show()

    def _wahl(self, block):
        """Mit „ganze Tasche schruppen, diese Wände schlichten“: Schlichten und Kanten nur die
        gewählten Flächen (und Kanten)."""
        wahl = super()._wahl(block)
        geteilt = self._beta_schlichten
        if (
            geteilt is not None
            and frozenset(self.gewaehlte) == geteilt[0]
            and abschnitt(block) in (SCHLICHTEN, KANTEN)
        ):
            return [n for n in wahl if n in geteilt[1] or not str(n).startswith("Face")]
        return wahl

    def ganze_tasche(self):
        for name in list(self._beta_fehlende):
            if name not in self.gewaehlte:
                self.flaeche_umschalten(name)

    def nur_diese(self):
        self._beta_tasche_ok.add(frozenset(self.gewaehlte))
        self._tasche_pruefen()
        self._beta_knoepfe()

    def _schlichten_danach_einrichten(self, form):
        """Wie im Assistenten – nur ohne den Messstopp, den „Schlichten danach“ nach einer Nut von
        sich aus anhakt, wenn „Weiter bearbeiten“ schon misst: mit zwei gleichen Schnitten
        zwischen ihnen (gangfolge), sonst mit „Messstopp davor“ vor den neuen Operationen
        (_anlegen) – dieser nur, wenn das Schruppen davor (Nut oder Räumen) nicht in diesem
        Durchgang neu kommt. Mit ihm standen zwei Halte da, die keiner verlangt hatte – bei zwei
        Schnitten vor dem ersten Wandzug (Nut 15,4 nach dem Schruppen), mit „Messstopp davor“ zwei
        hintereinander, beide an der Nut 15,4 (nachgestellt 2026-11-15, szenario_messstopp_einmal).
        Wird die Nut neu geschruppt, steht „Messstopp davor“ vor dem Schruppen: Dann bleibt der
        eigene – schruppen, messen, schlichten (Manuel, 2026-10-17; Zweifler 2026-11-15: sonst
        fehlte der Halt dazwischen). Von Hand angehakt bleibt er."""
        block = self.schlichten_danach
        haken = block.haken_felder.get("messstopp")
        vorher = bool(haken is not None and haken.isChecked())
        super()._schlichten_danach_einrichten(form)
        folge = getattr(self, "_beta_folge", None) or {}
        raeumt = self.raeumen.aktiv() and not getattr(self, "_raeumen_bei_nut", False)
        gross = self.raeumen if raeumt else self.nut
        neu_geschruppt = gross.aktiv() and abschnitt(gross) >= (self._beta_ab or 0)
        davor = getattr(self, "_beta_messstopp", False) and not neu_geschruppt
        misst = folge.get("ende") is not None or davor
        if haken is None or vorher or not misst or not haken.isChecked():
            return
        alt = (self._fuellt, self._ruhig)
        self._fuellt = self._ruhig = True
        try:
            haken.setChecked(False)
        finally:
            self._fuellt, self._ruhig = alt

    # --- Anlegen ----------------------------------------------------------------------------

    def _anlegen(self):
        """Mit „Messstopp davor“ (Weiter bearbeiten): erst der Messstopp, dann die Operationen –
        geht das Anlegen nicht, kommt er wieder heraus."""
        stopp = None
        ops = operationen_von(self.job) if self.job is not None else []
        folge = getattr(self, "_beta_folge", None)
        davor_namen = {o.Name for o in ops}
        if getattr(self, "_beta_messstopp", False) and ops:
            from . import gangfolge as gf
            from . import messstopp as ms

            davor = gf.davor_messen(ops)
            tc = getattr(davor, "ToolController", None)
            if tc is not None:
                stopp = ms.lege_an(self.job, tc, tc, messmerkmal(self.job, davor))
        vorher = {o.Name for o in operationen_von(self.job)} if stopp is not None else set()
        ergebnis = super()._anlegen()
        if stopp is not None and not ergebnis:
            self.job.Document.removeObject(stopp.Name)
        elif stopp is not None:
            self._beta_messstopp = False  # nur einmal
            if getattr(self, "_beta_korrigieren", False):
                # Das Schlichtwerkzeug danach – nur, wenn der gemessene Schnitt davor mit
                # demselben Werkzeug und mit G41/G42 lief (gangfolge.korrektur_setzen).
                neu = [o for o in operationen_von(self.job) if o.Name not in vorher]
                self.job.Document.recompute()
                gf.korrektur_setzen(stopp, davor, gf.schnitte(neu))
        if ergebnis and folge:
            self._beta_folge = None  # nur einmal
            self._folge_anhaengen(folge, davor_namen)
        return ergebnis

    def _folge_anhaengen(self, folge, davor_namen):
        """Hinter die gerade angelegten Operationen die Folge aus „Weiter bearbeiten“: Leerfahrt,
        Messstopp, derselbe Schnitt auf das Ende, Leerfahrt (gangfolge.folge). Geht es nicht,
        bleibt, was angelegt ist – mit einer Warnung im Protokoll."""
        from . import gangfolge as gf
        from . import messstopp as ms

        neu = [o for o in operationen_von(self.job) if o.Name not in davor_namen]
        if folge.get("nur_bohrungen"):
            # Bei den Löchern: nur „Bohrung fräsen“ mit Schlichtzug – Bohren, Senken, Gewinde noch
            # einmal wären Luft (gangfolge.schruppt_mit).
            neu = [o for o in neu if gf.schruppt_mit(o)]

        def stopp_anlegen(davor, danach):
            if not folge.get("messstopp"):
                return None
            return ms.lege_an(
                self.job, davor.ToolController, danach.ToolController, messmerkmal(self.job, davor)
            )

        try:
            ergebnis = gf.folge(
                self.job, neu, folge.get("ende"), bool(folge.get("leerfahrt")), stopp_anlegen
            )
            if folge.get("nur_bohrungen") and ergebnis.alle:
                # Direkt hinter „Bohrung fräsen“, vor Senken und Gewinde (Frage 3: „(b)“).
                gruppe = list(self.job.Operations.Group)
                self.job.Operations.Group = gf.direkt_dahinter(gruppe, neu, ergebnis.alle)
            if folge.get("messstopp") and ergebnis.stopp is None:
                self._stopp_dahinter(davor_namen)
            if ergebnis.alle:
                self.job.Document.recompute()
            if ergebnis.stopp is not None and getattr(self, "_beta_korrigieren", False):
                gemessen = (ergebnis.leer_vor or gf.schnitte(neu))[-1]
                gf.korrektur_setzen(ergebnis.stopp, gemessen, ergebnis.fertig)
        except Exception as fehler:  # noqa: BLE001 – die angelegten Operationen bleiben
            FreeCAD.Console.PrintWarning(f"Beta: Folge nicht angelegt: {fehler}\n")

    def _stopp_dahinter(self, davor_namen):
        """Der angehakte Messstopp, wenn die Folge keinen Platz für ihn hatte – bei den Löchern,
        wenn keine „Bohrung fräsen“ mit Schlichtzug entstand („Wand schlichten“ aus, oder nur
        Bohren, Senken, Gewinde): hinter den neuen Operationen, wo er mit zwei Schnitten auch
        gestanden hätte. Er misst die zuletzt gefräste Bohrung (ohne Schlichtzug auf Maß: Ø 30),
        ohne sie, was die Flächen am Job nach dem letzten Schnitt sind (gangfolge.davor_messen).
        Bis 0.379 fiel er dann still weg (Gegenprüfung 2026-11-14)."""
        from . import bohrung as bo
        from . import gangfolge as gf
        from . import messstopp as ms

        alle = operationen_von(self.job)
        neu = [o for o in alle if o.Name not in davor_namen]
        davor = next((o for o in reversed(neu) if bo.ist_bohrungsfraesen(o)), None)
        if davor is None:
            davor = gf.davor_messen(alle)
        tc = getattr(davor, "ToolController", None)
        if tc is None:
            return None
        return ms.lege_an(self.job, tc, tc, messmerkmal(self.job, davor))

    def _nur_diese_anlegen(self, aktive):
        bis = self._beta_bis
        if bis is None:
            return aktive
        von = self._beta_ab or 0
        return [b for b in aktive if von <= abschnitt(b) <= bis]

    def _kann_anlegen(self):
        """Wie im gewohnten Assistenten – aber nur mit dem, was „Anlegen“ hier anlegt: Ein roter
        Satz an der Flanke (später) sperrt das Schruppen nicht. Kommt hier nur eine Ebene dran,
        legt „Anlegen“ sie an."""
        a = self._aktueller_abschnitt() if hasattr(self, "_beta_seiten") else None
        if a is None or self.zu_aendern is not None:
            return super()._kann_anlegen()
        if self.hinweis.text():
            return False
        von = self._beta_ab or 0
        hier = [b for b in self.aktive_bloecke() if von <= abschnitt(b) <= a]
        if not hier:
            return bool(self._beta_geschwenkt) or self._folge_ohne_operation()
        return all(b.kann_anlegen() for b in hier)

    def accept(self, bis_hier=False):
        """„Anlegen“ in der Übersicht legt alles an; davor ist der Knopf oben „Weiter“. Mit
        `bis_hier` legt es an, was bis zum gezeigten Schritt angehakt ist – dafür gibt es keinen
        Knopf mehr, „Weiter bearbeiten“ an einem so entstandenen Job gibt es weiter (ältere Jobs,
        die Szenarien)."""
        stufe = bis_hier and self._aktueller_abschnitt() is not None
        if self._vor_anlegen() and self.zu_aendern is None and not stufe:
            self._oben_weiter = False
            self.weiter()
            return False
        if stufe:
            bis = self._aktueller_abschnitt()
        else:
            # Die Übersicht legt alles Angehakte an. Am Job steht danach, bis zu welchem Schritt
            # das reicht: Wer nur das Schruppen angehakt lässt (messen, später weiter), bekommt
            # mit „Weiter bearbeiten“ den nächsten Schritt angeboten.
            # In Stufen arbeitet, wer in einem späteren Schritt selbst einen Haken herausgenommen
            # hat – sonst gilt der Job als fertig (kein „Weiter bearbeiten“ im Fenster „Angelegt“,
            # nur weil niemand entgraten wollte).
            von = self._beta_ab or 0
            stufen = [abschnitt(b) for b in self.aktive_bloecke() if abschnitt(b) >= von]
            hoechste = max(stufen) if stufen else KANTEN
            in_stufen = any(
                b.moeglich and b.von_hand and not b.aktiv() and abschnitt(b) > hoechste
                for b in self.bloecke
            )
            bis = hoechste if in_stufen else KANTEN
        self._beta_bis = min(bis, KANTEN)
        job = self.job
        vorher = {o.Name for o in operationen_von(job)} if job is not None else set()
        try:
            ergebnis = super().accept()
        finally:
            bis, self._beta_bis = self._beta_bis, None
        if ergebnis is not False and job is not None and bis is not None:
            self._am_job_merken(job, bis)
        if ergebnis is not False and _UMSPANNEN:
            QtCore.QTimer.singleShot(500, _umspannen_wenn_frei)
        elif ergebnis is not False:
            fertig_melden(job, vorher)
        return ergebnis

    def reject(self):
        ergebnis = super().reject()
        if _UMSPANNEN:
            QtCore.QTimer.singleShot(500, _umspannen_wenn_frei)
        return ergebnis

    def umspannen(self):
        """„Anlegen und Teil umspannen …“ (Plan C4; Manuel, 2026-10-31: „das find ich irgendwie
        sinnvoll … sollten wir austesten“): legt an wie „Anlegen“ und öffnet danach – wenn auch
        die Ebenen der Kette fertig sind – dasselbe Teil in einer neuen Aufspannung, vorgewählt die
        Flächen, die in dieser nicht zu erreichen sind."""
        from . import schwenken as sw

        # Die dritte Aufspannung hängt wie die zweite am ersten Job (_an_grundjob_haengen).
        job = self.job.Grundjob if sw.ist_umspannen(self.job) else rw.grundjob_von(self.job)
        rest = self._nicht_erreichbar()
        _UMSPANNEN.update({"job": job, "flaechen": rest})
        if self.accept() is False:
            _UMSPANNEN.clear()  # nichts angelegt: hier bleiben

    def _von_oben_erreichbar(self):
        """Die Flächen, die in dieser Aufspannung von oben zu erreichen sind (zugang)."""
        from . import zugang as zg

        try:
            form = vr.modell(self.job).Shape
            ergebnis = zg.zugang(form, spannflaeche=self._unten or zg.spannflaeche_unten(form))
            if not self._fuenfachs():  # 3 Achsen: die schräge Bohrung von oben (zugang)
                ergebnis = zg.ohne_schwenken(ergebnis, form=form)
        except Exception as fehler:
            FreeCAD.Console.PrintLog(f"Beta: Zugang nicht gerechnet: {fehler}\n")
            return set()
        oben = ergebnis.richtungen[0] if ergebnis.richtungen else None
        if oben is None or oben.achse[2] < 1 - 1e-6:
            return set()
        return set(oben.flaechen)

    def _nicht_erreichbar(self):
        """Die Flächen des Teils, die in dieser Aufspannung nicht zu erreichen sind (zugang) –
        ohne 5-Achs-Maschine alles, was nicht von oben geht."""
        from . import zugang as zg

        try:
            form = vr.modell(self.job).Shape
            ergebnis = zg.zugang(form, spannflaeche=self._unten or zg.spannflaeche_unten(form))
            if not self._fuenfachs():
                ergebnis = zg.ohne_schwenken(ergebnis, form=form)
            namen = set(ergebnis.unerreichbar)
            spann = ergebnis.spannflaeche  # die Fläche im Spannmittel – erst umgespannt frei
            if isinstance(spann, str) and spann.startswith("Face"):
                namen.add(spann)
            return sorted(namen, key=lambda n: int(n[4:]) if n[4:].isdigit() else 0)
        except Exception as fehler:  # dann eben ohne Vorwahl
            FreeCAD.Console.PrintLog(f"Beta: Zugang nicht gerechnet: {fehler}\n")
            return []

    def _am_job_merken(self, job, bis):
        try:
            # Die beiden Merker ändern keine Bahn: Der Job soll danach nicht als „geändert“
            # dastehen (bis 0.371.3 blieb er es nach jedem „Anlegen“ – das blaue Häkchen im Baum,
            # und „Neu berechnen“ rechnete den Job noch einmal).
            sauber = "Touched" not in job.State
            if not hasattr(job, EIGENSCHAFT_FLAECHEN):
                job.addProperty("App::PropertyStringList", EIGENSCHAFT_FLAECHEN, GRUPPE, "")
                job.addProperty("App::PropertyInteger", EIGENSCHAFT_ABSCHNITT, GRUPPE, "")
                for name in (EIGENSCHAFT_FLAECHEN, EIGENSCHAFT_ABSCHNITT):
                    job.setEditorMode(name, 2)
            vorher = list(getattr(job, EIGENSCHAFT_FLAECHEN))
            setattr(job, EIGENSCHAFT_FLAECHEN, sorted(set(vorher) | set(self.gewaehlte)))
            setattr(job, EIGENSCHAFT_ABSCHNITT, max(int(bis), self._beta_ab or 0))
            if sauber:
                job.purgeTouched()
        except Exception as fehler:
            FreeCAD.Console.PrintWarning(f"Beta: am Job nicht gemerkt: {fehler}\n")


class BefehlBearbeitungBeta(BefehlBearbeitung):
    """„Bearbeitung in Schritten (Beta)“ – wie „Bearbeitung“, mit dem Fenster in Schritten."""

    def GetResources(self):
        return {
            "Pixmap": symbol("bearbeitung.svg"),
            "MenuText": tr("befehl.beta.bearbeitung.titel"),
            "ToolTip": tr("befehl.beta.bearbeitung.tooltip"),
        }

    def panel(self, dokument, wahl=None, **kwargs):
        # Alle vorher angeklickten Flächen des Teils kommen mit (der gewohnte Assistent nimmt die
        # erste) – Manuel klickt etwa zwei Wände an und dann den Befehl.
        flaechen = _angeklickte_flaechen(dokument, wahl)
        if len(flaechen) > 1 and "flaechen" not in kwargs:
            kwargs["flaechen"] = flaechen
        return BetaPanel(dokument, wahl, **kwargs)


def _angeklickte_flaechen(dokument, wahl):
    """Alle in `dokument` angeklickten Flächen des Teils aus `wahl` („Face2“, „Face3“ …)."""
    from .gui_vierachs import _entlang

    if not wahl or wahl[0] is None:
        return []
    namen = []
    for auswahl in FreeCADGui.Selection.getSelectionEx(dokument.Name, 0):
        for unterelement in auswahl.SubElementNames or []:
            teil, flaeche = _entlang(dokument, auswahl.Object, unterelement)
            passt = flaeche and teil is not None and vr.original(teil) is wahl[0]
            if passt and flaeche not in namen:
                namen.append(flaeche)
    return namen


def _gewaehlter_job():
    from .gui_vierachs import job_von

    for objekt in FreeCADGui.Selection.getSelection():
        job = job_von(objekt) if not hasattr(objekt, "Operations") else objekt
        if job is not None:
            return job
    return None


def _job_or_ask(titel, text, passt):
    """The job a command works on: the selected one, else the only one of the document that
    `passt(job)` accepts. With several of them the user picks one; with none, a message whose
    button leads to the assistant that makes one. None = nothing to do."""
    from . import job_schnittwerte as js
    from .gui_hilfe import arbeitsdokument

    gewaehlt = _gewaehlter_job()
    if gewaehlt is not None and passt(gewaehlt):
        return gewaehlt
    dokument = arbeitsdokument()
    alle = js.jobs(dokument)
    jobs = [job for job in alle if passt(job)]
    if len(jobs) == 1 and gewaehlt is None:
        return jobs[0]
    fenster = FreeCADGui.getMainWindow()
    stangen = [job for job in alle if vr.ist_stange(job)]  # next step: the 4-axis assistant
    if gewaehlt is not None:  # the selected job counts, not one beside it
        stangen = [job for job in stangen if job is gewaehlt]
    if jobs and not (gewaehlt is not None and stangen):
        return job_waehlen(titel, tr("beta.job.welcher"), jobs, fenster)
    if not stangen:
        weiter(
            titel,
            text,
            tr("weiter.bearbeitung"),
            lambda: FreeCADGui.runCommand("CamAddon_Bearbeitung"),
            fenster,
        )
        return None
    from . import vierachs_operation as vo
    from .gui_vierachs import rundum_operation

    # Only a job with an operation around the bar can be continued; without one a new job starts.
    offen = [job for job in stangen if rundum_operation(job) is not None]
    job = offen[0] if offen else None
    if len(offen) > 1:
        job = job_waehlen(titel, tr("beta.job.welcher"), offen, fenster)
        if job is None:
            return None
    operation = rundum_operation(job) if job is not None else None
    if operation is None:
        text = tr("beta.job.stange.leer")
    elif vo.ist_schruppen(operation):
        text = tr("beta.job.stange")
    else:  # the assistant adds further operations only to a job with roughing
        text = tr("beta.job.stange.ohne_schruppen", name=operation.Label)

    def zum_vierachs():
        if job is not None:
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(job)  # the command changes the selected job
        FreeCADGui.runCommand("CamAddon_Vierachs")

    weiter(
        titel,
        text,
        tr("befehl.vierachs.titel"),
        zum_vierachs,
        fenster,
    )
    return None


def naechster_abschnitt(job):
    """Der Abschnitt nach dem zuletzt angelegten – None, wenn nichts mehr kommt."""
    zuletzt = int(getattr(job, EIGENSCHAFT_ABSCHNITT, -1))
    return zuletzt + 1 if zuletzt + 1 <= KANTEN else None


class BefehlWeiterBearbeiten:
    """„Weiter bearbeiten (Beta)“: am gewählten Job mit dem nächsten Schritt weiter – dieselben
    Flächen, die Aufspannung fest."""

    def GetResources(self):
        return {
            "Pixmap": symbol("bearbeitung.svg"),
            "MenuText": tr("befehl.beta.weiter.titel"),
            "ToolTip": tr("befehl.beta.weiter.tooltip"),
        }

    def IsActive(self):
        return not FreeCADGui.Control.activeDialog()  # what is missing, _job_or_ask says

    def Activated(self):
        job = _job_or_ask(
            tr("befehl.beta.weiter.titel"),
            tr("beta.weiter.kein_job"),
            lambda job: hasattr(job, EIGENSCHAFT_FLAECHEN),
        )
        if job is None:
            return
        frage = WeiterFrage(FreeCADGui.getMainWindow(), job)
        if frage.exec():
            weiter_bearbeiten(
                job,
                frage.abschnitt(),
                frage.messstopp.isChecked(),
                frage.aufmass_wert(),
                frage.korrigieren_wert(),
                zwei=frage.zwei_wert(),
                leerfahrt=frage.leerfahrt_wert(),
            )


class WeiterFrage(QtGui.QDialog):
    """„Womit weiter?“ (Plan C3; Manuel, 2026-10-31: „einen knopf "weiter bearbeiten" … wo dann die
    selbe ausgewälte kontor nochmal … entgratet … geschlichtet oder nochmal geschlichtet oder
    vorgeschlcihtet ... 3 mm aufmass beim schruppen … schlichten auf 2mm … nochmal … auf 1 mm … und
    jedes mal dazwischen messschritte“): je Schritt eine Wahl – vorgewählt der nach dem zuletzt
    angelegten, sonst noch einmal Schlichten –, dazu „Messstopp davor“, vorbelegt an."""

    offen = None  # für die Oberflächen-Szenarien

    def __init__(self, eltern, job):
        super().__init__(eltern)
        WeiterFrage.offen = self
        self.setWindowTitle(tr("befehl.beta.weiter.titel"))
        self.setMinimumWidth(460)  # sonst schneiden die umbrochenen Sätze unten ab
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setSpacing(10)
        text = QtGui.QLabel(tr("beta.weiter.frage"))
        text.setWordWrap(True)
        text.setStyleSheet("font-weight: bold;")
        aufbau.addWidget(text)
        schritt_karte = QtGui.QFrame()
        schritt_karte.setObjectName("bfWeiterSchrittCard")
        schritt_karte.setStyleSheet(karte_stil("bfWeiterSchrittCard"))
        schritt_aufbau = QtGui.QVBoxLayout(schritt_karte)
        schritt_aufbau.setContentsMargins(12, 10, 12, 10)
        schritt_aufbau.setSpacing(6)
        zuletzt = int(getattr(job, EIGENSCHAFT_ABSCHNITT, -1))
        loecher = _hat_loecher(job)
        vorwahl = naechster_abschnitt(job)
        if vorwahl == LOECHER and not loecher:
            vorwahl = SCHLICHTEN
        if vorwahl is None:
            vorwahl = SCHLICHTEN
        self.wahl = {}
        texte = {
            SCHRUPPEN: tr("beta.weiter.schruppen"),
            LOECHER: tr("beta.weiter.loecher"),
            SCHLICHTEN: tr("beta.weiter.schlichten"),
            KANTEN: tr("beta.weiter.kanten"),
        }
        for a in ABSCHNITTE:
            knopf_ = QtGui.QRadioButton(texte[a])
            if a <= zuletzt:
                knopf_.setText(tr("beta.weiter.nochmal", text=texte[a]))
            knopf_.setChecked(a == vorwahl)
            if a == LOECHER and not loecher:
                knopf_.setEnabled(False)
                knopf_.setText(tr("beta.weiter.keine_loecher"))
            schritt_aufbau.addWidget(knopf_)
            self.wahl[a] = knopf_
        aufbau.addWidget(schritt_karte)
        option_karte = QtGui.QFrame()
        option_karte.setObjectName("bfWeiterOptionCard")
        option_karte.setStyleSheet(karte_stil("bfWeiterOptionCard"))
        option_aufbau = QtGui.QVBoxLayout(option_karte)
        option_aufbau.setContentsMargins(12, 10, 12, 10)
        option_aufbau.setSpacing(6)
        # Das Aufmaß dieses Gangs (Manuel, 2026-10-31: „3 mm aufmass beim schruppen … schlichten auf
        # 2mm … nochmal … auf 1 mm“): vorgeschlagen AUFMASS_STUFE weniger als beim Gang davor.
        zeile = QtGui.QHBoxLayout()
        self.aufmass_beschriftung = QtGui.QLabel(tr("beta.weiter.aufmass.feld"))
        zeile.addWidget(self.aufmass_beschriftung)
        self.aufmass = QtGui.QLineEdit(
            groesse_zeigen(aufmass_vorschlag(job), einheiten.LAENGE) or "0"
        )
        self.aufmass.setValidator(Zahlenpruefer(self.aufmass))
        self.aufmass.setToolTip(tr("beta.weiter.aufmass.tooltip"))
        self.aufmass.setMaximumWidth(80)
        zeile.addWidget(self.aufmass)
        self.aufmass_einheit = QtGui.QLabel(einheiten.einheit(einheiten.LAENGE))
        zeile.addWidget(self.aufmass_einheit)
        zeile.addStretch()
        option_aufbau.addLayout(zeile)
        # Der Satz dazu steht im Tooltip der Zeile (wenig Text im Fenster – mit den Haken darunter
        # überlagerte er sie): „Für mehrere Gänge … je Gang „Weiter bearbeiten““.
        self.aufmass_beschriftung.setToolTip(tr("beta.weiter.aufmass"))
        # Zwei gleiche Schnitte mit Messen dazwischen, und Leerfahrten (Manuel, 2026-11-14: „a“ –
        # „aber es muss auch die möglichkeit geben das man leerfahrten eingeben kann“; gangfolge).
        # Angehakt, sobald davor höchstens ZWEI_AB stehen: Dann steht im Feld das Ende (0), der
        # erste Schnitt nimmt die Hälfte.
        # Bei den Löchern dasselbe für „Bohrung fräsen“: Davor steht das Aufmaß ihrer Helix, das
        # Ende ist 0 (Manuel, 2026-11-14: „alles als option“). Wer den Haken selbst setzt, behält
        # ihn beim Wechsel des Schritts (_zwei_von_hand).
        self._job = job
        self._davor = gang_davor(job)
        self._zwei_von_hand = False
        self.zwei = QtGui.QCheckBox(tr("beta.weiter.zwei"))
        self.zwei.setToolTip(tr("beta.weiter.zwei.tooltip"))
        self.zwei.setChecked(0.0 < self._davor_hier() <= ZWEI_AB + 1e-9)
        option_aufbau.addWidget(self.zwei)
        self.zwei_text = _grau()
        self.zwei_text.setContentsMargins(22, 0, 0, 0)
        option_aufbau.addWidget(self.zwei_text)
        self.leerfahrt = QtGui.QCheckBox(tr("beta.weiter.leerfahrt"))
        self.leerfahrt.setToolTip(tr("beta.weiter.leerfahrt.tooltip"))
        option_aufbau.addWidget(self.leerfahrt)
        self.zwei.toggled.connect(self._zwei_umgeschaltet)
        self.aufmass.textChanged.connect(self._aufmass_zeigen)
        for knopf_ in self.wahl.values():
            knopf_.toggled.connect(self._aufmass_zeigen)
        self._aufmass_zeigen()
        self.messstopp = QtGui.QCheckBox(tr("beta.weiter.messstopp"))
        self.messstopp.setToolTip(tr("beta.weiter.messstopp.tooltip"))
        self.messstopp.setChecked(bool(operationen_von(job)))
        option_aufbau.addWidget(self.messstopp)
        self._messen_bauen(option_aufbau, job)
        aufbau.addWidget(option_karte)
        # Noch einmal, jetzt mit dem Messstopp: Mit zwei Schnitten steht er zwischen ihnen – bis
        # 0.379 hieß er „davor“, bis man den Schritt wechselte.
        self._aufmass_zeigen()
        knoepfe = knopfleiste_beschriften(
            QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        )
        ok_knopf = knoepfe.button(QtGui.QDialogButtonBox.Ok)
        ok_knopf.setText(tr("beta.weiter.los"))
        ok_knopf.setStyleSheet(primaer_knopf_stil())
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        aufbau.addWidget(knoepfe)

    def showEvent(self, ereignis):
        """Nach dem Zeigen die Größe noch einmal: Vorher kennt Qt die Höhe der umbrochenen Sätze
        nicht – stand der Messstopp schon beim Öffnen an, war der Satz darunter halb von den
        Knöpfen verdeckt (Szenario zwei_schnitte_nut, Bild 1)."""
        super().showEvent(ereignis)
        QtCore.QTimer.singleShot(0, self.adjustSize)

    def _davor_hier(self):
        """Was vor dem gewählten Schritt an der Wand steht (mm): bei den Löchern das Aufmaß, das
        die Helix von „Bohrung fräsen“ lässt, sonst was der letzte Gang ließ (gang_davor)."""
        if self.abschnitt() == LOECHER:
            from .gui_bearbeitung import _Bohrung

            # Was der Block „Bohrung fräsen“ im Feld vorschlägt (bohrung.AUFMASS, 0,3).
            return float(_Bohrung().vorschlag("aufmass", None, None))
        return self._davor

    def _ende(self):
        """Das Aufmaß nach dem zweiten Schnitt: bei den Löchern 0 (kein Feld), sonst das Feld."""
        return 0.0 if self.abschnitt() == LOECHER else self.aufmass_wert()

    def _zwei_umgeschaltet(self, *_):
        """Der Haken „In zwei gleichen Schnitten“ umgeschaltet – von Hand (die Vorgabe setzt
        _aufmass_zeigen mit blockierten Signalen): Er bleibt, wie man ihn setzt. Bis 0.381.0 hieß
        „von Hand“ erst das Signal „clicked“, und Qt meldet „toggled“ davor – _aufmass_zeigen setzte
        den Haken beim ersten Klick gleich wieder (gesehen 2026-11-15 im Szenario)."""
        self._zwei_von_hand = True
        self._aufmass_zeigen()

    def _aufmass_zeigen(self, *_):
        an = self.abschnitt() in (SCHRUPPEN, SCHLICHTEN)
        self.aufmass.setVisible(an)
        self.aufmass_beschriftung.setVisible(an)
        self.aufmass_einheit.setVisible(an)  # sonst stand bei den Löchern ein „mm“ allein da
        moeglich = self.abschnitt() in (SCHLICHTEN, LOECHER)
        davor = self._davor_hier()
        if not self._zwei_von_hand:  # die Vorgabe des Schritts: an, wenn höchstens ZWEI_AB steht
            self.zwei.blockSignals(True)
            self.zwei.setChecked(0.0 < davor <= ZWEI_AB + 1e-9)
            self.zwei.blockSignals(False)
        self.zwei.setVisible(moeglich and davor > 0)
        self.leerfahrt.setVisible(moeglich)
        ende = self._ende()
        zeigen = self.zwei_wert() and ende is not None
        if zeigen:
            from . import gangfolge as gf

            self.zwei_text.setText(
                tr(
                    "beta.weiter.zwei.aufmass",
                    halb=groesse_zeigen(gf.halbes_aufmass(davor, ende), einheiten.LAENGE, 3) or "0",
                    ende=groesse_zeigen(ende, einheiten.LAENGE, 3) or "0",
                )
            )
        self.zwei_text.setVisible(bool(zeigen))
        if hasattr(self, "messstopp"):  # mit zwei Schnitten steht er zwischen ihnen
            self.messstopp.setText(
                tr("beta.weiter.messstopp.zwischen") if zeigen else tr("beta.weiter.messstopp")
            )
        if hasattr(self, "messen_text"):
            self._merkmal_setzen()
            self._messen_zeigen()
        self.adjustSize()

    def zwei_wert(self):
        """In zwei gleichen Schnitten? Beim Schlichten und bei den Löchern, und nur, wenn davor
        mehr steht als das Ende."""
        if self.abschnitt() not in (SCHLICHTEN, LOECHER) or not self.zwei.isChecked():
            return False
        ende = self._ende()
        return ende is not None and self._davor_hier() > ende + 1e-9

    def leerfahrt_wert(self):
        return self.abschnitt() in (SCHLICHTEN, LOECHER) and self.leerfahrt.isChecked()

    def aufmass_wert(self):
        """Das Aufmaß dieses Gangs (mm) – None, wenn der Schritt keins hat oder das Feld leer ist."""
        if self.abschnitt() not in (SCHRUPPEN, SCHLICHTEN) or not self.aufmass.text().strip():
            return None
        try:
            return max(0.0, groesse_lesen(self.aufmass.text(), einheiten.LAENGE))
        except ValueError:
            return None

    def _messen_bauen(self, aufbau, job):
        """Unter „Messstopp davor“: was dort gemessen wird – mit Taster und Zyklus der Steuerung
        des Jobs, sonst warum es hält –, dazu die T-Nummer des Tasters zum Eintragen (an der
        Steuerung gemerkt, wie im Fenster „Programm schreiben“)."""
        from . import gui_programm as gp
        from . import postprozessor as pp

        self._davor_ohne = None  # _davor_ohne_korrektur
        self._merkmal_job = self.merkmal = messmerkmal(job)
        self._merkmal_roh = messmerkmal_roh(job)
        self._kennung = gp.steuerung_des_jobs(job)
        s = pp.steuerung(self._kennung, gp.gespeicherte_aenderungen(self._kennung))
        self._steuerung = s
        self._zyklus = _hat_zyklus(s, self.merkmal)
        self.messen_text = _grau()
        self.messen_text.setWordWrap(True)
        self.messen_text.setContentsMargins(22, 0, 0, 0)
        aufbau.addWidget(self.messen_text)
        zeile = QtGui.QHBoxLayout()
        zeile.setContentsMargins(22, 0, 0, 0)
        self.taster_beschriftung = QtGui.QLabel(tr("beta.weiter.messen.taster"))
        zeile.addWidget(self.taster_beschriftung)
        self.taster = QtGui.QLineEdit(s.taster)
        self.taster.setValidator(QtGui.QIntValidator(0, 99999, self.taster))
        self.taster.setToolTip(tr("beta.weiter.messen.taster.tooltip"))
        self.taster.setMaximumWidth(80)
        self.taster.textChanged.connect(self._messen_zeigen)
        zeile.addWidget(self.taster)
        zeile.addStretch()
        aufbau.addLayout(zeile)
        # Manuel, 2026-10-31: „ja mach das so“ – der Messzyklus trägt die Abweichung selbst als
        # Radius-Verschleiß des Schlichtfräsers ein (vorbelegt an, wie Neues sonst auch).
        self.korrigieren = QtGui.QCheckBox(tr("beta.weiter.korrigieren"))
        self.korrigieren.setToolTip(tr("beta.weiter.korrigieren.tooltip"))
        self.korrigieren.setChecked(True)
        self.korrigieren.setContentsMargins(22, 0, 0, 0)
        self.korrigieren.toggled.connect(self._messen_zeigen)
        aufbau.addWidget(self.korrigieren)
        self._steuerung_name = s.name
        self.messstopp.toggled.connect(self._messen_zeigen)
        self._merkmal_setzen()
        self._messen_zeigen()

    def _merkmal_setzen(self):
        """Was am Messstopp gemessen wird: mit zwei Schnitten bei den Löchern die Bohrung nach dem
        ersten (Ø um das halbe Aufmaß kleiner, Messzyklus Bohrung), sonst das Merkmal der Flächen
        am Job (messmerkmal). Ändert es sich, auch ob die Steuerung dafür einen Zyklus hat."""
        merkmal = self._merkmal_job
        if self.zwei_wert():
            from . import gangfolge as gf

            halb = gf.halbes_aufmass(self._davor_hier(), self._ende())
            if self.abschnitt() == LOECHER:
                merkmal = bohrung_messmerkmal(self._job, halb)
            elif self._merkmal_roh is not None:
                # Beim Schlichten misst er nach dem ersten Schnitt: um dessen Rest (0,5 → 0,25),
                # nicht um das, was davor stand – bis 0.379 stand hier „Tasche 59 × 39“, gemessen
                # wurde 59,5 × 39,5.
                from . import messen

                merkmal = messen.soll(self._merkmal_roh, halb)
        if merkmal == self.merkmal:
            return
        self.merkmal = merkmal
        self._zyklus = _hat_zyklus(self._steuerung, merkmal)

    def _messen_zeigen(self, *_):
        an = self.messstopp.isChecked()
        mit_zyklus = an and self._zyklus
        self.taster.setVisible(mit_zyklus)
        self.taster_beschriftung.setVisible(mit_zyklus)
        self.korrigieren.setVisible(
            mit_zyklus and bool(self.taster.text().strip()) and self._korrigieren_moeglich()
        )
        if not an:
            self.messen_text.setText("")
        elif self.merkmal is None:
            self.messen_text.setText(tr("beta.weiter.messen.keins"))
        elif self.merkmal.schmal:  # die Kugel passte nicht hinein: von Hand, mit Satz
            from . import messen

            mm = einheiten.text(messen.NUT_ZYKLUS_BREITE, einheiten.LAENGE, 3)
            mm += " " + einheiten.einheit(einheiten.LAENGE)
            self.messen_text.setText(
                tr("beta.weiter.messen.schmal", was=_merkmal_text(self.merkmal), mm=mm)
            )
        elif not self.merkmal.zyklus_moeglich:  # die schräge Nut: von Hand, mit Satz
            self.messen_text.setText(
                tr("beta.weiter.messen.schraeg", was=_merkmal_text(self.merkmal))
            )
        elif not self._zyklus:
            self.messen_text.setText(
                tr(
                    "beta.weiter.messen.kein_zyklus",
                    was=_merkmal_text(self.merkmal),
                    steuerung=self._steuerung_name,
                )
            )
        elif self.taster.text().strip():
            werte = {"was": _merkmal_text(self.merkmal), "t": self.taster.text().strip()}
            if self.korrigieren.isChecked() and self._korrigieren_moeglich():
                self.messen_text.setText(tr("beta.weiter.messen.mit_korrektur", **werte))
            else:
                text = tr("beta.weiter.messen.mit", **werte)
                ohne = self._davor_ohne_korrektur()
                if ohne and self._korrigieren_art():  # warum er hier nicht selbst korrigiert
                    text += " " + tr("beta.weiter.messen.ohne_korrektur", name=ohne)
                self.messen_text.setText(text)
        else:
            self.messen_text.setText(
                tr("beta.weiter.messen.ohne_taster", was=_merkmal_text(self.merkmal))
            )
        self.messen_text.setVisible(an)
        self.adjustSize()

    def _korrigieren_moeglich(self):
        """Kann der Messzyklus hier den Schlichtfräser korrigieren? Nicht bei den Löchern: „Bohrung
        fräsen“ fährt ohne Radiuskorrektur (die Bahn der Mitte). Nicht an der Nut: Ihre Wände
        schlichtet „Schlichten danach“ meist mit einer Nut „nur schlichten“, ebenfalls ohne
        Radiuskorrektur (die Nut 16 mit dem Ø 12 im Szenario zwei_schnitte_nut) – der Satz
        „trägt eine Abweichung … ein“ stimmte dort nicht; gemessen wird nur. Und nicht, wenn der
        gemessene Schnitt ohne Radiuskorrektur fuhr (_davor_ohne_korrektur)."""
        return self._korrigieren_art() and not self._davor_ohne_korrektur()

    def _korrigieren_art(self):
        """Ist das, was gemessen wird, etwas, das eine Kontur mit Radiuskorrektur schlichtet?"""
        from . import messen

        return self.abschnitt() != LOECHER and getattr(self.merkmal, "art", None) != messen.NUT

    def _davor_ohne_korrektur(self):
        """Der Name der Operation, deren Schnitt gemessen wird, wenn sie ohne Radiuskorrektur
        (G41/G42) fuhr – sonst "". Ihr Maß hängt dann nicht am Radius in der Werkzeugtabelle und
        sagt nichts über den Schlichtfräser. In zwei gleichen Schnitten misst er den ersten, und
        der fährt mit."""
        if self.zwei_wert():
            return ""
        if self._davor_ohne is None:  # once: a roughing path has many commands
            from . import gangfolge as gf

            davor = gf.davor_messen(operationen_von(self._job))
            fuhr_mit = davor is None or gf.mit_korrektur(davor)
            self._davor_ohne = "" if fuhr_mit else davor.Label
        return self._davor_ohne

    def korrigieren_wert(self):
        """Soll der Messzyklus den Schlichtfräser korrigieren? (nur mit Taster und Zyklus, nicht
        bei den Löchern und nicht an der Nut: _korrigieren_moeglich)"""
        return bool(
            self._korrigieren_moeglich()
            and self.messstopp.isChecked()
            and self._zyklus
            and self.taster.text().strip()
            and self.korrigieren.isChecked()
        )

    def taster_merken(self):
        """Die T-Nummer an der Steuerung des Jobs merken (gui_programm.gespeicherte_aenderungen)."""
        from . import gui_programm as gp

        if not self._zyklus:
            return
        aenderungen = dict(gp.gespeicherte_aenderungen(self._kennung))
        neu = self.taster.text().strip()
        if aenderungen.get("taster", "") != neu:
            aenderungen["taster"] = neu
            gp.aenderungen_merken(self._kennung, aenderungen)

    def abschnitt(self):
        return next((a for a, k in self.wahl.items() if k.isChecked()), SCHLICHTEN)

    def done(self, ergebnis):
        if ergebnis == QtGui.QDialog.Accepted:
            self.taster_merken()
        WeiterFrage.offen = None
        super().done(ergebnis)


def _werkzeug_text(w):
    """„Gühring 5510 32,000 (Bohrer Ø 32)“ mit Link, wenn es einen gibt."""
    from . import werkzeuge as wz

    text = dezimal(wz.kurz(w))
    if getattr(w, "name", ""):  # der Name aus dem Katalog: Reihe und Größe, Artikel
        text = f"{w.name} ({text})"
    text = html.escape(text)
    hersteller = getattr(w, "hersteller", "")
    if (
        hersteller
        and hersteller.split()[0].lower() not in text.lower()
        and wz.mit_hersteller(hersteller, text) != text  # „EMUGE-FRANKEN FRANKEN 3848“
    ):
        text = f"{html.escape(hersteller)} {text}"
    if getattr(w, "link", ""):
        text = _verweis(w.link, text)
    return text


def _katalog_kurz(w, namen):
    """Ein Werkzeug aus dem Katalog kurz: „Ø 32 Hoffmann“ als Link – hier zählt der Durchmesser.
    Der ganze Name (Reihe, Artikel) kommt nach `namen` (Link → Name) für den Tooltip unter der
    Maus: zwölf lange Artikelnamen hintereinander liest niemand (Zeigen statt sagen)."""
    from . import werkzeuge as wz

    hersteller = (getattr(w, "hersteller", "") or getattr(w, "name", "")).split()
    durchmesser = dezimal(wz.kurz(w)).partition("Ø")[2].strip()
    text = html.escape(
        " ".join(t for t in (f"Ø {durchmesser}" if durchmesser else "", *hersteller[:1]) if t)
    )
    link = getattr(w, "link", "")
    if not link:
        return text or _werkzeug_text(w)
    voll = dezimal(wz.kurz(w))
    if getattr(w, "name", ""):
        voll = f"{w.name} ({voll})"
    if getattr(w, "hersteller", "") and w.hersteller.split()[0].lower() not in voll.lower():
        voll = wz.mit_hersteller(w.hersteller, voll)
    namen[link] = voll
    return _verweis(link, text)


def _vorschlag_zeile(v, namen=None):
    """Eine Tabellenzeile je Weg: links „Vorbohren bis Ø 38“, rechts „deins: T3 Bohrer Ø 20 ·
    größer im Katalog: Ø 32 Hoffmann, …“. `namen`: siehe _katalog_kurz."""
    namen = {} if namen is None else namen
    weg = {
        "vorbohren": tr("beta.werkzeuge.vorbohren"),
        "schruppen": tr("beta.werkzeuge.schruppen"),
        "ecken": tr("beta.werkzeuge.ecken"),
        "bohrfraesen": tr("beta.werkzeuge.bohrfraesen"),
        "tauchfraesen": tr("beta.werkzeuge.tauchfraesen"),
    }[v.weg]
    teile = []
    if v.eigenes is not None:
        nummer = getattr(v.eigenes, "nummer", 0)
        name = _werkzeug_text(v.eigenes)
        teile.append(tr("beta.werkzeuge.eigenes", name=f"T{nummer} {name}" if nummer else name))
    elif v.zu_kurz:
        teile.append(tr("beta.werkzeuge.zu_kurz"))
    elif v.weg not in ("bohrfraesen", "tauchfraesen"):
        teile.append(tr("beta.werkzeuge.keins"))
    if v.katalog:
        teile.append(
            tr(
                "beta.werkzeuge.aus_katalog",
                namen=", ".join(_katalog_kurz(w, namen) for w in v.katalog),
            )
        )
    grenze = tr("beta.werkzeuge.bis", d=dezimal(f"{v.grenze:.0f}"))
    links = f'<td style="white-space: nowrap; padding-right: 8px;"><b>{weg}</b> {grenze}</td>'
    return f"<tr>{links}<td>{' · '.join(teile)}</td></tr>"


def messmerkmal(job, davor=None):
    """Was ein Taster am Messstopp messen würde (messen.merkmal, Plan C3b): das Merkmal der am Job
    gemerkten Flächen – nach „Bohrung fräsen“ ihrer Bohrung (der Ø) –, um das, was die Operation
    `davor` (ohne: die letzte mit Werkzeug, die keine Bohrung fräst – gangfolge.davor_messen) an
    der Wand lässt (gangfolge.messmerkmal) – None, wenn sie keins ergeben."""
    from . import gangfolge as gf

    flaechen = list(getattr(job, EIGENSCHAFT_FLAECHEN, []))
    if not flaechen:
        return None
    if davor is None:
        davor = gf.davor_messen(operationen_von(job))
    try:
        form = vr.modell(job).Shape
    except Exception:  # noqa: BLE001 – kein Modell am Job
        return None
    return gf.messmerkmal(form, flaechen, davor)


def messmerkmal_roh(job):
    """Das Merkmal der am Job gemerkten Flächen auf Maß (ohne Rest) – None, wenn sie keins
    ergeben."""
    from . import gangfolge as gf

    flaechen = list(getattr(job, EIGENSCHAFT_FLAECHEN, []))
    try:
        form = vr.modell(job).Shape
    except Exception:  # noqa: BLE001 – kein Modell am Job
        return None
    return gf.messmerkmal(form, flaechen, None) if flaechen else None


def bohrung_messmerkmal(job, rest):
    """Was ein Taster an der Bohrung misst, die „Löcher“ fräst: die eine Bohrung unter den am Job
    gemerkten Flächen, um `rest` (mm je Seite) kleiner – None, wenn es nicht genau eine ist."""
    from . import bohrung_bahn as bb
    from . import messen

    try:
        form = vr.modell(job).Shape
        namen_ = [n for n in getattr(job, EIGENSCHAFT_FLAECHEN, []) if bb.ist_bohrung(form, n)]
        m = messen.merkmal(form, namen_) if namen_ else None
    except Exception:  # noqa: BLE001 – Part.OCCError: ein Name passt nicht mehr zum Modell
        return None
    return None if m is None else messen.soll(m, max(float(rest), 0.0))


def _hat_zyklus(s, m):
    """Misst die Steuerung `s` das Merkmal `m` mit einem Zyklus (Steuerung.messen_*)? Nicht ohne
    Merkmal und nicht die schräge oder schmale Nut (messen.Merkmal.zyklus_moeglich)."""
    if m is None or not m.zyklus_moeglich:
        return False
    return bool(getattr(s, f"messen_{m.art}", ""))


def _merkmal_text(m):
    """„Tasche 59,4 × 39,4 mm“, „Bohrung Ø 18 mm“ (messen.text)."""
    from . import messen

    return messen.text(m)


def _hat_loecher(job):
    """Ob unter den gemerkten Flächen eine Bohrung ist: ein hohler Zylinder über mindestens einen
    halben Umfang (Rundungen in Ecken sind Viertel)."""
    import math

    try:
        form = vr.modell(job).Shape
        for name in getattr(job, EIGENSCHAFT_FLAECHEN, []):
            flaeche = form.getElement(name)
            if flaeche.Surface.__class__.__name__ != "Cylinder" or tw.gewoelbt(flaeche):
                continue
            u0, u1, _v0, _v1 = flaeche.ParameterRange
            if u1 - u0 >= math.pi - 1e-6:
                return True
    except Exception:  # noqa: BLE001 – im Zweifel anbieten
        return True
    return False


def gang_davor(job):
    """So viel ließ der letzte Gang im Job stehen (mm): die letzte Operation mit Werkzeug – ihr
    Schlichtrest, ihr Aufmaß am Boden oder ihr Aufmaß (leerfahrt.gang_aufmass); 0 ohne Angabe.
    „Bohrung fräsen“ (und ihre Leerfahrt) zählt nicht: Ihr Gang ist der der Bohrung (Abschnitt
    „Löcher“, gemessen am Ø), nicht der der Wände – seit sie ihren Schlichtrest kennt, stünde nach
    den Löchern sonst 0 da, und „zwei gleiche Schnitte“ fehlte beim Schlichten."""
    from . import gangfolge as gf
    from . import leerfahrt as lf
    from . import messstopp as ms

    for op in reversed(operationen_von(job)):
        if getattr(op, "ToolController", None) is None or ms.ist_messstopp(op):
            continue
        if gf.ist_bohrungsgang(op):
            continue
        aufmass = lf.gang_aufmass(op)
        if aufmass is None:
            return 0.0
        if lf.gang_feld(op) == "AufmassBoden":
            # Ein Räumen lässt an der Wand und am Boden stehen – das Größere ist noch zu holen.
            aufmass = max(aufmass, float(getattr(op, "Aufmass", 0.0) or 0.0))
        return max(0.0, float(aufmass))
    return 0.0


def aufmass_vorschlag(job):
    """Das Aufmaß für den nächsten Gang: was der letzte stehen ließ (gang_davor) weniger
    AUFMASS_STUFE, nicht unter 0."""
    return max(0.0, round(gang_davor(job) - AUFMASS_STUFE, 3))


def aufmass_setzen(panel, ab, aufmass):
    """Trägt `aufmass` bei den Strategien des Abschnitts `ab` ein, die ein Feld „aufmass“ haben,
    und rechnet die Vorschau neu."""
    for block in panel.bloecke:
        if abschnitt(block) == ab and "aufmass" in block.felder:
            block.felder["aufmass"].setText(groesse_zeigen(aufmass, einheiten.LAENGE) or "0")
    panel.vorschau_starten()


def weiter_bearbeiten(
    job, ab, messstopp=False, aufmass=None, korrigieren=False, zwei=False, leerfahrt=False
):
    """Öffnet die Beta am Job `job` beim Abschnitt `ab` – mit den gemerkten Flächen; `messstopp`:
    vor den neuen Operationen ein Messstopp (messstopp.py); `aufmass` (mm): das Aufmaß dieses Gangs
    für die Strategien des Abschnitts; `korrigieren`: der Messzyklus korrigiert den Schlichtfräser
    – dafür schlichten die Strategien mit Radiuskorrektur (Haken „korrektur“). `zwei`: in zwei
    gleichen Schnitten – der Assistent legt den ersten mit dem halben Aufmaß an, „Anlegen“ hängt
    den Messstopp und denselben Schnitt auf `aufmass` an (gangfolge.folge); `leerfahrt`: nach
    jedem Schnitt derselbe noch einmal. Bei den Löchern gilt beides für „Bohrung fräsen“ mit
    Schlichtzug: Der erste Schnitt ist ihr Schlichtzug mit dem halben Aufmaß ihrer Helix, der
    zweite der Schlichtzug auf Maß (gangfolge.teilen) – ohne Feld fürs Aufmaß, das Ende ist 0."""
    from . import gangfolge as gf

    loecher = ab == LOECHER
    davor = gang_davor(job)
    ende = aufmass
    if loecher:
        ende, aufmass = 0.0, None  # das Feld „aufmass“ der Bohrung ist das ihrer Helix
    elif zwei and aufmass is not None and davor > aufmass + 1e-9:
        aufmass = gf.halbes_aufmass(davor, ende)
    else:
        zwei = False
    klon = vr.modell(job)
    teil = vr.original(klon)
    flaechen = list(getattr(job, EIGENSCHAFT_FLAECHEN, []))
    panel = BetaPanel(
        job.Document,
        (teil, flaechen[0] if flaechen else None),
        ab=ab,
        angeklickt=klon,
        flaechen=flaechen,
    )
    # Mit zwei Schnitten steht der Messstopp zwischen ihnen (_anlegen), nicht davor.
    panel._beta_messstopp = messstopp and not zwei
    panel._beta_korrigieren = bool(messstopp and korrigieren)
    panel._beta_folge = None
    if zwei or leerfahrt:
        panel._beta_folge = {
            "ende": ende if zwei else None,
            "leerfahrt": bool(leerfahrt),
            "messstopp": bool(messstopp and zwei),
            "nur_bohrungen": loecher,  # nicht Bohrer, Senker, Gewinde: nur der Schlichtzug
        }
    if loecher and zwei and "passung" in panel.bohrung.haken_felder:
        # Zwei Schnitte mit Messen sind eine Passung (Manuel, 2026-11-28): vorbohren, wo das
        # Loch noch zu ist, dann fräsen – auch, wo ein Bohrer mit ihrem Ø da wäre.
        panel.bohrung.haken_felder["passung"].setChecked(True)
    if panel._beta_korrigieren:
        for block in panel.bloecke:
            if abschnitt(block) == ab and "korrektur" in block.haken_felder:
                block.haken_felder["korrektur"].setChecked(True)
    if aufmass is not None:
        aufmass_setzen(panel, ab, aufmass)
    FreeCADGui.Control.showDialog(panel)
    return panel


def fertig_zeigen_an():
    return FreeCAD.ParamGet(PARAMETER_PFAD).GetBool(FERTIG_ZEIGEN, True)


_FERTIG = []  # (Job, neue Operationen) – das Fenster „Angelegt“, sobald die Kette durch ist
RUHIG_TAKTE = 3  # so oft hintereinander frei (je 500 ms), dann kommt das Fenster „Angelegt“


def fertig_melden(job, vorher):
    """After "Create": the window "Created" for what was added to the job (`vorher`: the names of
    its operations before) – not when it is switched off or nothing was added."""
    if job is None or not fertig_zeigen_an():
        return
    neu = {o.Name for o in operationen_von(job)} - vorher
    if neu:
        _FERTIG.append((job, neu))
        QtCore.QTimer.singleShot(300, _fertig_wenn_frei)


def _fertig_wenn_frei(ruhig=0):
    """Das Fenster „Angelegt“ erst, wenn kein Assistent mehr offen ist und keine Ebene der Kette
    mehr kommt (Manuel, 2026-11-08, an der G550: „ich hab auf maschine prüfen gedrückt geendet bin
    ich hier bei der nächsten aufspannung oder was soll das nun sein ??“ – das Fenster kam mit der
    Ebene „von oben“ zugleich). Die nächste Ebene öffnet sich mit einer Verzögerung: Erst nach
    RUHIG_TAKTE freien Takten hintereinander gilt die Kette als durch. Dann je Job ein Fenster."""
    from .gui_bearbeitung import _FOLGE

    if not _FERTIG:
        return
    if FreeCADGui.Control.activeDialog() or _FOLGE:
        QtCore.QTimer.singleShot(500, _fertig_wenn_frei)
        return
    if ruhig < RUHIG_TAKTE:
        QtCore.QTimer.singleShot(500, lambda: _fertig_wenn_frei(ruhig + 1))
        return
    offen = list(_FERTIG)
    _FERTIG.clear()
    for job, neu in offen:
        _fertig_oeffnen(job, neu)


def _fertig_oeffnen(job, neu):
    try:
        job.Operations  # noqa: B018 – der Job ist noch da (das Dokument nicht geschlossen)
    except (ReferenceError, RuntimeError):
        return
    fenster = FertigFenster(FreeCADGui.getMainWindow(), job, neu)
    fenster.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    fenster.show()


def _knapp_liste(job):
    """(Werkzeugverwaltung, [(Nummer, Werkzeug, heraus, tiefe, [Operationen])]) – je Werkzeug des
    Jobs, das tiefer fräst, als es heraussteht (postprozessor.knapp_tiefe, wie der Kopf des
    Programms warnt): wie weit es heraussteht, die größte Tiefe und die Operationen. Mit dem
    Magazin der Maschine (dort gilt, wie weit es an seinem Platz herausschaut). Leer, wenn alles
    reicht oder es sich nicht lesen lässt."""
    from . import job_schnittwerte as js
    from . import magazin as mg
    from . import postprozessor as pp
    from . import schwenken as sw
    from . import werkzeuge as wz

    je_werkzeug = {}
    bibliothek = None
    try:
        bibliothek = wz.Bibliothek.laden()
        mg.des_jobs(rw.grundjob_von(job), bibliothek)
        geschwenkt = sw.ist_ebene(job)
        merk = {}
        for op in operationen_von(job):
            tc = getattr(op, "ToolController", None)
            nummer = int(getattr(tc, "ToolNumber", 0) or 0) if tc is not None else 0
            if not nummer:
                continue
            name = getattr(tc, "Name", "")
            if name not in merk:
                merk[name] = pp._einspannung_des_controllers(tc, bibliothek)
            _name, einspannung, heraus, _masse = merk[name]
            if not einspannung:
                continue
            tiefe = pp.knapp_tiefe(job, op, heraus, geschwenkt)
            if tiefe is None:
                continue
            eintrag = je_werkzeug.setdefault(
                nummer, [nummer, js.werkzeug_von(tc, bibliothek), heraus, 0.0, []]
            )
            eintrag[3] = max(eintrag[3], tiefe)
            eintrag[4].append(op)
    except Exception as fehler:  # noqa: BLE001 – die Warnung darf das Fenster nicht verhindern
        FreeCAD.Console.PrintLog(f"Angelegt: Auskragung nicht geprüft: {fehler}\n")
    return bibliothek, [tuple(e) for e in je_werkzeug.values()]


VERWEIS_BLOCK = "block|"  # in der Übersicht: „block|<Kennung>|<Verweis der Strategie>“
ZEIGE = "zeige|"  # Verweis einer Zeile der Übersicht: nur ihre Wege im Teil
FASEN_DAZU = "fasen|"  # Verweis in der Übersicht: die ausgelassenen Fasen in die Wahl
# Zeigen statt beschreiben (Manuel, 2026-11-11: „gibts vll einfach ne andere möglichkeit das gesagte
# … zu zeigen“): Was der Satz mit „Face1, Face2, Face4“ sagte, steht als Farbe im Teil.
UNFERTIG_FARBE = "#f08c00"  # hat am Ende keine genaue Bahn
REST_FARBE = "#8e44ad"  # geht in dieser Aufspannung von oben nicht
# Der Rest an der Unterkante (3D-Schlichten, B-033): als dicke Linie um ihn im Teil – rot, weil das
# Orange der „nicht fertigen“ Flächen dem der zweiten Bahn (3D-Schlichten) gleicht.
UNTERKANTE_FARBE = "#e01b24"
UNTERKANTE_BREITE = 4  # Pixel – die Wege sind 2 breit
TASCHE_FARBE = "#2f9be0"  # gehört zur Tasche der Auswahl, ist aber nicht gewählt
EBENE_FARBE = "#12a594"  # kommt in einer eigenen Ebene dran (geschwenkt oder von oben)
BLASS = "#909090"  # nur Flächen (Balken, Kästchen) – Schrift ist farben.GRAU
LEISTE_SCHLEIER = (6, 11)  # Deckkraft des Tons der Schrittleiste (0 … 255): hell, dunkel
WARN_ROT = farben.ROT
BALKEN_FARBE = "#3584e4"  # der Zeitbalken einer angehakten Strategie
BALKEN_ZEICHEN = 8  # so viele „▬“ hat in der Übersicht die längste Bearbeitung


class _Linienzug:
    """Eine Linie für gui_bahnvorschau, die keine Bahn ist (der Rest an der Unterkante): alle
    Punkte im Vorschub, dicker gezeichnet (`linienbreite`)."""

    def __init__(self, punkte):
        from . import bahn as bn

        self.punkte = [bn.Punkt(False, x, y, z) for x, y, z in punkte]
        self.linienbreite = UNTERKANTE_BREITE


def _unterkante_linien(unterkante):
    """[_Linienzug] um den Rest an der Unterkante (schlichten3d_bahn.Unterkante); [] ohne."""
    if unterkante is None:
        return []
    return [_Linienzug(linie) for linie in unterkante.linien if len(linie) >= 2]


def _verweise_fuer(kennung, text):
    """Der Satz einer Strategie für die Übersicht: seine Verweise führen über die Übersicht zu
    ihr zurück (BetaPanel._uebersicht_verweis)."""
    import re

    return re.sub(
        r'href="([^"]+)"', lambda m: f'href="{VERWEIS_BLOCK}{kennung}|{m.group(1)}"', text or ""
    )


def _kurz_mit_verweisen(kennung, satz):
    """Für „Nicht dabei“: vom Satz einer Strategie nur der Grund (bis zum ersten Doppelpunkt oder
    Punkt) und dahinter seine Verweise („So einrichten“, „T1 auf 51 mm ausspannen“) – der ganze
    Satz ist der Tooltip der Übersicht. Zeigen statt beschreiben: was fehlt, ist ein Klick."""
    import re

    grund = re.split(r"[:.](?:\s|$)", _ohne_marken(satz), maxsplit=1)[0].strip()
    verweise = re.findall(r"<a [^>]*>.*?</a>", _verweise_fuer(kennung, satz))
    teile = [html.escape(grund, quote=False)] if grund else []
    return " – ".join(teile + [" · ".join(verweise)] if verweise else teile)


def _ohne_marken(text):
    """Ein Satz der Oberfläche ohne seine HTML-Marken (Verweise, Farben) – für die Übersicht."""
    import re

    return html.unescape(re.sub(r"<[^>]+>", " ", text or "")).strip()


def _zehntel(minuten):
    """„1,4“ – und „< 0,1“ für alles, was auf 0,0 rundete: „Restmaterial (T3, 0,0 min)“ las sich,
    als gäbe es dort nichts zu tun."""
    if 0.0 < minuten < 0.05:
        return dezimal("< 0.1")
    return dezimal(f"{minuten:.1f}")


def _minuten_text(minuten):
    """„0,3 min“, „< 0,1 min“, „12 min“, „2 h 05 min“."""
    if minuten < 10:
        return tr("va.zeit.min", min=_zehntel(minuten))
    gesamt = int(round(minuten))
    if gesamt < 60:
        return tr("va.zeit.min", min=gesamt)
    return tr("va.zeit.h", h=gesamt // 60, min=f"{gesamt % 60:02d}")


class FertigFenster(QtGui.QDialog):
    """Nach „Anlegen“ (Konzept B6, Schritt „Prüfen“): was jetzt im Job steht – je Operation ihre
    Zeit (einrichtblatt.minuten), die eben angelegten fett –, zusammen, und die nächsten Schritte
    als Knöpfe (Gedächtnis „Nächster Schritt als Knopf“): „Auf der Maschine prüfen“, „Programm
    schreiben“, „Einrichtblatt“, „Weiter bearbeiten“. Die Zeiten rechnet es eine Operation je
    Uhrtakt – bei großen 3D-Bahnen bleibt das Fenster bedienbar. Ändert nichts am Job."""

    offen = None  # für die Oberflächen-Szenarien

    def __init__(self, eltern, job, neu=()):
        super().__init__(eltern)
        from . import maschinenspeicher as msp

        FertigFenster.offen = self
        self.job = job
        self.setWindowTitle(tr("beta.fertig.titel"))
        self.setMinimumWidth(480)
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setSpacing(10)
        karte = QtGui.QFrame()
        karte.setObjectName("bfFertigCard")
        karte.setStyleSheet(karte_stil("bfFertigCard"))
        karte_aufbau = QtGui.QVBoxLayout(karte)
        karte_aufbau.setContentsMargins(12, 10, 12, 10)
        karte_aufbau.setSpacing(8)
        kopf = QtGui.QLabel(tr("beta.fertig.kopf", job=job.Label, n=len(neu)))
        kopf.setWordWrap(True)
        kopf.setStyleSheet("font-weight: bold;")
        karte_aufbau.addWidget(kopf)
        self.liste = QtGui.QTreeWidget()
        self.liste.setRootIsDecorated(False)
        self.liste.setAlternatingRowColors(True)
        self.liste.setUniformRowHeights(True)
        # Zwischen Name und Zeit ein Balken: Was am längsten dauert, sieht man (wie in der Übersicht).
        self.liste.setHeaderLabels([tr("beta.fertig.operation"), "", tr("beta.fertig.zeit")])
        self._zeilen = []
        self._dauern = {}  # Name der Operation → Minuten, für die Balken
        for op, _ebene in rw.operationen_mit_ebene(job):
            zeile = QtGui.QTreeWidgetItem([op.Label, "", tr("ba.frage.rechnet")])
            zeile.setTextAlignment(2, QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            zeile.setForeground(1, QtGui.QBrush(QtGui.QColor(BALKEN_FARBE)))
            if op.Name in neu:
                schrift = zeile.font(0)
                schrift.setBold(True)
                zeile.setFont(0, schrift)
            self.liste.addTopLevelItem(zeile)
            self._zeilen.append((op, zeile))
        # Eine Zeile anklicken wählt die Operation – FreeCAD hebt ihre Bahn im Teil hervor.
        self.liste.setToolTip(tr("beta.fertig.liste.tooltip"))
        self.liste.itemClicked.connect(self._zeile_gewaehlt)
        self.liste.resizeColumnToContents(2)
        self.liste.header().setStretchLastSection(False)
        self.liste.header().setSectionResizeMode(0, QtGui.QHeaderView.Stretch)
        # So hoch wie die Operationen (höchstens FERTIG_ZEILEN), nicht ein leeres Feld darunter.
        hoehe = self.liste.sizeHintForRow(0) if self._zeilen else 18
        self.liste.setFixedHeight(
            self.liste.header().sizeHint().height()
            + hoehe * min(max(len(self._zeilen), 1), FERTIG_ZEILEN)
            + 2 * self.liste.frameWidth()
            + 2
        )
        karte_aufbau.addWidget(self.liste)
        self.summe = _grau(tr("ba.frage.rechnet"))
        karte_aufbau.addWidget(self.summe)
        # Was der Kopf des Programms als „ACHTUNG – knapp“ schriebe, steht schon hier, bevor
        # jemand das Programm schreibt – und zwar gezeigt: die Zeilen der Operationen rot, je
        # Werkzeug ein Satz mit dem Knopf, der es behebt („T3 auf 35 mm ausspannen“).
        self.warnung = QtGui.QLabel()  # der Text aller Sätze – für die Szenarien
        self.warnung.hide()
        self.knapp_box = QtGui.QWidget()
        QtGui.QVBoxLayout(self.knapp_box).setContentsMargins(0, 0, 0, 0)
        karte_aufbau.addWidget(self.knapp_box)
        aufbau.addWidget(karte)
        self.knapp_knoepfe = []
        self._knapp_zeigen()
        # Der Messzyklus sollte korrigieren und misst nur: warum (gangfolge.korrektur_setzen).
        saetze = [getattr(op, "OhneKorrektur", "") for op, _z in self._zeilen if op.Name in neu]
        self.nur_messen = QtGui.QLabel("\n".join(satz for satz in saetze if satz))
        self.nur_messen.setWordWrap(True)
        self.nur_messen.setVisible(bool(self.nur_messen.text()))
        karte_aufbau.addWidget(self.nur_messen)
        zeile = QtGui.QHBoxLayout()
        self.knopf_pruefen = knopf(
            tr("beta.fertig.pruefen"),
            tr("beta.fertig.pruefen.tooltip"),
            lambda: self._befehl("CamAddon_AufMaschinePruefen"),
        )
        self.knopf_programm = knopf(
            tr("beta.fertig.programm"),
            tr("beta.fertig.programm.tooltip"),
            lambda: self._befehl("CamAddon_ProgrammSchreiben"),
        )
        self.knopf_blatt = knopf(
            tr("beta.fertig.blatt"),
            tr("beta.fertig.blatt.tooltip"),
            lambda: self._befehl("CamAddon_Einrichtblatt"),
        )
        self.knopf_weiter = knopf(
            tr("befehl.beta.weiter.titel"),
            tr("beta.fertig.weiter.tooltip"),
            lambda: self._befehl("CamAddon_WeiterBearbeitenBeta"),
        )
        self.knopf_weiter.setVisible(
            hasattr(job, EIGENSCHAFT_FLAECHEN) and naechster_abschnitt(job) is not None
        )
        # Der Knopf zum Ziel fällt auf (wie „Alles vorschlagen →“): Wer nicht liest, findet
        # „Programm schreiben …“.
        self.knopf_programm.setStyleSheet(primaer_knopf_stil())
        for k in (self.knopf_pruefen, self.knopf_programm, self.knopf_blatt, self.knopf_weiter):
            zeile.addWidget(k)
        zeile.addStretch()
        aufbau.addLayout(zeile)
        unten = QtGui.QHBoxLayout()
        self.haken_zeigen = QtGui.QCheckBox(tr("beta.fertig.zeigen"))
        self.haken_zeigen.setToolTip(tr("beta.fertig.zeigen.tooltip"))
        self.haken_zeigen.setChecked(fertig_zeigen_an())
        self.haken_zeigen.toggled.connect(
            lambda an: FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(FERTIG_ZEIGEN, bool(an))
        )
        unten.addWidget(self.haken_zeigen)
        unten.addStretch()
        unten.addWidget(knopf(tr("kg.schliessen"), "", self.accept))
        aufbau.addLayout(unten)
        self._dynamik = msp.dynamik_des_jobs(rw.grundjob_von(job))
        # Die Werkzeugwechsel der Folge, mit der Wechselzeit der Maschine (wie die Fragen, W-040).
        from . import magazin as mg

        pfad = mg.maschine_von(rw.grundjob_von(job))
        eintrag = msp.finde(msp.laden(), pfad) if pfad else None
        nummern = [
            int(getattr(op.ToolController, "ToolNumber", 0))
            for op, _zeile in self._zeilen
            if getattr(op, "ToolController", None) is not None
        ]
        # Nur die Wechsel zwischen den Operationen – wie „Auf der Maschine prüfen“ (abfahren) und
        # die Zeit im Assistenten (_wechsel_zahl). Bis 0.398.0 zählte das Fenster das erste
        # Einwechseln mit: am Winkel „mit 2 Werkzeugwechseln“, das Prüfen „1 × 10 s“.
        self.wechsel = sum(1 for a, b in zip(nummern, nummern[1:], strict=False) if a != b)
        self._wechsel_minuten = self.wechsel * msp.wechselzeit_von(eintrag) / 60.0
        self._offen = list(self._zeilen)
        self._ausstehend = set()  # Operationen, deren Zeit ein Nebenrechner rechnet
        self.minuten = 0.0
        self.fertig = False
        QtCore.QTimer.singleShot(0, self._naechste)

    def _naechste(self):
        """Die Zeit der nächsten Operation – eine je Uhrtakt; eine große in einem Nebenrechner
        (_im_nebenrechner)."""
        if FertigFenster.offen is not self or not self._offen:
            return
        op, zeile = self._offen.pop(0)
        tc = getattr(op, "ToolController", None)
        if tc is None:
            self._eintragen(op, zeile, 0.0)
        elif not self._im_nebenrechner(op, zeile, tc):
            self._eintragen(op, zeile, self._rechnen(op, tc))
        if self._offen:
            QtCore.QTimer.singleShot(0, self._naechste)

    @staticmethod
    def _rechnen(op, tc):
        from . import einrichtblatt as eb

        try:
            return eb.minuten(op, tc)
        except Exception:  # noqa: BLE001 – dann ohne Zeit, wie im Einrichtblatt
            return 0.0

    def _im_nebenrechner(self, op, zeile, tc):
        """Ab MINUTEN_IM_NEBENRECHNER_AB Befehlen rechnet ein Nebenrechner die Zeit
        (einrichtblatt.minuten_gcode) – die Hobelbahn am Deckel (334 652 Befehle) stand sonst 1 s
        im Fenster (gemessen 2026-11-15), so bleibt nur toGCode (0,08 s). False: hier rechnen."""
        from . import einrichtblatt as eb
        from . import nebenrechner as nr

        try:
            gross = int(op.Path.Size) >= MINUTEN_IM_NEBENRECHNER_AB
        except Exception:  # noqa: BLE001
            gross = False
        if not gross:
            return False
        try:
            pool = nr.pool()
            if not pool.verfuegbar():
                return False
            auftrag = pool.auftrag(
                "einrichtblatt", "minuten_gcode", op.Path.toGCode(), eb.vorschub_von(tc)
            )
        except nr.Fehler:
            return False
        self._ausstehend.add(op.Name)

        def angekommen(a):
            if FertigFenster.offen is not self:
                return
            ok = a.fehler is None and not a.abgebrochen
            self._eintragen(op, zeile, a.ergebnis if ok else self._rechnen(op, tc), op.Name)

        auftrag.bei_fertig = angekommen
        return True

    def _eintragen(self, op, zeile, minuten, ausstehend=None):
        """Die Zeit einer Operation in ihre Zeile; ist es die letzte, die Balken und die Summe."""
        self._ausstehend.discard(ausstehend)
        zeile.setText(2, _minuten_text(minuten) if minuten > 0 else "–")
        self._dauern[op.Name] = minuten
        if self._offen or self._ausstehend:
            return
        # In der Reihenfolge der Zeilen, wie bisher – auch wenn ein Nebenrechner später kam.
        self.minuten = 0.0
        for o, _z in self._zeilen:
            self.minuten += self._dauern.get(o.Name, 0.0)
        laengste = max(self._dauern.values(), default=0.0)
        for o, z in self._zeilen:
            dauer = self._dauern.get(o.Name, 0.0)
            if laengste > 0 and dauer > 0:
                z.setText(1, "▬" * max(1, round(BALKEN_ZEICHEN * dauer / laengste)))
        self.liste.resizeColumnToContents(1)
        self.liste.resizeColumnToContents(2)
        zeit = _minuten_text(self.minuten + self._wechsel_minuten)
        if self.wechsel == 0:
            self.summe.setText(tr("beta.fertig.summe.keiner", zeit=zeit))
        elif self.wechsel == 1:
            self.summe.setText(tr("beta.fertig.summe.eins", zeit=zeit))
        else:
            self.summe.setText(tr("beta.fertig.summe", zeit=zeit, wechsel=self.wechsel))
        self.fertig = True

    def _zeile_gewaehlt(self, zeile):
        op = next((o for o, z in self._zeilen if z is zeile), None)
        if op is None:
            return
        try:
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(op.Document.Name, op.Name)
        except Exception as fehler:  # noqa: BLE001 – nur Anzeige
            FreeCAD.Console.PrintLog(f"Angelegt: Operation nicht gewählt: {fehler}\n")

    def _knapp_zeigen(self):
        """Je Werkzeug, das zu kurz heraussteht: seine Operationen rot in der Liste, darunter ein
        Satz und der Knopf „T… auf … mm ausspannen“ – er trägt es in die Werkzeugverwaltung (am
        Platz im Magazin) ein, die Warnung ist weg, und Einrichtblatt und Programmkopf nennen das
        neue Maß. Ist das Werkzeug dafür zu kurz, sagt es der Satz."""
        from . import postprozessor as pp

        box = self.knapp_box.layout()
        while box.count():
            altes = box.takeAt(0).widget()
            if altes is not None:
                altes.deleteLater()
        self.knapp_knoepfe = []
        normal = QtGui.QTreeWidgetItem().foreground(0)
        for _op, zeile in self._zeilen:
            zeile.setForeground(0, normal)
            zeile.setToolTip(0, "")
        bibliothek, liste = _knapp_liste(self.job)
        saetze = []
        for nummer, werkzeug, heraus, tiefe, operationen in liste:
            satz = tr(
                "beta.fertig.knapp.satz",
                t=nummer,
                heraus=dezimal(f"{heraus:.0f}"),
                tiefe=dezimal(f"{tiefe:.1f}"),
            )
            for op, zeile in self._zeilen:
                if op in operationen:
                    zeile.setForeground(0, QtGui.QBrush(QtGui.QColor(WARN_ROT)))
                    zeile.setToolTip(0, satz)
            reihe = QtGui.QWidget()
            aufbau = QtGui.QHBoxLayout(reihe)
            aufbau.setContentsMargins(0, 0, 0, 0)
            ziel = None
            if werkzeug is not None and bibliothek is not None:
                ziel = rw.ausspannen_auf(werkzeug, bibliothek, heraus, tiefe + pp.SPIEL_KNAPP)
            if ziel is None:
                satz += " " + tr("beta.fertig.knapp.zu_kurz")
            etikett = QtGui.QLabel("⚠ " + satz)
            etikett.setWordWrap(True)
            etikett.setStyleSheet(f"color: {WARN_ROT};")
            etikett.setToolTip(tr("beta.fertig.knapp.rat"))
            aufbau.addWidget(etikett, 1)
            if ziel is not None:
                weit, laenge = ziel
                taste = knopf(
                    tr("beta.fertig.ausspannen", t=nummer, mm=dezimal(f"{weit:.0f}")),
                    tr("beta.fertig.ausspannen.tooltip"),
                    lambda w=werkzeug, n=laenge, h=weit, b=bibliothek: self._ausspannen(w, n, h, b),
                )
                aufbau.addWidget(taste)
                self.knapp_knoepfe.append(taste)
            box.addWidget(reihe)
            saetze.append(satz)
        self.warnung.setText("\n".join(saetze))
        self.knapp_box.setVisible(bool(liste))

    def _ausspannen(self, werkzeug, laenge, heraus, bibliothek):
        rw.ausspannen_setzen(werkzeug, laenge, heraus, bibliothek)
        bibliothek.speichern()
        self._knapp_zeigen()

    def _befehl(self, name):
        """Den Job wählen und den Befehl starten – das Fenster geht zu."""
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(self.job.Document.Name, self.job.Name)
        self.accept()
        FreeCADGui.runCommand(name)

    def done(self, ergebnis):
        FertigFenster.offen = None
        super().done(ergebnis)


class BefehlNeueAufspannung:
    """„Neue Aufspannung (Beta)“: dasselbe Teil anders gespannt – ein neuer Job, die Beta beginnt
    bei der Aufspannung (Manuel, 2026-10-30: „wenn ich eine weitere Operation haben möchte, das
    heißt irgendwie anders eingespannt, muss ich einfach eine neue … einfügen“)."""

    def GetResources(self):
        return {
            "Pixmap": symbol("bearbeitung.svg"),
            "MenuText": tr("befehl.beta.aufspannung.titel"),
            "ToolTip": tr("befehl.beta.aufspannung.tooltip"),
        }

    def IsActive(self):
        return not FreeCADGui.Control.activeDialog()  # what is missing, _job_or_ask says

    def Activated(self):
        from . import schwenken as sw

        gewaehlt = _gewaehlter_job()
        job = _job_or_ask(
            tr("befehl.beta.aufspannung.titel"),
            tr("beta.aufspannung.kein_job"),
            # A tilted plane belongs to its base job – only offered when it is selected itself.
            lambda job: job is gewaehlt or not sw.ist_ebene(job),
        )
        if job is not None:
            neue_aufspannung(job)


def neue_aufspannung(job, vorwahl=None):
    """Öffnet die Beta mit einem neuen Job für das Teil von `job` – bei Schritt 1; `vorwahl`: die
    Flächen, die in Schritt 2 gewählt sind (umspannen)."""
    teil = vr.original(vr.modell(job))
    panel = BetaPanel(job.Document, (teil, None), neu=True, umspannen=True)
    panel._beta_vorwahl = list(vorwahl or [])
    panel._beta_rest_davor = list(vorwahl or [])
    from . import schwenken as sw

    panel._beta_grundjob = job.Grundjob if sw.ist_umspannen(job) else rw.grundjob_von(job)
    if panel.job is not None:
        panel._an_grundjob_haengen(panel.job)
    FreeCADGui.Control.showDialog(panel)
    return panel


def _spitze_einer_bohrung(form, name, gewaehlt):
    """Ist die Fläche `name` die Bohrspitze (ein Kegel, senkrecht, die Spitze auf der Achse unter
    dem Grund) einer der gewählten Bohrungen? Sie gehört zur Bohrung, wie der Grund einer
    Senkung: Bohren und „Bohrung fräsen“ machen sie mit. Bis 0.398.0 fragte der Schritt
    „Flächen“ nach einer „Tasche, in der noch Material steht“, wenn nur die Wand eines
    Kernlochs Ø 6,8 angeklickt war, und „Weiter“ ging nicht (Alltagsteile Runde 2, 2026-11-28)."""
    import Part

    from . import bohrung_bahn as bb

    try:
        flaeche = form.getElement(name)
        kegel = flaeche.Surface
        if not isinstance(kegel, Part.Cone) or abs(abs(kegel.Axis.z) - 1.0) > 1e-6:
            return False
        spitze = kegel.Apex
        for b in bb.bohrungen(form, [n for n in gewaehlt if n.startswith("Face")]):
            if b.spitze <= 0:
                continue
            auf_achse = abs(spitze.x - b.mitte[0]) < 1e-4 and abs(spitze.y - b.mitte[1]) < 1e-4
            if auf_achse and abs(flaeche.BoundBox.ZMax - b.z_unten) < 1e-4:
                return True
    except Exception:  # noqa: BLE001 – keine Fläche, die sich so fragen lässt
        return False
    return False


_UMSPANNEN = {}  # „Anlegen und Teil umspannen“: der Job und die Flächen für die neue Aufspannung


def _umspannen_wenn_frei():
    """Ist kein Aufgabenfenster mehr offen (die Ebenen der Kette sind durch), die neue
    Aufspannung; sonst wartet es auf das Schließen des nächsten Beta-Fensters."""
    if not _UMSPANNEN or FreeCADGui.Control.activeDialog():
        return
    job, flaechen = _UMSPANNEN.get("job"), _UMSPANNEN.get("flaechen")
    _UMSPANNEN.clear()
    try:
        if job is None or job.Document.getObject(job.Name) is None:
            return
    except Exception:  # noqa: BLE001 – das Dokument ist zu
        return
    neue_aufspannung(job, flaechen)


BEFEHLE = {
    "CamAddon_BearbeitungBeta": BefehlBearbeitungBeta,
    "CamAddon_WeiterBearbeitenBeta": BefehlWeiterBearbeiten,
    "CamAddon_NeueAufspannungBeta": BefehlNeueAufspannung,
}
WERKZEUGLEISTE_NAME = "CAM-Addon Beta"
# Die Schritte sind seit 0.350.0 der Assistent „Bearbeitung“; „Weiter bearbeiten“ und „Neue
# Aufspannung“ stehen in der gewohnten Leiste. Hier kommt, was wieder neu zum Ausprobieren ist:
# der CAM-Begleiter (gui_cockpit) und die Werkstatt (gui_werkstatt) – ihre Befehle meldet
# gui_start an. Mit demselben Haken öffnet der Doppelklick auf eine Bearbeitung das kompakte
# Fenster (gui_operation_panel).
WERKZEUGLEISTE = ["CamAddon_Cockpit", "CamAddon_Werkstatt"]


def leiste_anhaengen(arbeitsbereich):
    """Hängt die Beta-Leiste und das Menü „Beta“ an, wenn die Beta an ist – nimmt sie weg, wenn
    nicht. True, wenn sich etwas geändert hat."""
    neu = False
    an = beta_an() and bool(WERKZEUGLEISTE)
    da = WERKZEUGLEISTE_NAME in arbeitsbereich.listToolbars()
    if an and not da:
        arbeitsbereich.appendToolbar(WERKZEUGLEISTE_NAME, WERKZEUGLEISTE)
        arbeitsbereich.appendMenu(["CAM-Addon", tr("beta.menue")], WERKZEUGLEISTE)
        neu = True
    elif not an and da:
        arbeitsbereich.removeToolbar(WERKZEUGLEISTE_NAME)
        arbeitsbereich.removeMenu(tr("beta.menue"))
        neu = True
    return neu
