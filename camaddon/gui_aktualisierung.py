# SPDX-License-Identifier: LGPL-2.1-or-later
"""Oberfläche der Update-Suche: Knopf „Nach Updates suchen“, Gruppe in den Einstellungen.

Gesucht wird, wenn man den Knopf drückt (Manuel: „wenn das jedes Addon beim
Start machen würde, bei 10 Addons 10 Updates …“). Beim Start von FreeCAD
nur, wenn man es in den Einstellungen einschaltet – ab Werk aus.

Gesucht wird in einem eigenen Thread, damit FreeCAD nicht wartet.
Das Ergebnis zeigt das Hauptfenster, denn Qt-Fenster dürfen nur aus dem
Haupt-Thread kommen: Ein Zeitgeber schaut dort regelmäßig nach, ob die Suche
fertig ist. Die Suche selbst steht in aktualisierung.py.
"""

import os
import threading

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import ADDON_ORDNER, PARAMETER_PFAD, symbol, uhren
from . import aktualisierung as a
from .gui_teile import karte_stil, primaer_knopf_stil
from .sprache import tr

# Ist diese Umgebungsvariable gesetzt, sucht das Addon beim Start nicht – die
# Oberflächen-Szenarien laufen ohne Netz.
AUS_FUER_TESTS = "CAMADDON_OHNE_UPDATE"

START_VERZOEGERUNG_MS = 5000  # erst suchen, wenn FreeCAD fertig gestartet ist
NACHSEHEN_MS = 300  # so oft schaut das Hauptfenster, ob die Suche fertig ist
DIALOG_BREITE = 420  # Pixel

# Hält jede laufende Suche fest. Sonst räumte Python sie samt Zeitgeber ab,
# bevor sie fertig ist.
_laufende_suchen = []


def _parameter():
    return FreeCAD.ParamGet(PARAMETER_PFAD)


# Neuer Schlüssel seit P-2026-09-26-50: Unter dem alten („UpdateBeimStart“)
# stand bei vielen schon „an“ – ab Werk ist es jetzt aus.
BEIM_START = "UpdateSucheBeimStart"


def suche_beim_start():
    """Soll beim Start gesucht werden? Einstellbar; ab Werk nein."""
    return _parameter().GetBool(BEIM_START, False)


def beim_start():
    """Sucht kurz nach dem Start im Hintergrund – sofern eingeschaltet."""
    if os.environ.get(AUS_FUER_TESTS) or not suche_beim_start():
        return

    def fertig(ergebnis):
        _laufende_suchen.remove(suche)
        zeige(ergebnis)

    suche = Suche(fertig)
    _laufende_suchen.append(suche)
    QtCore.QTimer.singleShot(START_VERZOEGERUNG_MS, suche.start)


class Suche:
    """Sucht im Hintergrund und ruft danach `fertig(ergebnis)` im Hauptfenster auf."""

    def __init__(self, fertig, ordner=ADDON_ORDNER):
        self.fertig = fertig
        self.ordner = ordner
        self.ergebnis = None  # setzt der Such-Thread, liest der Zeitgeber
        self.uhr = QtCore.QTimer()
        self.uhr.setInterval(NACHSEHEN_MS)
        self.uhr.timeout.connect(uhren.aus_der_schleife(self.uhr, self._nachsehen))

    def start(self):
        a.netz_vorbereiten(self.ordner)  # hier im Hauptthread – Qt lädt nur dort
        # daemon: Ein hängendes Git hält FreeCAD beim Beenden nicht auf.
        threading.Thread(target=self._suchen, daemon=True).start()
        self.uhr.start()

    def _suchen(self):  # läuft im Such-Thread
        self.ergebnis = a.pruefe(self.ordner)

    def _nachsehen(self):  # läuft im Hauptfenster
        if self.ergebnis is not None:
            self.uhr.stop()
            self.fertig(self.ergebnis)


