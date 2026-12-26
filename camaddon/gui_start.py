# SPDX-License-Identifier: LGPL-2.1-or-later
"""Anmeldung des Addons in der FreeCAD-Oberfläche; InitGui.py ruft `starten()` auf.

Das Addon hat keinen eigenen Arbeitsbereich: Die Maschine wird in einer
Assembly gebaut und in CAM benutzt, also hängen eine Werkzeugleiste und ein
Menü an genau diesen beiden Arbeitsbereichen – über die öffentliche
Python-Schnittstelle der Arbeitsbereiche, nichts an FreeCAD wird überschrieben.
"""

import contextlib
import html

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import (
    VERSION,
    aufraeumen,
    farben,
    gui_aktualisierung,
    gui_bearbeitung,
    gui_beispiele,
    gui_bestueckung,
    gui_cockpit,
    gui_einrichtblatt,
    gui_fertigteil,
    gui_halter,
    gui_hilfe,
    gui_job_schnittwerte,
    gui_maschine,
    gui_maschinen,
    gui_materialstand,
    gui_neue_maschine,
    gui_programm,
    gui_rechnen_pruefen,
    gui_reichweite,
    gui_schwenken,
    gui_simultan_planung,
    gui_spannmittel,
    gui_sprachwahl,
    gui_verfahren,
    gui_vierachs,
    gui_werkstatt,
    gui_werkzeuge,
    job_zero,
    klone_speichern,
    shape_caches,
    sprache,
    stl_anzeige,
    symbol,
    work_folder,
)
from .sprache import tr

# Arbeitsbereiche, an die die Werkzeugleiste angehängt wird.
ZIEL_ARBEITSBEREICHE = ("AssemblyWorkbench", "CAMWorkbench")

# Werkzeugleiste und Menü heißen in jeder Sprache gleich: An ihrem Namen erkennt
# _werkzeugleiste_anhaengen(), dass sie schon hängen – auch nach einer Sprachwahl.
WERKZEUGLEISTE_NAME = "CAM-Addon"
MENUE_NAME = "CAM-Addon"

# Die Arbeitsbefehle – in der Werkzeugleiste, in Anzeigereihenfolge: erst der tägliche Weg
# (bearbeiten, prüfen, Programm), dann das Einrichten (Werkzeuge, Maschine), mit Trennstrichen
# (Manuel, 2026-11-11, Frage 3: „ja“ – vorher stand „Bearbeitung“ an elfter Stelle).
WERKZEUGLEISTE = [
    "CamAddon_Bearbeitung",
    "CamAddon_Vierachs",
    "CamAddon_Schwenken",
    "CamAddon_SimultanPlanen",
    "CamAddon_WeiterBearbeitenBeta",
    "CamAddon_NeueAufspannungBeta",
    "Separator",
    "CamAddon_AufMaschinePruefen",
    "CamAddon_ProgrammSchreiben",
    "Separator",
    "CamAddon_Werkzeugverwaltung",
    "CamAddon_Halter",
    "CamAddon_Spannmittel",
    "CamAddon_SchnittwerteJob",
    "CamAddon_Bestueckung",
    "Separator",
    "CamAddon_NeueMaschine",
    "CamAddon_MaschineBearbeiten",
    "CamAddon_MaschineVerfahren",
]
# Das Menü: oben „So geht’s“ (D-54), dann alle Befehle mit Text – auch „Nach Updates
# suchen“ und „Über“, die in der Werkzeugleiste nur Platz kosteten (Durchsicht W-004, D-13).
MENUE = [
    "CamAddon_SoGehts",
    "Separator",
    "CamAddon_Maschinen",
    "CamAddon_NeueMaschine",
    "CamAddon_MaschineBearbeiten",
    "CamAddon_MaschineVerfahren",
    "Separator",
    "CamAddon_Werkzeugverwaltung",
    "CamAddon_Halter",
    "CamAddon_Spannmittel",
    "CamAddon_SchnittwerteJob",
    "CamAddon_Bestueckung",
    "CamAddon_AufMaschinePruefen",
    "CamAddon_Vierachs",
    "CamAddon_Bearbeitung",
    "CamAddon_WeiterBearbeitenBeta",
    "CamAddon_NeueAufspannungBeta",
    "CamAddon_Schwenken",
    "CamAddon_SimultanPlanen",
    "CamAddon_ProgrammSchreiben",
    "CamAddon_Einrichtblatt",
    "CamAddon_Fertigteil",
    "Separator",
    "CamAddon_BeispieleLaden",
    "CamAddon_RechnenPruefen",
    "CamAddon_UpdateSuchen",
    "CamAddon_Ueber",
]


