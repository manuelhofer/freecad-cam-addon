# SPDX-License-Identifier: LGPL-2.1-or-later
"""Das Fenster „Rechnen prüfen“: misst im Hintergrund, ob und wie schnell dieser Rechner für das
Addon rechnet (rechnen_pruefen.py), und zeigt den Bericht als Text mit „Kopieren“.

Für den, bei dem alles lange dauert (Manuel, 2026-12-11, am Windows-Rechner: CPU bei 25 %): Er
öffnet es über das Menü „CAM-Addon“, die Einstellungen oder den Hinweis neben „rechnet …“,
wartet, bis „fertig“ dasteht, und schickt den kopierten Text. Was nicht stimmt, steht gelb mit
einem Satz darunter, was meist dahintersteckt.

Gemessen wird im Faden des Fensters, aber nur wartend: Die Nebenrechner und der Rechenkern
rechnen in eigenen Prozessen, das Fenster verarbeitet dabei seine Ereignisse und bleibt bedienbar.
"""

import html
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import farben, nebenrechner, rechnen_pruefen, symbol
from .gui_teile import knopf, neuer_look, primaer_knopf_stil
from .sprache import tr

HOECHSTENS_S = 120.0  # so lange wartet die Messung mit Rückruf höchstens


class Fenster(QtGui.QDialog):
    """Der Bericht, Zeile für Zeile, während gemessen wird; unten „Kopieren“ und „Noch einmal“."""

    offen = None

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(tr("rp.titel"))
        self.setWindowIcon(QtGui.QIcon(symbol("camaddon.svg")))
        self.zeilen = []
        self.laeuft = False
        self._zu = False
        dunkel = farben.dunkel()
        hintergrund = "#23272e" if dunkel else "#ffffff"
        textfarbe = "#e2e8f0" if dunkel else "#1e293b"
        rand = "rgba(255, 255, 255, 34)" if dunkel else "rgba(0, 0, 0, 28)"
        self.text = QtGui.QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont))
        if neuer_look():
            self.text.setStyleSheet(
                f"QPlainTextEdit {{ background-color: {hintergrund}; color: {textfarbe};"
                f" border: 1px solid {rand}; border-radius: 6px; padding: 8px 10px; }}"
            )
        self.stand = QtGui.QLabel()
        self.stand.setWordWrap(True)
        schrift_s = self.stand.font()
        schrift_s.setBold(True)
        self.stand.setFont(schrift_s)
        self.kopieren = knopf(tr("rp.kopieren"), tr("rp.kopieren.tooltip"), self._kopieren)
        self.kopieren.setStyleSheet(primaer_knopf_stil())
        self.nochmal = knopf(tr("rp.nochmal"), tr("rp.nochmal.tooltip"), self.messen)
        schliessen = knopf(tr("weiter.schliessen"), "", self.close)
        unten = QtGui.QHBoxLayout()
        unten.setSpacing(6)
        unten.addWidget(self.kopieren)
        unten.addWidget(self.nochmal)
        unten.addStretch()
        unten.addWidget(schliessen)
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setContentsMargins(12, 12, 12, 12)
        aufbau.setSpacing(8)
        aufbau.addWidget(self.text, 1)
        aufbau.addWidget(self.stand)
        aufbau.addLayout(unten)
        self.resize(740, 460)
        Fenster.offen = self

    def messen(self):
        """Misst (neu) und füllt den Bericht; kommt zurück, wenn alles gemessen ist."""
        if self.laeuft:
            return
        self.laeuft = True
        self.zeilen = []
        self.text.clear()
        self.text.appendPlainText(tr("rp.kopf"))
        self.nochmal.setEnabled(False)
        self.stand.setStyleSheet(f"color: {farben.GRAU};")
        self.stand.setText(tr("rp.misst"))
        fehler = None
        try:
            rechnen_pruefen.pruefen(
                melden=self._zeile, zwischendurch=self._zwischendurch, drehen=self._drehen
            )
        except rechnen_pruefen.Abbruch:
            self.laeuft = False
            return
        except Exception as ausnahme:  # noqa: BLE001 – der Bericht soll auch dann zu kopieren sein
            fehler = ausnahme
            FreeCAD.Console.PrintError(f"CAM-Addon: Rechnen prüfen: {ausnahme!r}\n")
        self.laeuft = False
        if self._zu:
            return
        if fehler is not None:
            self._zeile(rechnen_pruefen.Zeile(tr("rp.abgebrochen"), repr(fehler)))
        auffaellig = sum(1 for z in self.zeilen if z.urteil)
        if auffaellig:
            self.stand.setStyleSheet(f"color: {farben.GELB};")
            self.stand.setText(
                tr("rp.fertig.auffaellig.eins", anzahl=auffaellig)
                if auffaellig == 1
                else tr("rp.fertig.auffaellig", anzahl=auffaellig)
            )
        else:
            self.stand.setStyleSheet(f"color: {farben.GRUEN};")
            self.stand.setText(tr("rp.fertig.gut"))
        self.nochmal.setEnabled(True)

    def bericht(self):
        """Der Text, den „Kopieren“ in die Zwischenablage legt."""
        return rechnen_pruefen.bericht(self.zeilen)

    def _zeile(self, zeile):
        self.zeilen.append(zeile)
        self.text.appendPlainText(zeile.text)
        if zeile.urteil:
            self.text.appendHtml(
                f"<span style='color: {farben.GELB};'>"
                f"&nbsp;&nbsp;&nbsp;→ {html.escape(zeile.urteil)}</span>"
            )

    def _zwischendurch(self):
        QtGui.QApplication.processEvents()
        return not self._zu

    def _drehen(self, bis):
        """Die Ereignisschleife läuft, bis `bis()` wahr ist – wie ein Fenster, das auf seine
        Vorschau wartet. Die Uhr hier sieht nur nach, ob es so weit ist; sie fragt den Pool nicht.
        """
        schleife = QtCore.QEventLoop()
        ende = time.monotonic() + HOECHSTENS_S
        uhr = QtCore.QTimer()
        uhr.setInterval(2)
        uhr.timeout.connect(
            lambda: (bis() or self._zu or time.monotonic() > ende) and schleife.quit()
        )
        uhr.start()
        schleife.exec() if hasattr(schleife, "exec") else schleife.exec_()
        uhr.stop()

    def _kopieren(self):
        QtGui.QApplication.clipboard().setText(self.bericht())
        self.kopieren.setText(tr("rp.kopiert"))
        QtCore.QTimer.singleShot(1500, self._kopieren_zurueck)

    def _kopieren_zurueck(self):
        if not self._zu:
            self.kopieren.setText(tr("rp.kopieren"))

    def closeEvent(self, ereignis):  # noqa: N802 – Qt
        self._zu = True
        if Fenster.offen is self:
            Fenster.offen = None
        super().closeEvent(ereignis)


