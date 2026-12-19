# SPDX-License-Identifier: LGPL-2.1-or-later
"""Sprache und Zahlen: Dialog beim ersten Start und Seite in den Einstellungen.

Der Dialog beim ersten Start beschriftet sich beim Durchblättern der Liste
sofort in der markierten Sprache um – wer kein Englisch kann, sieht so, dass
er richtig ist, bevor er bestätigt. Darunter Maßsystem und Dezimalzeichen,
mit Beispielzahlen, vorbelegt aus FreeCAD (Stufe B des Plans).

Die Einstellungsseite enthält auch die Gruppe „Updates“ (gui_aktualisierung).
"""

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import einheiten, farben, gui_aktualisierung, klone_speichern, sprache, symbol
from .gui_hilfe import einleitung
from .gui_teile import karte_stil, knopfleiste_beschriften, primaer_knopf_stil, ruhiges_mausrad
from .gui_zahlen import dezimalzeichen
from .sprache import tr

# Was nach einer Sprachwahl geschehen soll (gui_start: Knöpfe neu beschriften).
NACH_SPRACHWAHL = []


def _sprachliste(auswahl):
    """Füllt eine QComboBox mit allen Sprachen, `auswahl` vorgewählt."""
    liste = QtGui.QComboBox()
    for code, name in sprache.verfuegbare_sprachen().items():
        liste.addItem(name, code)
    index = liste.findData(auswahl)
    liste.setCurrentIndex(max(index, 0))
    return liste


def _dezimalzeichenliste():
    """QComboBox mit Komma und Punkt, vorgewählt das gewählte oder FreeCADs Dezimalzeichen."""
    liste = QtGui.QComboBox()
    for zeichen in einheiten.DEZIMALZEICHEN:
        liste.addItem("", zeichen)
    index = liste.findData(dezimalzeichen())
    liste.setCurrentIndex(max(index, 0))
    return liste


def _dezimalzeichen_beschriften(liste, code=None):
    """Die Einträge mit Beispielzahlen – in der Sprache `code` (None: der des Addons)."""
    liste.setItemText(0, tr("zahlen.komma", sprache=code))
    liste.setItemText(1, tr("zahlen.punkt", sprache=code))


def masssystemliste():
    """QComboBox mit mm und inch, vorgewählt das gewählte oder FreeCADs Maßsystem."""
    liste = QtGui.QComboBox()
    for wahl in einheiten.MASSSYSTEME:
        liste.addItem("", wahl)
    liste.setCurrentIndex(max(liste.findData(einheiten.masssystem()), 0))
    return liste


def _masssystem_beschriften(liste, code=None):
    """Die Einträge mit Beispielen – in der Sprache `code` (None: der des Addons)."""
    liste.setItemText(0, tr("zahlen.metrisch", sprache=code))
    liste.setItemText(1, tr("zahlen.zoll", sprache=code))


