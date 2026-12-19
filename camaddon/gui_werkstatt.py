# SPDX-License-Identifier: LGPL-2.1-or-later
"""Beta: die „Werkstatt“ – Werkzeuge, Halter, Magazine, Spannmittel, Maschinen und Werkstoffe in
EINEM Fenster, links die Bereiche mit Zählern, dazu der Bereich „Prüfung“, der Lücken in der
Einrichtung findet (Doppelklick springt hin).

Das Fenster baut nichts nach: Jede Seite IST das gewohnte Fenster (gui_werkzeuge, gui_halter,
gui_magazine, gui_spannmittel, gui_maschinen, gui_werkstoffe), nur eingebettet statt als eigenes
Fenster – was dort dazukommt (zuletzt die Spalte „Kühlung“ der Magazine), steht von selbst auch
hier. Eine Seite entsteht erst beim ersten Klick. Werkzeuge, Halter, Magazine und Werkstoffe
arbeiten an derselben Bibliothek; gespeichert wird unten mit „Anwenden“ oder „OK“ für alles.

Solange die Werkstatt offen ist, holen die gewohnten Befehle „Werkzeugverwaltung“, „Halter“ und
„Maschinen“ sie nach vorn, statt ein zweites Fenster auf dieselbe Datei zu öffnen (_eingebettet).

Ursprung: Geminis Fassung (refs/agy/main), übernommen als Beta (Manuel, 2026-12-11): sichtbar
nur mit dem Haken „Beta-Funktionen zeigen“ (gui_bearbeitung_beta.WERKZEUGLEISTE).
"""

import contextlib

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import farben, symbol
from . import maschinenspeicher as msp
from .gui_halter import HalterDialog
from .gui_hilfe import kopfzeile
from .gui_magazine import MagazinDialog
from .gui_maschinen import MaschinenDialog
from .gui_spannmittel import SpannmittelDialog
from .gui_teile import fenster_merken, knopf, primaer_knopf_stil, rueckfrage, ruhiges_mausrad
from .gui_werkstoffe import WerkstoffDialog
from .gui_werkzeuge import WerkzeugDialog, iso_symbol
from .sprache import tr

FENSTER_GROESSE = (1180, 760)  # Pixel
NAV_BREITE = 200  # Pixel: die Liste der Bereiche links
KOPF_RAND = 12  # Pixel: Luft über und unter einem zweizeiligen Spaltenkopf


def _nav_stil():
    """Ruhige, gut lesbare Seitenleiste links (hell und dunkel, ohne Qt-Default-Schwarz)."""
    dunkel = farben.dunkel()
    bg = "rgba(255, 255, 255, 10)" if dunkel else "rgba(0, 0, 0, 7)"
    rand = "rgba(255, 255, 255, 32)" if dunkel else "rgba(0, 0, 0, 28)"
    text = farben.schrift("#e2e8f0", 10) if dunkel else farben.schrift("#1e293b", 7)
    hover = "rgba(255, 255, 255, 24)" if dunkel else "rgba(0, 0, 0, 14)"
    return (
        f"QListWidget {{ background-color: {bg}; border: 1px solid {rand};"
        f" border-radius: 8px; padding: 6px 4px; outline: none; color: {text}; }}"
        "QListWidget::item { padding: 7px 10px; border-radius: 6px; margin: 1px 2px; }"
        f"QListWidget::item:hover {{ background-color: {hover}; }}"
        "QListWidget::item:selected { background-color: #2563eb; color: #ffffff;"
        " font-weight: bold; }"
    )


def _diag_banner_stil(ok):
    """Sanft grün/gelb getöntes Status-Banner über der Prüfungs-Tabelle."""
    if ok:
        bg = "rgba(138, 226, 52, 26)" if farben.dunkel() else "rgba(46, 125, 50, 22)"
        rand = "rgba(138, 226, 52, 95)" if farben.dunkel() else "rgba(46, 125, 50, 80)"
    else:
        bg = "rgba(242, 201, 76, 28)" if farben.dunkel() else "rgba(185, 119, 14, 22)"
        rand = "rgba(242, 201, 76, 105)" if farben.dunkel() else "rgba(185, 119, 14, 90)"
    return (
        f"QFrame#wsDiagBanner {{ background-color: {bg}; border: 1px solid {rand};"
        " border-radius: 6px; }"
    )