def von_hand_suchen(eltern=None, ordner=ADDON_ORDNER, danach=None):
    """Sucht jetzt – Knopf in der Werkzeugleiste oder in den Einstellungen – und sagt
    in jedem Fall, was dabei herauskam. `danach()` läuft, wenn die Suche fertig ist."""
    hauptfenster = FreeCADGui.getMainWindow()
    hauptfenster.statusBar().showMessage(tr("update.sucht"))

    def fertig(ergebnis):
        _laufende_suchen.remove(suche)
        hauptfenster.statusBar().clearMessage()
        if danach is not None:
            danach()
        zeige(ergebnis, von_hand=True, ordner=ordner, eltern=eltern)

    suche = Suche(fertig, ordner=ordner)
    _laufende_suchen.append(suche)
    suche.start()
    return suche


class BefehlUpdateSuchen:
    """Befehl in der Werkzeugleiste: sucht auf Knopfdruck nach einer neuen Version."""

    def GetResources(self):
        return {
            "Pixmap": symbol("update.svg"),
            "MenuText": tr("befehl.update.titel"),
            "ToolTip": tr("befehl.update.tooltip"),
        }

    def IsActive(self):
        # Nicht zweimal zugleich suchen.
        return not _laufende_suchen

    def Activated(self):
        von_hand_suchen()


def zeige(ergebnis, von_hand=False, ordner=ADDON_ORDNER, eltern=None):
    """Zeigt das Ergebnis einer Suche; gibt den UpdateDialog zurück, falls einer aufgeht.

    Beim Start (`von_hand=False`) bleibt es still, außer es gibt etwas zu tun,
    und manche Hinweise kommen nur einmal. Nach „Jetzt nach Updates suchen“
    gibt es immer eine Antwort.
    """
    eltern = eltern or FreeCADGui.getMainWindow()
    parameter = _parameter()
    if ergebnis.status == a.NEU:
        dialog = UpdateDialog(ergebnis, ordner)
        dialog.show()
        return dialog
    if ergebnis.status == a.LOKAL_GEAENDERT:
        # Einmal je neuer Version sagen, nicht bei jedem Start.
        schon_gesagt = parameter.GetString("HinweisLokalFuer", "") == ergebnis.version_neu
        parameter.SetString("HinweisLokalFuer", ergebnis.version_neu)
        if von_hand or not schon_gesagt:
            _hinweis(eltern, tr("update.lokal_geaendert", neu=ergebnis.version_neu))
    elif ergebnis.status == a.KEIN_GIT:
        schon_gesagt = parameter.GetBool("HinweisKeinGitGezeigt", False)
        parameter.SetBool("HinweisKeinGitGezeigt", True)
        if von_hand or not schon_gesagt:
            _hinweis(eltern, tr("update.kein_git"))
    elif ergebnis.status == a.FEHLER:
        # Beim Start kein Fenster – oft ist nur gerade kein Netz da.
        text = tr("update.fehler", fehler=ergebnis.meldung)
        FreeCAD.Console.PrintWarning(text + "\n")
        if von_hand:
            QtGui.QMessageBox.warning(eltern, tr("update.titel"), text)
    elif von_hand:  # AKTUELL
        _hinweis(eltern, tr("update.aktuell", jetzt=ergebnis.version_jetzt))
    return None


def _hinweis(eltern, text):
    QtGui.QMessageBox.information(eltern, tr("update.titel"), text)


def neu_starten(hauptfenster=None, starten=None):
    """Startet FreeCAD neu – wie der Addon-Manager von FreeCAD: erst das Hauptfenster
    schließen (FreeCAD fragt dabei nach ungespeicherten Dokumenten), dann dasselbe
    Programm mit denselben Argumenten starten. Bricht man beim Schließen ab, bleibt
    alles, wie es ist. `hauptfenster` und `starten` nur für die Prüfungen."""
    hauptfenster = hauptfenster or FreeCADGui.getMainWindow()
    starten = starten or QtCore.QProcess.startDetached
    argumente = QtGui.QApplication.arguments()[1:]
    if hauptfenster.close():
        starten(QtGui.QApplication.applicationFilePath(), argumente)
        return True
    return False