class ErsterStartDialog(QtGui.QDialog):
    """Fragt beim ersten Start nach Sprache, Maßsystem und Dezimalzeichen."""

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setWindowIcon(QtGui.QIcon(symbol("camaddon.svg")))
        self.liste = _sprachliste(sprache.aktuelle_sprache())
        self._titel_label = QtGui.QLabel()
        schrift_t = self._titel_label.font()
        schrift_t.setBold(True)
        schrift_t.setPointSize(schrift_t.pointSize() + 2)
        self._titel_label.setFont(schrift_t)
        self._titel_label.setWordWrap(True)

        self.frage = QtGui.QLabel()
        self.frage.setWordWrap(True)
        schrift_f = self.frage.font()
        schrift_f.setBold(True)
        self.frage.setFont(schrift_f)
        self.frage_zahlen = QtGui.QLabel()
        self.frage_zahlen.setWordWrap(True)
        self.frage_zahlen.setFont(schrift_f)
        self.wahl_masssystem = masssystemliste()
        self.wahl_dezimalzeichen = _dezimalzeichenliste()
        self.hinweis = QtGui.QLabel()
        self.hinweis.setWordWrap(True)
        self.hinweis.setStyleSheet(f"color: {farben.GRAU};")
        self.knopf = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok)
        knopfleiste_beschriften(self.knopf)
        ok_knopf = self.knopf.button(QtGui.QDialogButtonBox.Ok)
        if ok_knopf is not None:
            ok_knopf.setStyleSheet(primaer_knopf_stil())
        self.knopf.accepted.connect(self.accept)

        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setContentsMargins(14, 14, 14, 14)
        aufbau.setSpacing(10)

        kopf = QtGui.QHBoxLayout()
        kopf.setSpacing(10)
        bild = QtGui.QLabel()
        pix = QtGui.QIcon(symbol("camaddon.svg")).pixmap(32, 32)
        if not pix.isNull():
            bild.setPixmap(pix)
        bild.setFixedSize(32, 32)
        kopf.addWidget(bild, 0, QtCore.Qt.AlignVCenter)
        kopf.addWidget(self._titel_label, 1)
        aufbau.addLayout(kopf)

        sprache_karte = QtGui.QFrame()
        sprache_karte.setObjectName("esSpracheCard")
        sprache_karte.setStyleSheet(karte_stil("esSpracheCard"))
        sk_aufbau = QtGui.QVBoxLayout(sprache_karte)
        sk_aufbau.setContentsMargins(12, 10, 12, 10)
        sk_aufbau.setSpacing(6)
        sk_aufbau.addWidget(self.frage)
        sk_aufbau.addWidget(self.liste)
        aufbau.addWidget(sprache_karte)

        zahlen_karte = QtGui.QFrame()
        zahlen_karte.setObjectName("esZahlenCard")
        zahlen_karte.setStyleSheet(karte_stil("esZahlenCard"))
        zk_aufbau = QtGui.QVBoxLayout(zahlen_karte)
        zk_aufbau.setContentsMargins(12, 10, 12, 10)
        zk_aufbau.setSpacing(6)
        zk_aufbau.addWidget(self.frage_zahlen)
        zk_aufbau.addWidget(self.wahl_masssystem)
        zk_aufbau.addWidget(self.wahl_dezimalzeichen)
        aufbau.addWidget(zahlen_karte)

        aufbau.addWidget(self.hinweis)
        aufbau.addWidget(self.knopf)
        self.setMinimumWidth(460)

        self.liste.currentIndexChanged.connect(self._beschriften)
        self._platz_fuer_alle_sprachen()
        self._beschriften()
        ruhiges_mausrad(self)

    def gewaehlt(self):
        """Der Code der markierten Sprache, z. B. "de"."""
        return self.liste.currentData()

    def gewaehltes_dezimalzeichen(self):
        """„,“ oder „.“."""
        return self.wahl_dezimalzeichen.currentData()

    def gewaehltes_masssystem(self):
        """einheiten.METRISCH oder einheiten.ZOLL."""
        return self.wahl_masssystem.currentData()

    def _beschriften(self, *_):
        self._texte_setzen(self.gewaehlt())

    def _texte_setzen(self, code):
        titel = tr("sprachwahl.titel", sprache=code)
        self.setWindowTitle(titel)
        self._titel_label.setText(titel)
        self.frage.setText(tr("sprachwahl.frage", sprache=code))
        self.frage_zahlen.setText(tr("zahlen.frage", sprache=code))
        _masssystem_beschriften(self.wahl_masssystem, code)
        _dezimalzeichen_beschriften(self.wahl_dezimalzeichen, code)
        self.hinweis.setText(tr("sprachwahl.hinweis", sprache=code))

    def _platz_fuer_alle_sprachen(self):
        """Macht das Fenster gleich so groß, dass die Texte jeder Sprache hineinpassen.

        Beim Umschalten wächst ein offenes Fenster nicht auf jedem System mit
        (bei Manuel unter KDE nicht) – der längere Text wäre abgeschnitten.
        """
        breite = max(self.minimumWidth(), self.sizeHint().width())
        hoehe = 0
        for index in range(self.liste.count()):
            self._texte_setzen(self.liste.itemData(index))
            hoehe = max(hoehe, self.heightForWidth(breite), self.sizeHint().height())
        self.setMinimumSize(breite, hoehe)

    def reject(self):
        # Schließen ohne Wahl gilt als Wahl der Vorauswahl: Die Frage soll
        # nicht bei jedem Start wiederkommen.
        self.accept()