def _warn_symbol():
    """Kleines 12×12-Warndreieck für Zeilen der Werkstatt-Prüfung."""
    pix = QtGui.QPixmap(12, 12)
    pix.fill(QtCore.Qt.transparent)
    maler = QtGui.QPainter(pix)
    maler.setRenderHint(QtGui.QPainter.Antialiasing)
    maler.setPen(QtCore.Qt.NoPen)
    maler.setBrush(QtGui.QColor(farben.GELB))
    dreieck = QtGui.QPolygonF(
        [QtCore.QPointF(6.0, 1.2), QtCore.QPointF(11.2, 10.6), QtCore.QPointF(0.8, 10.6)]
    )
    maler.drawPolygon(dreieck)
    maler.end()
    return QtGui.QIcon(pix)


# Die Bereiche in der Reihenfolge der Liste: (Schlüssel, Titel, Bild, Satz über der Seite).
BEREICHE = (
    (
        "werkzeuge",
        lambda: tr("ws_hub.nav.werkzeuge"),
        "werkzeugverwaltung.svg",
        lambda: tr("ws_hub.info.werkzeuge"),
    ),
    ("halter", lambda: tr("ws_hub.nav.halter"), "halter.svg", lambda: tr("ws_hub.info.halter")),
    (
        "magazine",
        lambda: tr("ws_hub.nav.magazine"),
        "bestueckung.svg",
        lambda: tr("ws_hub.info.magazine"),
    ),
    (
        "spannmittel",
        lambda: tr("ws_hub.nav.spannmittel"),
        "spannmittel.svg",
        lambda: tr("ws_hub.info.spannmittel"),
    ),
    (
        "maschinen",
        lambda: tr("ws_hub.nav.maschinen"),
        "maschinen.svg",
        lambda: tr("ws_hub.info.maschinen"),
    ),
    (
        "werkstoffe",
        lambda: tr("ws_hub.nav.werkstoffe"),
        "camaddon.svg",
        lambda: tr("ws_hub.info.werkstoffe"),
    ),
    (
        "diagnose",
        lambda: tr("ws_hub.nav.diagnose"),
        "reichweite.svg",
        lambda: tr("ws_hub.info.diagnose"),
    ),
)
SCHLUESSEL = tuple(b[0] for b in BEREICHE)


def _jobs_offen():
    """Die Jobs des aktiven Dokuments ohne geschwenkte Ebenen – wie „Spannmittel“ sie nimmt
    (gui_spannmittel.oeffne)."""
    from . import job_schnittwerte as js
    from . import schwenken as sw

    dokument = FreeCAD.ActiveDocument
    if dokument is None:
        return []
    return [j for j in js.jobs(dokument) if not sw.ist_ebene(j)]


def _eingebettet(klasse):
    """Eine Fassung des Dialogs `klasse`, die als Seite in der Werkstatt lebt. OK, Abbrechen und
    Esc der Seite gelten der Werkstatt (sonst verschwände die Seite und ließe ein leeres Feld
    zurück). Und wer die Seite für ein offenes Fenster hält – die Befehle „Werkzeugverwaltung“,
    „Halter“, „Maschinen“ fragen `klasse.offen.isVisible()` und rufen `raise_()` –, bekommt die
    Werkstatt mit dieser Seite nach vorn: So gibt es nie zwei Fenster, die dieselbe Datei
    ändern."""

    class Eingebettet(klasse):
        werkstatt = None  # die Werkstatt, in der die Seite steckt (gesetzt nach dem Anlegen)
        bereich = ""  # ihr Schlüssel in BEREICHE

        def accept(self):
            if self.werkstatt is not None:
                self.werkstatt.accept()

        def reject(self):
            if self.werkstatt is not None:
                self.werkstatt.reject()

        def isVisible(self):  # noqa: N802 – Name von Qt
            return self.werkstatt is not None and self.werkstatt.isVisible()

        def raise_(self):
            if self.werkstatt is not None:
                self.werkstatt.bereich_waehlen(self.bereich)
                self.werkstatt.raise_()

        def activateWindow(self):  # noqa: N802 – Name von Qt
            if self.werkstatt is not None:
                self.werkstatt.activateWindow()

    Eingebettet.__name__ = f"Eingebettet{klasse.__name__}"
    return Eingebettet


def _anzahl_text(n):
    """„1 Hinweis …“ oder „3 Hinweise …“ – die Zeile über der Liste der Befunde."""
    return tr("ws_hub.diag.anzahl.eins", n=1) if n == 1 else tr("ws_hub.diag.anzahl", n=n)


class _Werkzeuge(_eingebettet(WerkzeugDialog)):
    """Die Werkzeugverwaltung als Seite. „Halter“ aus der Werkzeugleiste (gui_halter.oeffne ruft
    halter_zeigen ohne Werkzeug) zeigt den Bereich „Halter“ der Werkstatt statt eines zweiten
    Halter-Fensters darüber."""

    def halter_zeigen(self, mit_werkzeug=True):
        if mit_werkzeug or self.werkstatt is None:
            super().halter_zeigen(mit_werkzeug)
        else:
            self.werkstatt.bereich_waehlen("halter")