def starten():
    """Meldet Befehle, Werkzeugleiste und Einstellungsseite an, fragt beim ersten
    Start nach der Sprache und sucht nach Updates, falls das eingeschaltet ist."""
    BEFEHLE.update(
        {
            "CamAddon_SoGehts": gui_hilfe.BefehlSoGehts(),
            "CamAddon_Maschinen": gui_maschinen.BefehlMaschinen(),
            "CamAddon_NeueMaschine": gui_neue_maschine.BefehlNeueMaschine(),
            "CamAddon_MaschineBearbeiten": gui_maschine.BefehlMaschineBearbeiten(),
            "CamAddon_MaschineVerfahren": gui_verfahren.BefehlMaschineVerfahren(),
            "CamAddon_Werkzeugverwaltung": gui_werkzeuge.BefehlWerkzeugverwaltung(),
            "CamAddon_Halter": gui_halter.BefehlHalter(),
            "CamAddon_Spannmittel": gui_spannmittel.BefehlSpannmittel(),
            "CamAddon_SchnittwerteJob": gui_job_schnittwerte.BefehlSchnittwerteJob(),
            "CamAddon_Bestueckung": gui_bestueckung.BefehlBestueckung(),
            "CamAddon_AufMaschinePruefen": gui_reichweite.BefehlAufMaschinePruefen(),
            "CamAddon_Vierachs": gui_vierachs.BefehlVierachs(),
            "CamAddon_Bearbeitung": gui_bearbeitung.BefehlBearbeitung(),
            "CamAddon_Schwenken": gui_schwenken.BefehlSchwenken(),
            "CamAddon_SimultanPlanen": gui_simultan_planung.BefehlSimultanPlanen(),
            "CamAddon_ProgrammSchreiben": gui_programm.BefehlProgrammSchreiben(),
            "CamAddon_Einrichtblatt": gui_einrichtblatt.BefehlEinrichtblatt(),
            "CamAddon_Fertigteil": gui_fertigteil.BefehlFertigteil(),
            "CamAddon_Ueber": BefehlUeber(),
            "CamAddon_UpdateSuchen": gui_aktualisierung.BefehlUpdateSuchen(),
            "CamAddon_BeispieleLaden": gui_beispiele.BefehlBeispieleLaden(),
            "CamAddon_RechnenPruefen": gui_rechnen_pruefen.BefehlRechnenPruefen(),
        }
    )
    from . import gui_bearbeitung_beta

    # Die Beta (Manuel, 2026-10-30: „dass wir erstmal das Alte behalten …, und wir noch einen
    # Beta-Bereich reinmachen“): angemeldet immer, in Leiste und Menü nur, wenn eingeschaltet.
    BEFEHLE.update({name: klasse() for name, klasse in gui_bearbeitung_beta.BEFEHLE.items()})
    # Beta: in keiner gewohnten Leiste und keinem gewohnten Menü – nur mit dem Haken
    # „Beta-Funktionen zeigen“ in der Leiste „CAM-Addon Beta“ (gui_bearbeitung_beta.WERKZEUGLEISTE).
    BEFEHLE["CamAddon_Cockpit"] = gui_cockpit.BefehlCockpit()
    BEFEHLE["CamAddon_Werkstatt"] = gui_werkstatt.BefehlWerkstatt()
    for name, befehl in BEFEHLE.items():
        FreeCADGui.addCommand(name, befehl)
    _TEXTE["gelesen_in"] = sprache.aktuelle_sprache()
    gui_sprachwahl.NACH_SPRACHWAHL.append(befehle_beschriften)
    FreeCADGui.getMainWindow().workbenchActivated.connect(_werkzeugleiste_anhaengen)
    gui_sprachwahl.einstellungsseite_anmelden()
    gui_maschinen.beobachten()  # gespeicherte Maschinen kommen in die Liste (W-011)
    gui_materialstand.beobachten()  # Operationen mit Materialstand rechnen nach (W-012)
    aufraeumen.beobachten()  # verwaiste Klone nach einem Rückgängig (B-016)
    job_zero.observe()  # ein verschobener Job-Nullpunkt: Teil und Rohteil ziehen nach
    shape_caches.observe()  # the last document closed: nothing keeps its shapes any longer
    klone_speichern.beobachten()  # schwere Modellklone ohne ihre Form speichern (W-017)
    stl_anzeige.beobachten()  # ein Teil aus einem STL als Netz (W-017)
    gui_sprachwahl.beim_ersten_start_fragen()
    gui_aktualisierung.beim_start()
    work_folder.sweep_in_background()  # document copies that a crashed FreeCAD left behind
    _werkzeugkiste_vorbereiten()
    from . import gui_kataloge

    gui_kataloge.beim_start()  # „Kataloge der Hersteller laden?“
    FreeCAD.Console.PrintLog("CAM-Addon geladen\n")


