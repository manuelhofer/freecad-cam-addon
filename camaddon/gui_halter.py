# SPDX-License-Identifier: LGPL-2.1-or-later
"""Das Fenster „Halter“ (W-002 Stufe D, spezifikation_halter.md, Abschnitt 5).

Aus der Werkzeugverwaltung heraus („Halter …“ beim Werkzeug): links die
Halter mit Suche, Neu (leer oder aus einer Vorlage), Kopieren und Löschen;
rechts Name, Bezeichnung, Spanntiefe, die Richtung (gerade oder gewinkelt mit
Winkel, Drehung, Versatz und Kopf-Ø – Stufe E) und die Kontur als Tabelle der
Abschnitte (Länge, Ø oben, Ø unten), daneben der Halter im Schnitt mit dem
Werkzeug daran, in den Farben des Werkzeugbilds. Gearbeitet wird an einer Kopie der Bibliothek: OK
übernimmt die Halter in die Werkzeugverwaltung und gibt dem Werkzeug den
gewählten Halter; Abbrechen verwirft alles. Gespeichert wird mit OK oder
Übernehmen der Werkzeugverwaltung – wie bei den Werkstoffen.
"""

import contextlib
import math

from PySide import QtCore, QtGui

from . import einheiten, farben, symbol
from . import halter as hl
from . import werkzeuge as wz
from .gui_eingriff import FARBE_KANTE, FARBE_SCHAFT, FARBE_WERKZEUG, FARBE_WERKZEUG_RAND
from .gui_hilfe import kopfzeile
from .gui_teile import (
    bild_hintergrund,
    fenster_merken,
    karte_stil,
    knopf,
    knopfleiste_beschriften,
    mit_einheit,
    neuer_look,
    primaer_knopf_stil,
    rueckfrage,
    ruhiges_mausrad,
)
from .gui_zahlen import (
    Zahlenpruefer,
    groesse_fest,
    groesse_lesen,
    groesse_zeigen,
    zahl_lesen,
    zahl_zeigen,
    zahlenformat,
)
from .sprache import tr

FENSTER_GROESSE = (820, 520)  # Pixel
LAENGE, D_OBEN, D_UNTEN = range(3)  # Spalten der Kontur
FELDER = ("laenge", "d_oben", "d_unten")
NEUER_ABSCHNITT = 20.0  # mm lang, wenn man einen Abschnitt dazunimmt
BILD_BREITE, BILD_HOEHE = 130, 230  # Pixel
BILD_RAND = 8  # Pixel
SPINDEL_HOEHE = 14  # Pixel: das Stück Spindel über der Spindelnase
FARBE_HALTER = QtGui.QColor("#9aa3ab")
FARBE_HALTER_RAND = QtGui.QColor("#4d555c")
FARBE_SPINDEL = QtGui.QColor("#5c6670")
# Der Abschnitt der Zeile, die in der Tabelle gewählt ist (Manuel, 2026-10-25: „wenn ich den
# bereich anklicke … wäre es cool wenn rechts im bild der bereich farblich markiert wäre“).
FARBE_MARKIERT = QtGui.QColor(240, 160, 48, 190)
FARBE_MARKIERT_RAND = QtGui.QColor("#b8650f")


def _laenge(mm):
    """Eine Länge mit Einheit zum Lesen: „70,00 mm“."""
    return f"{groesse_fest(mm, einheiten.LAENGE, 2)} {einheiten.einheit(einheiten.LAENGE)}"