_Halter = _eingebettet(HalterDialog)
_Magazine = _eingebettet(MagazinDialog)
_Spannmittel = _eingebettet(SpannmittelDialog)
_Maschinen = _eingebettet(MaschinenDialog)
_Werkstoffe = _eingebettet(WerkstoffDialog)


class _DiagnoseSeite(QtGui.QWidget):
    """Der Bereich „Prüfung“: eine Zeile je Lücke in Werkzeugen, Haltern, Magazinen und Maschinen;
    Doppelklick oder der Knopf springt in den Bereich und wählt, wo es geht, den Eintrag."""

    def __init__(self, eltern, bei_sprung):
        super().__init__(eltern)
        self._bei_sprung = bei_sprung
        self.befunde = []  # [(Schlüssel des Bereichs, Satz, Werkzeug/Magazin oder None)]
        self._warn_icon = _warn_symbol()
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setContentsMargins(0, 0, 0, 0)
        aufbau.setSpacing(10)
        aufbau.addWidget(kopfzeile(tr("ws_hub.diag.titel"), "werkstatt"))

        self._banner = QtGui.QFrame()
        self._banner.setObjectName("wsDiagBanner")
        banner_aufbau = QtGui.QHBoxLayout(self._banner)
        banner_aufbau.setContentsMargins(12, 8, 12, 8)
        self.summe = QtGui.QLabel()
        self.summe.setWordWrap(True)
        banner_aufbau.addWidget(self.summe, 1)
        aufbau.addWidget(self._banner)

        self.tabelle = QtGui.QTableWidget(0, 2)
        self.tabelle.setHorizontalHeaderLabels(
            [tr("ws_hub.diag.spalte.bereich"), tr("ws_hub.diag.spalte.befund")]
        )
        self.tabelle.setSelectionBehavior(QtGui.QAbstractItemView.SelectRows)
        self.tabelle.setSelectionMode(QtGui.QAbstractItemView.SingleSelection)
        self.tabelle.setEditTriggers(QtGui.QAbstractItemView.NoEditTriggers)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setShowGrid(False)
        self.tabelle.setIconSize(QtCore.QSize(12, 12))
        self.tabelle.verticalHeader().hide()
        self.tabelle.verticalHeader().setDefaultSectionSize(30)
        self.tabelle.horizontalHeader().setSectionResizeMode(0, QtGui.QHeaderView.Interactive)
        self.tabelle.setColumnWidth(0, 145)
        self.tabelle.horizontalHeader().setSectionResizeMode(1, QtGui.QHeaderView.Stretch)
        self.tabelle.cellDoubleClicked.connect(lambda zeile, _s: self.springen(zeile))
        for taste in ("Return", "Enter"):
            kuerzel = QtGui.QShortcut(QtGui.QKeySequence(taste), self.tabelle)
            kuerzel.setContext(QtCore.Qt.WidgetShortcut)
            kuerzel.activated.connect(lambda: self.springen(self.tabelle.currentRow()))
        aufbau.addWidget(self.tabelle, 1)

        zeile = QtGui.QHBoxLayout()
        self.knopf_sprung = knopf(
            tr("ws_hub.diag.oeffnen"), "", lambda: self.springen(self.tabelle.currentRow())
        )
        self.knopf_sprung.setStyleSheet(
            "QPushButton:enabled { background-color: #2563eb; color: #ffffff; font-weight: bold;"
            " border: none; border-radius: 5px; padding: 6px 14px; }"
            "QPushButton:hover:enabled { background-color: #1d4ed8; }"
        )
        zeile.addWidget(self.knopf_sprung)
        zeile.addStretch()
        aufbau.addLayout(zeile)

    def pruefen(self, bibliothek):
        """Sucht die Lücken in `bibliothek` und der Liste der Maschinen und zeigt sie."""
        self.befunde = befunde(bibliothek, msp.laden())
        titel = {schluessel: text() for schluessel, text, _bild, _satz in BEREICHE}
        self.tabelle.setRowCount(len(self.befunde))
        for zeile, (bereich, satz, _ziel) in enumerate(self.befunde):
            self.tabelle.setItem(zeile, 0, QtGui.QTableWidgetItem(self._warn_icon, titel[bereich]))
            self.tabelle.setItem(zeile, 1, QtGui.QTableWidgetItem(satz))
        if self.befunde:
            self.tabelle.selectRow(0)
            self._banner.setStyleSheet(_diag_banner_stil(ok=False))
            self.summe.setStyleSheet(f"color: {farben.GELB}; font-weight: bold;")
            self.summe.setText("⚠ " + _anzahl_text(len(self.befunde)))
        else:
            self._banner.setStyleSheet(_diag_banner_stil(ok=True))
            self.summe.setStyleSheet(f"color: {farben.GRUEN}; font-weight: bold;")
            self.summe.setText("✓ " + tr("ws_hub.diag.alles_ok"))
        self.knopf_sprung.setEnabled(bool(self.befunde))

    def springen(self, zeile):
        """Öffnet den Bereich zur Zeile und wählt dort ihr Werkzeug oder Magazin."""
        if 0 <= zeile < len(self.befunde):
            bereich, _satz, ziel = self.befunde[zeile]
            self._bei_sprung(bereich, ziel)