def _erster_start():
    dialog = ErsterStartDialog(FreeCADGui.getMainWindow())
    dialog.exec_()  # wartet, bis eine Sprache gewählt ist
    _uebernehmen(
        dialog.gewaehlt(), dialog.gewaehltes_masssystem(), dialog.gewaehltes_dezimalzeichen()
    )


def _uebernehmen(code, masssystem, zeichen):
    """Speichert Sprache, Maßsystem und Dezimalzeichen sofort – FreeCAD schreibt seine
    Einstellungen sonst erst beim Beenden, und nach einem Absturz käme die Frage wieder –
    und beschriftet neu."""
    sprache.setze_sprache(code)
    einheiten.setze_masssystem(masssystem)
    einheiten.setze_dezimalzeichen(zeichen)
    FreeCAD.saveParameter()
    for aufgabe in NACH_SPRACHWAHL:
        aufgabe()


def beim_ersten_start_fragen():
    """Fragt einmal nach Sprache und Dezimalzeichen, sobald das Hauptfenster steht.

    Auch, wer die Sprache schon gewählt hat, wird einmal gefragt, wenn das
    Dezimalzeichen neu dazugekommen ist – mit seiner Sprache vorgewählt. Nach
    dem Maßsystem allein fragt es nicht noch einmal: Das folgt bis zu einer
    Wahl FreeCADs Einheitensystem.
    """
    if sprache.gewaehlte_sprache() is None or einheiten.gewaehltes_dezimalzeichen() is None:
        QtCore.QTimer.singleShot(0, _erster_start)


# Zwischen Beschriftung und Feld der Einstellungsseite: Ohne eigenen Wert nimmt das Formular den
# des Stils, und der ist in FreeCADs Themes so klein, dass „Sprache des Addons:“ und
# „Nebenrechner“ an ihr Feld stießen.
FELD_ABSTAND = 8