class HalterDialog(QtGui.QDialog):
    """Die Halter bearbeiten. `werkzeug`: das Werkzeug der Werkzeugverwaltung, aus dem heraus
    das Fenster geöffnet wurde – es bekommt mit OK den gewählten Halter."""

    offen = None  # für die Oberflächen-Szenarien

    def __init__(self, eltern, bibliothek, werkzeug=None):
        super().__init__(eltern)
        HalterDialog.offen = self
        self.original = bibliothek
        self.bibliothek = bibliothek.kopie()
        self.werkzeug = None
        if werkzeug is not None:
            self.werkzeug = next(
                (w for w in self.bibliothek.werkzeuge if w.kennung == werkzeug.kennung), None
            )
        self._gezeigt = []  # die Halter in der Liste, in ihrer Reihenfolge
        self._fuellt = False
        self.setWindowTitle(tr("hd.titel"))
        fenster_merken(self, "Halter", FENSTER_GROESSE)

        aufbau = QtGui.QVBoxLayout(self)
        aufbau.addWidget(kopfzeile(tr("hd.titel"), "halter"))
        teilung = QtGui.QHBoxLayout()
        teilung.addLayout(self._bereich_liste(), 2)
        teilung.addLayout(self._bereich_halter(), 5)
        aufbau.addLayout(teilung, 1)
        self.ok_hinweis = QtGui.QLabel()
        self.ok_hinweis.setWordWrap(True)
        self.ok_hinweis.setStyleSheet(f"color: {farben.GRAU};")
        aufbau.addWidget(self.ok_hinweis)
        self.knoepfe = knopfleiste_beschriften(
            QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        )
        ok_knopf = self.knoepfe.button(QtGui.QDialogButtonBox.Ok)
        if ok_knopf is not None:
            ok_knopf.setStyleSheet(primaer_knopf_stil())
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        aufbau.addWidget(self.knoepfe)
        ruhiges_mausrad(self)

        halter = self.bibliothek.halter_von(self.werkzeug) if self.werkzeug else None
        self._fuellen(auswahl=halter)

    # --- Aufbau -------------------------------------------------------------------------

    def _bereich_liste(self):
        aufbau = QtGui.QVBoxLayout()
        self.suche = QtGui.QLineEdit()
        self.suche.setPlaceholderText(tr("hd.suche.platzhalter"))
        self.suche.setClearButtonEnabled(True)
        self.suche.textChanged.connect(lambda _text: self._fuellen())
        aufbau.addWidget(self.suche)
        self.liste = QtGui.QListWidget()
        self.liste.setAlternatingRowColors(True)
        # Lange Namen enden mit „…“ (ganz im Tooltip) – kein waagrechter Rollbalken.
        self.liste.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.liste.setTextElideMode(QtCore.Qt.ElideRight)
        self.liste.currentRowChanged.connect(lambda _zeile: self._zeigen())
        aufbau.addWidget(self.liste, 1)
        zeile = QtGui.QHBoxLayout()
        self.knopf_neu = QtGui.QPushButton(tr("hd.neu"))
        self.knopf_neu.setToolTip(tr("hd.neu.tooltip"))
        self.knopf_neu.setAutoDefault(False)
        self.menue_neu = QtGui.QMenu(self.knopf_neu)
        # Die Reihen der Hersteller (W-042, halter_katalog) – wie die Werkzeugkiste.
        self.menue_neu.addAction(tr("hd.neu.katalog"), self.aus_katalog)
        self.menue_neu.addSeparator()
        self.menue_neu.addAction(tr("hd.neu.leer"), lambda: self.neu())
        aus_datei = self.menue_neu.addAction(tr("hd.neu.datei"), lambda: self.aus_datei())
        aus_datei.setToolTip(tr("hd.neu.datei.tooltip"))
        self.menue_neu.setToolTipsVisible(True)
        self.menue_neu.addSeparator()
        vdi = _vdi_offener_maschinen()
        aufnahme = _aufnahme_offener_maschinen()
        in_gruppe = {v: g for g, vorlagen in hl.GRUPPEN.items() for v in vorlagen.values()}
        for schluessel in hl.VORLAGEN:
            gruppe = in_gruppe.get(schluessel)
            if gruppe is None:
                self.menue_neu.addAction(
                    hl.vorlage_text(schluessel, vdi, aufnahme),
                    lambda s=schluessel, a=aufnahme: self.neu(s, a),
                )
            elif schluessel == next(iter(hl.GRUPPEN[gruppe].values())):
                # Angetrieben je Spannzange: ein Untermenü „VDI angetrieben radial“ → ER16 …
                untermenue = self.menue_neu.addMenu(hl.gruppe_text(gruppe, vdi))
                for er, vorlage in hl.GRUPPEN[gruppe].items():
                    untermenue.addAction(er, lambda s=vorlage: self.neu(s))
        # Die Normreihen (Manuel, 2026-10-25: „halterdatenbank deutlichst erweitern“): Art →
        # Größe → Länge, an der Aufnahme der offenen Maschine.
        self.menue_neu.addSeparator()
        self._reihen_menue(self.menue_neu.addMenu(tr("hd.neu.reihen")), aufnahme)
        # Die Vorlagen für jede andere Aufnahme (W-022): je eine ein Untermenü, darin auch die
        # Normreihen – gebaut erst beim Aufklappen (30 Aufnahmen × 250 Einträge).
        andere = self.menue_neu.addMenu(tr("hd.neu.andere_aufnahme"))
        an_der_spindel = [s for s in hl.VORLAGEN if s not in hl.VDI_VORLAGEN]
        for name, (norm, _d, _l) in hl.AUFNAHMEN.items():
            untermenue = andere.addMenu(f"{name} ({norm})")
            for schluessel in an_der_spindel:
                untermenue.addAction(
                    hl.vorlage_text(schluessel, 0, name),
                    lambda s=schluessel, a=name: self.neu(s, a),
                )
            untermenue.addSeparator()
            self._reihen_menue(untermenue.addMenu(tr("hd.neu.reihen")), name)
        self.knopf_neu.setMenu(self.menue_neu)
        self.knopf_katalog = knopf(
            tr("hd.katalog.knopf"), tr("hd.katalog.knopf.tooltip"), self.aus_katalog
        )
        self.knopf_kopieren = knopf(tr("hd.kopieren"), tr("hd.kopieren.tooltip"), self.kopieren)
        self.knopf_loeschen = knopf(tr("hd.loeschen"), tr("hd.loeschen.tooltip"), self.loeschen)
        for element in (
            self.knopf_neu,
            self.knopf_katalog,
            self.knopf_kopieren,
            self.knopf_loeschen,
        ):
            element.setStyleSheet("QPushButton { min-width: 0px; padding: 4px 8px; }")
            zeile.addWidget(element)
        aufbau.addLayout(zeile)
        return aufbau

    def _bereich_halter(self):
        aufbau = QtGui.QVBoxLayout()
        self._leer_karte = self._baue_leer_karte()
        aufbau.addWidget(self._leer_karte, 1)
        self.rahmen = QtGui.QFrame()
        self.rahmen.setObjectName("hdDetailCard")
        self.rahmen.setStyleSheet(karte_stil("hdDetailCard"))
        innen = QtGui.QVBoxLayout(self.rahmen)
        innen.setContentsMargins(12, 10, 12, 10)
        innen.setSpacing(8)

        gitter = QtGui.QGridLayout()
        gitter.setColumnStretch(1, 1)
        self.feld_name = QtGui.QLineEdit()
        self.feld_name.setToolTip(tr("hd.name.tooltip"))
        self.feld_name.textEdited.connect(self._name_geaendert)
        self.feld_bezeichnung = QtGui.QLineEdit()
        self.feld_bezeichnung.setPlaceholderText(tr("wv.bezeichnung.platzhalter"))
        self.feld_bezeichnung.setToolTip(tr("hd.bezeichnung.tooltip"))
        self.feld_bezeichnung.textEdited.connect(self._bezeichnung_geaendert)
        # Der Link zur Katalogseite (die Vorlagen bringen den ihres Vorbilds mit) und „Öffnen“.
        self.feld_link = QtGui.QLineEdit()
        self.feld_link.setPlaceholderText(tr("hd.link.platzhalter"))
        self.feld_link.setToolTip(tr("hd.link.tooltip"))
        self.feld_link.textEdited.connect(self._link_geaendert)
        self.knopf_link = QtGui.QPushButton(tr("hd.link.oeffnen"))
        self.knopf_link.setToolTip(tr("hd.link.tooltip"))
        self.knopf_link.clicked.connect(self.link_oeffnen)
        zeile_link = QtGui.QWidget()
        link_aufbau = QtGui.QHBoxLayout(zeile_link)
        link_aufbau.setContentsMargins(0, 0, 0, 0)
        link_aufbau.addWidget(self.feld_link, 1)
        link_aufbau.addWidget(self.knopf_link)
        self.feld_spanntiefe = QtGui.QLineEdit()
        self.feld_spanntiefe.setValidator(Zahlenpruefer(self.feld_spanntiefe))
        self.feld_spanntiefe.setToolTip(tr("hd.spanntiefe.tooltip"))
        self.feld_spanntiefe.editingFinished.connect(self._spanntiefe_uebernehmen)
        # Welchen Schaft er spannt (Halter.spann_d) – die Empfehlung bietet ihn nur dafür an.
        self.feld_spann_d = QtGui.QLineEdit()
        self.feld_spann_d.setValidator(Zahlenpruefer(self.feld_spann_d))
        self.feld_spann_d.setToolTip(tr("hd.spann_d.tooltip"))
        self.feld_spann_d.setPlaceholderText(tr("hd.spann_d.leer"))
        self.feld_spann_d.editingFinished.connect(self._spann_d_uebernehmen)
        mm = einheiten.einheit(einheiten.LAENGE)
        self.wahl_richtung = QtGui.QComboBox()
        self.wahl_richtung.addItem(tr("hd.richtung.gerade"), hl.GERADE)
        self.wahl_richtung.addItem(tr("hd.richtung.gewinkelt"), hl.GEWINKELT)
        self.wahl_richtung.setToolTip(tr("hd.richtung.tooltip"))
        self.wahl_richtung.currentIndexChanged.connect(self._richtung_geaendert)
        # Nur beim gewinkelten Halter: Winkel, Drehung, Versatz, Kopf-Ø.
        self.felder_gewinkelt = {}
        gewinkelt = []
        for feld, text, tooltip, einheit, minus in (
            ("winkel", tr("hd.winkel"), tr("hd.winkel.tooltip"), "°", False),
            ("drehung", tr("hd.drehung"), tr("hd.drehung.tooltip"), "°", True),
            ("versatz", tr("hd.versatz"), tr("hd.versatz.tooltip"), mm, False),
            ("kopf_d", tr("hd.kopf_d"), tr("hd.kopf_d.tooltip"), mm, False),
        ):
            eingabe = QtGui.QLineEdit()
            eingabe.setValidator(Zahlenpruefer(eingabe, mit_minus=minus))
            eingabe.setToolTip(tooltip)
            eingabe.editingFinished.connect(lambda f=feld: self._gewinkelt_uebernehmen(f))
            self.felder_gewinkelt[feld] = eingabe
            gewinkelt.append((text, mit_einheit(eingabe, einheit)))
        self._zeilen_gewinkelt = []
        for reihe, (text, feld) in enumerate(
            (
                (tr("hd.name"), self.feld_name),
                (tr("hd.bezeichnung"), self.feld_bezeichnung),
                (tr("hd.link"), zeile_link),
                (tr("hd.spanntiefe"), mit_einheit(self.feld_spanntiefe, mm)),
                (tr("hd.spann_d"), mit_einheit(self.feld_spann_d, mm)),
                (tr("hd.richtung"), self.wahl_richtung),
                *gewinkelt,
            )
        ):
            beschriftung = QtGui.QLabel(text)
            gitter.addWidget(beschriftung, reihe, 0)
            gitter.addWidget(feld, reihe, 1)
            if reihe >= 6:
                self._zeilen_gewinkelt += [beschriftung, feld]
        innen.addLayout(gitter)

        self.kontur = QtGui.QLabel(tr("hd.kontur"))
        self.kontur.setStyleSheet("font-weight: bold;")
        self.kontur.setToolTip(tr("hd.kontur.tooltip"))
        innen.addWidget(self.kontur)
        unten = QtGui.QHBoxLayout()
        links = QtGui.QVBoxLayout()
        einheit = einheiten.einheit(einheiten.LAENGE)
        self.tabelle = QtGui.QTableWidget(0, 3)
        ueberschriften = [
            tr("hd.spalte.laenge", einheit=einheit),
            tr("hd.spalte.d_oben", einheit=einheit),
            tr("hd.spalte.d_unten", einheit=einheit),
        ]
        self.tabelle.setHorizontalHeaderLabels(ueberschriften)
        kopf = self.tabelle.horizontalHeader()
        kopf.setSectionResizeMode(QtGui.QHeaderView.Stretch)
        # Die Spalten sind gleich breit – so breit, dass jede Überschrift ganz zu lesen ist,
        # auch fett (so zeigt Qt sie, solange eine Zeile gewählt ist).
        schrift = QtGui.QFont(kopf.font())
        schrift.setBold(True)
        masse = QtGui.QFontMetrics(schrift)
        rand = 2 * self.style().pixelMetric(QtGui.QStyle.PM_HeaderMargin) + 8
        spalte = max(masse.horizontalAdvance(text) for text in ueberschriften) + rand
        nummern = masse.horizontalAdvance("99") + rand  # die Zeilennummern links
        self.tabelle.setMinimumWidth(3 * spalte + nummern + 2 * self.tabelle.frameWidth())
        self.tabelle.setSelectionBehavior(QtGui.QAbstractItemView.SelectRows)
        self.tabelle.setSelectionMode(QtGui.QAbstractItemView.SingleSelection)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setShowGrid(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(26)
        self.tabelle.setItemDelegate(_Zahlendelegat(self.tabelle))
        self.tabelle.setToolTip(tr("hd.kontur.tooltip"))
        self.tabelle.itemChanged.connect(self._zelle_geaendert)
        self.tabelle.currentCellChanged.connect(self._zeile_gewaehlt)
        links.addWidget(self.tabelle, 1)
        zeile = QtGui.QHBoxLayout()
        self.knopf_dazu = knopf(
            tr("hd.abschnitt.dazu"), tr("hd.abschnitt.dazu.tooltip"), self.abschnitt_dazu
        )
        self.knopf_weg = knopf(
            tr("hd.abschnitt.weg"), tr("hd.abschnitt.weg.tooltip"), self.abschnitt_weg
        )
        zeile.addWidget(self.knopf_dazu)
        zeile.addWidget(self.knopf_weg)
        zeile.addStretch()
        links.addLayout(zeile)
        self.zusammenfassung = QtGui.QLabel()
        self.zusammenfassung.setWordWrap(True)
        links.addWidget(self.zusammenfassung)
        self.benutzt = QtGui.QLabel()
        self.benutzt.setWordWrap(True)
        self.benutzt.setStyleSheet(f"color: {farben.GRAU};")
        links.addWidget(self.benutzt)
        unten.addLayout(links, 1)
        self.bild = HalterBild()
        self.bild.setToolTip(tr("hd.bild.tooltip"))
        unten.addWidget(self.bild, 0, QtCore.Qt.AlignTop)
        innen.addLayout(unten, 1)
        aufbau.addWidget(self.rahmen, 1)
        return aufbau

    def keyPressEvent(self, ereignis):
        """Enter bestätigt nur das Feld, nicht das Fenster (wie in der Werkzeugverwaltung)."""
        if ereignis.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            ereignis.accept()  # das Feld hat seinen Wert schon übernommen
            return
        super().keyPressEvent(ereignis)

    # --- Liste --------------------------------------------------------------------------

    def _fuellen(self, auswahl=None):
        """Die Halter, die zur Suche passen, nach Namen; die Auswahl bleibt, wenn es geht."""
        vorher = auswahl or self.gewaehlt
        worte = self.suche.text().lower().split()
        self._gezeigt = [
            h
            for h in self.bibliothek.sortierte_halter()
            if all(wort in f"{hl.text(h)} {h.bezeichnung}".lower() for wort in worte)
        ]
        self.liste.blockSignals(True)
        self.liste.clear()
        for h in self._gezeigt:
            eintrag = QtGui.QListWidgetItem(hl.text(h))
            eintrag.setToolTip(
                hl.text(h)
                + "\n"
                + tr(
                    "hd.liste.tooltip",
                    laenge=_laenge(h.laenge),
                    durchmesser=_laenge(h.groesster_durchmesser),
                )
            )
            self.liste.addItem(eintrag)
        if vorher in self._gezeigt:
            self.liste.setCurrentRow(self._gezeigt.index(vorher))
        elif self._gezeigt:
            self.liste.setCurrentRow(0)
        self.liste.blockSignals(False)
        self._zeigen()

    @property
    def gewaehlt(self):
        """Der gewählte Halter, oder None."""
        zeile = self.liste.currentRow()
        return self._gezeigt[zeile] if 0 <= zeile < len(self._gezeigt) else None

    def _reihen_menue(self, menue, aufnahme):
        """Füllt `menue` beim ersten Aufklappen mit den Normreihen (halter.REIHEN): je Art ein
        Untermenü, darin je Größe eines mit den Längen."""
        menue.setToolTipsVisible(True)
        menue.menuAction().setToolTip(tr("hd.neu.reihen.tooltip"))

        def fuellen():
            if menue.actions():
                return
            for art in hl.REIHEN:
                art_menue = menue.addMenu(hl.reihe_gruppe_text(art))
                for groesse in hl.REIHE_GROESSEN[art]:
                    groesse_menue = art_menue.addMenu(hl.reihe_groesse_text(art, groesse))
                    for laenge in hl.REIHE_LAENGEN[art]:
                        schluessel = hl.reihe(art, groesse, laenge)
                        groesse_menue.addAction(
                            hl.laengen_text(laenge),
                            lambda s=schluessel, a=aufnahme: self.neu(s, a),
                        )

        menue.aboutToShow.connect(fuellen)
        return menue

    def waehle(self, halter):
        """Wählt einen Halter (die Suche wird geleert)."""
        self.suche.blockSignals(True)
        self.suche.clear()
        self.suche.blockSignals(False)
        self._fuellen(auswahl=halter)

    def neu(self, vorlage=None, aufnahme=None):
        """Ein neuer Halter – leer oder aus einer Vorlage (halter.VORLAGEN), an der Spindel für
        `aufnahme` (ohne: die der offenen Maschine, sonst SK40)."""
        aufnahme = aufnahme or _aufnahme_offener_maschinen()
        halter = self.bibliothek.neuer_halter(vorlage, _vdi_offener_maschinen(), aufnahme)
        if not halter.abschnitte:
            halter.abschnitte.append(hl.Abschnitt(NEUER_ABSCHNITT, 40.0, 40.0))
        self.waehle(halter)
        if vorlage is None:
            self.feld_name.setFocus()
        return halter

    def aus_datei(self, pfad=None):
        """Ein neuer Halter aus einer CAD-Datei (STEP, STL – etwa die Katalogdatei des eigenen
        Halters): seine Kontur ab der Spindelnase (halter_datei). Erkennt es die Spindelseite
        nicht, sagt es das."""
        from . import halter_datei as hd

        if pfad is None:
            pfad, _filter = QtGui.QFileDialog.getOpenFileName(
                self, tr("hd.datei.titel"), "", tr("hd.datei.filter")
            )
        if not pfad:
            return None
        QtGui.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            halter, erkannt = hd.halter_aus_datei(pfad, _aufnahme_offener_maschinen())
        except Exception as fehler:  # unlesbar: sagen, nichts anlegen
            halter, erkannt = None, str(fehler)
        finally:
            QtGui.QApplication.restoreOverrideCursor()
        if halter is None or not halter.abschnitte:
            meldung = erkannt if isinstance(erkannt, str) else tr("halter.datei_leer")
            QtGui.QMessageBox.warning(
                self, tr("hd.titel"), tr("hd.datei.fehler", datei=pfad, fehler=meldung)
            )
            return None
        self.waehle(self.bibliothek.halter_dazu(halter))
        self.feld_spanntiefe.setFocus()
        if not erkannt:
            QtGui.QMessageBox.information(self, tr("hd.titel"), tr("hd.datei.ohne_spindel"))
        return halter

    def aus_katalog(self):
        """„Aus dem Katalog der Hersteller …“ (W-042): die angehakten Größen als Halter; die
        Aufnahme der offenen Maschine steht oben."""
        from . import halter_katalog as hk
        from .gui_katalog import KatalogDialog

        aufnahme = _aufnahme_offener_maschinen() or hl.VORGABE_AUFNAHME

        def holen():
            reihen = sorted(hk.katalog_reihen(), key=lambda r: r.aufnahme != aufnahme)
            aufnahmen = list(dict.fromkeys(r.aufnahme for r in reihen))
            return reihen, [(a, f"{a} ({hl.AUFNAHMEN[a][0]})") for a in aufnahmen]

        reihen, gruppen = holen()
        dialog = KatalogDialog(
            self,
            tr("hk.titel"),
            tr("hk.erklaerung", aufnahme=aufnahme),
            reihen,
            gruppen,
            lambda reihe: reihe.aufnahme,
            _katalog_zeile,
            holen,
        )
        if not dialog.exec():
            return None
        bericht = hk.hinzufuegen(self.bibliothek, dialog.gewaehlt())
        if bericht.neu:
            self.waehle(bericht.neu[0])
        satz = tr("hk.bericht", neu=len(bericht.neu))
        if bericht.schon_da:
            satz += " " + tr("hk.schon_da", anzahl=len(bericht.schon_da))
        QtGui.QMessageBox.information(self, tr("hk.titel"), satz)
        return bericht

    def kopieren(self):
        if self.gewaehlt is not None:
            self.waehle(self.bibliothek.kopiere_halter(self.gewaehlt))

    def loeschen(self, fragen=True):
        """Löscht den gewählten Halter; benutzen ihn Werkzeuge, fragt es vorher."""
        halter = self.gewaehlt
        if halter is None:
            return
        werkzeuge = self.bibliothek.benutzt_von(halter)
        if werkzeuge and fragen:
            antwort = rueckfrage(
                self,
                tr("hd.titel"),
                tr("hd.loeschen.frage", halter=hl.text(halter), werkzeuge=_nummern(werkzeuge)),
            )
            if antwort != QtGui.QMessageBox.Yes:
                return
        index = self._gezeigt.index(halter)
        self.bibliothek.entferne_halter(halter)
        self._fuellen()
        if self._gezeigt:
            self.liste.setCurrentRow(min(index, len(self._gezeigt) - 1))

    # --- Der gewählte Halter ------------------------------------------------------------

    def _baue_leer_karte(self):
        """Freundlicher Leerzustand rechts mit Symbol, Text und direkten Knöpfen („Neu“ / „Katalog …“)."""
        wrapper = QtGui.QWidget()
        mitte = QtGui.QVBoxLayout(wrapper)
        mitte.addStretch(1)
        karte = QtGui.QFrame()
        karte.setObjectName("hdLeerKarte")
        if farben.dunkel():
            stil = (
                "QFrame#hdLeerKarte { background-color: rgba(255, 255, 255, 10);"
                " border: 1px solid rgba(255, 255, 255, 32); border-radius: 10px; }"
            )
        else:
            stil = (
                "QFrame#hdLeerKarte { background-color: rgba(0, 0, 0, 7);"
                " border: 1px solid rgba(0, 0, 0, 26); border-radius: 10px; }"
            )
        karte.setStyleSheet(stil if neuer_look() else "")
        karte.setMaximumWidth(460)
        in_karte = QtGui.QVBoxLayout(karte)
        in_karte.setContentsMargins(24, 22, 24, 22)
        in_karte.setSpacing(12)
        bild = QtGui.QLabel()
        bild.setPixmap(QtGui.QIcon(symbol("halter.svg")).pixmap(42, 42))
        bild.setAlignment(QtCore.Qt.AlignCenter)
        in_karte.addWidget(bild)
        self.leer = QtGui.QLabel(tr("hd.leer"))
        self.leer.setWordWrap(True)
        self.leer.setAlignment(QtCore.Qt.AlignCenter)
        in_karte.addWidget(self.leer)
        aktionen = QtGui.QHBoxLayout()
        aktionen.setSpacing(8)
        aktionen.addStretch(1)
        k_katalog = knopf(tr("hd.katalog.knopf"), tr("hd.katalog.knopf.tooltip"), self.aus_katalog)
        k_katalog.setStyleSheet(primaer_knopf_stil())
        k_neu = QtGui.QPushButton(tr("hd.neu"))
        k_neu.setToolTip(tr("hd.neu.tooltip"))
        k_neu.setAutoDefault(False)
        k_neu.setMenu(self.menue_neu)
        aktionen.addWidget(k_katalog)
        aktionen.addWidget(k_neu)
        aktionen.addStretch(1)
        in_karte.addLayout(aktionen)
        zeile = QtGui.QHBoxLayout()
        zeile.addStretch(1)
        zeile.addWidget(karte)
        zeile.addStretch(1)
        mitte.addLayout(zeile)
        mitte.addStretch(1)
        return wrapper

    def _zeigen(self):
        """Zeigt den gewählten Halter in den Feldern, der Tabelle und dem Bild."""
        h = self.gewaehlt
        self._leer_karte.setVisible(h is None)
        self.rahmen.setVisible(h is not None)
        self.knopf_kopieren.setEnabled(h is not None)
        self.knopf_loeschen.setEnabled(h is not None)
        self._ok_hinweis()
        if h is None:
            return
        self._fuellt = True
        self.feld_name.setText(h.name)
        self.feld_name.setPlaceholderText(hl.text(hl.Halter(abschnitte=h.abschnitte)))
        self.feld_bezeichnung.setText(h.bezeichnung)
        self.feld_link.setText(h.link)
        # Lange Texte von vorn zeigen (nicht ihr Ende) und ganz im Tooltip.
        for feld, erklaerung in (
            (self.feld_name, tr("hd.name.tooltip")),
            (self.feld_bezeichnung, tr("hd.bezeichnung.tooltip")),
            (self.feld_link, tr("hd.link.tooltip")),
        ):
            feld.setCursorPosition(0)
            feld.setToolTip(f"{feld.text()}\n\n{erklaerung}" if feld.text() else erklaerung)
        self._link_knopf_zeigen(h)
        self.feld_spanntiefe.setText(groesse_zeigen(h.spanntiefe, einheiten.LAENGE))
        self.feld_spann_d.setText(groesse_zeigen(h.spann_d, einheiten.LAENGE) if h.spann_d else "")
        self.wahl_richtung.setCurrentIndex(self.wahl_richtung.findData(h.richtung))
        for feld, eingabe in self.felder_gewinkelt.items():
            eingabe.setText(self._gewinkelt_text(h, feld))
        self._richtung_zeigen(h)
        self._tabelle_fuellen()
        self._fuellt = False
        self._neu_berechnet()

    @staticmethod
    def _gewinkelt_text(h, feld):
        wert = getattr(h, feld)
        if feld in ("winkel", "drehung"):  # 0° ist ein Winkel, kein „nichts eingetragen“ (D-47)
            return zahlenformat().toString(float(wert), "g", 12)
        return groesse_zeigen(wert, einheiten.LAENGE)

    def _richtung_zeigen(self, h):
        """Die Felder des gewinkelten Halters nur bei ihm; die Kontur sagt, wovon aus."""
        for element in self._zeilen_gewinkelt:
            element.setVisible(h.gewinkelt)
        self.kontur.setText(tr("hd.kontur.gewinkelt") if h.gewinkelt else tr("hd.kontur"))

    def _tabelle_fuellen(self):
        h = self.gewaehlt
        zeile_vorher = self.tabelle.currentRow()
        self.tabelle.blockSignals(True)
        self.tabelle.setRowCount(len(h.abschnitte))
        for zeile, abschnitt in enumerate(h.abschnitte):
            # Flansch und Spannmutter sind eine Zeile; das Bild zeigt Greiferrille und Fasen.
            art = {
                hl.FLANSCH: tr("hd.art.flansch"),
                hl.MUTTER: tr("hd.art.mutter"),
            }.get(abschnitt.art, "")
            for spalte, feld in enumerate(FELDER):
                zelle = QtGui.QTableWidgetItem(
                    groesse_zeigen(getattr(abschnitt, feld), einheiten.LAENGE)
                )
                zelle.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if art:
                    zelle.setToolTip(art)
                self.tabelle.setItem(zeile, spalte, zelle)
            kopf = QtGui.QTableWidgetItem(str(zeile + 1))
            kopf.setToolTip(art)
            self.tabelle.setVerticalHeaderItem(zeile, kopf)
        self.tabelle.blockSignals(False)
        if h.abschnitte:
            self.tabelle.setCurrentCell(min(max(zeile_vorher, 0), len(h.abschnitte) - 1), LAENGE)

    def _neu_berechnet(self):
        """Nach jeder Änderung: Zusammenfassung, wer ihn benutzt, das Bild, die Liste."""
        h = self.gewaehlt
        if h is None:
            return
        if h.gewinkelt:
            text = tr(
                "hd.zusammenfassung.gewinkelt",
                laenge=_laenge(h.laenge),
                durchmesser=_laenge(h.groesster_durchmesser),
                winkel=f"{zahl_zeigen(h.winkel) or '0'}°",
                versatz=_laenge(h.versatz),
            )
        else:
            text = tr(
                "hd.zusammenfassung",
                laenge=_laenge(h.laenge),
                durchmesser=_laenge(h.groesster_durchmesser),
            )
        self.zusammenfassung.setText(text)
        werkzeuge = self.bibliothek.benutzt_von(h)
        self.benutzt.setText(
            tr("hd.benutzt", werkzeuge=_nummern(werkzeuge)) if werkzeuge else tr("hd.unbenutzt")
        )
        self.knopf_weg.setEnabled(len(h.abschnitte) > 1)
        werkzeug = self.werkzeug if self.werkzeug is not None else _beispielwerkzeug(werkzeuge)
        laenge = 0.0
        if werkzeug is not None:
            laenge = wz.laenge_im_halter(werkzeug, h)
        self.bild.zeige(h, werkzeug, laenge)
        zeile = self._gezeigt.index(h)
        eintrag = self.liste.item(zeile)
        if eintrag is not None:
            eintrag.setText(hl.text(h))
        self._ok_hinweis()

    def _ok_hinweis(self):
        """Grau über OK: was OK mit dem Werkzeug macht."""
        if self.werkzeug is None:
            self.ok_hinweis.hide()
            return
        h = self.gewaehlt
        nummer = wz.genannt(self.werkzeug)
        if h is None:
            text = tr("hd.ok.ohne", werkzeug=nummer)
        else:
            text = tr("hd.ok.halter", werkzeug=nummer, halter=hl.text(h))
        self.ok_hinweis.setText(text)
        self.ok_hinweis.show()

    def _name_geaendert(self, text):
        if self._fuellt or self.gewaehlt is None:
            return
        self.gewaehlt.name = text
        self._neu_berechnet()

    def _bezeichnung_geaendert(self, text):
        if not self._fuellt and self.gewaehlt is not None:
            self.gewaehlt.bezeichnung = text

    def _link_geaendert(self, text):
        if not self._fuellt and self.gewaehlt is not None:
            self.gewaehlt.link = text.strip()
            self._link_knopf_zeigen(self.gewaehlt)

    def _link_knopf_zeigen(self, h):
        """Mit Link „Öffnen“; ohne „Im Katalog suchen“ – die Suche nach dem Namen des Halters
        (Manuel, 2026-10-16: „man kann ja auf das produkt verlinken“)."""
        mit = bool(h.link.strip())
        self.knopf_link.setText(tr("hd.link.oeffnen") if mit else tr("hd.link.suchen"))
        self.knopf_link.setToolTip(tr("hd.link.tooltip") if mit else tr("hd.link.suchen.tooltip"))
        self.knopf_link.setEnabled(mit or bool(hl.text(h).strip()))

    def link_adresse(self):
        """Wohin „Öffnen“ führt: der Link des Halters – ohne die Suche im Katalog nach seinem
        Namen."""
        from urllib.parse import quote

        h = self.gewaehlt
        if h is None:
            return ""
        if h.link.strip():
            return h.link.strip()
        return hl.KATALOG_SUCHE.format(begriff=quote(hl.text(h).replace("·", " ")))

    def link_oeffnen(self):
        """Zeigt die Katalogseite des Halters im Browser – ohne Link die Suche danach."""
        adresse = self.link_adresse()
        if adresse:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(adresse))

    def _spanntiefe_uebernehmen(self):
        h = self.gewaehlt
        if self._fuellt or h is None:
            return
        with contextlib.suppress(ValueError):  # Unlesbares („,“): bleibt, wie es war
            h.spanntiefe = groesse_lesen(self.feld_spanntiefe.text(), einheiten.LAENGE)
        self.feld_spanntiefe.setText(groesse_zeigen(h.spanntiefe, einheiten.LAENGE))
        self._neu_berechnet()

    def _spann_d_uebernehmen(self):
        h = self.gewaehlt
        if self._fuellt or h is None:
            return
        text = self.feld_spann_d.text().strip()
        with contextlib.suppress(ValueError):  # Unlesbares: bleibt, wie es war
            h.spann_d = groesse_lesen(text, einheiten.LAENGE) if text else 0.0
        self.feld_spann_d.setText(groesse_zeigen(h.spann_d, einheiten.LAENGE) if h.spann_d else "")

    def _richtung_geaendert(self, _index):
        h = self.gewaehlt
        if self._fuellt or h is None:
            return
        h.richtung = self.wahl_richtung.currentData() or hl.GERADE
        self._richtung_zeigen(h)
        self._neu_berechnet()

    def _gewinkelt_uebernehmen(self, feld):
        """Winkel, Drehung, Versatz oder Kopf-Ø: übernehmen, schön zeigen, neu zeichnen."""
        h = self.gewaehlt
        if self._fuellt or h is None:
            return
        eingabe = self.felder_gewinkelt[feld]
        with contextlib.suppress(ValueError):  # Unlesbares: bleibt, wie es war
            if feld in ("winkel", "drehung"):
                wert = zahl_lesen(eingabe.text())
                setattr(h, feld, min(max(wert, 0.0), 180.0) if feld == "winkel" else wert)
            else:
                setattr(h, feld, groesse_lesen(eingabe.text(), einheiten.LAENGE))
        eingabe.setText(self._gewinkelt_text(h, feld))
        self._neu_berechnet()

    def _zeile_gewaehlt(self, zeile, *_):
        """Die gewählte Zeile der Kontur steht im Bild farbig."""
        bild = getattr(self, "bild", None)
        if bild is not None:
            bild.markiere(zeile if zeile >= 0 else None)

    def _zelle_geaendert(self, zelle):
        """Eine Zahl in der Kontur: übernehmen, schön zeigen, neu zeichnen."""
        h = self.gewaehlt
        if self._fuellt or h is None or not 0 <= zelle.row() < len(h.abschnitte):
            return
        abschnitt = h.abschnitte[zelle.row()]
        feld = FELDER[zelle.column()]
        with contextlib.suppress(ValueError):  # Unlesbares: bleibt, wie es war
            setattr(abschnitt, feld, groesse_lesen(zelle.text(), einheiten.LAENGE))
        self.tabelle.blockSignals(True)
        zelle.setText(groesse_zeigen(getattr(abschnitt, feld), einheiten.LAENGE))
        self.tabelle.blockSignals(False)
        self._neu_berechnet()

    def abschnitt_dazu(self):
        """Ein Abschnitt unter dem gewählten – so dick, wie der gewählte unten ist."""
        h = self.gewaehlt
        if h is None:
            return
        zeile = self.tabelle.currentRow()
        zeile = zeile if 0 <= zeile < len(h.abschnitte) else len(h.abschnitte) - 1
        d = h.abschnitte[zeile].d_unten if h.abschnitte else 40.0
        h.abschnitte.insert(zeile + 1, hl.Abschnitt(NEUER_ABSCHNITT, d, d))
        self._fuellt = True
        self._tabelle_fuellen()
        self._fuellt = False
        self.tabelle.setCurrentCell(zeile + 1, LAENGE)
        self._neu_berechnet()

    def abschnitt_weg(self):
        """Nimmt den gewählten Abschnitt weg – einer bleibt immer."""
        h = self.gewaehlt
        zeile = self.tabelle.currentRow()
        if h is None or len(h.abschnitte) <= 1 or not 0 <= zeile < len(h.abschnitte):
            return
        del h.abschnitte[zeile]
        self._fuellt = True
        self._tabelle_fuellen()
        self._fuellt = False
        self._neu_berechnet()

    # --- OK und Abbrechen ---------------------------------------------------------------

    def accept(self):
        """Übernimmt die Halter in die Werkzeugverwaltung; das Werkzeug bekommt den gewählten."""
        self.uebernehmen()
        HalterDialog.offen = None
        super().accept()

    def uebernehmen(self):
        """Was accept() in die Bibliothek der Werkzeugverwaltung schreibt – ohne das Fenster zu
        schließen (die Werkstatt, gui_werkstatt, bettet es ein und ruft das beim Wechsel der
        Seite)."""
        self._spanntiefe_uebernehmen()
        self._spann_d_uebernehmen()
        for feld in self.felder_gewinkelt:
            self._gewinkelt_uebernehmen(feld)
        self.original.halter = self.bibliothek.halter
        halter_je_werkzeug = {w.kennung: w.halter for w in self.bibliothek.werkzeuge}
        for werkzeug in self.original.werkzeuge:
            werkzeug.halter = halter_je_werkzeug.get(werkzeug.kennung, werkzeug.halter)
        if self.werkzeug is not None:
            original = next(
                (w for w in self.original.werkzeuge if w.kennung == self.werkzeug.kennung), None
            )
            if original is not None:
                original.halter = self.gewaehlt.kennung if self.gewaehlt is not None else ""

    def reject(self):
        HalterDialog.offen = None
        super().reject()