def _werkzeugkiste_vorbereiten():
    """Sorgt 20 s nach dem Start dafür, dass der Zwischenspeicher der mitgelieferten Werkzeugkiste
    (140 000 Größen) passt – nach einem Update prüft sie ein Nebenrechner
    (werkzeugkiste_datei.im_hintergrund_vorbereiten). Geladen wird sie erst, wenn jemand sie
    braucht (über 400 MB); wer die Werkzeugkiste öffnet, wartet dann 0,3 s statt 6 s."""
    from PySide import QtCore

    from . import werkzeugkiste_datei as wd

    def bereitstellen():
        try:
            wd.im_hintergrund_vorbereiten(laden=False)
        except Exception as fehler:  # noqa: BLE001 – dann eben beim Öffnen
            FreeCAD.Console.PrintLog(f"CAM-Addon: Werkzeugkiste nicht vorbereitet: {fehler}\n")

    QtCore.QTimer.singleShot(20000, bereitstellen)


class UeberDialog(QtGui.QDialog):
    """Übersichtliches „Über“-Fenster mit Symbol, Versionsplakette, Leistungsüberblick und
    Live-Status des Rust-Rechenkerns."""

    def __init__(self, eltern=None):
        super().__init__(eltern)
        from . import kern
        from .gui_teile import karte_stil, knopf, neuer_look, primaer_knopf_stil, verweis

        self.setWindowTitle(tr("befehl.ueber.titel"))
        self.setMinimumWidth(520)

        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setContentsMargins(16, 16, 16, 14)
        aufbau.setSpacing(12)

        # Kopf: Symbol, Name, Versionsplakette, Untertitel
        kopf = QtGui.QHBoxLayout()
        kopf.setSpacing(12)
        bild = QtGui.QLabel()
        pix = QtGui.QIcon(symbol("camaddon.svg")).pixmap(48, 48)
        bild.setPixmap(pix)
        bild.setFixedSize(48, 48)
        kopf.addWidget(bild, 0, QtCore.Qt.AlignTop)

        titel_box = QtGui.QVBoxLayout()
        titel_box.setSpacing(3)
        name_zeile = QtGui.QHBoxLayout()
        name_zeile.setSpacing(8)
        name = QtGui.QLabel("CAM-Addon")
        schrift = name.font()
        schrift.setPointSize(max(schrift.pointSize() + 4, 14))
        schrift.setBold(True)
        name.setFont(schrift)
        name_zeile.addWidget(name)

        plakette = QtGui.QLabel(f"v{VERSION}")
        dunkel = farben.dunkel()
        if neuer_look():
            schild = "#1e3a5f" if dunkel else "#dbeafe"
            auf_schild = farben.abheben("#93c5fd" if dunkel else "#1d4ed8", farben.rgb(schild))
            plakette.setStyleSheet(
                f"QLabel {{ background-color: {schild}; color: {auf_schild}; font-weight: bold;"
                " border-radius: 10px; padding: 2px 9px; }"
            )
        else:
            plakette.setStyleSheet("font-weight: bold;")
        name_zeile.addWidget(plakette, 0, QtCore.Qt.AlignVCenter)
        name_zeile.addStretch()
        titel_box.addLayout(name_zeile)

        untertitel = QtGui.QLabel(tr("ueber.untertitel"))
        untertitel.setWordWrap(True)
        untertitel.setStyleSheet(f"color: {farben.GRAU};")
        titel_box.addWidget(untertitel)
        kopf.addLayout(titel_box, 1)
        aufbau.addLayout(kopf)

        # Funktions-Karte (nutzt die gepflegte Beschreibung aus ueber.text ohne doppeltes <h3>)
        inhalt_html = tr("ueber.text", version=VERSION)
        if "</h3>" in inhalt_html:
            inhalt_html = inhalt_html.split("</h3>", 1)[1]
        if "<p>Lizenz:" in inhalt_html:
            inhalt_html = inhalt_html.split("<p>Lizenz:", 1)[0]
        elif "<p>License:" in inhalt_html:
            inhalt_html = inhalt_html.split("<p>License:", 1)[0]
        karte = QtGui.QFrame()
        karte.setObjectName("ueberCard")
        karte.setStyleSheet(karte_stil("ueberCard"))
        karte_box = QtGui.QVBoxLayout(karte)
        karte_box.setContentsMargins(12, 10, 12, 10)
        text = QtGui.QLabel(inhalt_html)
        text.setWordWrap(True)
        text.setTextFormat(QtCore.Qt.RichText)
        text.setOpenExternalLinks(True)
        karte_box.addWidget(text)
        aufbau.addWidget(karte)

        # System- & Rust-Kern-Statuskarte
        sys_karte = QtGui.QFrame()
        sys_karte.setObjectName("ueberSysCard")
        sys_karte.setStyleSheet(karte_stil("ueberSysCard"))
        sys_form = QtGui.QFormLayout(sys_karte)
        sys_form.setContentsMargins(12, 9, 12, 9)
        sys_form.setVerticalSpacing(4)
        sys_form.setHorizontalSpacing(12)

        programm = kern.pfad() if kern.bereit() else None
        if programm:
            anzahl = len(kern._rechnungen(programm))
            kern_label = QtGui.QLabel(tr("ueber.kern.aktiv", anzahl=anzahl))
            kern_label.setStyleSheet(f"color: {farben.GRUEN}; font-weight: bold;")
        else:
            kern_label = QtGui.QLabel(tr("ueber.kern.aus"))
            kern_label.setStyleSheet(f"color: {farben.GRAU};")
        sys_form.addRow(tr("ueber.kern"), kern_label)

        fc_ver = FreeCAD.Version()
        fc_text = ".".join(fc_ver[:3]) + (
            f" ({fc_ver[3].split()[0]})" if len(fc_ver) > 3 and fc_ver[3] else ""
        )
        sys_form.addRow(tr("ueber.freecad"), QtGui.QLabel(fc_text))

        lizenz = QtGui.QLabel(
            "LGPL-2.1-or-later · "
            + verweis(
                "https://github.com/manuelhofer/freecad-cam-addon",
                "github.com/manuelhofer/freecad-cam-addon",
            )
        )
        lizenz.setOpenExternalLinks(True)
        sys_form.addRow(tr("ueber.lizenz"), lizenz)
        aufbau.addWidget(sys_karte)

        # Fußleiste mit Schnellzugriffen und blauem Schließen-Knopf
        fuss = QtGui.QHBoxLayout()
        fuss.setSpacing(8)

        def _zur_hilfe():
            self.accept()
            gui_hilfe.zeige_hilfe("einstieg")

        def _zum_pruefen():
            self.accept()
            gui_rechnen_pruefen.oeffnen()

        fuss.addWidget(
            knopf(tr("befehl.so_gehts.titel"), tr("befehl.so_gehts.tooltip"), _zur_hilfe)
        )
        fuss.addWidget(knopf(tr("rp.knopf"), tr("rp.knopf.tooltip"), _zum_pruefen))
        fuss.addStretch()
        schliessen = QtGui.QPushButton(tr("ueber.schliessen"))
        schliessen.setStyleSheet(primaer_knopf_stil())
        schliessen.clicked.connect(self.accept)
        schliessen.setDefault(True)
        fuss.addWidget(schliessen)
        aufbau.addLayout(fuss)


