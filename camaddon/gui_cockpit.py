# SPDX-License-Identifier: LGPL-2.1-or-later
"""Beta: der „CAM-Begleiter“ – ein andockbares Seitenpanel, das in vier Schritten vom Teil zum
Programm führt (Teil & Spannen → Fräsen → Prüfen → NC-Programm).

Je Schritt ein kleines Bild, ein Satz und EIN Hauptknopf für das, was als Nächstes dran ist;
darunter die Bearbeitungen des Jobs mit Werkzeug und Zeit. Ein Klick auf eine Zeile zeigt in der
3D-Ansicht nur ihre Bahn und markiert ihre Flächen am Teil.

Das Panel rechnet nichts selbst und legt nichts selbst an: Die Knöpfe rufen die Befehle des
Addons („Bearbeitung“, „Auf der Maschine prüfen“, „Programm schreiben“ …), die Zeit je Bearbeitung
kommt aus einrichtblatt.minuten – dieselbe Zahl wie im Einrichtblatt und im Fenster „Angelegt“.

Ursprung: Geminis Fassung (refs/agy/main, „CAM Guide“), übernommen als Beta (Manuel, 2026-12-11):
sichtbar nur mit dem Haken „Beta-Funktionen zeigen“, in der Leiste „CAM-Addon Beta“
(gui_bearbeitung_beta.WERKZEUGLEISTE). Die gewohnten Fenster bleiben, wie sie sind.
"""

import os

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import farben, symbol
from . import maschinenspeicher as msp
from .gui_hilfe import zeige_hilfe
from .gui_teile import knopf
from .job_operationen import operationen_von, verschiebe_neben
from .sprache import tr

DOCK_NAME = "CamAddon_JobCockpitDock"
BEFEHL_PROGRAMM = "CamAddon_ProgrammSchreiben"
ZEIT_MERKEN = 256  # so viele gerechnete Zeiten merkt sich das Panel, dann fängt es neu an

PHASEN = (
    ("aufspannung", lambda: tr("cp.phase.aufspannung")),
    ("bearbeitung", lambda: tr("cp.phase.bearbeitung")),
    ("pruefen", lambda: tr("cp.phase.pruefen")),
    ("programm", lambda: tr("cp.phase.programm")),
)

# Klare, schlichte Schritt-Grafiken (funktionieren im hellen wie im dunklen Theme).
_SVG_TEIL = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 76">
  <polygon points="24,48 60,64 96,48 96,26 60,42 24,26" fill="#5c9ce6" fill-opacity="0.28" stroke="#3b82f6" stroke-width="2" stroke-linejoin="round"/>
  <polygon points="24,26 60,10 96,26 60,42" fill="#5c9ce6" fill-opacity="0.45" stroke="#3b82f6" stroke-width="2" stroke-linejoin="round"/>
  <line x1="60" y1="42" x2="60" y2="64" stroke="#3b82f6" stroke-width="2"/>
  <circle cx="94" cy="20" r="11" fill="#22c55e"/>
  <path d="M89,20 H99 M94,15 V25" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>
</svg>"""

_SVG_AUFSPANNUNG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 76">
  <rect x="14" y="48" width="18" height="18" rx="2" fill="#64748b"/>
  <rect x="88" y="48" width="18" height="18" rx="2" fill="#64748b"/>
  <rect x="10" y="64" width="100" height="6" rx="2" fill="#475569"/>
  <rect x="32" y="28" width="56" height="36" rx="3" fill="#3b82f6" fill-opacity="0.32" stroke="#3b82f6" stroke-width="2"/>
  <path d="M60,26 V8 M54,14 L60,8 L66,14" fill="none" stroke="#22c55e" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="69" y="15" font-family="sans-serif" font-size="11" font-weight="bold" fill="#22c55e">Z</text>
</svg>"""

_SVG_BEARBEITUNG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 76">
  <rect x="18" y="44" width="84" height="24" rx="3" fill="#3b82f6" fill-opacity="0.25" stroke="#3b82f6" stroke-width="2"/>
  <path d="M26,44 C36,34 48,52 60,42 C72,32 82,48 94,40" fill="none" stroke="#f59e0b" stroke-width="2.6" stroke-linecap="round"/>
  <rect x="55" y="6" width="10" height="18" rx="1" fill="#64748b"/>
  <rect x="57" y="24" width="6" height="16" rx="1" fill="#f59e0b"/>
  <line x1="57" y1="28" x2="63" y2="32" stroke="#ffffff" stroke-width="1.2"/>
  <line x1="57" y1="33" x2="63" y2="37" stroke="#ffffff" stroke-width="1.2"/>