def oeffnen():
    """Öffnet das Fenster (oder holt das offene nach vorn) und beginnt zu messen."""
    fenster = Fenster.offen
    if fenster is not None:
        fenster.raise_()
        fenster.activateWindow()
        return fenster
    fenster = Fenster(FreeCADGui.getMainWindow())
    fenster.show()
    QtCore.QTimer.singleShot(100, fenster.messen)  # erst zeigen, dann messen
    return fenster


def hinweis_ein_kern():
    """Für „rechnet …“ (gui_rechnet): ein Satz mit Verweis auf dieses Fenster, wenn gerade NICHT
    auf den Nebenrechnern gerechnet wird, obwohl der Benutzer es erwartet – sonst ""."""
    grund = nebenrechner.pool().warum_nicht()
    if grund == "freecadcmd":
        satz = tr("re.ein_kern.freecadcmd")
    elif grund == "start":
        satz = tr("re.ein_kern.start")
    else:
        return ""
    return f"{html.escape(satz)} <a href='pruefen'>{html.escape(tr('rp.knopf'))}</a>"


class BefehlRechnenPruefen:
    """Befehl im Menü „CAM-Addon“: öffnet „Rechnen prüfen“."""

    def GetResources(self):
        return {
            "Pixmap": symbol("camaddon.svg"),
            "MenuText": tr("rp.knopf"),
            "ToolTip": tr("rp.knopf.tooltip"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        oeffnen()