class BefehlUeber:
    """Zeigt Name, Version, Kurzbeschreibung und Rust-Kern-Status des Addons."""

    def GetResources(self):
        return {
            "Pixmap": symbol("camaddon.svg"),
            "MenuText": tr("befehl.ueber.titel"),
            "ToolTip": tr("befehl.ueber.tooltip"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        dialog = UeberDialog(FreeCADGui.getMainWindow())
        dialog.exec_()
        dialog.deleteLater()  # its parent is the main window: it would stay until FreeCAD ends


BEFEHLE = {}  # Name → Befehl, in Anzeigereihenfolge
# In welcher Sprache FreeCAD die Texte der Befehle gelesen hat, und ob sie seither
# umgeschrieben wurden.
_TEXTE = {"gelesen_in": None, "umgeschrieben": False}


def befehle_beschriften():
    """Schreibt die Texte der Befehle in der gewählten Sprache an ihre Knöpfe.

    FreeCAD liest Name und Tooltip eines Befehls nur einmal, beim Anmelden –
    beim ersten Start also vor der Sprachwahl. Ohne das stünden bis zum
    Neustart die Texte in der alten Sprache da.
    """
    if _TEXTE["gelesen_in"] is None:
        return
    if sprache.aktuelle_sprache() == _TEXTE["gelesen_in"] and not _TEXTE["umgeschrieben"]:
        return  # stimmen schon – FreeCADs eigene Tooltips bleiben unberührt
    _TEXTE["umgeschrieben"] = True
    for name, befehl in BEFEHLE.items():
        daten = befehl.GetResources()
        freecad_befehl = FreeCADGui.Command.get(name)
        for aktion in freecad_befehl.getAction() if freecad_befehl is not None else []:
            aktion.setText(daten["MenuText"])
            aktion.setToolTip(_tooltip(daten["MenuText"], daten["ToolTip"], name))
            aktion.setStatusTip(daten["ToolTip"])


def _tooltip(titel, text, name):
    """Tooltip wie bei FreeCAD: Titel fett, Text, Befehlsname kursiv."""
    return (
        f"<p style='white-space:pre; margin-bottom:0.5em;'><b>{html.escape(titel)}</b></p>"
        f"<p style='margin:0;'>{html.escape(text)}</p>"
        f"<p style='white-space:pre; margin-top:0.5em;'><i>{html.escape(name)}</i></p>"
    )


def beta_umgeschaltet():
    """Die Beta in den Einstellungen ein- oder ausgeschaltet: gleich im aktiven Arbeitsbereich.
    Ausgeschaltet verschwindet auch der CAM-Begleiter, falls er offen ist."""
    from . import gui_bearbeitung_beta

    if not gui_bearbeitung_beta.beta_an():
        gui_cockpit.schliessen()
    with contextlib.suppress(Exception):
        _werkzeugleiste_anhaengen(FreeCADGui.activeWorkbench().name())


def _werkzeugleiste_anhaengen(name_arbeitsbereich):
    """Hängt Werkzeugleiste und Menü an, sobald ein Ziel-Arbeitsbereich aktiv wird.

    Ein WorkbenchManipulator kann nur an vorhandene Werkzeugleisten anhängen,
    keine neue anlegen (ausprobiert, P-2026-09-25-12) – deshalb der Weg über
    appendToolbar und appendMenu des Arbeitsbereichs, einmal je Arbeitsbereich.
    """
    if name_arbeitsbereich not in ZIEL_ARBEITSBEREICHE:
        return
    arbeitsbereich = FreeCADGui.getWorkbench(name_arbeitsbereich)
    neu = False
    if WERKZEUGLEISTE_NAME not in arbeitsbereich.listToolbars():
        arbeitsbereich.appendToolbar(WERKZEUGLEISTE_NAME, WERKZEUGLEISTE)
        neu = True
    if MENUE_NAME not in arbeitsbereich.listMenus():
        arbeitsbereich.appendMenu(MENUE_NAME, MENUE)
        neu = True
    from . import gui_bearbeitung_beta

    if gui_bearbeitung_beta.leiste_anhaengen(arbeitsbereich):
        neu = True
    if neu:
        arbeitsbereich.reloadActive()  # erst danach erscheinen Leiste und Menü
    # Neue Knöpfe legt FreeCAD mit den Texten vom Start an.
    befehle_beschriften()