</svg>"""

_SVG_PRUEFEN = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 76">
  <rect x="18" y="44" width="60" height="22" rx="3" fill="#3b82f6" fill-opacity="0.25" stroke="#3b82f6" stroke-width="2"/>
  <rect x="44" y="14" width="8" height="24" rx="1" fill="#64748b"/>
  <path d="M26,44 H70" stroke="#f59e0b" stroke-width="2.4" stroke-dasharray="5 3"/>
  <path d="M88,16 L104,22 V36 C104,48 96,55 88,59 C80,55 72,48 72,36 V22 Z" fill="#22c55e" fill-opacity="0.22" stroke="#22c55e" stroke-width="2.2" stroke-linejoin="round"/>
  <path d="M81,37 L86,42 L96,31" fill="none" stroke="#22c55e" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""

_SVG_PROGRAMM = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 76">
  <rect x="20" y="10" width="48" height="56" rx="4" fill="#3b82f6" fill-opacity="0.16" stroke="#3b82f6" stroke-width="2"/>
  <text x="27" y="27" font-family="monospace" font-size="9" font-weight="bold" fill="#3b82f6">G0 Z50</text>
  <text x="27" y="40" font-family="monospace" font-size="9" fill="#3b82f6">G1 X40</text>
  <text x="27" y="53" font-family="monospace" font-size="9" fill="#3b82f6">M30</text>
  <path d="M74,38 H96 M90,31 L97,38 L90,45" fill="none" stroke="#22c55e" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


def _svg_bild(svg_text, breite=108, hoehe=68):
    """Das Schrittbild als Pixmap in der Größe der Karte."""
    pix = QtGui.QPixmap()
    pix.loadFromData(svg_text.encode("utf-8"), "SVG")
    if pix.isNull():
        return pix
    return pix.scaled(breite, hoehe, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)


def _schritt_knopf_stil(erledigt=False):
    """Stil eines Schritt-Knopfs in der 4-Schritt-Leiste (hell/dunkel, offen/erledigt/aktiv).
    Nie palette(button-text): FreeCAD Dark lässt QPalette.ButtonText auf Schwarz."""
    dunkel = farben.dunkel()
    akzent = "#60a5fa" if dunkel else "#2563eb"
    aktiv_bg = "rgba(59, 130, 246, 56)" if dunkel else "rgba(37, 99, 235, 24)"
    aktiv_text = (
        farben.schrift("#ffffff", 56, ton=(59, 130, 246))
        if dunkel
        else farben.schrift("#0f172a", 24, ton=(37, 99, 235))
    )
    if erledigt:
        rand = "rgba(138, 226, 52, 95)" if dunkel else "rgba(46, 125, 50, 85)"
        bg = "rgba(138, 226, 52, 22)" if dunkel else "rgba(46, 125, 50, 16)"
        text = farben.GRUEN
    else:
        rand = "rgba(255, 255, 255, 42)" if dunkel else "rgba(0, 0, 0, 34)"
        bg = "rgba(255, 255, 255, 12)" if dunkel else "rgba(0, 0, 0, 8)"
        text = farben.schrift("#e2e8f0", 12) if dunkel else farben.schrift("#1e293b", 8)
    hover_bg = "rgba(255, 255, 255, 26)" if dunkel else "rgba(0, 0, 0, 16)"
    return (
        f"QPushButton {{ background-color: {bg}; color: {text}; border: 1px solid {rand};"
        f" border-radius: 5px; padding: 5px 6px; min-width: 0px; }}"
        f"QPushButton:hover {{ background-color: {hover_bg}; }}"
        f"QPushButton:checked {{ background-color: {aktiv_bg}; color: {aktiv_text};"
        f" border: 1px solid {akzent}; border-bottom: 3px solid {akzent}; font-weight: bold; }}"
    )


def _hero_karten_stil():
    """Abgehobene Schritt-Karte (weiß im hellen Theme, leicht angehoben im dunklen)."""
    if farben.dunkel():
        return (
            "QFrame#cpHeroCard { background-color: rgba(255, 255, 255, 14);"
            " border: 1px solid rgba(255, 255, 255, 38); border-radius: 8px; }"
        )
    return (
        "QFrame#cpHeroCard { background-color: rgba(255, 255, 255, 235);"
        " border: 1px solid rgba(0, 0, 0, 36); border-radius: 8px; }"
    )


def _neben_knopf_stil():
    """Klar klickbarer, aber ruhiger Zweitknopf unter dem blauen Hauptknopf."""
    if farben.dunkel():
        return (
            "QPushButton { background-color: rgba(255, 255, 255, 10);"
            " border: 1px solid rgba(255, 255, 255, 42); border-radius: 5px;"
            " padding: 5px 10px; text-align: center; }"
            "QPushButton:hover { background-color: rgba(255, 255, 255, 24); }"
        )
    return (
        "QPushButton { background-color: rgba(0, 0, 0, 6);"
        " border: 1px solid rgba(0, 0, 0, 40); border-radius: 5px;"
        " padding: 5px 10px; text-align: center; }"
        "QPushButton:hover { background-color: rgba(0, 0, 0, 16); }"
    )


def _ampel_stil(bereit):
    """Sanft getöntes Status-Banner (grün = bereit, gelb = Hinweis mit Knopf)."""
    if bereit:
        bg = "rgba(138, 226, 52, 26)" if farben.dunkel() else "rgba(46, 125, 50, 22)"
        rand = "rgba(138, 226, 52, 95)" if farben.dunkel() else "rgba(46, 125, 50, 80)"
    else:
        bg = "rgba(242, 201, 76, 28)" if farben.dunkel() else "rgba(185, 119, 14, 22)"
        rand = "rgba(242, 201, 76, 105)" if farben.dunkel() else "rgba(185, 119, 14, 90)"
    return (
        f"QFrame#cpAmpel {{ background-color: {bg}; border: 1px solid {rand};"
        " border-radius: 6px; }"
    )


def _uebersicht_karten_stil():
    """Dezente 4-Schritte-Übersicht, solange noch kein Job im Dokument liegt."""
    if farben.dunkel():
        return (
            "QFrame#cpFlowCard { background-color: rgba(255, 255, 255, 8);"
            " border: 1px solid rgba(255, 255, 255, 26); border-radius: 7px; }"
        )
    return (
        "QFrame#cpFlowCard { background-color: rgba(0, 0, 0, 7);"
        " border: 1px solid rgba(0, 0, 0, 24); border-radius: 7px; }"
    )


def _jobs_sammeln():
    """Alle CAM-Jobs der offenen Dokumente – die des aktiven Dokuments zuerst."""
    aktiv = FreeCAD.ActiveDocument
    doks = [aktiv] if aktiv is not None else []
    doks += [d for d in FreeCAD.listDocuments().values() if d is not aktiv]
    jobs = []
    for dok in doks:
        for obj in dok.Objects:
            if obj.TypeId == "Path::FeaturePython" and hasattr(obj, "Operations"):
                jobs.append(obj)
    return jobs


def _hat_bauteil():
    """Der erste sichtbare Körper im aktiven Dokument (kein CAM-Objekt) – oder None."""
    dok = FreeCAD.ActiveDocument
    if dok is None:
        return None
    for obj in dok.Objects:
        if obj.TypeId.startswith("Path::"):
            continue
        form = getattr(obj, "Shape", None)
        if form is None or form.isNull() or not form.Faces:
            continue
        ansicht = getattr(obj, "ViewObject", None)
        if ansicht is None or getattr(ansicht, "Visibility", True):
            return obj
    return None


def _minuten_text(minuten):
    """„0,3 min“, „12 min“, „2 h 05 min“ – geschrieben wie im Fenster „Angelegt“."""
    from . import gui_bearbeitung_beta as beta

    return beta._minuten_text(minuten)


def _programmdatei(job):
    """Die Datei, in die „Programm schreiben“ den Job zuletzt geschrieben hat – "" ohne oder
    wenn es sie nicht mehr gibt."""
    from . import postprozessor as pp

    datei = str(getattr(job, pp.EIGENSCHAFT_DATEI, "") or "") if job is not None else ""
    return datei if datei and os.path.isfile(datei) else ""


def _steuerung_text(job):
    """Der Name der Steuerung, für die „Programm schreiben“ den Job schreibt (ohne Wahl: die
    Vorgabe des Postprozessors)."""
    from . import postprozessor as pp

    kennung = str(getattr(job, pp.EIGENSCHAFT_STEUERUNG, "") or "") or pp.VORGABE
    steuerung = pp.STEUERUNGEN.get(kennung)
    return steuerung.name if steuerung is not None else kennung


def _dynamik(job):
    """(Eilgang, Beschleunigung) der Maschine des Jobs, wie das Einrichtblatt sie nimmt: bei einer
    geschwenkten Ebene (3+2) die ihres Grundjobs."""
    from . import reichweite as rw

    grund = rw.grundjob_von(job)
    return msp.dynamik_des_jobs(grund if grund is not None else job)


def _status_symbol(zustand):
    """Kleines 12×12-Statussymbol für eine Zeile der Bearbeitungstabelle:
    „aktiv“ (grüner Punkt), „pause“ (grauer Ring), „warnung“ (gelbes Dreieck)."""
    pix = QtGui.QPixmap(12, 12)
    pix.fill(QtCore.Qt.transparent)
    maler = QtGui.QPainter(pix)
    maler.setRenderHint(QtGui.QPainter.Antialiasing)
    if zustand == "aktiv":
        farbe = QtGui.QColor("#22c55e")
        maler.setPen(QtCore.Qt.NoPen)
        maler.setBrush(QtGui.QColor(34, 197, 94, 65))
        maler.drawEllipse(QtCore.QRectF(0.5, 0.5, 11.0, 11.0))
        maler.setBrush(farbe)
        maler.drawEllipse(QtCore.QRectF(2.5, 2.5, 7.0, 7.0))
    elif zustand == "pause":
        maler.setBrush(QtCore.Qt.NoBrush)
        maler.setPen(QtGui.QPen(QtGui.QColor(farben.GRAU), 1.6))
        maler.drawEllipse(QtCore.QRectF(2.2, 2.2, 7.6, 7.6))
    else:
        maler.setPen(QtCore.Qt.NoPen)
        maler.setBrush(QtGui.QColor(farben.GELB))
        dreieck = QtGui.QPolygonF(
            [QtCore.QPointF(6.0, 1.2), QtCore.QPointF(11.2, 10.6), QtCore.QPointF(0.8, 10.6)]
        )
        maler.drawPolygon(dreieck)
    maler.end()
    return QtGui.QIcon(pix)


class _ZeitBalkenDelegate(QtGui.QStyledItemDelegate):
    """Malt die Spalte „Dauer“ mit einem sauberen, abgerundeten Balken (proportional zur längsten
    aktiven Bearbeitung) und rechtsbündiger Zeit – lesbar im hellen, dunklen und markierten Zustand.
    """

    BALKEN_BREITE = 38
    BALKEN_HOEHE = 6

    def paint(self, maler, option, index):
        opt = QtGui.QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        stil = opt.widget.style() if opt.widget else QtGui.QApplication.style()
        stil.drawControl(QtGui.QStyle.CE_ItemViewItem, opt, maler, opt.widget)

        maler.save()
        maler.setRenderHint(QtGui.QPainter.Antialiasing)
        markiert = bool(opt.state & QtGui.QStyle.State_Selected)
        anteil = index.data(QtCore.Qt.UserRole)
        innen = opt.rect.adjusted(6, 0, -6, 0)
        text_b = opt.fontMetrics.horizontalAdvance(text)

        text_links = innen.left()
        if isinstance(anteil, float) and anteil > 0.0:
            balken_b = min(self.BALKEN_BREITE, innen.width() - text_b - 6)
            if balken_b >= 12:
                y = innen.center().y() - self.BALKEN_HOEHE / 2.0
                spur = QtCore.QRectF(innen.left(), y, balken_b, self.BALKEN_HOEHE)
                if markiert:
                    spur_farbe = QtGui.QColor(255, 255, 255, 65)
                    balken_farbe = QtGui.QColor(255, 255, 255, 230)
                elif farben.dunkel():
                    spur_farbe = QtGui.QColor(255, 255, 255, 26)
                    balken_farbe = QtGui.QColor("#60a5fa")
                else:
                    spur_farbe = QtGui.QColor(0, 0, 0, 22)
                    balken_farbe = QtGui.QColor("#2563eb")
                maler.setPen(QtCore.Qt.NoPen)
                maler.setBrush(spur_farbe)
                maler.drawRoundedRect(spur, 3.0, 3.0)
                fuell = max(4.0, balken_b * min(1.0, anteil))
                maler.setBrush(balken_farbe)
                maler.drawRoundedRect(
                    QtCore.QRectF(innen.left(), y, fuell, self.BALKEN_HOEHE), 3.0, 3.0
                )
                text_links = innen.left() + balken_b + 6

        if markiert:
            text_farbe = opt.palette.color(QtGui.QPalette.HighlightedText)
        else:
            vorder = index.data(QtCore.Qt.ForegroundRole)
            if isinstance(vorder, QtGui.QBrush):
                text_farbe = vorder.color()
            elif isinstance(vorder, QtGui.QColor):
                text_farbe = vorder
            else:
                # Gegen den Grund der Tabelle, wie das Theme ihn malt – passt der nicht zum
                # Theme (noch nicht gefärbt), gegen den der Dialoge.
                basis = opt.palette.color(QtGui.QPalette.Base)
                auf = (basis.red(), basis.green(), basis.blue())
                if (basis.lightness() < 128) != farben.dunkel():
                    auf = farben.GRUND
                text_farbe = QtGui.QColor(
                    farben.abheben("#f1f5f9" if farben.dunkel() else "#1e293b", auf)
                )
        maler.setPen(text_farbe)
        maler.setFont(opt.font)
        text_rect = QtCore.QRect(
            text_links, innen.top(), max(0, innen.right() - text_links + 1), innen.height()
        )
        maler.drawText(text_rect, QtCore.Qt.AlignVCenter | QtCore.Qt.AlignRight, text)
        maler.restore()

    def sizeHint(self, option, index):
        basis = super().sizeHint(option, index)
        text = str(index.data(QtCore.Qt.DisplayRole) or "")
        text_b = option.fontMetrics.horizontalAdvance(text)
        return QtCore.QSize(max(96, self.BALKEN_BREITE + text_b + 18), max(28, basis.height()))


def _erklaerung_stil():
    """Dezente Info-Leiste zur gewählten Bearbeitung mit blauem Rand links."""
    if farben.dunkel():
        return (
            "background-color: rgba(59, 130, 246, 24);"
            " border-left: 3px solid #60a5fa; border-radius: 3px; padding: 5px 8px;"
        )
    return (
        "background-color: rgba(37, 99, 235, 16);"
        " border-left: 3px solid #2563eb; border-radius: 3px; padding: 5px 8px;"
    )


def _mini_knopf_stil():
    """Kompakte Aktionsknöpfe (✎ ▲ ▼ ⏸ ✕) über der Bearbeitungstabelle."""
    if farben.dunkel():
        return (
            "QToolButton { border: 1px solid transparent; border-radius: 4px; padding: 2px; }"
            "QToolButton:hover:enabled { background-color: rgba(255, 255, 255, 26);"
            " border-color: rgba(255, 255, 255, 40); }"
            "QToolButton:disabled { color: rgba(255, 255, 255, 75); }"
        )
    return (
        "QToolButton { border: 1px solid transparent; border-radius: 4px; padding: 2px; }"
        "QToolButton:hover:enabled { background-color: rgba(0, 0, 0, 16);"
        " border-color: rgba(0, 0, 0, 34); }"
        "QToolButton:disabled { color: rgba(0, 0, 0, 75); }"
    )


def _operation_werkzeug(op):
    """„T3 VHM 12 – Planen“ – oder „–“ ohne Controller. Die Controller des Addons heißen schon
    „T3 …“ (job_schnittwerte.controller_name); einem anderen stellt das Panel die Nummer voran."""
    tc = getattr(op, "ToolController", None)
    if tc is None:
        return "–"
    nummer = f"T{tc.ToolNumber}"
    return tc.Label if tc.Label.split(" ")[0] == nummer else f"{nummer} {tc.Label}"


def _operation_saetze(op):
    """So viele Sätze hat die Bahn der Operation (0: noch keine Bahn)."""
    bahn = getattr(op, "Path", None)
    return int(bahn.Size) if bahn is not None else 0


def _operation_flaechen(op):
    """[(Objekt, Unterelement)] – die Flächen, die FreeCAD an der Operation als „Base“ führt."""
    basis = getattr(op, "Base", None) or ()
    if not isinstance(basis, (list, tuple)):
        return []
    return [(obj, name) for obj, namen in basis for name in namen]


class _Beobachter:
    """Sagt dem Panel Bescheid, wenn sich an Dokumenten, Jobs oder Operationen etwas ändert – das
    Panel füllt sich dann neu, gebündelt über seine Uhr."""

    def __init__(self, bei_aenderung):
        self._bei = bei_aenderung

    def slotCreatedDocument(self, _dok):  # noqa: N802 – Name von FreeCAD
        self._bei()

    def slotDeletedDocument(self, _dok):  # noqa: N802 – Name von FreeCAD
        self._bei()

    def slotActivateDocument(self, _dok):  # noqa: N802 – Name von FreeCAD
        self._bei()

    def slotCreatedObject(self, obj):  # noqa: N802 – Name von FreeCAD
        if obj.TypeId.startswith("Path::") or hasattr(obj, "Shape"):
            self._bei()

    def slotDeletedObject(self, obj):  # noqa: N802 – Name von FreeCAD
        if obj.TypeId.startswith("Path::") or hasattr(obj, "Shape"):
            self._bei()

    def slotRecomputedDocument(self, _dok):  # noqa: N802 – Name von FreeCAD
        self._bei()


class CockpitDock(QtGui.QDockWidget):
    """Das Seitenpanel „CAM-Begleiter“: Schrittleiste, Karte mit Bild und Hauptknopf, Liste der
    Bearbeitungen mit Zeit, Schalter für die 3D-Ansicht."""

    offen = None

    def __init__(self, eltern=None):
        super().__init__(tr("cp.titel"), eltern or FreeCADGui.getMainWindow())
        CockpitDock.offen = self
        self.setObjectName(DOCK_NAME)
        self.setAllowedAreas(QtCore.Qt.LeftDockWidgetArea | QtCore.Qt.RightDockWidgetArea)
        self._jobs = []
        self._ops = []
        self._zeilen = []  # je Operation (op, aktiv, Sätze, Schlüssel ihrer Zeit)
        self._status_symbole = {
            "aktiv": _status_symbol("aktiv"),
            "pause": _status_symbol("pause"),
            "warnung": _status_symbol("warnung"),
        }
        self._letzter_job = None
        self._zeit_merk = {}  # Schlüssel (_zeit_schluessel) -> Minuten
        self._zeit_offen = []  # [(op, Schlüssel)] – noch zu rechnen, eine je Uhrtakt
        self._zeit_ausstehend = set()  # Schlüssel, die gerade ein Nebenrechner rechnet
        self._gesamt_min = 0.0
        self._zeit_fehlt = False  # eine Zeit steht noch aus: die Summe ist „mindestens“
        self._aktive_mit_bahn = 0
        self._phase = "aufspannung"
        self._phase_manuell = False
        self._beobachter = None
        self._ursprung_sicht = {}  # op.Name -> war ihre Bahn sichtbar, bevor nur eine gezeigt wurde
        self._ursprung_transparenz = []  # [(Objekt, Transparenz)] vor „Durchsichtig“
        self._hauptaktion = None
        self._nebenaktion = None
        self._ampel_aktion = None
        self._uhr = QtCore.QTimer(self)
        self._uhr.setSingleShot(True)
        self._uhr.setInterval(250)
        self._uhr.timeout.connect(self.aktualisieren)

        inhalt = QtGui.QWidget()
        aufbau = QtGui.QVBoxLayout(inhalt)
        aufbau.setContentsMargins(10, 10, 10, 10)
        aufbau.setSpacing(10)
        self._baue_jobwahl(aufbau)
        self._baue_schrittleiste(aufbau)
        self._baue_karte(aufbau)
        self._baue_ampel(aufbau)
        self._baue_leer_uebersicht(aufbau)
        self._baue_bearbeitungen(aufbau)
        self._fueller = QtGui.QWidget()
        self._fueller.setSizePolicy(QtGui.QSizePolicy.Preferred, QtGui.QSizePolicy.Expanding)
        aufbau.addWidget(self._fueller, 1)
        self._baue_sicht(aufbau)
        self._baue_fuss(aufbau)
        self.setWidget(inhalt)
        self.aktualisieren()

    # --- Aufbau -----------------------------------------------------------------------

    def _baue_jobwahl(self, aufbau):
        """Die Auswahl des Jobs – zu sehen nur, wenn es mehr als einen gibt."""
        self._job_zeile = QtGui.QWidget()
        kopf = QtGui.QHBoxLayout(self._job_zeile)
        kopf.setContentsMargins(0, 0, 0, 0)
        kopf.addWidget(QtGui.QLabel(tr("cp.job")))
        self.wahl_job = QtGui.QComboBox()
        self.wahl_job.setSizeAdjustPolicy(QtGui.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.wahl_job.setMinimumContentsLength(10)
        self.wahl_job.currentIndexChanged.connect(lambda _i: self._ansicht_fuellen())
        kopf.addWidget(self.wahl_job, 1)
        aufbau.addWidget(self._job_zeile)

    def _baue_schrittleiste(self, aufbau):
        """Die vier Schritte als Knöpfe nebeneinander, dahinter der Knopf (?)."""
        zeile = QtGui.QHBoxLayout()
        zeile.setSpacing(4)
        self._phase_gruppe = QtGui.QButtonGroup(self)
        self._phase_gruppe.setExclusive(True)
        self._phase_knoepfe = {}
        for nummer, (schluessel, text) in enumerate(PHASEN, 1):
            k = QtGui.QPushButton(f"{nummer}. {text()}")
            k.setCheckable(True)
            k.setAutoDefault(False)
            k.setStyleSheet(_schritt_knopf_stil(erledigt=False))
            k.clicked.connect(lambda _an=False, s=schluessel: self.phase_waehlen(s, manuell=True))
            self._phase_gruppe.addButton(k, nummer - 1)
            self._phase_knoepfe[schluessel] = k
            zeile.addWidget(k, 1)
        # ein QToolButton: FreeCADs Farbschema gibt jedem QPushButton eine Mindestbreite
        hilfe = QtGui.QToolButton()
        hilfe.setText("?")
        hilfe.setToolTip(tr("hilfe.knopf.tooltip"))
        hilfe.clicked.connect(lambda: zeige_hilfe(self, "cockpit"))
        zeile.addWidget(hilfe)
        aufbau.addLayout(zeile)

    def _baue_karte(self, aufbau):
        """Die Karte „Nächster Schritt“: Bild, Überschrift, ein Satz, der Hauptknopf – und
        höchstens ein leiser zweiter Knopf darunter."""
        karte = QtGui.QFrame()
        karte.setObjectName("cpHeroCard")
        karte.setStyleSheet(_hero_karten_stil())
        # Not "Maximum": that caps the card at its height without line breaks, and a narrow window
        # cut the sentence off at the top and bottom.
        karte.setSizePolicy(QtGui.QSizePolicy.Preferred, QtGui.QSizePolicy.Preferred)
        in_karte = QtGui.QVBoxLayout(karte)
        in_karte.setContentsMargins(12, 12, 12, 12)
        in_karte.setSpacing(10)

        oben = QtGui.QHBoxLayout()
        oben.setSpacing(12)
        self.lbl_grafik = QtGui.QLabel()
        self.lbl_grafik.setFixedSize(112, 72)
        self.lbl_grafik.setAlignment(QtCore.Qt.AlignCenter)
        oben.addWidget(self.lbl_grafik, 0, QtCore.Qt.AlignTop)
        text_spalte = QtGui.QVBoxLayout()
        text_spalte.setSpacing(4)
        self.lbl_schritt_titel = QtGui.QLabel()
        self.lbl_schritt_titel.setWordWrap(True)
        schrift = self.lbl_schritt_titel.font()
        schrift.setBold(True)
        schrift.setPointSize(schrift.pointSize() + 1)
        self.lbl_schritt_titel.setFont(schrift)
        text_spalte.addWidget(self.lbl_schritt_titel)
        self.lbl_schritt_text = QtGui.QLabel()
        self.lbl_schritt_text.setWordWrap(True)
        text_spalte.addWidget(self.lbl_schritt_text)
        text_spalte.addStretch()
        oben.addLayout(text_spalte, 1)
        in_karte.addLayout(oben)

        self.knopf_haupt = QtGui.QPushButton()
        self.knopf_haupt.setAutoDefault(False)
        self.knopf_haupt.setMinimumHeight(36)
        # Weiß auf Blau, in jedem Farbschema von FreeCAD gleich gut zu lesen.
        self.knopf_haupt.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: #ffffff; font-weight: bold;"
            " border: none; border-radius: 6px; padding: 6px 14px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
            "QPushButton:pressed { background-color: #1e40af; }"
            "QPushButton:disabled { background-color: #64748b; }"
        )
        self.knopf_haupt.clicked.connect(self._hauptaktion_ausfuehren)
        in_karte.addWidget(self.knopf_haupt)

        self.knopf_neben = QtGui.QPushButton()
        self.knopf_neben.setAutoDefault(False)
        self.knopf_neben.setMinimumHeight(30)
        self.knopf_neben.setStyleSheet(_neben_knopf_stil())
        self.knopf_neben.clicked.connect(self._nebenaktion_ausfuehren)
        self.knopf_neben.hide()
        in_karte.addWidget(self.knopf_neben)
        aufbau.addWidget(karte)

    def _baue_ampel(self, aufbau):
        """Eine Zeile „was fehlt noch“ – mit dem Knopf, der es behebt (Arbeitsregeln, Abschnitt 8:
        der nächste Schritt ist ein Knopf)."""
        self._ampel_zeile = QtGui.QFrame()
        self._ampel_zeile.setObjectName("cpAmpel")
        zeile = QtGui.QHBoxLayout(self._ampel_zeile)
        zeile.setContentsMargins(10, 6, 10, 6)
        zeile.setSpacing(8)
        self.lbl_ampel = QtGui.QLabel()
        self.lbl_ampel.setWordWrap(True)
        zeile.addWidget(self.lbl_ampel, 1)
        self.knopf_ampel_aktion = QtGui.QPushButton()
        self.knopf_ampel_aktion.setAutoDefault(False)
        self.knopf_ampel_aktion.clicked.connect(self._ampel_aktion_ausfuehren)
        self.knopf_ampel_aktion.hide()
        zeile.addWidget(self.knopf_ampel_aktion)
        aufbau.addWidget(self._ampel_zeile)

    def _baue_leer_uebersicht(self, aufbau):
        """Kompakte 4-Schritte-Übersicht, solange noch kein Job angelegt ist – füllt die leere
        Fläche sinnvoll und zeigt sofort den ganzen Ablauf."""
        self._leer_uebersicht = QtGui.QFrame()
        self._leer_uebersicht.setObjectName("cpFlowCard")
        self._leer_uebersicht.setStyleSheet(_uebersicht_karten_stil())
        box = QtGui.QVBoxLayout(self._leer_uebersicht)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(6)
        titel = QtGui.QLabel(tr("cp.ablauf.titel"))
        schrift = titel.font()
        schrift.setBold(True)
        titel.setFont(schrift)
        box.addWidget(titel)
        for nummer, schritt_text in enumerate(
            (
                tr("cp.ablauf.aufspannung"),
                tr("cp.ablauf.bearbeitung"),
                tr("cp.ablauf.pruefen"),
                tr("cp.ablauf.programm"),
            ),
            1,
        ):
            zeile = QtGui.QHBoxLayout()
            zeile.setSpacing(8)
            badge = QtGui.QLabel(str(nummer))
            badge.setFixedSize(20, 20)
            badge.setAlignment(QtCore.Qt.AlignCenter)
            # Die Ziffer auf dem blau getönten Kreis (stand mit 3,2 und 4,0 : 1 darauf).
            akzent = (
                farben.schrift("#93c5fd", 48, ton=(96, 165, 250))
                if farben.dunkel()
                else farben.schrift("#2563eb", 24, ton=(37, 99, 235))
            )
            badge_bg = "rgba(96, 165, 250, 48)" if farben.dunkel() else "rgba(37, 99, 235, 24)"
            badge.setStyleSheet(
                f"background-color: {badge_bg}; color: {akzent};"
                " border-radius: 10px; font-weight: bold;"
            )
            zeile.addWidget(badge, 0, QtCore.Qt.AlignTop)
            text = QtGui.QLabel(schritt_text)
            text.setWordWrap(True)
            text.setStyleSheet(f"color: {farben.GRAU};")
            zeile.addWidget(text, 1)
            box.addLayout(zeile)
        aufbau.addWidget(self._leer_uebersicht)

    def _baue_bearbeitungen(self, aufbau):
        """Die Bearbeitungen des Jobs mit Werkzeug und Zeit, darunter „◀ Zurück / Nächste ▶“ zum
        Durchgehen im Teil."""
        self._bereich_ops = QtGui.QWidget()
        in_ops = QtGui.QVBoxLayout(self._bereich_ops)
        in_ops.setContentsMargins(0, 0, 0, 0)
        in_ops.setSpacing(6)

        kopf_ops = QtGui.QHBoxLayout()
        kopf_ops.setContentsMargins(0, 0, 0, 0)
        kopf_ops.setSpacing(2)
        self._lbl_ops_titel = QtGui.QLabel(f"<b>{tr('cp.schritte.titel')}</b>")
        kopf_ops.addWidget(self._lbl_ops_titel, 1)

        def _mini(zeichen, tooltip, aktion):
            k = QtGui.QToolButton()
            k.setText(zeichen)
            k.setToolTip(tooltip)
            k.setFixedSize(24, 24)
            k.setStyleSheet(_mini_knopf_stil())
            k.clicked.connect(aktion)
            kopf_ops.addWidget(k)
            return k

        self.knopf_op_bearbeiten = _mini(
            "✎",
            tr("vo.bearbeiten"),
            lambda: self.operation_bearbeiten(self.op_tabelle.currentRow(), voll=False),
        )
        self.knopf_op_hoch = _mini(
            "▲", tr("cp.aktion.hoch.tooltip"), lambda: self.operation_verschieben(-1)
        )
        self.knopf_op_runter = _mini(
            "▼", tr("cp.aktion.runter.tooltip"), lambda: self.operation_verschieben(1)
        )
        self.knopf_op_aktiv = _mini(
            "⏸",
            tr("cp.aktion.deaktivieren"),
            lambda: self.operation_aktiv_umschalten(self.op_tabelle.currentRow()),
        )
        self.knopf_op_entfernen = _mini(
            "✕",
            tr("cp.aktion.entfernen"),
            lambda: self.operation_entfernen(self.op_tabelle.currentRow()),
        )
        in_ops.addLayout(kopf_ops)

        self.op_tabelle = QtGui.QTableWidget(0, 3)
        self.op_tabelle.setHorizontalHeaderLabels(
            [tr("cp.spalte.operation"), tr("cp.spalte.werkzeug"), tr("cp.spalte.zeit")]
        )
        self.op_tabelle.setSelectionBehavior(QtGui.QAbstractItemView.SelectRows)
        self.op_tabelle.setSelectionMode(QtGui.QAbstractItemView.SingleSelection)
        self.op_tabelle.setEditTriggers(QtGui.QAbstractItemView.NoEditTriggers)
        self.op_tabelle.setAlternatingRowColors(True)
        self.op_tabelle.setShowGrid(False)
        self.op_tabelle.setTextElideMode(QtCore.Qt.ElideRight)
        self.op_tabelle.setIconSize(QtCore.QSize(12, 12))
        self.op_tabelle.verticalHeader().hide()
        self.op_tabelle.verticalHeader().setDefaultSectionSize(28)
        kopfzeile = self.op_tabelle.horizontalHeader()
        kopfzeile.setMinimumSectionSize(48)
        kopfzeile.setSectionResizeMode(0, QtGui.QHeaderView.Stretch)
        kopfzeile.setSectionResizeMode(1, QtGui.QHeaderView.Stretch)
        kopfzeile.setSectionResizeMode(2, QtGui.QHeaderView.ResizeToContents)
        self.op_tabelle.setItemDelegateForColumn(2, _ZeitBalkenDelegate(self.op_tabelle))
        self.op_tabelle.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.op_tabelle.setMinimumWidth(0)
        self.op_tabelle.cellClicked.connect(lambda zeile, _s: self._op_auswaehlen(zeile))
        self.op_tabelle.itemSelectionChanged.connect(self._erklaerung_aktualisieren)
        self.op_tabelle.cellDoubleClicked.connect(
            lambda zeile, _s: self.operation_bearbeiten(zeile)
        )
        self.op_tabelle.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.op_tabelle.customContextMenuRequested.connect(self._op_kontextmenue)
        in_ops.addWidget(self.op_tabelle, 1)

        # Tasten nur, solange die Tabelle den Fokus hat – die 3D-Ansicht und FreeCADs eigene
        # Kürzel bleiben, wie sie sind.
        for taste, ziel in (
            ("Return", lambda: self.operation_bearbeiten(self.op_tabelle.currentRow())),
            ("Enter", lambda: self.operation_bearbeiten(self.op_tabelle.currentRow())),
            ("Space", lambda: self.operation_aktiv_umschalten(self.op_tabelle.currentRow())),
            ("Alt+Up", lambda: self.operation_verschieben(-1)),
            ("Alt+Down", lambda: self.operation_verschieben(1)),
        ):
            kuerzel = QtGui.QShortcut(QtGui.QKeySequence(taste), self.op_tabelle)
            kuerzel.setContext(QtCore.Qt.WidgetShortcut)
            kuerzel.activated.connect(ziel)

        self.lbl_op_erklaerung = QtGui.QLabel()
        self.lbl_op_erklaerung.setWordWrap(True)
        self.lbl_op_erklaerung.setMinimumWidth(0)
        self.lbl_op_erklaerung.setStyleSheet(_erklaerung_stil())
        in_ops.addWidget(self.lbl_op_erklaerung)

        # In einer eigenen Zeile: neben der Überschrift machte der Haken das Panel 560 Pixel
        # breit – die halbe 3D-Ansicht.
        self.haken_fokus = QtGui.QCheckBox(tr("cp.fokus.titel"))
        self.haken_fokus.setToolTip(tr("cp.fokus.tooltip"))
        self.haken_fokus.setChecked(True)
        self.haken_fokus.toggled.connect(self._fokus_umgeschaltet)
        in_ops.addWidget(self.haken_fokus)

        durchgang = QtGui.QHBoxLayout()
        durchgang.setSpacing(6)
        self.knopf_schritt_zurueck = knopf(
            tr("cp.durchgang.zurueck"),
            tr("cp.durchgang.zurueck.tooltip"),
            lambda: self.schritt_durchgehen(-1),
        )
        self.lbl_schritt_stand = QtGui.QLabel("")
        self.lbl_schritt_stand.setAlignment(QtCore.Qt.AlignCenter)
        self.knopf_schritt_weiter = knopf(
            tr("cp.durchgang.weiter"),
            tr("cp.durchgang.weiter.tooltip"),
            lambda: self.schritt_durchgehen(1),
        )
        durchgang.addWidget(self.knopf_schritt_zurueck)
        durchgang.addWidget(self.lbl_schritt_stand, 1)
        durchgang.addWidget(self.knopf_schritt_weiter)
        in_ops.addLayout(durchgang)
        aufbau.addWidget(self._bereich_ops, 1)

    def _baue_sicht(self, aufbau):
        """Vier Schalter für die 3D-Ansicht: Rohteil · Durchsichtig · Alle Bahnen · Einpassen.
        Sichtbar nur, wenn ein Job vorhanden ist – sonst keine vier grauen Knöpfe."""
        self._sicht_bereich = QtGui.QWidget()
        raster = QtGui.QGridLayout(self._sicht_bereich)
        raster.setContentsMargins(0, 0, 0, 0)
        raster.setSpacing(6)
        self.knopf_rohteil = QtGui.QPushButton(tr("cp.sicht.rohteil"))
        self.knopf_rohteil.setToolTip(tr("cp.sicht.rohteil.tooltip"))
        self.knopf_rohteil.setCheckable(True)
        self.knopf_rohteil.setAutoDefault(False)
        self.knopf_rohteil.clicked.connect(self._rohteil_umschalten)
        self.knopf_durchsichtig = QtGui.QPushButton(tr("cp.sicht.durchsichtig"))
        self.knopf_durchsichtig.setToolTip(tr("cp.sicht.durchsichtig.tooltip"))
        self.knopf_durchsichtig.setCheckable(True)
        self.knopf_durchsichtig.setAutoDefault(False)
        self.knopf_durchsichtig.clicked.connect(self._durchsichtig_umschalten)
        self.knopf_alle_bahnen = knopf(
            tr("cp.sicht.alle_bahnen"), tr("cp.sicht.alle_bahnen.tooltip"), self.alle_bahnen_zeigen
        )
        self.knopf_einpassen = knopf(
            tr("cp.sicht.einpassen"), tr("cp.sicht.einpassen.tooltip"), self.ansicht_einpassen
        )
        raster.addWidget(self.knopf_rohteil, 0, 0)
        raster.addWidget(self.knopf_durchsichtig, 0, 1)
        raster.addWidget(self.knopf_alle_bahnen, 1, 0)
        raster.addWidget(self.knopf_einpassen, 1, 1)
        aufbau.addWidget(self._sicht_bereich)

    def _baue_fuss(self, aufbau):
        """Unten: „Werkstatt …“ und das Menü „Weitere …“ mit den selteneren Befehlen."""
        fuss = QtGui.QHBoxLayout()
        fuss.addWidget(
            knopf(
                tr("befehl.werkstatt.titel"),
                tr("befehl.werkstatt.tooltip"),
                lambda: FreeCADGui.runCommand("CamAddon_Werkstatt"),
            )
        )
        fuss.addStretch()
        self.knopf_weitere = QtGui.QPushButton(tr("cp.weitere"))
        self.knopf_weitere.setAutoDefault(False)
        self.knopf_weitere.setMenu(self._baue_weitere_menue())
        fuss.addWidget(self.knopf_weitere)
        aufbau.addLayout(fuss)

    def _baue_weitere_menue(self):
        menue = QtGui.QMenu(self)
        menue.addAction(
            tr("cp.aktion.vierachs"), lambda: FreeCADGui.runCommand("CamAddon_Vierachs")
        )
        for text, befehl in (
            (tr("cp.aktion.spannmittel"), "CamAddon_Spannmittel"),
            (tr("cp.aktion.neue_aufspannung"), "CamAddon_NeueAufspannungBeta"),
            (tr("cp.aktion.schwenken"), "CamAddon_Schwenken"),
            (None, None),
            (tr("cp.aktion.schnittwerte"), "CamAddon_SchnittwerteJob"),
            # mit der Kühlung je Werkzeug (seit 0.443.1)
            (tr("cp.aktion.bestueckung"), "CamAddon_Bestueckung"),
            (tr("cp.aktion.einrichtblatt"), "CamAddon_Einrichtblatt"),
            (tr("cp.aktion.fertigteil"), "CamAddon_Fertigteil"),
        ):
            if befehl is None:
                menue.addSeparator()
            else:
                menue.addAction(text, lambda b=befehl: self._befehl_mit_job(b))
        menue.addSeparator()
        menue.addAction(tr("cp.aktion.neu_rechnen"), self.job_neu_berechnen)
        return menue

    # --- Zeigen, Verbergen, Beobachten --------------------------------------------------

    def showEvent(self, ereignis):  # noqa: N802 – Name von Qt
        super().showEvent(ereignis)
        self._beobachter_anmelden()
        self.aktualisieren()

    def hideEvent(self, ereignis):  # noqa: N802 – Name von Qt
        self._aufraeumen()
        super().hideEvent(ereignis)

    def closeEvent(self, ereignis):  # noqa: N802 – Name von Qt
        self._aufraeumen()
        super().closeEvent(ereignis)

    def _aufraeumen(self):
        """Die 3D-Ansicht wieder so, wie sie war; nichts beobachten und nichts mehr rechnen,
        solange das Panel nicht zu sehen ist."""
        self._fokus_aufheben()
        self._durchsichtig_aufheben()
        self._beobachter_abmelden()
        self._zeit_offen.clear()

    def _beobachter_anmelden(self):
        if self._beobachter is None:
            self._beobachter = _Beobachter(self._aktualisierung_planen)
            FreeCAD.addDocumentObserver(self._beobachter)

    def _beobachter_abmelden(self):
        self._uhr.stop()
        if self._beobachter is not None:
            FreeCAD.removeDocumentObserver(self._beobachter)
            self._beobachter = None

    def _aktualisierung_planen(self):
        """Viele Änderungen kurz hintereinander (ein Assistent legt zehn Operationen an) füllen
        das Panel einmal, 250 ms nach der letzten."""
        if self.isVisible():
            self._uhr.start()

    # --- Stand lesen und zeigen ---------------------------------------------------------

    def phase_waehlen(self, schluessel, manuell=False):
        """Zeigt den Schritt `schluessel`; `manuell`: Der Benutzer hat ihn gewählt – das Panel
        springt dann nicht mehr von selbst zum empfohlenen."""
        if schluessel not in self._phase_knoepfe:
            return
        self._phase = schluessel
        if manuell:
            self._phase_manuell = True
        self._phase_knoepfe[schluessel].setChecked(True)
        self._karte_aktualisieren()

    def aktueller_job(self):
        """Der gewählte Job – oder None."""
        stelle = self.wahl_job.currentIndex()
        return self._jobs[stelle] if 0 <= stelle < len(self._jobs) else None

    def aktualisieren(self):
        """Liest Jobs und Operationen neu und füllt das Panel."""
        vorher = self.aktueller_job()
        self._jobs = _jobs_sammeln()
        self.wahl_job.blockSignals(True)
        self.wahl_job.clear()
        for job in self._jobs:
            self.wahl_job.addItem(f"{job.Label} ({job.Document.Label})")
        if vorher in self._jobs:
            self.wahl_job.setCurrentIndex(self._jobs.index(vorher))
        elif self._jobs:
            self.wahl_job.setCurrentIndex(0)
        self.wahl_job.blockSignals(False)
        self._job_zeile.setVisible(len(self._jobs) > 1)
        self._ansicht_fuellen()

    def _empfohlene_phase(self, job):
        if job is None:
            return "aufspannung"
        if not self._aktive_mit_bahn:
            return "bearbeitung"
        return "programm" if _programmdatei(job) else "pruefen"

    def _ansicht_fuellen(self):
        job = self.aktueller_job()
        if job is not self._letzter_job:
            self._fokus_aufheben()
            self._durchsichtig_aufheben()
            self._letzter_job = job
        self._ops = operationen_von(job) if job is not None else []
        self._bereich_ops.setVisible(bool(self._ops))
        self._leer_uebersicht.setVisible(job is None)
        self._sicht_bereich.setVisible(job is not None)
        self._fueller.setVisible(not self._ops)
        self._ampel_zeile.setVisible(job is not None)
        self._tabelle_fuellen(job)

        rohteil = getattr(getattr(job, "Stock", None), "ViewObject", None)
        self.knopf_rohteil.setEnabled(rohteil is not None)
        self.knopf_rohteil.setChecked(rohteil is not None and bool(rohteil.Visibility))
        self.knopf_durchsichtig.setEnabled(bool(self._modelle(job)))
        self.knopf_alle_bahnen.setEnabled(bool(self._ops))
        self.knopf_einpassen.setEnabled(FreeCAD.ActiveDocument is not None)

        if not self._phase_manuell:
            self._phase = self._empfohlene_phase(job)
            self._phase_knoepfe[self._phase].setChecked(True)
        self._schritt_haken_setzen(job)
        if job is not None:
            self._ampel_aktualisieren(job)
        self._karte_aktualisieren()
        self._erklaerung_aktualisieren()

    def _tabelle_fuellen(self, job):
        """Eine Zeile je Operation: Name mit Zeichen (● aktiv, ○ pausiert, ⚠ ohne Bahn),
        Werkzeug, Zeit. Zeiten, die noch nicht gerechnet sind, kommen nach (_zeit_naechste)."""
        self.op_tabelle.setRowCount(len(self._ops))
        grau = self.palette().color(QtGui.QPalette.Disabled, QtGui.QPalette.Text)
        dynamik = _dynamik(job) if job is not None else (0.0, 0.0)
        self._zeilen = []
        self._zeit_offen = []
        self._aktive_mit_bahn = 0
        self._leere_ops = 0
        for zeile, op in enumerate(self._ops):
            aktiv = bool(getattr(op, "Active", True))
            saetze = _operation_saetze(op)
            schluessel = self._zeit_schluessel(op, saetze, dynamik)
            self._zeilen.append((op, aktiv, saetze, schluessel))
            if aktiv and saetze:
                self._aktive_mit_bahn += 1
            elif aktiv:
                self._leere_ops += 1
            if saetze and schluessel not in self._zeit_merk:
                self._zeit_offen.append((op, schluessel, dynamik))
            zustand = "pause" if not aktiv else ("aktiv" if saetze else "warnung")
            op_zelle = QtGui.QTableWidgetItem(self._status_symbole[zustand], op.Label)
            op_zelle.setToolTip(op.Label)
            wz_text = _operation_werkzeug(op)
            wz_zelle = QtGui.QTableWidgetItem(wz_text)
            wz_zelle.setToolTip(wz_text)
            zellen = (
                op_zelle,
                wz_zelle,
                QtGui.QTableWidgetItem(""),
            )
            for spalte, zelle in enumerate(zellen):
                if not aktiv:
                    zelle.setForeground(grau)
                    schrift = zelle.font()
                    schrift.setItalic(True)
                    zelle.setFont(schrift)
                elif spalte == 0 and not saetze:
                    zelle.setForeground(QtGui.QColor(farben.GELB))
                self.op_tabelle.setItem(zeile, spalte, zelle)
        self._zeiten_zeigen()
        if self._zeit_offen:
            QtCore.QTimer.singleShot(0, self._zeit_naechste)

    # --- Zeiten -------------------------------------------------------------------------

    @staticmethod
    def _zeit_schluessel(op, saetze, dynamik):
        """Woran das Panel eine schon gerechnete Zeit wiedererkennt: Operation, Größe und Länge
        ihrer Bahn, Vorschub des Controllers, Maschine."""
        from . import einrichtblatt as eb

        tc = getattr(op, "ToolController", None)
        laenge = round(float(op.Path.Length), 3) if saetze else 0.0
        return (op.Document.Name, op.Name, saetze, laenge, eb.vorschub_von(tc), dynamik)

    def _zeit_naechste(self):
        """Rechnet die Zeit der nächsten Operation – eine je Uhrtakt, damit das Fenster bedienbar
        bleibt; eine große Bahn rechnet ein Nebenrechner (wie im Fenster „Angelegt“)."""
        if not self._zeit_offen or not self.isVisible():
            return
        op, schluessel, dynamik = self._zeit_offen.pop(0)
        if schluessel not in self._zeit_merk and schluessel not in self._zeit_ausstehend:
            try:
                if not self._zeit_im_nebenrechner(op, schluessel, dynamik):
                    self._zeit_merken(schluessel, self._zeit_rechnen(op, dynamik))
            except ReferenceError:  # die Operation ist inzwischen gelöscht – ihre Zeile auch
                pass
        if self._zeit_offen:
            QtCore.QTimer.singleShot(0, self._zeit_naechste)
        elif not self._zeit_ausstehend:
            self._zeiten_zeigen()

    @staticmethod
    def _zeit_rechnen(op, dynamik):
        """Die Minuten der Operation wie im Einrichtblatt (einrichtblatt.minuten: F je Satz,
        Eilgang und Beschleunigung der Maschine) – 0, wenn sie sich nicht rechnen lässt."""
        from . import einrichtblatt as eb

        return float(eb.minuten(op, getattr(op, "ToolController", None), dynamik) or 0.0)

    def _zeit_im_nebenrechner(self, op, schluessel, dynamik):
        """Ab gui_bearbeitung_beta.MINUTEN_IM_NEBENRECHNER_AB Befehlen rechnet ein Nebenrechner
        (einrichtblatt.minuten_gcode) – eine Hobelbahn mit 330 000 Befehlen stand sonst 1 s im
        Fenster. False: hier rechnen."""
        from . import einrichtblatt as eb
        from . import gui_bearbeitung_beta as beta
        from . import nebenrechner as nr

        if int(op.Path.Size) < beta.MINUTEN_IM_NEBENRECHNER_AB:
            return False
        try:
            pool = nr.pool()
            if not pool.verfuegbar():
                return False
            auftrag = pool.auftrag(
                "einrichtblatt",
                "minuten_gcode",
                op.Path.toGCode(),
                eb.vorschub_von(getattr(op, "ToolController", None)),
                dynamik,
            )
        except nr.Fehler:
            return False
        self._zeit_ausstehend.add(schluessel)

        def angekommen(a):
            self._zeit_ausstehend.discard(schluessel)
            if CockpitDock.offen is not self:
                return
            if a.fehler is None and not a.abgebrochen:
                self._zeit_merken(schluessel, float(a.ergebnis or 0.0))
            else:
                # Der Nebenrechner hat sie nicht geliefert: hier rechnen (wie das Fenster
                # „Angelegt“) – eine Zeile ohne Zeit hieße sonst „dauert nichts“.
                FreeCAD.Console.PrintWarning(
                    f"CAM-Addon: Zeit von {schluessel[1]} im Nebenrechner nicht gerechnet "
                    f"({a.fehler}) – rechne sie hier.\n"
                )
                try:
                    self._zeit_merken(schluessel, self._zeit_rechnen(op, dynamik))
                except ReferenceError:  # die Operation ist inzwischen gelöscht
                    self._zeit_merken(schluessel, 0.0)
            if not self._zeit_offen and not self._zeit_ausstehend:
                self._zeiten_zeigen()

        auftrag.bei_fertig = angekommen
        return True

    def _zeit_merken(self, schluessel, minuten):
        if len(self._zeit_merk) >= ZEIT_MERKEN:
            self._zeit_merk.clear()
        self._zeit_merk[schluessel] = minuten

    def _zeiten_zeigen(self):
        """Trägt die Zeiten in die Tabelle ein („…“: wird noch gerechnet, „–“: keine Bahn, „?“:
        ließ sich nicht rechnen), die Summe der aktiven Bearbeitungen in die Überschrift."""
        dauern = [self._zeit_merk.get(s) if n else 0.0 for _op, _a, n, s in self._zeilen]
        laengste = max(
            (
                d
                for d, (_op, aktiv, _n, _s) in zip(dauern, self._zeilen, strict=True)
                if aktiv and d
            ),
            default=0.0,
        )
        self._gesamt_min = 0.0
        self._zeit_fehlt = False
        for zeile, (dauer, (_op, aktiv, saetze, _s)) in enumerate(
            zip(dauern, self._zeilen, strict=True)
        ):
            zelle = self.op_tabelle.item(zeile, 2)
            if zelle is None:
                continue
            zelle.setToolTip("")
            zelle.setData(QtCore.Qt.UserRole, None)
            if dauer is None:
                zelle.setText("…")
                self._zeit_fehlt = self._zeit_fehlt or aktiv
            elif not saetze:
                zelle.setText("–")
            elif dauer <= 0:
                # Eine Bahn ist da, ihre Zeit ließ sich aber nicht rechnen: Das steht da – und
                # die Summe ist „mindestens“, statt die Bearbeitung stillschweigend auszulassen.
                zelle.setText("?")
                zelle.setToolTip(tr("cp.zeit.unbekannt"))
                self._zeit_fehlt = self._zeit_fehlt or aktiv
            else:
                if aktiv and laengste > 0:
                    zelle.setData(QtCore.Qt.UserRole, min(1.0, dauer / laengste))
                zelle.setText(_minuten_text(dauer))
                if aktiv:
                    self._gesamt_min += dauer
        self.op_tabelle.resizeColumnToContents(2)
        titel = f"<b>{tr('cp.schritte.titel')}</b>"
        if self._gesamt_min > 0:
            titel += f" · {self._zeit_summe_text()}"
        self._lbl_ops_titel.setText(titel)
        if self._phase == "pruefen":
            self._karte_aktualisieren()

    def _zeit_summe_text(self):
        """Die Summe der aktiven Bearbeitungen – mit „≥“, solange eine Zeit noch aussteht oder
        wenn sich eine nicht rechnen ließ."""
        return ("≥ " if self._zeit_fehlt else "") + _minuten_text(self._gesamt_min)

    # --- Schrittleiste, Karte, Ampel ----------------------------------------------------

    def _schritt_haken_setzen(self, job):
        """„✓“ vor jedem Schritt, der erledigt ist: Job da, Bahnen da, Programm geschrieben."""
        geschrieben = bool(_programmdatei(job))
        fertig = {
            "aufspannung": job is not None,
            "bearbeitung": self._aktive_mit_bahn > 0,
            "pruefen": geschrieben,
            "programm": geschrieben,
        }
        for nummer, (schluessel, text) in enumerate(PHASEN, 1):
            ist_fertig = fertig[schluessel]
            vorn = "✓ " if ist_fertig else f"{nummer}. "
            knopf_ = self._phase_knoepfe[schluessel]
            knopf_.setText(f"{vorn}{text()}")
            knopf_.setStyleSheet(_schritt_knopf_stil(erledigt=ist_fertig))

    def _karte_setzen(self, bild, titel, text, knopf_text, aktion, neben=None):
        """Füllt die Karte; `neben`: (Text, Aktion) des leisen zweiten Knopfs."""
        self.lbl_grafik.setPixmap(_svg_bild(bild))
        self.lbl_schritt_titel.setText(titel)
        self.lbl_schritt_text.setText(text)
        self.knopf_haupt.setText(knopf_text.replace("&", "&&"))  # „&“ wäre sonst ein Kürzel
        self._hauptaktion = aktion
        self._nebenaktion = neben[1] if neben else None
        self.knopf_neben.setVisible(bool(neben))
        if neben:
            self.knopf_neben.setText(neben[0])

    def _karte_aktualisieren(self):
        job = self.aktueller_job()
        programm = (tr("cp.aktion.programm"), lambda: self._befehl_mit_job(BEFEHL_PROGRAMM))
        if job is None and self._phase == "aufspannung":
            teil = _hat_bauteil()
            if teil is None:
                self._karte_setzen(
                    _SVG_TEIL,
                    tr("cp.guide.kein_teil.titel"),
                    tr("cp.guide.kein_teil.text"),
                    tr("cp.guide.kein_teil.knopf"),
                    lambda: FreeCADGui.runCommand("CamAddon_BeispieleLaden"),
                )
            else:
                self._karte_setzen(
                    _SVG_AUFSPANNUNG,
                    tr("cp.guide.start.titel"),
                    tr("cp.guide.start.text", teil=teil.Label),
                    tr("cp.guide.start.knopf"),
                    lambda t=teil: self._bearbeitung_mit_teil(t),
                    (tr("cp.aktion.vierachs"), lambda: FreeCADGui.runCommand("CamAddon_Vierachs")),
                )
        elif job is None:
            # Ein späterer Schritt von Hand gewählt, aber noch kein Job: sagen, was zuerst kommt,
            # und hinführen.
            self._karte_setzen(
                _SVG_AUFSPANNUNG,
                tr("cp.guide.start.titel"),
                tr("cp.kein_job"),
                tr("cp.guide.start.knopf"),
                lambda: FreeCADGui.runCommand("CamAddon_Bearbeitung"),
            )
        elif self._phase == "aufspannung":
            self._karte_setzen(
                _SVG_AUFSPANNUNG,
                tr("cp.guide.aufspannung.titel"),
                tr("cp.guide.aufspannung.text"),
                tr("cp.guide.aufspannung.knopf"),
                lambda: self._befehl_mit_job("CamAddon_Bearbeitung"),
                (tr("cp.aktion.spannmittel"), lambda: self._befehl_mit_job("CamAddon_Spannmittel")),
            )
        elif self._phase == "bearbeitung":
            befehl = "CamAddon_WeiterBearbeitenBeta" if self._ops else "CamAddon_Bearbeitung"
            self._karte_setzen(
                _SVG_BEARBEITUNG,
                tr("cp.guide.bearbeitung.titel"),
                tr("cp.guide.bearbeitung.text"),
                tr("cp.guide.bearbeitung.knopf"),
                lambda b=befehl: self._befehl_mit_job(b),
            )
        elif self._phase == "pruefen":
            self._karte_setzen(
                _SVG_PRUEFEN,
                tr("cp.guide.pruefen.titel"),
                (
                    tr("cp.guide.pruefen.text.eins", n=1, zeit=self._zeit_summe_text())
                    if self._aktive_mit_bahn == 1
                    else tr(
                        "cp.guide.pruefen.text",
                        n=self._aktive_mit_bahn,
                        zeit=self._zeit_summe_text(),
                    )
                ),
                tr("cp.guide.pruefen.knopf"),
                lambda: self._befehl_mit_job("CamAddon_AufMaschinePruefen"),
                programm,
            )
        elif _programmdatei(job):
            self._karte_setzen(
                _SVG_PROGRAMM,
                tr("cp.guide.fertig.titel"),
                tr("cp.guide.fertig.text", datei=os.path.basename(_programmdatei(job))),
                tr("pp.ordner"),
                self.nc_ordner_oeffnen,
                programm,
            )
        else:
            self._karte_setzen(
                _SVG_PROGRAMM,
                tr("cp.guide.programm.titel"),
                tr("cp.guide.programm.text", steuerung=_steuerung_text(job)),
                tr("cp.guide.programm.knopf"),
                programm[1],
            )

    def _hauptaktion_ausfuehren(self):
        if self._hauptaktion is not None:
            self._hauptaktion()

    def _nebenaktion_ausfuehren(self):
        if self._nebenaktion is not None:
            self._nebenaktion()

    def _ampel_aktion_ausfuehren(self):
        if self._ampel_aktion is not None:
            self._ampel_aktion()

    def _bearbeitung_mit_teil(self, teil):
        """„Bearbeitung“ für das Teil – ist nichts gewählt, wählt das Panel es vorher."""
        if not FreeCADGui.Selection.getSelection():
            FreeCADGui.Selection.addSelection(teil)
        FreeCADGui.runCommand("CamAddon_Bearbeitung")

    def _ampel_aktualisieren(self, job):
        """Gelb mit Knopf, wenn etwas fehlt (Maschine, Bearbeitungen, Bahnen) – sonst grün."""
        from . import magazin as mg

        ohne_maschine = not mg.maschine_von(job)
        warnungen = []
        if ohne_maschine:
            warnungen.append(tr("cp.ampel.keine_maschine"))
        if not self._ops:
            warnungen.append(tr("cp.ampel.keine_ops"))
        elif self._leere_ops:
            warnungen.append(
                tr("cp.ampel.leere_ops.eins", n=1)
                if self._leere_ops == 1
                else tr("cp.ampel.leere_ops", n=self._leere_ops)
            )
        meldung = self._teil_meldung(job)
        if meldung is not None:
            warnungen.insert(0, meldung.text)
        self._ampel_aktion = None
        if not warnungen:
            self._ampel_zeile.setStyleSheet(_ampel_stil(bereit=True))
            self.lbl_ampel.setStyleSheet(f"color: {farben.GRUEN}; font-weight: bold;")
            self.lbl_ampel.setText("✓ " + tr("cp.ampel.bereit"))
        else:
            self._ampel_zeile.setStyleSheet(_ampel_stil(bereit=False))
            self.lbl_ampel.setStyleSheet(f"color: {farben.GELB}; font-weight: bold;")
            self.lbl_ampel.setText("⚠ " + " · ".join(warnungen))
            if meldung is not None:
                self.knopf_ampel_aktion.setText(meldung.button)
                self._ampel_aktion = lambda: self._meldung_beheben(meldung)
            elif ohne_maschine:
                self.knopf_ampel_aktion.setText(tr("cp.ampel.maschine_waehlen"))
                self._ampel_aktion = lambda: self._werkstatt_oeffnen("maschinen")
            elif self._leere_ops:
                self.knopf_ampel_aktion.setText(tr("cp.aktion.neu_rechnen"))
                self._ampel_aktion = self.job_neu_berechnen
        self.knopf_ampel_aktion.setVisible(self._ampel_aktion is not None)

    @staticmethod
    def _teil_meldung(job):
        """Die erste Meldung über Bearbeitungen, die nicht mehr zum Teil oder Rohteil passen
        (gui_meldungen) – None, wenn alles passt."""
        from . import gui_meldungen

        try:
            meldungen = gui_meldungen.part_messages(job)
        except Exception as fehler:  # noqa: BLE001 – die Ampel darf daran nicht scheitern
            FreeCAD.Console.PrintWarning(f"CAM-Addon: {fehler}\n")
            return None
        return next((m for m in meldungen if not m.quiet), None)

    def _meldung_beheben(self, meldung):
        meldung.action()
        self._ansicht_fuellen()

    def _erklaerung_aktualisieren(self, zeile=None):
        """Ein Satz zur gewählten Zeile und „Schritt 2 von 5“ zwischen den Pfeilknöpfen."""
        if zeile is None:
            zeile = self.op_tabelle.currentRow()
        anzahl = len(self._ops)
        gewaehlt = 0 <= zeile < anzahl
        if not gewaehlt:
            self.lbl_op_erklaerung.setText(tr("cp.op.hinweis") if anzahl else "")
        else:
            op = self._ops[zeile]
            if not bool(getattr(op, "Active", True)):
                text = tr("cp.op.pausiert", name=op.Label)
            elif not _operation_saetze(op):
                text = tr("cp.op.ohne_bahn", name=op.Label)
            else:
                werkzeug = _operation_werkzeug(op)
                if werkzeug == "–":
                    werkzeug = tr("cp.op.ohne_werkzeug")
                flaechen = len(_operation_flaechen(op))
                if flaechen:
                    werte = {"name": op.Label, "flaechen": flaechen, "werkzeug": werkzeug}
                    text = (
                        tr("cp.op.erklaerung_flaechen.eins", **werte)
                        if flaechen == 1
                        else tr("cp.op.erklaerung_flaechen", **werte)
                    )
                else:
                    text = tr("cp.op.erklaerung", name=op.Label, werkzeug=werkzeug)
            self.lbl_op_erklaerung.setText(text)
        if gewaehlt:
            self.lbl_schritt_stand.setText(tr("cp.durchgang.stand", nr=zeile + 1, gesamt=anzahl))
        else:
            self.lbl_schritt_stand.setText(
                tr("cp.durchgang.bereit", gesamt=anzahl) if anzahl else ""
            )
        self.knopf_schritt_zurueck.setEnabled(anzahl > 1 and zeile > 0)
        self.knopf_schritt_weiter.setEnabled(anzahl > 0 and zeile < anzahl - 1)
        self.knopf_op_bearbeiten.setEnabled(gewaehlt)
        self.knopf_op_hoch.setEnabled(gewaehlt and zeile > 0)
        self.knopf_op_runter.setEnabled(gewaehlt and zeile < anzahl - 1)
        self.knopf_op_entfernen.setEnabled(gewaehlt)
        hat_aktiv = gewaehlt and hasattr(self._ops[zeile], "Active")
        self.knopf_op_aktiv.setEnabled(hat_aktiv)
        if hat_aktiv and not bool(self._ops[zeile].Active):
            self.knopf_op_aktiv.setText("▶")
            self.knopf_op_aktiv.setToolTip(tr("cp.aktion.aktivieren"))
        else:
            self.knopf_op_aktiv.setText("⏸")
            self.knopf_op_aktiv.setToolTip(tr("cp.aktion.deaktivieren"))

    def schritt_durchgehen(self, richtung):
        """Springt zur vorigen (-1) oder nächsten (+1) Bearbeitung und zeigt sie im Teil."""
        if not self._ops:
            return
        aktuell = self.op_tabelle.currentRow()
        if aktuell < 0:
            ziel = 0 if richtung > 0 else len(self._ops) - 1
        else:
            ziel = max(0, min(len(self._ops) - 1, aktuell + richtung))
        if not self.haken_fokus.isChecked():
            self.haken_fokus.blockSignals(True)
            self.haken_fokus.setChecked(True)
            self.haken_fokus.blockSignals(False)
        self.op_tabelle.selectRow(ziel)
        self._op_auswaehlen(ziel)
        op = self._ops[ziel]
        if _operation_saetze(op) or _operation_flaechen(op):
            FreeCADGui.SendMsgToActiveView("ViewSelection")

    # --- 3D-Ansicht: nur eine Bahn, Rohteil, durchsichtig -------------------------------

    def _fokus_umgeschaltet(self, an):
        if not an:
            self._fokus_aufheben()
        elif 0 <= self.op_tabelle.currentRow() < len(self._ops):
            self._fokus_anwenden(self.op_tabelle.currentRow())

    def _fokus_anwenden(self, zeile):
        """Wählt die Operation und ihre Flächen in der 3D-Ansicht; mit dem Haken „Nur gewählte
        Bahn“ sind die Bahnen der anderen so lange ausgeblendet."""
        if not 0 <= zeile < len(self._ops):
            return
        ziel = self._ops[zeile]
        if self.haken_fokus.isChecked():
            for op in self._ops:
                ansicht = getattr(op, "ViewObject", None)
                if ansicht is None:
                    continue
                self._ursprung_sicht.setdefault(op.Name, bool(ansicht.Visibility))
                ansicht.Visibility = op is ziel
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(ziel)
        for obj, name in _operation_flaechen(ziel):
            try:
                FreeCADGui.Selection.addSelection(obj, name)
            except Exception as fehler:  # noqa: BLE001 – eine Fläche, die es nicht mehr gibt
                FreeCAD.Console.PrintWarning(
                    f"CAM-Addon: {ziel.Label}: {obj.Label}.{name} lässt sich nicht zeigen: {fehler}\n"
                )

    def _fokus_aufheben(self):
        """Blendet die Bahnen wieder ein, die vor „Nur gewählte Bahn“ zu sehen waren."""
        for op in self._ops:
            try:
                if op.Name in self._ursprung_sicht and op.ViewObject is not None:
                    op.ViewObject.Visibility = self._ursprung_sicht[op.Name]
            except (ReferenceError, RuntimeError):  # gelöscht oder ihr Dokument ist zu
                continue
        self._ursprung_sicht.clear()

    def _rohteil_umschalten(self, sichtbar):
        """Zeigt oder verbirgt das Rohteil. Ein undurchsichtiges wird beim Einblenden
        durchscheinend – sonst verdeckt es das Teil."""
        job = self.aktueller_job()
        ansicht = getattr(getattr(job, "Stock", None), "ViewObject", None)
        if ansicht is None:
            return
        ansicht.Visibility = bool(sichtbar)
        if sichtbar and hasattr(ansicht, "Transparency") and ansicht.Transparency == 0:
            ansicht.Transparency = 75

    @staticmethod
    def _modelle(job):
        """Die Teile des Jobs (seine Klone unter „Model“)."""
        return list(job.Model.Group) if job is not None and hasattr(job, "Model") else []

    def _durchsichtig_umschalten(self, an):
        """Macht das Teil durchscheinend, damit Bohrungen und tiefe Taschen mit ihren Bahnen zu
        sehen sind; aus: wie vorher."""
        self._durchsichtig_aufheben()
        if not an:
            return
        for obj in self._modelle(self.aktueller_job()):
            ansicht = getattr(obj, "ViewObject", None)
            if ansicht is not None and hasattr(ansicht, "Transparency"):
                self._ursprung_transparenz.append((obj, int(ansicht.Transparency)))
                ansicht.Transparency = 65
        self.knopf_durchsichtig.setChecked(True)

    def _durchsichtig_aufheben(self):
        for obj, vorher in self._ursprung_transparenz:
            try:
                obj.ViewObject.Transparency = vorher
            except (ReferenceError, RuntimeError, AttributeError):  # gelöscht oder Dokument zu
                continue
        self._ursprung_transparenz.clear()
        self.knopf_durchsichtig.setChecked(False)

    def alle_bahnen_zeigen(self):
        """Nimmt den Haken „Nur gewählte Bahn“ heraus und zeigt die Bahnen aller aktiven
        Bearbeitungen."""
        self.haken_fokus.blockSignals(True)
        self.haken_fokus.setChecked(False)
        self.haken_fokus.blockSignals(False)
        self._ursprung_sicht.clear()
        for op in self._ops:
            if getattr(op, "ViewObject", None) is not None:
                op.ViewObject.Visibility = bool(getattr(op, "Active", True))

    def ansicht_einpassen(self):
        """Das Ganze ins Bild."""
        FreeCADGui.SendMsgToActiveView("ViewFit")

    # --- Aktionen -----------------------------------------------------------------------

    def nc_ordner_oeffnen(self):
        """Öffnet den Ordner des zuletzt geschriebenen Programms im Dateimanager."""
        datei = _programmdatei(self.aktueller_job())
        if datei:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(os.path.dirname(datei)))

    def _werkstatt_oeffnen(self, bereich, werkzeug_nummer=None):
        from . import gui_werkstatt

        gui_werkstatt.oeffnen(bereich, werkzeug_nummer=werkzeug_nummer)

    def _befehl_mit_job(self, befehl):
        """Ruft einen Befehl des Addons für den gewählten Job – der Befehl liest ihn aus der
        Auswahl wie bei einem Klick in der Werkzeugleiste."""
        job = self.aktueller_job()
        if job is not None:
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(job)
        FreeCADGui.runCommand(befehl)

    def _op_auswaehlen(self, zeile):
        if 0 <= zeile < len(self._ops):
            self._fokus_anwenden(zeile)
            self._erklaerung_aktualisieren(zeile)

    def _in_transaktion(self, dokument, name, aenderung):
        """Führt `aenderung()` in EINER Transaktion aus und rechnet neu – ein Klick, ein Schritt
        Rückgängig; im Fehlerfall bleibt das Dokument, wie es war."""
        dokument.openTransaction(name)
        try:
            aenderung()
            dokument.recompute()
        except Exception:
            dokument.abortTransaction()
            raise
        dokument.commitTransaction()
        self._ansicht_fuellen()

    def operation_verschieben(self, richtung):
        """Tauscht die gewählte Bearbeitung mit der davor (-1) oder danach (+1)."""
        job = self.aktueller_job()
        zeile = self.op_tabelle.currentRow()
        ziel = zeile + richtung
        if job is None or not 0 <= zeile < len(self._ops) or not 0 <= ziel < len(self._ops):
            return

        def tauschen():
            verschiebe_neben(job, self._ops[zeile], self._ops[ziel], dahinter=richtung > 0)

        self._in_transaktion(job.Document, tr("cp.aktion.reihenfolge"), tauschen)
        self.op_tabelle.selectRow(ziel)

    def operation_bearbeiten(self, zeile, voll=True):
        """Öffnet die Bearbeitung zum Ändern: im Assistenten (`voll`) oder so, wie der Doppelklick
        im Baum sie öffnet (mit der Beta: das kompakte Panel)."""
        if not 0 <= zeile < len(self._ops):
            return
        from . import gui_vierachs_operation as gvo

        gvo.bearbeiten(self._ops[zeile], voll=voll)

    def operation_aktiv_umschalten(self, zeile):
        """Pausiert die Bearbeitung oder nimmt sie wieder dazu (FreeCADs „Active“)."""
        if not 0 <= zeile < len(self._ops) or not hasattr(self._ops[zeile], "Active"):
            return
        op = self._ops[zeile]

        def umschalten():
            op.Active = not bool(op.Active)

        self._in_transaktion(
            op.Document, tr("cp.aktion.aktiv_umschalten", name=op.Label), umschalten
        )

    def job_neu_berechnen(self):
        """Rechnet den Job neu – die Bearbeitungen ohne Bahn auf jeden Fall. Ohne eigene
        Transaktion, wie FreeCADs „Neu berechnen“: Es ändert keine Eingabe."""
        job = self.aktueller_job()
        if job is None:
            return
        for op in self._ops:
            if bool(getattr(op, "Active", True)) and not _operation_saetze(op):
                op.touch()
        job.Document.recompute()
        self._ansicht_fuellen()

    def operation_entfernen(self, zeile):
        """Löscht die Bearbeitung aus dem Job (Strg+Z holt sie zurück)."""
        if not 0 <= zeile < len(self._ops):
            return
        op = self._ops[zeile]
        dokument = op.Document
        self._in_transaktion(
            dokument,
            tr("cp.aktion.entfernen_tx", name=op.Label),
            lambda: dokument.removeObject(op.Name),
        )

    def _op_kontextmenue(self, ort):
        zeile = self.op_tabelle.rowAt(ort.y())
        if not 0 <= zeile < len(self._ops):
            return
        op = self._ops[zeile]
        menue = QtGui.QMenu(self.op_tabelle)
        menue.addAction(
            tr("op_panel.assistent"), lambda: self.operation_bearbeiten(zeile, voll=True)
        )
        menue.addAction(tr("vo.bearbeiten"), lambda: self.operation_bearbeiten(zeile, voll=False))
        nummer = getattr(getattr(op, "ToolController", None), "ToolNumber", None)
        if nummer is not None:
            menue.addAction(
                tr("cp.aktion.werkzeug_werkstatt"),
                lambda: self._werkstatt_oeffnen("werkzeuge", werkzeug_nummer=int(nummer)),
            )
        menue.addSeparator()
        menue.addAction(
            tr("cp.aktion.hoch.tooltip"),
            lambda: (self.op_tabelle.selectRow(zeile), self.operation_verschieben(-1)),
        )
        menue.addAction(
            tr("cp.aktion.runter.tooltip"),
            lambda: (self.op_tabelle.selectRow(zeile), self.operation_verschieben(1)),
        )
        if hasattr(op, "Active"):
            menue.addSeparator()
            text = tr("cp.aktion.deaktivieren") if op.Active else tr("cp.aktion.aktivieren")
            menue.addAction(text, lambda: self.operation_aktiv_umschalten(zeile))
        menue.addSeparator()
        menue.addAction(tr("cp.aktion.entfernen"), lambda: self.operation_entfernen(zeile))
        menue.exec_(self.op_tabelle.viewport().mapToGlobal(ort))


def oeffnen():
    """Zeigt den CAM-Begleiter (rechts angedockt) oder holt ihn nach vorn; gibt ihn zurück."""
    hauptfenster = FreeCADGui.getMainWindow()
    dock = hauptfenster.findChild(QtGui.QDockWidget, DOCK_NAME)
    if dock is None:
        dock = CockpitDock(hauptfenster)
        hauptfenster.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
    dock.show()
    dock.raise_()
    dock.aktualisieren()
    return dock


def schliessen():
    """Nimmt den CAM-Begleiter ganz weg (die Beta wurde abgeschaltet, oder die Sprache hat
    gewechselt und er soll sich neu beschriften) – die 3D-Ansicht bleibt, wie sie vorher war."""
    dock = CockpitDock.offen
    CockpitDock.offen = None
    if dock is None:
        return
    dock.hide()
    dock.setObjectName("")  # oeffnen() findet ihn nicht mehr, bis Qt ihn gelöscht hat
    dock.deleteLater()


class BefehlCockpit:
    """Der Befehl „CAM-Begleiter“ (Beta): blendet das Seitenpanel ein oder aus."""

    def GetResources(self):  # noqa: N802 – Name von FreeCAD
        return {
            "Pixmap": symbol("camaddon.svg"),
            "MenuText": tr("befehl.cockpit.titel"),
            "ToolTip": tr("befehl.cockpit.tooltip"),
        }

    def IsActive(self):  # noqa: N802 – Name von FreeCAD
        return True

    def Activated(self):  # noqa: N802 – Name von FreeCAD
        dock = CockpitDock.offen
        if dock is not None and dock.isVisible():
            dock.hide()
        else:
            oeffnen()