def befunde(bibliothek, maschinen):
    """[(Bereich, Satz, Ziel)] – was in der Einrichtung fehlt: Werkzeuge ohne Halter, ohne
    Schnittwerte, ohne Länge; je Magazin, was gui_magazine.probleme meldet, und Einträge, deren
    Werkzeug es nicht mehr gibt; Maschinen, deren Datei fehlt. `Ziel`: das erste betroffene
    Werkzeug oder das Magazin (zum Hinspringen), sonst None."""
    from . import gui_magazine

    ergebnis = []
    werkzeuge = list(bibliothek.werkzeuge)
    if not werkzeuge:
        ergebnis.append(("werkzeuge", tr("ws_hub.diag.keine_werkzeuge"), None))
    ohne_halter = [w for w in werkzeuge if not w.halter]
    if ohne_halter:
        # Ohne einen einzigen Halter ist der erste Schritt, einen anzulegen.
        ziel = ("werkzeuge", ohne_halter[0]) if bibliothek.halter else ("halter", None)
        ergebnis.append(
            (
                ziel[0],
                (
                    tr("ws_hub.diag.ohne_halter.eins", n=1)
                    if len(ohne_halter) == 1
                    else tr("ws_hub.diag.ohne_halter", n=len(ohne_halter))
                ),
                ziel[1],
            )
        )
    ohne_schnitt = [w for w in werkzeuge if not any(w.schnittwerte.values())]
    if ohne_schnitt:
        ergebnis.append(
            (
                "werkzeuge",
                (
                    tr("ws_hub.diag.ohne_schnittwerte.eins", n=1)
                    if len(ohne_schnitt) == 1
                    else tr("ws_hub.diag.ohne_schnittwerte", n=len(ohne_schnitt))
                ),
                ohne_schnitt[0],
            )
        )
    ohne_laenge = [w for w in werkzeuge if not w.laenge_spindelnase and not w.ausspannlaenge]
    if ohne_laenge:
        ergebnis.append(
            (
                "werkzeuge",
                (
                    tr("ws_hub.diag.ohne_laenge.eins", n=1)
                    if len(ohne_laenge) == 1
                    else tr("ws_hub.diag.ohne_laenge", n=len(ohne_laenge))
                ),
                ohne_laenge[0],
            )
        )

    kennungen = {w.kennung for w in werkzeuge}
    for magazin in bibliothek.magazine:
        for problem in gui_magazine.probleme(magazin, maschinen):
            ergebnis.append(
                ("magazine", tr("ws_hub.diag.magazin", name=magazin.name, problem=problem), magazin)
            )
        verwaist = sum(1 for e in magazin.eintraege if e.werkzeug and e.werkzeug not in kennungen)
        if verwaist:
            ergebnis.append(
                (
                    "magazine",
                    (
                        tr("ws_hub.diag.magazin_verwaist.eins", name=magazin.name, n=1)
                        if verwaist == 1
                        else tr("ws_hub.diag.magazin_verwaist", name=magazin.name, n=verwaist)
                    ),
                    magazin,
                )
            )

    if not maschinen:
        ergebnis.append(("maschinen", tr("ws_hub.diag.keine_maschinen"), None))
    for eintrag in maschinen:
        if not eintrag.vorhanden:
            ergebnis.append(
                ("maschinen", tr("ws_hub.diag.maschine_fehlt", name=eintrag.name), None)
            )
    return ergebnis