def _katalog_zeile(reihe, groesse):
    """Eine Größe im Katalog: „d 12 A 80 – Schrumpffutter, Ø vorn 24 mm · 302235-12“."""
    from . import halter_katalog as hk

    masse = groesse["masse"]
    teile = [hk.typ_text(reihe.art)]
    if masse.get("d_nase"):
        teile.append(tr("hk.zeile.nase", wert=_laenge(masse["d_nase"])))
    if masse.get("a"):
        teile.append(tr("hk.zeile.a", wert=_laenge(masse["a"])))
    text = f"{groesse['name']} – {', '.join(teile)}"
    return f"{text} · {groesse['artikel']}" if groesse["artikel"] else text


class BefehlHalter:
    """„Halter und Aufnahmen“ (W-042; Manuel, 2026-10-31: „die halter oder aufnahmen einen
    eigenen knopf“): das Fenster „Halter“ ohne den Weg über die Werkzeugverwaltung."""

    def GetResources(self):
        from . import symbol

        return {
            "Pixmap": symbol("halter.svg"),
            "MenuText": tr("befehl.halter.titel"),
            "ToolTip": tr("befehl.halter.tooltip"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        oeffne()


def oeffne(pfad=None):
    """Öffnet das Fenster „Halter“. Ist die Werkzeugverwaltung offen, geht es über sie – ihre
    ungespeicherten Änderungen bleiben, gespeichert wird dort. Sonst liest es die Bibliothek und
    speichert sie mit OK (und gibt sie an CAM, wenn sie dort schon steht)."""
    import FreeCAD
    import FreeCADGui

    from . import uebergabe_werkzeuge as ue
    from .gui_werkzeuge import WerkzeugDialog

    verwaltung = WerkzeugDialog.offen
    if verwaltung is not None and verwaltung.isVisible():
        verwaltung.raise_()
        verwaltung.halter_zeigen(mit_werkzeug=False)
        return
    try:
        bibliothek = wz.Bibliothek.laden(pfad)
    except wz.BeschaedigteDatei as fehler:
        QtGui.QMessageBox.warning(
            None, tr("hd.titel"), tr("wv.fehler.laden", fehler=fehler, datei=fehler.beiseite)
        )
        return
    dialog = HalterDialog(FreeCADGui.getMainWindow(), bibliothek)
    if not dialog.exec():
        return
    try:
        bibliothek.speichern(pfad)
    except OSError as fehler:
        QtGui.QMessageBox.warning(None, tr("hd.titel"), tr("wv.fehler.speichern", fehler=fehler))
        return
    try:
        if ue.schon_uebergeben():
            ue.uebergeben(bibliothek)
    except Exception as fehler:  # jeder Fehler von CAM soll als Satz ankommen
        FreeCAD.Console.PrintError(f"CAM-Addon: Übergabe an CAM: {fehler}\n")


def _nummern(werkzeuge):
    """„T3, T7“."""
    return ", ".join(wz.genannt(w) for w in werkzeuge)


def _beispielwerkzeug(werkzeuge):
    """Das Werkzeug fürs Bild, wenn das Fenster ohne Werkzeug offen ist: das erste, das den
    Halter benutzt – oder keins."""
    return werkzeuge[0] if werkzeuge else None


class _Zahlendelegat(QtGui.QStyledItemDelegate):
    """Die Zellen der Kontur nehmen beim Bearbeiten nur Zahlen an."""

    def createEditor(self, eltern, option, index):
        feld = super().createEditor(eltern, option, index)
        if isinstance(feld, QtGui.QLineEdit):
            feld.setValidator(Zahlenpruefer(feld))
        return feld


class HalterBild(QtGui.QWidget):
    """Der Halter im Schnitt, maßstäblich: oben die Aufnahme (Spindel), darunter der Halter –
    gerade oder mit Kopf und Knick –, an seiner Nase das Werkzeug bis zur Spitze (Schaft grau,
    Schneide blau – wie im Bild des Werkzeugs). Die Drehung um die Aufnahmeachse zeigt es
    nicht: gezeichnet ist die Ebene des Knicks."""

    def __init__(self, hell=False):
        super().__init__()
        self._hell = hell
        self.setFixedSize(BILD_BREITE, BILD_HOEHE)
        self.halter = None
        self.werkzeug = None
        self.laenge = 0.0
        self.markiert = None  # die Nummer des Abschnitts, der farbig steht (ab 0) – oder None

    def markiere(self, abschnitt):
        """Färbt den Abschnitt `abschnitt` (Index in halter.abschnitte, None: keinen)."""
        if abschnitt != self.markiert:
            self.markiert = abschnitt
            self.update()

    def zeige(self, halter, werkzeug=None, laenge=0.0):
        """`laenge`: vom Bezugspunkt (gerade: von der Spindelnase) bis zur Spitze des
        Werkzeugs, mm (0 = ohne Werkzeug)."""
        self.halter, self.werkzeug, self.laenge = halter, werkzeug, laenge
        self.update()

    def paintEvent(self, _ereignis):
        maler = QtGui.QPainter(self)
        maler.setRenderHint(QtGui.QPainter.Antialiasing)
        bild_hintergrund(maler, self.rect(), hell=self._hell)
        h = self.halter
        if h is not None and (h.kontur() or h.gewinkelt):
            self._zeichne(maler, h)
        maler.end()

    def _markiert_bereich(self, h):
        """(Anfang, Ende) des markierten Abschnitts unter der Spindelnase, mm – None ohne."""
        k = self.markiert
        if k is None or not 0 <= k < len(h.abschnitte) or h.abschnitte[k].laenge <= 0:
            return None
        anfang = sum(a.laenge for a in h.abschnitte[:k] if a.laenge > 0)
        return anfang, anfang + h.abschnitte[k].laenge

    def _zeichne(self, maler, h):
        """In Maßen gerechnet (x quer, y Tiefe unter der Aufnahme), dann eingepasst."""
        w = self.werkzeug if self.laenge > h.laenge else None
        winkel = math.radians(h.winkel) if h.gewinkelt else 0.0
        versatz = h.versatz if h.gewinkelt else 0.0
        kopf = h.kopf_d if h.gewinkelt and versatz > 0 else 0.0
        laengs = (math.sin(winkel), math.cos(winkel))  # zur Spitze hin
        quer = (math.cos(winkel), -math.sin(winkel))

        def punkt(a, r):
            """a längs der Werkzeugachse ab dem Bezugspunkt, r quer dazu."""
            return (a * laengs[0] + r * quer[0], versatz + a * laengs[1] + r * quer[1])

        def streifen(von, bis, breite):
            return [punkt(von, breite / 2), punkt(bis, breite / 2)] + [
                punkt(bis, -breite / 2),
                punkt(von, -breite / 2),
            ]

        kontur = h.kontur()
        halter = [punkt(a, r) for a, r in kontur] + [punkt(a, -r) for a, r in reversed(kontur)]
        koerper = []  # (Punkte, Füllung, Rand)
        if kopf > 0:
            koerper.append(
                (
                    [(-kopf / 2, 0.0), (kopf / 2, 0.0), (kopf / 2, versatz + kopf / 2)]
                    + [(-kopf / 2, versatz + kopf / 2)],
                    FARBE_HALTER,
                    FARBE_HALTER_RAND,
                )
            )
        if w is not None:
            schneide = min(wz.mass(w, "schneidenlaenge") or 2 * w.durchmesser, self.laenge)
            schaft = wz.schaft_fuer_cam(w) or w.durchmesser
            if self.laenge - schneide > h.laenge:
                streifen_schaft = streifen(h.laenge, self.laenge - schneide, schaft)
                koerper.append((streifen_schaft, FARBE_SCHAFT, FARBE_KANTE))
            von = max(h.laenge, self.laenge - schneide)
            koerper.append(
                (streifen(von, self.laenge, w.durchmesser), FARBE_WERKZEUG, FARBE_WERKZEUG_RAND)
            )
        if halter:
            koerper.append((halter, FARBE_HALTER, FARBE_HALTER_RAND))

        alle = [p for teile, _f, _r in koerper for p in teile] + [(0.0, 0.0)]
        x_min, x_max = min(p[0] for p in alle), max(p[0] for p in alle)
        y_max = max(p[1] for p in alle)
        platz_x = self.width() - 2 * BILD_RAND
        platz_y = self.height() - 2 * BILD_RAND - SPINDEL_HOEHE
        s = min(platz_x / max(x_max - x_min, 1.0), platz_y / max(y_max, 1.0))
        links = BILD_RAND + (platz_x - (x_max - x_min) * s) / 2 - x_min * s
        nase = BILD_RAND + SPINDEL_HOEHE  # y der Aufnahme

        def bild(p):
            return QtCore.QPointF(links + p[0] * s, nase + p[1] * s)

        # Die Spindel über der Aufnahme, etwas breiter als der Halter dort.
        oben_breit = max(kopf, max((2 * r for a, r in kontur if a == 0), default=0.0), 1.0)
        halb = oben_breit * s / 2 + 4
        mitte = links
        maler.setPen(QtCore.Qt.NoPen)
        maler.setBrush(FARBE_SPINDEL)
        maler.drawRect(QtCore.QRectF(mitte - halb, BILD_RAND, 2 * halb, SPINDEL_HOEHE))

        # Das Werkzeug zuerst, der Halter liegt darüber (erst der Kopf, dann die Kontur).
        werkzeug = [k for k in koerper if k[1] is not FARBE_HALTER]
        for teile, fuellung, rand in werkzeug + [k for k in koerper if k not in werkzeug]:
            maler.setPen(QtGui.QPen(rand, 1.2 if fuellung is FARBE_HALTER else 1.0))
            maler.setBrush(fuellung)
            maler.drawPolygon(QtGui.QPolygonF([bild(p) for p in teile]))

        # Der gewählte Abschnitt farbig über dem Halter – so weit, wie seine Stücke im Profil reichen.
        markiert = self._markiert_bereich(h)
        if markiert is not None:
            a0, a1 = markiert
            stuecke, oben = [], 0.0
            for laenge, d_oben, d_unten in hl.profil(h):
                if oben >= a0 - 1e-9 and oben + laenge <= a1 + 1e-9:
                    stuecke.append((oben, d_oben / 2))
                    stuecke.append((oben + laenge, d_unten / 2))
                oben += laenge
            if stuecke:
                rand = [punkt(a, r) for a, r in stuecke] + [
                    punkt(a, -r) for a, r in reversed(stuecke)
                ]
                maler.setPen(QtGui.QPen(FARBE_MARKIERT_RAND, 1.5))
                maler.setBrush(FARBE_MARKIERT)
                maler.drawPolygon(QtGui.QPolygonF([bild(p) for p in rand]))

        # Die Aufnahme als Strich.
        maler.setPen(QtGui.QPen(FARBE_SPINDEL, 1.5))
        maler.drawLine(QtCore.QPointF(mitte - halb, nase), QtCore.QPointF(mitte + halb, nase))

        if w is not None:
            # Wie weit das Werkzeug aus dem Halter schaut – das Maß, das in der Werkstatt zählt
            # (Herbert im Forum, P-2026-10-12-113): ein Maßstrich neben ihm, die Zahl daneben.
            seite = max(w.durchmesser, wz.schaft_fuer_cam(w) or w.durchmesser) / 2
            a, b = bild(punkt(h.laenge, seite)), bild(punkt(self.laenge, seite))
            versatz, haken = 6.0, 3.0
            a = QtCore.QPointF(a.x() + quer[0] * versatz, a.y() + quer[1] * versatz)
            b = QtCore.QPointF(b.x() + quer[0] * versatz, b.y() + quer[1] * versatz)
            maler.setPen(QtGui.QPen(FARBE_SPINDEL, 1.0))
            maler.drawLine(a, b)
            for p in (a, b):
                maler.drawLine(
                    QtCore.QPointF(p.x() - quer[0] * haken, p.y() - quer[1] * haken),
                    QtCore.QPointF(p.x() + quer[0] * haken, p.y() + quer[1] * haken),
                )
            zahl = einheiten.text(self.laenge - h.laenge, einheiten.LAENGE, 1)
            mitte_mass = QtCore.QPointF((a.x() + b.x()) / 2 + 4, (a.y() + b.y()) / 2)
            hoehe = maler.fontMetrics().height()
            maler.drawText(
                QtCore.QRectF(mitte_mass.x(), mitte_mass.y() - hoehe / 2, 60, hoehe),
                int(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter),
                zahl,
            )


def _aufnahme_offener_maschinen():
    """Die Werkzeugaufnahme der offenen Fräsen (maschine.werkzeugaufnahme, die erste
    eingetragene) – die Vorlagen an der Spindel bekommen ihren Flansch (W-022); "" ohne: SK40."""
    from . import gui_reichweite
    from . import maschine as m

    try:
        maschinen = gui_reichweite.offene_maschinen()
    except Exception:  # ohne Dokumente oder Oberfläche: SK40
        return ""
    return next((a for a in (m.werkzeugaufnahme(ma) for _asm, ma in maschinen) if a), "")


def _vdi_offener_maschinen():
    """Die VDI-Größe der offenen Maschinen (die größte) – die VDI-Vorlagen nehmen sie als Maß
    und nennen sie im Namen; 0 ohne Maschine oder ohne Größe."""
    from . import gui_reichweite
    from . import maschine as m

    try:
        maschinen = gui_reichweite.offene_maschinen()
    except Exception:  # ohne Dokumente oder Oberfläche: die Beispielmaße für VDI 30
        return 0.0
    return max((m.vdi_groesse(ma) for _assembly, ma in maschinen), default=0.0)