class UpdateDialog(QtGui.QDialog):
    """„Neue Version – jetzt aktualisieren?“ Nicht modal: FreeCAD bleibt bedienbar."""

    offen = None  # das zuletzt geöffnete Fenster – für die Oberflächen-Szenarien

    def __init__(self, ergebnis, ordner=ADDON_ORDNER):
        super().__init__(FreeCADGui.getMainWindow())
        UpdateDialog.offen = self
        self.ordner = ordner
        self.setWindowTitle(tr("update.titel"))
        self.setWindowIcon(QtGui.QIcon(symbol("update.svg")))
        self.setMinimumWidth(DIALOG_BREITE)
        karte = QtGui.QFrame()
        karte.setObjectName("updInfoCard")
        karte.setStyleSheet(karte_stil("updInfoCard"))
        k_aufbau = QtGui.QVBoxLayout(karte)
        k_aufbau.setContentsMargins(12, 10, 12, 10)
        self.text = QtGui.QLabel(
            tr("update.neu", neu=ergebnis.version_neu, jetzt=ergebnis.version_jetzt)
        )
        self.text.setWordWrap(True)
        k_aufbau.addWidget(self.text)
        knoepfe = QtGui.QDialogButtonBox()
        self.knopf_jetzt = knoepfe.addButton(tr("update.jetzt"), QtGui.QDialogButtonBox.AcceptRole)
        self.knopf_jetzt.setStyleSheet(primaer_knopf_stil())
        # Erst nach dem Aktualisieren: FreeCAD gleich neu starten.
        self.knopf_neustart = knoepfe.addButton(
            tr("update.neu_starten"), QtGui.QDialogButtonBox.ActionRole
        )
        self.knopf_neustart.setStyleSheet(primaer_knopf_stil())
        self.knopf_neustart.setToolTip(tr("update.neu_starten.tooltip"))
        self.knopf_neustart.hide()
        self.knopf_neustart.clicked.connect(neu_starten)
        knoepfe.addButton(tr("update.spaeter"), QtGui.QDialogButtonBox.RejectRole)
        knoepfe.accepted.connect(self._aktualisieren)
        knoepfe.rejected.connect(self.close)
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setContentsMargins(12, 12, 12, 12)
        aufbau.setSpacing(10)
        aufbau.addWidget(karte)
        aufbau.addWidget(knoepfe)

    def _aktualisieren(self):
        """Holt den neuen Stand; das Fenster sagt danach, ob es geklappt hat."""
        self.knopf_jetzt.hide()
        try:
            a.aktualisiere(self.ordner)
        except (
            Exception
        ) as fehler:  # jeder Fehler von Git oder Download: sagen statt still scheitern
            FreeCAD.Console.PrintError(f"CAM-Addon: {fehler}\n")
            self.text.setText(tr("update.fehlgeschlagen", fehler=str(fehler)))
            return
        self.text.setText(tr("update.fertig"))
        self.knopf_neustart.show()


# --- Gruppe „Updates“ in den Einstellungen --------------------------------------


def einstellungen_gruppe(seite):
    """Die Gruppe für die Einstellungsseite; legt `seite.update_beim_start` an."""
    gruppe = QtGui.QFrame()
    gruppe.setObjectName("updKarte")
    gruppe.setStyleSheet(karte_stil("updKarte", statt_gruppe=True))
    kopf = QtGui.QLabel(tr("update.gruppe"))
    schrift = kopf.font()
    schrift.setBold(True)
    kopf.setFont(schrift)
    seite.update_beim_start = QtGui.QCheckBox(tr("update.beim_start"))
    seite.update_beim_start.setToolTip(tr("update.beim_start.tooltip"))
    knopf = QtGui.QPushButton(tr("update.jetzt_suchen"))

    def jetzt_suchen():
        knopf.setEnabled(False)  # bis die Suche fertig ist
        von_hand_suchen(eltern=gruppe, danach=lambda: knopf.setEnabled(True))

    knopf.clicked.connect(jetzt_suchen)
    aufbau = QtGui.QVBoxLayout(gruppe)
    aufbau.setContentsMargins(10, 7, 10, 7)
    aufbau.setSpacing(4)
    aufbau.addWidget(kopf)
    aufbau.addWidget(seite.update_beim_start)
    aufbau.addWidget(knopf, 0, QtCore.Qt.AlignLeft)
    return gruppe


def einstellungen_laden(seite):
    seite.update_beim_start.setChecked(suche_beim_start())


def einstellungen_speichern(seite):
    _parameter().SetBool(BEIM_START, seite.update_beim_start.isChecked())