def _spannmittel_zaehlen(pfad=None):
    """Wie viele Spannmittel die Datei trägt – nur gelesen, nichts beiseitegelegt; None, wenn
    sie nicht lesbar ist."""
    import json
    import os

    from . import spannmittel as sm

    pfad = pfad or sm.datei_pfad()
    if not os.path.exists(pfad):
        return 0
    try:
        with open(pfad, encoding="utf-8") as datei:
            return len(json.load(datei)["spannmittel"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


class WerkstattDialog(QtGui.QDialog):
    """Das Fenster „Werkstatt“: links die Bereiche, rechts die Seite des gewählten, unten
    „Anwenden“, „OK“ und „Abbrechen“ für alles zusammen."""

    offen = None  # das offene Fenster – es gibt höchstens eins

    def __init__(
        self, eltern=None, startbereich="werkzeuge", pfad_werkzeuge=None, pfad_spannmittel=None
    ):
        super().__init__(eltern or FreeCADGui.getMainWindow())
        WerkstattDialog.offen = self
        self._pfad_werkzeuge = pfad_werkzeuge  # None: die Dateien beim Benutzer
        self._pfad_spannmittel = pfad_spannmittel
        self._seiten = {}  # Schlüssel -> Seite (ein eingebetteter Dialog oder die Prüfung)
        self._aktuell = None
        self.setWindowTitle(tr("ws_hub.titel"))
        fenster_merken(self, "Werkstatt", FENSTER_GROESSE)

        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setSpacing(10)
        mitte = QtGui.QHBoxLayout()
        mitte.setSpacing(12)
        self.nav = QtGui.QListWidget()
        self.nav.setFixedWidth(NAV_BREITE)
        self.nav.setIconSize(QtCore.QSize(20, 20))
        self.nav.setSpacing(2)
        self.nav.setStyleSheet(_nav_stil())
        self.nav.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        for schluessel, titel, bild, satz in BEREICHE:
            eintrag = QtGui.QListWidgetItem(QtGui.QIcon(symbol(bild)), titel())
            eintrag.setData(QtCore.Qt.UserRole, schluessel)
            eintrag.setToolTip(satz())
            self.nav.addItem(eintrag)
        self.nav.currentRowChanged.connect(self._seite_wechseln)
        mitte.addWidget(self.nav)
        self.stapel = QtGui.QStackedWidget()
        mitte.addWidget(self.stapel, 1)
        aufbau.addLayout(mitte, 1)

        linie = QtGui.QFrame()
        linie.setFrameShape(QtGui.QFrame.HLine)
        linie.setFrameShadow(QtGui.QFrame.Plain)
        linie_farbe = "rgba(255, 255, 255, 30)" if farben.dunkel() else "rgba(0, 0, 0, 26)"
        linie.setStyleSheet(f"color: {linie_farbe};")
        aufbau.addWidget(linie)

        # Kein eigener „?“-Knopf hier unten: Jede Seite hat ihren oben rechts (die Prüfung den zur
        # Werkstatt) – zwei nebeneinander waren einer zu viel.
        unten = QtGui.QHBoxLayout()
        self.status = QtGui.QLabel()
        self.status.setStyleSheet(f"color: {farben.GRUEN}; font-weight: bold;")
        unten.addWidget(self.status, 1)
        self.knoepfe = QtGui.QDialogButtonBox(
            QtGui.QDialogButtonBox.Apply | QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel
        )
        # In der Sprache des Addons – Qt beschriftet sie sonst in der Sprache von FreeCAD
        # („Apply“ neben deutschen Seiten); die Hilfe nennt sie „Anwenden“, „OK“, „Abbrechen“.
        box = QtGui.QDialogButtonBox
        for welcher, text, tipp in (
            (box.Apply, tr("ws_hub.knopf.anwenden"), tr("ws_hub.knopf.anwenden.tooltip")),
            (box.Ok, tr("ws_hub.knopf.ok"), tr("ws_hub.knopf.ok.tooltip")),
            (box.Cancel, tr("ws_hub.knopf.abbrechen"), tr("ws_hub.knopf.abbrechen.tooltip")),
        ):
            self.knoepfe.button(welcher).setText(text)
            self.knoepfe.button(welcher).setToolTip(tipp)
        self.knoepfe.button(box.Ok).setStyleSheet(primaer_knopf_stil())
        self.knoepfe.button(QtGui.QDialogButtonBox.Apply).clicked.connect(self.speichern)
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        unten.addWidget(self.knoepfe)
        aufbau.addLayout(unten)

        ruhiges_mausrad(self)
        self.bereich_waehlen(startbereich)

    # --- Bereiche und ihre Seiten -------------------------------------------------------

    @property
    def werkzeuge(self):
        """Die eingebettete Werkzeugverwaltung – mit ihr die eine Bibliothek, an der Werkzeuge,
        Halter, Magazine und Werkstoffe arbeiten. Entsteht beim ersten Zugriff."""
        return self.seite("werkzeuge")

    def bereich_waehlen(self, schluessel, ziel=None):
        """Zeigt den Bereich `schluessel`; `ziel`: das Werkzeug oder Magazin, das dort gewählt
        sein soll."""
        if schluessel not in SCHLUESSEL:
            schluessel = SCHLUESSEL[0]
        self.nav.setCurrentRow(SCHLUESSEL.index(schluessel))
        if ziel is None:
            return
        if schluessel == "werkzeuge":
            self.werkzeuge._liste_aufbauen(auswahl=ziel)
        elif schluessel == "magazine":
            self.seite("magazine")._liste_fuellen(ziel)

    def seite(self, schluessel):
        """Die Seite des Bereichs – beim ersten Mal gebaut, vorher kostet sie nichts."""
        if schluessel not in self._seiten:
            seite = self._seite_bauen(schluessel)
            if isinstance(seite, QtGui.QDialog):
                self._einbetten(seite, schluessel)
            self._seiten[schluessel] = seite
            self.stapel.addWidget(seite)
        return self._seiten[schluessel]

    def _seite_bauen(self, schluessel):
        if schluessel == "werkzeuge":
            dialog = _Werkzeuge(self, pfad=self._pfad_werkzeuge)
            # Werkstoffe und Magazine stehen hier links in der Liste.
            dialog.knopf_werkstoffe.hide()
            dialog.knopf_magazine.hide()
            return dialog
        if schluessel == "halter":
            return _Halter(self, self.werkzeuge.bibliothek)
        if schluessel == "magazine":
            return _Magazine(self, self.werkzeuge.bibliothek)
        if schluessel == "spannmittel":
            return _Spannmittel(self, jobs=_jobs_offen(), pfad=self._pfad_spannmittel)
        if schluessel == "maschinen":
            return _Maschinen(self)
        if schluessel == "werkstoffe":
            return _Werkstoffe(self, self.werkzeuge.bibliothek, iso_symbol)
        return _DiagnoseSeite(self, self.bereich_waehlen)

    def _einbetten(self, dialog, schluessel):
        """Macht aus dem Dialog eine Seite: kein eigenes Fenster, keine eigenen Knöpfe „OK“,
        „Abbrechen“, „Schließen“ – die stehen unten für alle Bereiche."""
        dialog.werkstatt = self
        dialog.bereich = schluessel
        dialog.setWindowFlags(QtCore.Qt.Widget)
        if dialog.layout() is not None:
            dialog.layout().setContentsMargins(0, 0, 0, 0)
        for leiste in dialog.findChildren(QtGui.QDialogButtonBox):
            if leiste.parent() == dialog:
                leiste.hide()
        for k in dialog.findChildren(QtGui.QPushButton):
            if k.parent() == dialog and k.text() == tr("mg.schliessen"):
                k.hide()
        if schluessel == "magazine":
            self._magazine_anpassen(dialog)

    @staticmethod
    def _magazine_anpassen(dialog):
        """Die Seite „Magazine“ in der Werkstatt: Ihr Satz zum Speichern nennt die Knöpfe hier
        unten (im eigenen Fenster: die der Werkzeugverwaltung), und die Spaltenköpfe der Tabelle
        brechen auf zwei Zeilen um – die Seite ist schmaler als das Fenster „Magazine“, „Name an
        der Steuerung“ und „Halter an dieser Maschine“ waren sonst abgeschnitten."""
        for satz in dialog.findChildren(QtGui.QLabel):
            if satz.text() == tr("mg.speichern"):
                satz.setText(tr("ws_hub.magazine.speichern"))
        kopf = dialog.tabelle.horizontalHeader()
        kopf.setDefaultAlignment(QtCore.Qt.AlignCenter | QtCore.Qt.TextWordWrap)
        kopf.setFixedHeight(2 * kopf.fontMetrics().lineSpacing() + KOPF_RAND)

    def _halter_uebernehmen(self):
        """Die Seite „Halter“ arbeitet (wie das Fenster) an einer Kopie – beim Verlassen und vor
        dem Speichern kommt sie in die gemeinsame Bibliothek. Nur, solange sie die gezeigte Seite
        ist: Danach ist ihre Kopie alt (beim nächsten Betreten wird sie neu gezogen) und würde
        überschreiben, was bei den Werkzeugen inzwischen geändert wurde."""
        if self._aktuell == "halter":
            self._seiten["halter"].uebernehmen()

    def _seite_wechseln(self, index):
        if not 0 <= index < len(BEREICHE):
            return
        neu = SCHLUESSEL[index]
        if neu != "halter":
            self._halter_uebernehmen()
        elif self._aktuell == "werkzeuge":
            self.werkzeuge._felder_uebernehmen()
        seite = self.seite(neu)
        self.stapel.setCurrentWidget(seite)
        self._aktuell = neu

        # Die Seite zeigt, was die anderen inzwischen geändert haben.
        if neu == "werkzeuge":
            seite._halter_anbieten()
            seite._schnittwerte_zeigen()
        elif neu == "halter":
            seite.original = self.werkzeuge.bibliothek
            seite.bibliothek = self.werkzeuge.bibliothek.kopie()
            gewaehlt = seite.gewaehlt
            seite._fuellen(
                auswahl=next(
                    (
                        h
                        for h in seite.bibliothek.halter
                        if gewaehlt and h.kennung == gewaehlt.kennung
                    ),
                    None,
                )
            )
        elif neu == "magazine":
            seite.maschinen = msp.laden()
            seite._liste_fuellen(seite.magazin)
        elif neu == "maschinen":
            seite.fuellen()
        elif neu == "diagnose":
            seite.pruefen(self.werkzeuge.bibliothek)
        self._zaehler_zeigen()

    def _zaehler_zeigen(self):
        """„Werkzeuge (24)“ in der Liste links – aus dem, was schon geladen ist; die Prüfung zählt
        sofort mit (ohne ihre Seite vorzeitig zu bauen) und zeigt Hinweise oder „✓“."""
        zahl = {}
        hinweise = None
        if "werkzeuge" in self._seiten:
            bibliothek = self.werkzeuge.bibliothek
            zahl["werkzeuge"] = len(bibliothek.werkzeuge)
            zahl["halter"] = len(bibliothek.halter)
            zahl["magazine"] = len(bibliothek.magazine)
            with contextlib.suppress(
                Exception
            ):  # eigene und mitgelieferte, wie die Seite sie zeigt
                from . import werkstoffe as ws

                zahl["werkstoffe"] = len(bibliothek.eigene_werkstoffe) + len(ws.mitgelieferte())
            maschinen = (
                self._seiten["maschinen"].eintraege if "maschinen" in self._seiten else msp.laden()
            )
            zahl["maschinen"] = len(maschinen)
            hinweise = (
                len(self._seiten["diagnose"].befunde)
                if "diagnose" in self._seiten
                else len(befunde(bibliothek, maschinen))
            )
        if "spannmittel" in self._seiten:
            zahl["spannmittel"] = len(self._seiten["spannmittel"].sammlung.spannmittel)
        else:
            # Auch vor dem ersten Besuch der Seite eine Zahl, wie bei den Nachbarn – einmal aus
            # der Datei gelesen (ohne Datei: 0). Ist sie nicht lesbar, bleibt der Eintrag ohne
            # Zahl; die Seite selbst meldet das beim Öffnen.
            if not hasattr(self, "_spannmittel_zahl"):
                self._spannmittel_zahl = _spannmittel_zaehlen(self._pfad_spannmittel)
            if self._spannmittel_zahl is not None:
                zahl["spannmittel"] = self._spannmittel_zahl
        if "maschinen" in self._seiten:
            zahl["maschinen"] = len(self._seiten["maschinen"].eintraege)
        for zeile, (schluessel, titel, _bild, _satz) in enumerate(BEREICHE):
            eintrag = self.nav.item(zeile)
            text = titel()
            if schluessel == "diagnose" and hinweise is not None:
                text += f" ({hinweise})" if hinweise else " ✓"
                eintrag.setForeground(QtGui.QColor(farben.GELB if hinweise else farben.GRUEN))
            elif schluessel in zahl:
                text += f" ({zahl[schluessel]})"
            eintrag.setText(text)

    # --- Speichern und Schließen --------------------------------------------------------

    def _aufspannung_geaendert(self):
        """Hat die Seite „Spannmittel“ an einem Job eine andere Aufspannung als der Job selbst?"""
        from . import spannmittel as sm

        seite = self._seiten.get("spannmittel")
        if seite is None:
            return False
        for job in seite.jobs:
            neu, alt = seite._aufspannungen.get(job.Name), sm.aufspannung(job)
            if (neu and neu.als_dict()) != (alt and alt.als_dict()):
                return True
        return False

    def ungespeichert(self):
        """Gibt es Änderungen, die „Abbrechen“ verwerfen würde?"""
        self._halter_uebernehmen()
        if "werkzeuge" in self._seiten:
            self.werkzeuge._felder_uebernehmen()
            if self.werkzeuge.geaendert:
                return True
        seite = self._seiten.get("spannmittel")
        if seite is not None and seite.sammlung.als_dict() != seite._gespeichert.als_dict():
            return True
        return self._aufspannung_geaendert()

    def speichern(self):
        """„Anwenden“: speichert alle Bereiche, die offen waren, und lässt das Fenster offen.
        True, wenn alles geklappt hat. Die Aufspannungen an den Jobs kommen in EINER Transaktion
        ins Dokument (ein Schritt Rückgängig)."""
        self._halter_uebernehmen()
        if "werkzeuge" in self._seiten and not self.werkzeuge.uebernehmen():
            return False
        seite = self._seiten.get("spannmittel")
        if seite is not None and not self._spannmittel_speichern(seite):
            return False
        self._zaehler_zeigen()
        self.status.setText(tr("ws_hub.gespeichert"))
        from . import gui_cockpit

        begleiter = gui_cockpit.CockpitDock.offen
        if begleiter is not None and begleiter.isVisible():
            begleiter.aktualisieren()
        return True

    def _spannmittel_speichern(self, seite):
        dokumente = {job.Document for job in seite.jobs} if self._aufspannung_geaendert() else set()
        for dokument in dokumente:
            dokument.openTransaction(tr("ws_hub.transaktion"))
        try:
            gespeichert = seite.speichern()
        except Exception:
            for dokument in dokumente:
                dokument.abortTransaction()
            raise
        for dokument in dokumente:
            if gespeichert:
                dokument.commitTransaction()
            else:
                dokument.abortTransaction()
        return gespeichert

    def accept(self):
        """OK: speichern und schließen – bleibt offen, wenn das Speichern scheitert."""
        if self.speichern():
            super().accept()

    def reject(self):
        """Abbrechen, Esc, Schließen: fragt nach, wenn noch etwas ungespeichert ist."""
        if self.ungespeichert():
            antwort = rueckfrage(
                self,
                tr("ws_hub.titel"),
                tr("ws_hub.frage.speichern"),
                QtGui.QMessageBox.Save | QtGui.QMessageBox.Discard | QtGui.QMessageBox.Cancel,
                QtGui.QMessageBox.Save,
            )
            if antwort == QtGui.QMessageBox.Cancel:
                return
            if antwort == QtGui.QMessageBox.Save and not self.speichern():
                return
        super().reject()

    def done(self, ergebnis):
        """Beim Schließen: Die eingebetteten Seiten melden sich als „offenes Fenster“ ab – sonst
        hielten die gewohnten Befehle sie weiter für offen."""
        for seite in self._seiten.values():
            for klasse in type(seite).__mro__:
                if klasse.__dict__.get("offen") is seite:
                    klasse.offen = None
            if hasattr(seite, "werkstatt"):
                seite.werkstatt = None
        if WerkstattDialog.offen is self:
            WerkstattDialog.offen = None
        super().done(ergebnis)


def _anderes_fenster_offen():
    """Ist eines der gewohnten Fenster offen, die dieselben Dateien ändern (Werkzeugverwaltung,
    Halter, Maschinen)? Dann schließt es zuerst – es fragt selbst, ob es speichern soll. True,
    wenn es offen bleibt (der Benutzer hat abgebrochen): Dann öffnet die Werkstatt nicht."""
    for klasse in (WerkzeugDialog, HalterDialog, MaschinenDialog):
        fenster = klasse.offen
        try:
            if fenster is None or not fenster.isVisible():
                continue
            fenster.close()
            if fenster.isVisible():
                fenster.raise_()
                return True
        except RuntimeError:  # Qt hat das Fenster schon gelöscht, nur der Verweis ist geblieben
            continue
    return False


def oeffnen(startbereich="werkzeuge", werkzeug_nummer=None):
    """Öffnet die Werkstatt im Bereich `startbereich` – oder holt die offene nach vorn – und
    wählt, wenn angegeben, das Werkzeug mit dieser T-Nummer. Gibt das Fenster zurück (None,
    wenn ein anderes Fenster mit ungespeicherten Änderungen offen bleibt)."""
    dialog = WerkstattDialog.offen
    if dialog is not None:
        dialog.bereich_waehlen(startbereich)
        dialog.raise_()
        dialog.activateWindow()
    else:
        if _anderes_fenster_offen():
            return None
        dialog = WerkstattDialog(startbereich=startbereich)
        dialog.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        dialog.show()
    if werkzeug_nummer is not None:
        dialog.bereich_waehlen("werkzeuge")
        dialog.werkzeuge.waehle_nummer(werkzeug_nummer)
    return dialog


class BefehlWerkstatt:
    """Der Befehl „Werkstatt …“ (Beta): öffnet das Fenster bei den Werkzeugen."""

    def GetResources(self):  # noqa: N802 – Name von FreeCAD
        return {
            "Pixmap": symbol("werkzeugverwaltung.svg"),
            "MenuText": tr("befehl.werkstatt.titel"),
            "ToolTip": tr("befehl.werkstatt.tooltip"),
        }

    def IsActive(self):  # noqa: N802 – Name von FreeCAD
        return True

    def Activated(self):  # noqa: N802 – Name von FreeCAD
        oeffnen("werkzeuge")