class Einstellungsseite:
    """Seite „CAM-Addon“ unter Bearbeiten → Einstellungen."""

    def __init__(self):
        self.form = QtGui.QWidget()
        self.form.setWindowTitle(tr("einstellungen.titel"))
        self.liste = _sprachliste(sprache.aktuelle_sprache())
        hinweis = QtGui.QLabel(tr("einstellungen.sprache.neustart"))
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet(f"color: {farben.GRAU};")

        gruppe, gruppe_box = _einstellungs_karte(tr("einstellungen.sprache.gruppe"))
        gruppen_aufbau = QtGui.QFormLayout()
        gruppen_aufbau.setVerticalSpacing(4)
        gruppen_aufbau.setHorizontalSpacing(FELD_ABSTAND)
        gruppen_aufbau.addRow(tr("einstellungen.sprache.feld"), self.liste)
        _mit_satz(gruppe_box, gruppen_aufbau, hinweis)

        self.wahl_masssystem = masssystemliste()
        _masssystem_beschriften(self.wahl_masssystem)
        self.wahl_dezimalzeichen = _dezimalzeichenliste()
        _dezimalzeichen_beschriften(self.wahl_dezimalzeichen)
        zahlen, zahlen_box = _einstellungs_karte(tr("einstellungen.zahlen.gruppe"))
        zahlen_aufbau = QtGui.QFormLayout()
        zahlen_aufbau.setVerticalSpacing(4)
        zahlen_aufbau.setHorizontalSpacing(FELD_ABSTAND)
        zahlen_aufbau.addRow(tr("einstellungen.zahlen.masssystem"), self.wahl_masssystem)
        zahlen_aufbau.addRow(tr("einstellungen.zahlen.feld"), self.wahl_dezimalzeichen)
        self.zahlen_hinweis = einleitung(
            tr("einstellungen.zahlen.hinweis")
        )  # der Rest ist der Tooltip
        self.zahlen_hinweis.setWordWrap(True)
        self.zahlen_hinweis.setStyleSheet(f"color: {farben.GRAU};")
        _mit_satz(zahlen_box, zahlen_aufbau, self.zahlen_hinweis)
        self.gruppe_updates = gui_aktualisierung.einstellungen_gruppe(self)
        dateien, dateien_box = _einstellungs_karte(tr("einstellungen.dateien.gruppe"))
        self.klone_einmal = QtGui.QCheckBox(tr("einstellungen.dateien.klone"))
        dateien_aufbau = QtGui.QFormLayout()
        dateien_aufbau.setVerticalSpacing(4)
        dateien_aufbau.setHorizontalSpacing(FELD_ABSTAND)
        dateien_aufbau.addRow(self.klone_einmal)
        self.klone_hinweis = einleitung(
            tr("einstellungen.dateien.klone.hinweis")
        )  # der Rest ist der Tooltip
        self.klone_hinweis.setWordWrap(True)
        self.klone_hinweis.setStyleSheet(f"color: {farben.GRAU};")
        _mit_satz(dateien_box, dateien_aufbau, self.klone_hinweis)

        # Wie viele Nebenrechner (nebenrechner) – vorgegeben alle Kerne (Manuel, 2026-10-24: „alle
        # cpus müssen genutzt werden!“); weniger für den, dessen Rechner nebenbei anderes tut. Von
        # 1 bis zu den Kernen, die der Rechner hat, anfangs alle (Manuel, 2026-10-25: „0 als alle
        # kerne ist doof was ist wenn ich 255 eintragen würde ? … schreib anfangs immer die
        # maximal ermittelte anzahl rein“).
        from . import nebenrechner

        kerne = nebenrechner.anzahl_kerne()
        rechnen, rechnen_box = _einstellungs_karte(tr("einstellungen.rechnen.gruppe"))
        self.wahl_nebenrechner = QtGui.QSpinBox()
        self.wahl_nebenrechner.setRange(1, kerne)
        self.wahl_nebenrechner.setValue(kerne)
        self.wahl_nebenrechner.setSuffix(tr("einstellungen.rechnen.von", kerne=kerne))
        rechnen_aufbau = QtGui.QFormLayout()
        rechnen_aufbau.setVerticalSpacing(4)
        rechnen_aufbau.setHorizontalSpacing(FELD_ABSTAND)
        # Daneben „Rechnen prüfen …“: misst, wie viele wirklich rechnen (gui_rechnen_pruefen) – ein
        # Knopf in der Zeile, keine neue Zeile: Die Seite ist voll.
        from . import gui_rechnen_pruefen
        from .gui_teile import knopf

        self.rechnen_pruefen = knopf(
            tr("rp.knopf"), tr("rp.knopf.tooltip"), gui_rechnen_pruefen.oeffnen
        )
        zeile = QtGui.QHBoxLayout()
        zeile.addWidget(self.wahl_nebenrechner, 1)
        zeile.addWidget(self.rechnen_pruefen)
        rechnen_aufbau.addRow(tr("einstellungen.rechnen.feld"), zeile)
        self.rechnen_hinweis = einleitung(
            tr("einstellungen.rechnen.hinweis")
        )  # der Rest ist der Tooltip
        self.rechnen_hinweis.setWordWrap(True)
        self.rechnen_hinweis.setStyleSheet(f"color: {farben.GRAU};")
        self.wahl_nebenrechner.setToolTip(tr("einstellungen.rechnen.tooltip"))
        self.rechnen_hinweis.setToolTip(tr("einstellungen.rechnen.tooltip"))
        # Weniger als alle Kerne: gleich darunter, dass es dann länger dauert (Manuel, 2026-10-25).
        self.rechnen_weniger = QtGui.QLabel()
        self.rechnen_weniger.setWordWrap(True)
        self.rechnen_weniger.setStyleSheet(f"color: {farben.GELB};")
        rechnen_aufbau.addRow(self.rechnen_weniger)
        self.wahl_nebenrechner.valueChanged.connect(self._weniger_kerne_zeigen)
        # Der Rechenkern (kern.py, kernel/): vorbelegt an, abschaltbar (Notiz „Neues als Haken,
        # vorbelegt an“; docs/rechenkern_plan.md) – die Erklärung im Tooltip, die Seite ist voll.
        self.kern_an = QtGui.QCheckBox(tr("einstellungen.rechenkern.haken"))
        self.kern_an.setToolTip(tr("einstellungen.rechenkern.tooltip"))
        # Oben, damit der Satz unter der Gruppe beim Feld „Nebenrechner“ steht, zu dem er gehört.
        rechnen_aufbau.insertRow(0, self.kern_an)
        _mit_satz(rechnen_box, rechnen_aufbau, self.rechnen_hinweis)

        # Die Beta (Manuel, 2026-10-30): neue Wege zum Ausprobieren, das Gewohnte bleibt.
        # Ein Haken in der Gruppe „Updates“, die Erklärung im Tooltip – eine eigene Gruppe mit Satz
        # machte die Seite so hoch, dass die Sätze darüber gestaucht wurden
        # (szenario_erster_start, 680 hoch).
        self.beta_an = QtGui.QCheckBox(tr("einstellungen.beta.haken"))
        self.beta_an.setToolTip(tr("einstellungen.beta.hinweis"))
        upd_layout = self.gruppe_updates.layout()
        upd_layout.insertWidget(upd_layout.indexOf(self.update_beim_start) + 1, self.beta_an)
        # „Bearbeitung“ öffnet die Schritte; das alte Fenster ist dieser Haken – in einer eigenen
        # Gruppe, unter „Updates“ suchte ihn niemand. Den Platz dafür gibt der gekürzte Satz zu den
        # Nebenrechnern (der Rest steht im Tooltip).
        bearbeitung, bearbeitung_box = _einstellungs_karte(tr("einstellungen.bearbeitung.gruppe"))
        self.altes_fenster = QtGui.QCheckBox(tr("einstellungen.altes_fenster.haken"))
        self.altes_fenster.setToolTip(tr("einstellungen.altes_fenster.hinweis"))
        bearbeitung_box.addWidget(self.altes_fenster)
        # Der Haken stand in jedem Schritt des Assistenten – hier und im Fenster „Angelegt“ selbst
        # genügt er (Manuel, 2026-11-11: zu viel Text in den Fenstern).
        self.fertig_zeigen = QtGui.QCheckBox(tr("einstellungen.fertig_zeigen.haken"))
        self.fertig_zeigen.setToolTip(tr("einstellungen.fertig_zeigen.hinweis"))
        bearbeitung_box.addWidget(self.fertig_zeigen)
        # Der 4-Achs-Assistent klappt die Felder je Strategie ein; wer sie alle offen will (wie
        # bis 0.360), hakt das an.
        self.vierachs_offen = QtGui.QCheckBox(tr("einstellungen.vierachs_offen.haken"))
        self.vierachs_offen.setToolTip(tr("einstellungen.vierachs_offen.hinweis"))
        bearbeitung_box.addWidget(self.vierachs_offen)

        aufbau = QtGui.QVBoxLayout(self.form)
        aufbau.setSpacing(6)
        aufbau.addWidget(gruppe)
        aufbau.addWidget(zahlen)
        aufbau.addWidget(bearbeitung)
        aufbau.addWidget(dateien)
        aufbau.addWidget(rechnen)
        aufbau.addWidget(self.gruppe_updates)
        aufbau.addStretch()
        ruhiges_mausrad(self.form)  # FreeCADs Einstellungen blättern

    def _weniger_kerne_zeigen(self, anzahl):
        """Unter dem Feld: Stehen weniger Nebenrechner da, als der Rechner Kerne hat, dass es
        länger dauert – sonst nichts."""
        from . import nebenrechner

        kerne = nebenrechner.anzahl_kerne()
        if anzahl < kerne:
            self.rechnen_weniger.setText(
                tr("einstellungen.rechnen.weniger", anzahl=anzahl, kerne=kerne)
            )
            self.rechnen_weniger.show()
        else:
            self.rechnen_weniger.clear()
            self.rechnen_weniger.hide()

    # loadSettings und saveSettings ruft FreeCAD beim Öffnen und bei OK auf.
    def loadSettings(self):
        index = self.liste.findData(sprache.aktuelle_sprache())
        self.liste.setCurrentIndex(max(index, 0))
        index = self.wahl_masssystem.findData(einheiten.masssystem())
        self.wahl_masssystem.setCurrentIndex(max(index, 0))
        index = self.wahl_dezimalzeichen.findData(dezimalzeichen())
        self.wahl_dezimalzeichen.setCurrentIndex(max(index, 0))
        self.klone_einmal.setChecked(klone_speichern.an())
        from . import gui_bearbeitung_beta

        self.beta_an.setChecked(gui_bearbeitung_beta.beta_an())
        self.altes_fenster.setChecked(gui_bearbeitung_beta.altes_fenster())
        self.fertig_zeigen.setChecked(gui_bearbeitung_beta.fertig_zeigen_an())
        from . import gui_vierachs

        self.vierachs_offen.setChecked(gui_vierachs.werte_offen())
        from . import nebenrechner

        # Gespeichert heißt 0 „alle“ (ein Rechner mit mehr Kernen nimmt dann alle seine).
        self.wahl_nebenrechner.setValue(nebenrechner.eingestellte_anzahl())
        self._weniger_kerne_zeigen(self.wahl_nebenrechner.value())
        from . import PARAMETER_PFAD, kern

        self.kern_an.setChecked(FreeCAD.ParamGet(PARAMETER_PFAD).GetBool(kern.EINSTELLUNG, True))
        gui_aktualisierung.einstellungen_laden(self)

    def saveSettings(self):
        _uebernehmen(
            self.liste.currentData(),
            self.wahl_masssystem.currentData(),
            self.wahl_dezimalzeichen.currentData(),
        )
        klone_speichern.setzen(self.klone_einmal.isChecked())
        from . import gui_bearbeitung_beta, gui_start

        if self.beta_an.isChecked() != gui_bearbeitung_beta.beta_an():
            gui_bearbeitung_beta.beta_setzen(self.beta_an.isChecked())
            gui_start.beta_umgeschaltet()
        gui_bearbeitung_beta.altes_fenster_setzen(self.altes_fenster.isChecked())
        FreeCAD.ParamGet(gui_bearbeitung_beta.PARAMETER_PFAD).SetBool(
            gui_bearbeitung_beta.FERTIG_ZEIGEN, self.fertig_zeigen.isChecked()
        )
        from . import gui_vierachs

        FreeCAD.ParamGet(gui_bearbeitung_beta.PARAMETER_PFAD).SetBool(
            gui_vierachs.WERTE_OFFEN, self.vierachs_offen.isChecked()
        )
        from . import nebenrechner

        anzahl = self.wahl_nebenrechner.value()
        nebenrechner.anzahl_setzen(0 if anzahl >= nebenrechner.anzahl_kerne() else anzahl)
        from . import PARAMETER_PFAD, kern

        FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(kern.EINSTELLUNG, self.kern_an.isChecked())
        gui_aktualisierung.einstellungen_speichern(self)


def einstellungsseite_anmelden():
    FreeCADGui.addPreferencePage(Einstellungsseite, tr("einstellungen.gruppe"))


def _einstellungs_karte(titel):
    """Gerundete Einstellungs-Karte mit fetter Überschrift im Inneren (hell und dunkel)."""
    karte = QtGui.QFrame()
    karte.setObjectName("esKarte")
    karte.setStyleSheet(karte_stil("esKarte", statt_gruppe=True))
    box = QtGui.QVBoxLayout(karte)
    box.setContentsMargins(10, 7, 10, 7)
    box.setSpacing(4)
    kopf = QtGui.QLabel(titel)
    schrift = kopf.font()
    schrift.setBold(True)
    kopf.setFont(schrift)
    box.addWidget(kopf)
    return karte, box


def _mit_satz(box, formular, satz):
    """Das Formular und darunter ein Satz mit Umbruch in der Karte. Als Zeile im Formular bekam
    der Satz nicht die Höhe seines Umbruchs und lief in die nächste Gruppe (Durchsicht 3,
    D-50)."""
    box.addLayout(formular)
    box.addWidget(satz)
