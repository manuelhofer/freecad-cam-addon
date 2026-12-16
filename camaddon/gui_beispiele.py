# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Beispiele laden …“: die Testteile aus `beispiele/` auf Wunsch von GitHub holen (beispiele.py) –
das Update lädt sie nicht mit (Manuel, 2026-10-16: „mit beispiel datein" oder "ohne beispiel
dateien"“). Das Fenster nennt jede Datei mit Größe, holt im Hintergrund und öffnet danach den
Ordner."""

import os
import threading

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import ADDON_ORDNER, farben, symbol, uhren
from . import aktualisierung as a
from . import beispiele as bsp
from .gui_teile import primaer_knopf_stil
from .gui_zahlen import dezimal
from .sprache import tr


def _karte_stil(objektname):
    if farben.dunkel():
        return (
            f"QFrame#{objektname} {{ background: #2b3038; border: 1px solid #3f4754;"
            " border-radius: 6px; }"
        )
    return (
        f"QFrame#{objektname} {{ background: #f8fafc; border: 1px solid #dbe2ea;"
        " border-radius: 6px; }"
    )


def _stand_stil(fehler=False):
    if farben.dunkel():
        bg, bd, fg = ("#3b2a1e", "#b45309", "#fde68a") if fehler else ("#1f3328", "#2f6b48", "#bbf7d0")
    else:
        bg, bd, fg = ("#fef3c7", "#d97706", "#78350f") if fehler else ("#ecfdf5", "#86efac", "#14532d")
    return (
        f"QLabel {{ background: {bg}; border: 1px solid {bd}; color: {fg};"
        " border-radius: 5px; padding: 6px 10px; }"
    )

NACHSEHEN_MS = 200
# Was „Öffnen“ in FreeCAD öffnet (FreeCADGui.open) – alles andere mit dem Programm des Systems.
IN_FREECAD = (".fcstd", ".stl", ".step", ".stp", ".iges", ".igs", ".brep", ".fcmacro", ".py")


def _groesse(anzahl_bytes):
    """„3,3 MB“, „97 kB“ – mit dem Dezimalzeichen der Sprache."""
    if anzahl_bytes >= 1_000_000:
        return dezimal(f"{anzahl_bytes / 1_000_000:.1f} MB")
    return f"{max(round(anzahl_bytes / 1000), 1)} kB"


class BeispieleDialog(QtGui.QDialog):
    """Die Liste der Beispiele mit Haken, „Laden“, „Öffnen“ und „Ordner öffnen“."""

    offen = None  # für die Szenarien

    def __init__(self, eltern=None, liste=None, wohin=None, hole=None):
        super().__init__(eltern or FreeCADGui.getMainWindow())
        BeispieleDialog.offen = self
        self.setWindowTitle(tr("bsp.titel"))
        self.wohin = wohin or bsp.ordner()
        self.beispiele = liste if liste is not None else bsp.liste()
        self._hole = hole
        self._ergebnis = None
        self._stand = (0, 0, None)
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setSpacing(8)
        info_karte = QtGui.QFrame()
        info_karte.setObjectName("bspInfoCard")
        info_karte.setStyleSheet(_karte_stil("bspInfoCard"))
        info_aufbau = QtGui.QVBoxLayout(info_karte)
        info_aufbau.setContentsMargins(12, 9, 12, 9)
        text = QtGui.QLabel(
            tr(
                "bsp.text",
                anzahl=len(self.beispiele),
                groesse=_groesse(sum(b.bytes for b in self.beispiele)),
                ordner=self.wohin,
            )
        )
        text.setWordWrap(True)
        text.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        info_aufbau.addWidget(text)
        aufbau.addWidget(info_karte)
        # Zu Beginn nichts angehakt, darüber Suche, „Alle anhaken“ und „Alle abhaken“ wie in der
        # Werkzeugkiste (Manuel, 2026-10-16: „hier erstmal alles nicht angeklickt .. und nen button
        # wie in der werkzeuglsite ... alles anhacken und nichts anhacken“).
        oben = QtGui.QHBoxLayout()
        self.suche = QtGui.QLineEdit()
        self.suche.setPlaceholderText(tr("bsp.suche"))
        self.suche.setClearButtonEnabled(True)
        self.suche.textChanged.connect(self._filtern)
        oben.addWidget(self.suche, 1)
        self.knopf_alle = QtGui.QPushButton(tr("bsp.alle"))
        self.knopf_alle.setToolTip(tr("bsp.alle.tooltip"))
        self.knopf_alle.setStyleSheet("QPushButton { min-width: 0px; padding: 4px 10px; }")
        self.knopf_alle.clicked.connect(lambda: self.alle_setzen(True))
        self.knopf_keine = QtGui.QPushButton(tr("bsp.keine"))
        self.knopf_keine.setToolTip(tr("bsp.keine.tooltip"))
        self.knopf_keine.setStyleSheet("QPushButton { min-width: 0px; padding: 4px 10px; }")
        self.knopf_keine.clicked.connect(lambda: self.alle_setzen(False))
        oben.addWidget(self.knopf_alle)
        oben.addWidget(self.knopf_keine)
        self.auswahl_text = QtGui.QLabel()
        self.auswahl_text.setStyleSheet(f"color: {farben.GRAU};")
        oben.addWidget(self.auswahl_text)
        aufbau.addLayout(oben)
        self.liste = QtGui.QListWidget()
        self.liste.setAlternatingRowColors(True)
        self.da = []  # je Beispiel: liegt es schon im Ordner?
        for _beispiel in self.beispiele:
            eintrag = QtGui.QListWidgetItem()
            eintrag.setFlags(eintrag.flags() | QtCore.Qt.ItemIsUserCheckable)
            eintrag.setCheckState(QtCore.Qt.Unchecked)
            eintrag.setSizeHint(QtCore.QSize(0, 25))
            self.liste.addItem(eintrag)
        self._da_zeigen()
        self.liste.itemChanged.connect(lambda _eintrag: self._laden_freigeben())
        # Was schon da ist, öffnet „Öffnen“ (oder ein Doppelklick) – Manuel, 2026-10-17: „die die
        # schon da sind ... könnte man unten auch einen button einfügen ... mit "öffnen" der
        # ausgegraut ist wenn das beispiel noch nicht geladen ist“.
        self.liste.currentRowChanged.connect(lambda _zeile: self._oeffnen_freigeben())
        self.liste.itemDoubleClicked.connect(lambda _eintrag: self.oeffnen())
        aufbau.addWidget(self.liste, 1)
        self.stand = QtGui.QLabel()
        self.stand.setWordWrap(True)
        self.stand.hide()
        aufbau.addWidget(self.stand)
        knoepfe = QtGui.QHBoxLayout()
        self.knopf_laden = QtGui.QPushButton(tr("bsp.laden"))
        self.knopf_laden.setToolTip(tr("bsp.laden.tooltip"))
        self.knopf_laden.setStyleSheet(primaer_knopf_stil())
        self.knopf_laden.clicked.connect(self.laden)
        self.knopf_oeffnen = QtGui.QPushButton(tr("bsp.oeffnen"))
        self.knopf_oeffnen.setToolTip(tr("bsp.oeffnen.tooltip"))
        self.knopf_oeffnen.clicked.connect(self.oeffnen)
        self.knopf_ordner = QtGui.QPushButton(tr("bsp.ordner"))
        self.knopf_ordner.setToolTip(tr("bsp.ordner.tooltip"))
        self.knopf_ordner.clicked.connect(self.ordner_oeffnen)
        self.knopf_ordner.setEnabled(os.path.isdir(self.wohin))
        schliessen = QtGui.QPushButton(tr("bsp.schliessen"))
        schliessen.clicked.connect(self.reject)
        knoepfe.addWidget(self.knopf_laden)
        knoepfe.addWidget(self.knopf_oeffnen)
        knoepfe.addWidget(self.knopf_ordner)
        knoepfe.addStretch()
        knoepfe.addWidget(schliessen)
        aufbau.addLayout(knoepfe)
        self.uhr = QtCore.QTimer(self)
        self.uhr.setInterval(NACHSEHEN_MS)
        self.uhr.timeout.connect(uhren.aus_der_schleife(self.uhr, self._nachsehen))
        self.resize(660, 480)
        self._laden_freigeben()
        self._oeffnen_freigeben()

    def _filtern(self, text):
        begriff = (text or "").strip().lower()
        for i, beispiel in enumerate(self.beispiele):
            self.liste.item(i).setHidden(bool(begriff) and begriff not in beispiel.name.lower())

    def _da_zeigen(self):
        """Je Eintrag Name, Größe und „schon da“ – nach dem Laden neu nachgesehen."""
        self.da = [bsp.schon_da(b, self.wohin) for b in self.beispiele]
        gruen = QtGui.QBrush(QtGui.QColor(farben.GRUEN))
        normal = QtGui.QListWidgetItem().foreground()
        self.liste.blockSignals(True)
        try:
            for i, beispiel in enumerate(self.beispiele):
                zeile = f"{beispiel.name} – {_groesse(beispiel.bytes)}"
                if self.da[i]:
                    zeile += " – ✓ " + tr("bsp.schon_da")
                eintrag = self.liste.item(i)
                eintrag.setText(zeile)
                eintrag.setForeground(gruen if self.da[i] else normal)
                eintrag.setToolTip(tr("bsp.eintrag.da") if self.da[i] else "")
        finally:
            self.liste.blockSignals(False)

    def _oeffnen_freigeben(self):
        """„Öffnen“ geht für den gewählten Eintrag, wenn er schon geladen ist."""
        zeile = self.liste.currentRow()
        self.knopf_oeffnen.setEnabled(0 <= zeile < len(self.da) and self.da[zeile])

    def oeffnen(self):
        """Öffnet die gewählte Datei, wenn sie schon da ist: in FreeCAD, was FreeCAD öffnen kann
        (Teile, STL, STEP, Makros), sonst mit dem Programm des Systems (README …). Gibt den Pfad
        zurück – None, wenn nichts geöffnet wurde."""
        zeile = self.liste.currentRow()
        if not (0 <= zeile < len(self.da)) or not self.da[zeile]:
            return None
        pfad = bsp.ziel(self.beispiele[zeile], self.wohin)
        endung = os.path.splitext(pfad)[1].lower()
        if endung == ".fcstd":
            offen = next(
                (
                    d
                    for d in FreeCAD.listDocuments().values()
                    if os.path.normcase(os.path.abspath(d.FileName or ""))
                    == os.path.normcase(os.path.abspath(pfad))
                ),
                None,
            )
            dokument = offen or FreeCAD.openDocument(pfad)
            FreeCAD.setActiveDocument(dokument.Name)
        elif endung == ".stl":
            import Mesh

            Mesh.open(pfad)  # ein neues Dokument mit dem Netz
        elif endung in (".step", ".stp", ".iges", ".igs", ".brep"):
            import Part

            Part.open(pfad)
        elif endung in IN_FREECAD:
            FreeCADGui.open(pfad)  # ein Makro: im Editor
        else:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(pfad))
        return pfad

    def alle_setzen(self, an):
        """Hakt alle sichtbaren Dateien an (`an`) oder ab."""
        zustand = QtCore.Qt.Checked if an else QtCore.Qt.Unchecked
        for i in range(self.liste.count()):
            eintrag = self.liste.item(i)
            if not eintrag.isHidden():
                eintrag.setCheckState(zustand)

    def _laden_freigeben(self):
        """„Laden“ geht, sobald etwas angehakt ist – und nicht, solange geladen wird."""
        auswahl = self.gewaehlt()
        if auswahl:
            self.auswahl_text.setText(
                tr("bsp.gewaehlt", n=len(auswahl), groesse=_groesse(sum(b.bytes for b in auswahl)))
            )
        else:
            self.auswahl_text.setText("")
        if not self.uhr_laeuft():
            self.knopf_laden.setEnabled(bool(auswahl))

    def uhr_laeuft(self):
        uhr = getattr(self, "uhr", None)
        return uhr is not None and uhr.isActive()

    def gewaehlt(self):
        return [
            b
            for i, b in enumerate(self.beispiele)
            if self.liste.item(i).checkState() == QtCore.Qt.Checked
        ]

    def laden(self):
        """Holt die angehakten Beispiele im Hintergrund; der Stand steht darunter."""
        auswahl = self.gewaehlt()
        if not auswahl:
            return
        hole = self._hole
        if hole is None:
            installierer = a._installierer(ADDON_ORDNER)
            installierer.netz_vorbereiten()  # im Hauptthread: Qt lädt nur dort
            hole = installierer.hole
        self.knopf_laden.setEnabled(False)
        self._ergebnis = None

        def fortschritt(i, anzahl, beispiel):
            self._stand = (i, anzahl, beispiel)

        def im_hintergrund():
            try:
                self._ergebnis = bsp.laden(auswahl, self.wohin, hole, fortschritt)
            except Exception as fehler:  # noqa: BLE001 – erscheint im Fenster
                self._ergebnis = ([], [], [(None, str(fehler))])

        # daemon: Ein hängender Download hält FreeCAD beim Beenden nicht auf.
        threading.Thread(target=im_hintergrund, daemon=True).start()
        self.uhr.start()

    def _nachsehen(self):
        if self._ergebnis is None:
            i, anzahl, beispiel = self._stand
            if beispiel is not None:
                self.stand.setStyleSheet("")
                self.stand.setText(tr("bsp.laedt", nummer=i + 1, anzahl=anzahl, name=beispiel.name))
                self.stand.show()
            return
        self.uhr.stop()
        geladen, da, fehler = self._ergebnis
        satz = tr("bsp.fertig", geladen=len(geladen), da=len(da), ordner=self.wohin)
        if fehler:
            namen = ", ".join(b.name if b is not None else "?" for b, _g in fehler[:3])
            satz += " " + tr("bsp.fehler", anzahl=len(fehler), namen=namen, grund=fehler[0][1])
        self.stand.setStyleSheet(_stand_stil(fehler=bool(fehler)))
        self.stand.setText(satz)
        self.stand.show()
        self._da_zeigen()
        self._laden_freigeben()
        self._oeffnen_freigeben()
        self.knopf_ordner.setEnabled(os.path.isdir(self.wohin))

    def ordner_oeffnen(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.wohin))

    def done(self, ergebnis):
        BeispieleDialog.offen = None
        self.uhr.stop()
        super().done(ergebnis)


class BefehlBeispieleLaden:
    """Befehl im Menü: die Beispiele (Testteile) auf Wunsch laden."""

    def GetResources(self):
        return {
            "Pixmap": symbol("so_gehts.svg"),
            "MenuText": tr("befehl.beispiele.titel"),
            "ToolTip": tr("befehl.beispiele.tooltip"),
        }

    def IsActive(self):
        return BeispieleDialog.offen is None

    def Activated(self):
        if not bsp.liste():
            FreeCAD.Console.PrintWarning(tr("bsp.keine_liste") + "\n")
            return
        BeispieleDialog().show()
