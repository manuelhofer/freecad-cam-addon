# SPDX-License-Identifier: LGPL-2.1-or-later
"""Beta: das kompakte Fenster beim Doppelklick auf eine Bearbeitung – nur ihre Zahlen und
Schalter, das Werkzeug mit seiner Kühlung und „aktiv“, dazu der Knopf „Im Assistenten
bearbeiten …“.

Wer nur die Zustellung oder das Aufmaß ändern will, braucht dafür nicht den ganzen Assistenten mit
Flächenwahl und Vorschau: Das Fenster liest die änderbaren Eigenschaften der Operation, zeigt je
eine Zeile und schreibt mit OK nur, was geändert wurde – in EINER Transaktion (ein Schritt
Rückgängig); die Bahn rechnet danach FreeCAD neu wie nach jeder Änderung im Eigenschaftsfenster.
Nicht gezeigt wird, was einer Formel folgt (Starttiefe aus dem Rohteil …) und was nur ein Ergebnis
ist (Lagen, Zeilen). Lehnt die Operation die neuen Werte ab („Entlang“ an einer Kuppel), steht ihr
Satz rot im Fenster, das Fenster bleibt offen und die Operation, wie sie war. Was bei der
gewählten Strategie nichts an der Bahn ändert (`ohne_wirkung` am Proxy der Operation, schruppen3d:
die Zwischenlagen bei „Entlang“), steht nicht da; eine graue Zeile unter der Auswahl nennt es.

Geöffnet von gui_vierachs_operation.bearbeiten, nur mit dem Haken „Beta-Funktionen zeigen“; ohne
ihn öffnet der Doppelklick den Assistenten wie immer. Ursprung: Geminis Fassung (refs/agy/main),
übernommen als Beta (Manuel, 2026-12-11).
"""

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import einheiten, farben
from .gui_hilfe import zeige_hilfe
from .gui_teile import (
    ganzer_text,
    hinweiszeile,
    karte_stil,
    knopf,
    primaer_knopf_stil,
    ruhiges_mausrad,
)
from .gui_zahlen import Zahlenpruefer, zahl_lesen, zahl_zeigen
from .sprache import tr

# Was nie eine Zeile bekommt: was FreeCAD selbst verwaltet, und was das Fenster oben eigens
# zeigt (Werkzeug, aktiv).
AUSLASSEN = {
    "Active",
    "Base",
    "CoolantMode",
    "CycleTime",
    "DoNotSetDefaultValues",
    "ExpressionEngine",
    "Label",
    "Label2",
    "Path",
    "Placement",
    "Proxy",
    "ToolController",
    "Visibility",
}
BOOL = "App::PropertyBool"
ENUM = "App::PropertyEnumeration"
AUSWAHL_FELDER = {"Strategie"}
ENUM_TEXTE = {
    "Automatisch": lambda: tr("r3.strategie.auto"),
    "Kontur": lambda: tr("r3.strategie.kontur"),
    "Raeumen": lambda: tr("r3.strategie.raeumen"),
    "Entlang": lambda: tr("r3.strategie.entlang"),
}
GANZZAHLEN = ("App::PropertyInteger", "App::PropertyPercent")
# Zahlen, die nie negativ sind – und die, die es sein dürfen (eine Tiefe unter dem Nullpunkt).
ZAHLEN_AB_NULL = ("App::PropertyLength", "App::PropertySpeed")
ZAHLEN_MIT_MINUS = (
    "App::PropertyFloat",
    "App::PropertyFloatConstraint",
    "App::PropertyDistance",
    "App::PropertyAngle",
)
ZAHLEN = ZAHLEN_AB_NULL + ZAHLEN_MIT_MINUS

# Die Beschriftung je Eigenschaft – die Namen der Eigenschaften sind Bezeichner („Aufmass“,
# „NurGleichlauf“, „StepDown“), keine Texte für die Oberfläche. Eine Eigenschaft, die hier fehlt
# (eine neue Operation), zeigt ihren Bezeichner in Wörtern (_aus_bezeichner): dann hier und in
# translations/*.json nachtragen.
FELDNAMEN = {
    "AbstandFutter": lambda: tr("op_panel.feld.abstandfutter"),
    "Anstellen": lambda: tr("op_panel.feld.anstellen"),
    "Anstellwinkel": lambda: tr("op_panel.feld.anstellwinkel"),
    "Aufmass": lambda: tr("op_panel.feld.aufmass"),
    "AufmassBoden": lambda: tr("op_panel.feld.aufmassboden"),
    "AufmassWand": lambda: tr("op_panel.feld.aufmasswand"),
    "BahnGrathoehe": lambda: tr("op_panel.feld.bahngrathoehe"),
    "BahnenJeSeite": lambda: tr("op_panel.feld.bahnenjeseite"),
    "Bodenrunde": lambda: tr("op_panel.feld.bodenrunde"),
    "Breite": lambda: tr("op_panel.feld.breite"),
    "Drehsinn": lambda: tr("op_panel.feld.drehsinn"),
    "Durchgaenge": lambda: tr("op_panel.feld.durchgaenge"),
    "DurchmesserDavor": lambda: tr("op_panel.feld.durchmesserdavor"),
    "EckenradiusDavor": lambda: tr("op_panel.feld.eckenradiusdavor"),
    "Einfahrradius": lambda: tr("op_panel.feld.einfahrradius"),
    "Einseitig": lambda: tr("op_panel.feld.einseitig"),
    "Eintauchwinkel": lambda: tr("op_panel.feld.eintauchwinkel"),
    "EngLassen": lambda: tr("op_panel.feld.englassen"),
    "Freivorschub": lambda: tr("op_panel.feld.freivorschub"),
    "Gleichlauf": lambda: tr("op_panel.feld.gleichlauf"),
    "Grathoehe": lambda: tr("op_panel.feld.grathoehe"),
    "Grenzwinkel": lambda: tr("op_panel.feld.grenzwinkel"),
    "HalterZumFutter": lambda: tr("op_panel.feld.halterzumfutter"),
    "HelixMin": lambda: tr("op_panel.feld.helixmin"),
    "Kammhoehe": lambda: tr("op_panel.feld.kammhoehe"),
    "Kantenradius": lambda: tr("op_panel.feld.kantenradius"),
    "Korrektur": lambda: tr("op_panel.feld.korrektur"),
    "Leerfahrten": lambda: tr("op_panel.feld.leerfahrten"),
    "Leerumlaeufe": lambda: tr("op_panel.feld.leerumlaeufe"),
    "Linksgewinde": lambda: tr("op_panel.feld.linksgewinde"),
    "NurEngVon": lambda: tr("op_panel.feld.nurengvon"),
    "NurGleichlauf": lambda: tr("op_panel.feld.nurgleichlauf"),
    "NurNoetig": lambda: tr("op_panel.feld.nurnoetig"),
    "NurSchlichten": lambda: tr("op_panel.feld.nurschlichten"),
    "NurStueck": lambda: tr("op_panel.feld.nurstueck"),
    "NurUeber": lambda: tr("op_panel.feld.nurueber"),
    "QuerAufNull": lambda: tr("op_panel.feld.queraufnull"),
    "Querachse": lambda: tr("op_panel.feld.querachse"),
    "RadiusDavor": lambda: tr("op_panel.feld.radiusdavor"),
    "Radiuskorrektur": lambda: tr("op_panel.feld.radiuskorrektur"),
    "Rampenanlauf": lambda: tr("op_panel.feld.rampenanlauf"),
    "Randgang": lambda: tr("op_panel.feld.randgang"),
    "Raster": lambda: tr("op_panel.feld.raster"),
    "RasterRundum": lambda: tr("op_panel.feld.rasterrundum"),
    "Rest": lambda: tr("op_panel.feld.rest"),
    "RestBoden": lambda: tr("op_panel.feld.restboden"),
    "RestUnten": lambda: tr("op_panel.feld.restunten"),
    "RinneRest": lambda: tr("op_panel.feld.rinnerest"),
    "Satzlaenge": lambda: tr("op_panel.feld.satzlaenge"),
    "Schaft": lambda: tr("op_panel.feld.schaft"),
    "Schlichten": lambda: tr("op_panel.feld.schlichten"),
    "Schlichtrest": lambda: tr("op_panel.feld.schlichtrest"),
    "Schritt": lambda: tr("op_panel.feld.schritt"),
    "Schrittweite": lambda: tr("op_panel.feld.schrittweite"),
    "Seitenabstand": lambda: tr("op_panel.feld.seitenabstand"),
    "Seitlich": lambda: tr("op_panel.feld.seitlich"),
    "SektorWellen": lambda: tr("op_panel.feld.sektorwellen"),
    "SektorenY": lambda: tr("op_panel.feld.sektoreny"),
    "Sicherheitsabstand": lambda: tr("op_panel.feld.sicherheitsabstand"),
    "SpielHalter": lambda: tr("op_panel.feld.spielhalter"),
    "SpielSchaft": lambda: tr("op_panel.feld.spielschaft"),
    "Steigung": lambda: tr("op_panel.feld.steigung"),
    "Stetig": lambda: tr("op_panel.feld.stetig"),
    "Stirnseite": lambda: tr("op_panel.feld.stirnseite"),
    "StueckBis": lambda: tr("op_panel.feld.stueckbis"),
    "StueckVon": lambda: tr("op_panel.feld.stueckvon"),
    "Stufe": lambda: tr("op_panel.feld.stufe"),
    "Stufen": lambda: tr("op_panel.feld.stufen"),
    "Tiefer": lambda: tr("op_panel.feld.tiefer"),
    "Ueberlauf": lambda: tr("op_panel.feld.ueberlauf"),
    "UnterRandSpirale": lambda: tr("op_panel.feld.unterrandspirale"),
    "VollnutAp": lambda: tr("op_panel.feld.vollnutap"),
    "VonBeidenSeiten": lambda: tr("op_panel.feld.vonbeidenseiten"),
    "Vorgefraest": lambda: tr("op_panel.feld.vorgefraest"),
    "Vorschlichten": lambda: tr("op_panel.feld.vorschlichten"),
    "VorschlichtenBis": lambda: tr("op_panel.feld.vorschlichtenbis"),
    "VorschubAustritt": lambda: tr("op_panel.feld.vorschubaustritt"),
    "VorschubJeUmdrehung": lambda: tr("op_panel.feld.vorschubjeumdrehung"),
    "VorschubUeberlappt": lambda: tr("op_panel.feld.vorschubueberlappt"),
    "Wegkippen": lambda: tr("op_panel.feld.wegkippen"),
    "WegkippenBis": lambda: tr("op_panel.feld.wegkippenbis"),
    "Wellen": lambda: tr("op_panel.feld.wellen"),
    "Wendel": lambda: tr("op_panel.feld.wendel"),
    "Winkel": lambda: tr("op_panel.feld.winkel"),
    "YWeg": lambda: tr("op_panel.feld.yweg"),
    "Zaehne": lambda: tr("op_panel.feld.zaehne"),
    "Zeilenabstand": lambda: tr("op_panel.feld.zeilenabstand"),
    "Zustellung": lambda: tr("op_panel.feld.zustellung"),
    "Zwischenlagen": lambda: tr("op_panel.feld.zwischenlagen"),
    "ZwischenlagenVonUnten": lambda: tr("op_panel.feld.zwischenlagenvonunten"),
    "Strategie": lambda: tr("op_panel.feld.strategie"),
    "BlockDelete": lambda: tr("op_panel.feld.blockdelete"),
    "StartDepth": lambda: tr("op_panel.feld.startdepth"),
    "FinalDepth": lambda: tr("op_panel.feld.finaldepth"),
    "StepDown": lambda: tr("op_panel.feld.stepdown"),
    "SafeHeight": lambda: tr("op_panel.feld.safeheight"),
    "ClearanceHeight": lambda: tr("op_panel.feld.clearanceheight"),
}

# Felder, bei denen 0 „automatisch“ (Vorschlag der Strategie) bedeutet.
AUTO_FELDER = {"Ueberlauf", "Raster", "RasterRundum"}

# Oben stehen die Werte, die man am häufigsten ändert; der Rest folgt nach dem Abc.
REIHENFOLGE = (
    "Strategie",
    "Zustellung",
    "Zeilenabstand",
    "Schrittweite",
    "Seitlich",
    "Aufmass",
    "AufmassBoden",
    "Schlichten",
    "Ueberlauf",
    "Breite",
    "Tiefer",
    "Einfahrradius",
    "Sicherheitsabstand",
)
_RANG = {name: i for i, name in enumerate(REIHENFOLGE)}


def _aus_bezeichner(name):
    """„NurGleichlauf“ → „Nur Gleichlauf“ – wie FreeCADs Eigenschaftsfenster Bezeichner zeigt."""
    woerter = []
    for zeichen in name:
        if zeichen.isupper() and woerter and not woerter[-1][-1:].isupper():
            woerter.append(zeichen)
        elif woerter:
            woerter[-1] += zeichen
        else:
            woerter.append(zeichen)
    return " ".join(woerter)


def beschriftung(name):
    """Die Beschriftung der Eigenschaft `name` in der Sprache der Oberfläche."""
    text = FELDNAMEN.get(name)
    return text() if text is not None else _aus_bezeichner(name)


def kompakt_an():
    """Öffnet der Doppelklick auf eine Bearbeitung dieses Fenster? Nur mit dem Haken
    „Beta-Funktionen zeigen“ – ohne ihn den Assistenten, wie gewohnt."""
    from . import gui_bearbeitung_beta

    return gui_bearbeitung_beta.beta_an()


def _job_von(op):
    """Der Job der Operation – sie hängt in seiner Gruppe „Operations“."""
    for eltern in op.InList:
        for kandidat in (eltern, *eltern.InList):
            if hasattr(kandidat, "Operations") and hasattr(kandidat, "Tools"):
                return kandidat
    return None


def _schnittwerte_text(tc):
    """„8000 U/min · vf 1200 mm/min · vz 400 mm/min“ – Drehzahl und Vorschübe des Controllers."""
    if tc is None:
        return ""
    teile = []
    if tc.SpindleSpeed:
        teile.append(tr("rw.schnittwerte.n", n=int(round(float(tc.SpindleSpeed)))))
    einheit = einheiten.einheit(einheiten.VORSCHUB)
    for kuerzel, vorschub in (("vf", tc.HorizFeed), ("vz", tc.VertFeed)):
        wert = float(vorschub.Value) * 60.0  # CAM führt mm/s
        if wert > 0:
            teile.append(f"{kuerzel} {einheiten.text(wert, einheiten.VORSCHUB, 0)} {einheit}")
    return " · ".join(teile)


def _anzeige(op, name):
    """(Wert, Faktor, Einheit) einer Zahl, wie FreeCAD sie dem Benutzer zeigt: Wert × Faktor ist
    der gespeicherte Wert – so stimmen Zeigen und Zurückschreiben auch in Zoll und bei mm/min
    (gespeichert mm/s)."""
    wert = getattr(op, name)
    if not hasattr(wert, "getUserPreferred"):
        return float(wert), 1.0, ""
    _text, faktor, einheit = wert.getUserPreferred()
    faktor = float(faktor) or 1.0
    return float(wert.Value) / faktor, faktor, einheit or ""


def aenderbare(op):
    """[(Name, Typ)] – die Eigenschaften der Operation, die eine Zeile bekommen: Zahlen und
    Schalter, die im Eigenschaftsfenster änderbar sind und keiner Formel folgen; in der
    Reihenfolge des Fensters."""
    mit_formel = {pfad for pfad, _formel in getattr(op, "ExpressionEngine", ())}
    # Die Operationen des Addons rechnen aus Flächen und Aufmaß; ihre Endtiefe ist nur zum Lesen
    # (planfraesen._endtiefe) – ein Feld dafür änderte nichts an der Bahn.
    eigene = type(getattr(op, "Proxy", None)).__module__.startswith("camaddon")
    ergebnis = []
    for name in op.PropertiesList:
        if name in AUSLASSEN or name in mit_formel or name.startswith(("_", "CamAddon", "Op")):
            continue
        if eigene and name == "FinalDepth":
            continue
        if {"ReadOnly", "Hidden", "Output"} & set(op.getPropertyStatus(name)):
            continue
        typ = op.getTypeIdOfProperty(name)
        if (
            typ == BOOL
            or typ in GANZZAHLEN
            or typ in ZAHLEN
            or (typ == ENUM and name in AUSWAHL_FELDER)
        ):
            ergebnis.append((name, typ))
    ergebnis.sort(key=lambda e: (_RANG.get(e[0], len(_RANG)), beschriftung(e[0]).lower()))
    return ergebnis


def _kurzinfo(op, job):
    """„Job · 3 Fläche(n) · 412 Sätze“ – eine Zeile unter dem Namen (ohne doppeltes „Job Job“)."""
    teile = []
    if job is not None:
        name = job.Label.strip()
        teile.append(name if name.lower().startswith("job") else tr("op_panel.job", name=name))
    basis = getattr(op, "Base", None) or ()
    flaechen = sum(len(namen) for _obj, namen in basis) if isinstance(basis, (list, tuple)) else 0
    if flaechen:
        teile.append(
            tr("op_panel.flaechen.eins", n=1)
            if flaechen == 1
            else tr("op_panel.flaechen", n=flaechen)
        )
    saetze = int(op.Path.Size) if getattr(op, "Path", None) is not None else 0
    if saetze:
        teile.append(
            tr("op_panel.saetze.eins", n=1) if saetze == 1 else tr("op_panel.saetze", n=saetze)
        )
    return " · ".join(teile)


def _karten_stil():
    """Gerundete Karte für Werkzeug und Kühlung – passt im hellen wie im dunklen Theme."""
    return karte_stil("opToolCard")


def _trennlinie():
    linie = QtGui.QFrame()
    linie.setFrameShape(QtGui.QFrame.HLine)
    linie.setFrameShadow(QtGui.QFrame.Plain)
    farbe = "rgba(255, 255, 255, 32)" if farben.dunkel() else "rgba(0, 0, 0, 28)"
    linie.setStyleSheet(f"color: {farbe};")
    return linie


def _abschnitt_titel(text):
    label = QtGui.QLabel(text)
    schrift = label.font()
    schrift.setBold(True)
    label.setFont(schrift)
    label.setStyleSheet(f"color: {farben.GRAU};")
    return label


def _schmal(form):
    """Das Aufgabenfenster von FreeCAD ist schmal: Lange Einträge einer Auswahl und umbrochene
    Sätze dürfen es nicht breiter drücken, sonst ist rechts etwas abgeschnitten."""
    form.setMinimumWidth(0)
    form.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Preferred)
    for auswahl in form.findChildren(QtGui.QComboBox):
        auswahl.setSizeAdjustPolicy(QtGui.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        auswahl.setMinimumContentsLength(8)
        auswahl.setSizePolicy(QtGui.QSizePolicy.Expanding, QtGui.QSizePolicy.Fixed)
    for text in form.findChildren(QtGui.QLabel):
        if text.wordWrap():
            text.setMinimumWidth(0)


class Abgelehnt(ValueError):
    """Die Operation rechnet mit den neuen Werten keine Bahn – ihr Satz sagt, warum und was
    stattdessen geht."""


class OperationPanel:
    """Das Aufgabenfenster (FreeCADs Task-Panel) mit den Zahlen einer Bearbeitung."""

    offen = None  # das offene Fenster – für die Oberflächen-Szenarien

    def __init__(self, objekt):
        OperationPanel.offen = self
        self.objekt = objekt
        self.job = _job_von(objekt)
        self.felder = {}  # Name -> (Typ, Feld, Faktor, Wert beim Öffnen)
        self.zeilen = {}  # Name -> (Formular, alles, was in der Zeile steht)
        self.lbl_ohne_wirkung = None  # unter der Auswahl: was sie gerade wirkungslos macht
        self.wahl_tc = None
        self.wahl_kuehlung = None
        self._bib_magazin = None  # (Bibliothek, Magazin) – erst gelesen, wenn gebraucht
        self.lbl_tc_werte = None
        self.haken_aktiv = None
        self.lbl_aenderungen = None
        self.lbl_abgelehnt = None
        self.form = self._baue()
        _schmal(self.form)

    def _baue(self):
        form = QtGui.QWidget()
        form.setWindowTitle(tr("op_panel.titel", name=self.objekt.Label))
        aufbau = QtGui.QVBoxLayout(form)
        aufbau.setContentsMargins(6, 6, 6, 6)
        aufbau.setSpacing(8)

        kopf = QtGui.QHBoxLayout()
        kopf.setContentsMargins(0, 0, 0, 0)
        kopf.setSpacing(6)
        kurz = _kurzinfo(self.objekt, self.job)
        lbl_kurz = QtGui.QLabel(kurz)
        lbl_kurz.setWordWrap(True)
        lbl_kurz.setStyleSheet(f"color: {farben.GRAU};")
        kopf.addWidget(lbl_kurz, 1)
        hilfe = QtGui.QToolButton()
        hilfe.setText("?")
        hilfe.setToolTip(tr("hilfe.knopf.tooltip"))
        hilfe.clicked.connect(lambda: zeige_hilfe(self.form, "bearbeitung"))
        kopf.addWidget(hilfe, 0, QtCore.Qt.AlignTop)
        aufbau.addLayout(kopf)

        self._baue_werkzeug(aufbau)

        rollfeld = QtGui.QScrollArea()
        rollfeld.setWidgetResizable(True)
        rollfeld.setFrameShape(QtGui.QFrame.NoFrame)
        rollfeld.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        innen = QtGui.QWidget()
        innen_aufbau = QtGui.QVBoxLayout(innen)
        # Rechter Rand lässt Platz für den Rollbalken, damit „mm“ und „°“ nie abgeschnitten werden.
        innen_aufbau.setContentsMargins(2, 2, 14, 4)
        innen_aufbau.setSpacing(8)

        alle = aenderbare(self.objekt)
        werte = [(n, t) for n, t in alle if t != BOOL]
        schalter = [(n, t) for n, t in alle if t == BOOL]

        # Einheits-Spalte über alle Zahlenfelder gleich breit → alle Eingabefelder fluchten sauber.
        schrift = form.fontMetrics()
        einheit_breite = 0
        for name, typ in werte:
            if typ in ZAHLEN:
                _g, _f, einheit = _anzeige(self.objekt, name)
                if einheit:
                    einheit_breite = max(einheit_breite, schrift.horizontalAdvance(einheit) + 6)

        if werte:
            innen_aufbau.addWidget(_abschnitt_titel(tr("op_panel.abschnitt.werte")))
            zeilen = QtGui.QFormLayout()
            zeilen.setContentsMargins(0, 0, 0, 0)
            zeilen.setHorizontalSpacing(10)
            zeilen.setVerticalSpacing(6)
            for name, typ in werte:
                self._baue_zeile(zeilen, name, typ, einheit_breite)
            innen_aufbau.addLayout(zeilen)

        if schalter:
            if werte:
                innen_aufbau.addWidget(_trennlinie())
            innen_aufbau.addWidget(_abschnitt_titel(tr("op_panel.abschnitt.optionen")))
            opt_zeilen = QtGui.QFormLayout()
            opt_zeilen.setContentsMargins(0, 0, 0, 0)
            opt_zeilen.setHorizontalSpacing(10)
            opt_zeilen.setVerticalSpacing(6)
            for name, typ in schalter:
                self._baue_zeile(opt_zeilen, name, typ, 0)
            innen_aufbau.addLayout(opt_zeilen)

        innen_aufbau.addStretch(1)
        rollfeld.setWidget(innen)
        aufbau.addWidget(rollfeld, 1)

        self.lbl_aenderungen = QtGui.QLabel()
        self.lbl_aenderungen.setWordWrap(True)
        self.lbl_aenderungen.setStyleSheet(f"color: {farben.BLAU}; font-weight: bold;")
        self.lbl_aenderungen.hide()
        aufbau.addWidget(self.lbl_aenderungen)
        # Der Satz der Operation, wenn sie die neuen Werte ablehnt (accept) – rot, bis sich im
        # Fenster etwas ändert.
        self.lbl_abgelehnt = hinweiszeile()
        self.lbl_abgelehnt.hide()
        aufbau.addWidget(self.lbl_abgelehnt)

        self.knopf_assistent = knopf(
            tr("op_panel.assistent"), tr("op_panel.assistent.tooltip"), self.im_assistenten_oeffnen
        )
        aufbau.addWidget(self.knopf_assistent)
        ruhiges_mausrad(form)
        self._wirkung_zeigen()
        return form

    def _baue_werkzeug(self, aufbau):
        """Karte oben: Werkzeug mit „…“-Sprung in die Werkstatt, Drehzahl/Vorschübe, Kühlung und
        „Bearbeitung aktiv“."""
        hat_tc = hasattr(self.objekt, "ToolController") and self.job is not None
        controller = list(self.job.Tools.Group) if hat_tc else []
        hat_aktiv = hasattr(self.objekt, "Active")
        if not controller and not hat_aktiv:
            return

        karte = QtGui.QFrame()
        karte.setObjectName("opToolCard")
        karte.setStyleSheet(_karten_stil())
        in_karte = QtGui.QVBoxLayout(karte)
        in_karte.setContentsMargins(10, 8, 10, 8)
        in_karte.setSpacing(6)

        if controller:
            gitter = QtGui.QGridLayout()
            gitter.setContentsMargins(0, 0, 0, 0)
            gitter.setHorizontalSpacing(8)
            gitter.setVerticalSpacing(6)
            gitter.setColumnStretch(1, 1)
            gitter.addWidget(QtGui.QLabel(tr("op_panel.werkzeug")), 0, 0)
            self.wahl_tc = QtGui.QComboBox()
            for tc in controller:
                nummer = f"T{tc.ToolNumber}"  # die Controller des Addons heißen schon „T3 …“
                self.wahl_tc.addItem(
                    tc.Label if tc.Label.split(" ")[0] == nummer else f"{nummer} {tc.Label}", tc
                )
                if tc is self.objekt.ToolController:
                    self.wahl_tc.setCurrentIndex(self.wahl_tc.count() - 1)
            self.wahl_tc.currentIndexChanged.connect(lambda _i: self._tc_gewaehlt())
            gitter.addWidget(self.wahl_tc, 0, 1)
            # QToolButton statt QPushButton: FreeCADs Theme gibt jedem QPushButton ~80 px Breite.
            self.knopf_tc_werkstatt = QtGui.QToolButton()
            self.knopf_tc_werkstatt.setText("…")
            self.knopf_tc_werkstatt.setToolTip(tr("cp.aktion.werkzeug_werkstatt"))
            self.knopf_tc_werkstatt.setFixedWidth(28)
            self.knopf_tc_werkstatt.clicked.connect(self._werkzeug_in_werkstatt)
            gitter.addWidget(self.knopf_tc_werkstatt, 0, 2)
            self.lbl_tc_werte = QtGui.QLabel()
            self.lbl_tc_werte.setWordWrap(True)
            self.lbl_tc_werte.setStyleSheet(f"color: {farben.GRAU};")
            gitter.addWidget(self.lbl_tc_werte, 1, 0, 1, 3)
            # Die Kühlart des Werkzeugs in diesem Job – die Auswahl, die der Assistent unter dem
            # Fräser zeigt (kuehlung; gewählt wird wie im Fenster „Bestückung“).
            text = QtGui.QLabel(tr("op_panel.kuehlung"))
            text.setToolTip(tr("bs.kuehlung.tooltip"))
            gitter.addWidget(text, 2, 0)
            self.wahl_kuehlung = QtGui.QComboBox()
            self.wahl_kuehlung.setToolTip(tr("bs.kuehlung.tooltip"))
            self.wahl_kuehlung.currentIndexChanged.connect(lambda _i: self._aenderungsstand())
            gitter.addWidget(self.wahl_kuehlung, 2, 1, 1, 2)
            in_karte.addLayout(gitter)
            self._tc_gewaehlt()

        if hat_aktiv:
            self.haken_aktiv = QtGui.QCheckBox(tr("op_panel.aktiv"))
            self.haken_aktiv.setChecked(bool(self.objekt.Active))
            self.haken_aktiv.toggled.connect(lambda _v: self._aenderungsstand())
            in_karte.addWidget(self.haken_aktiv)

        aufbau.addWidget(karte)

    def _tc_gewaehlt(self):
        self._tc_werte_zeigen()
        self._kuehlung_fuellen()
        self._aenderungsstand()

    def _kuehlung_fuellen(self):
        """Die Auswahl „Kühlung“ zum gewählten Werkzeug, wie im Fenster „Bestückung“: zuerst die
        Vorgabe (wie im Magazin beladen, sonst außen), dann die Arten; ein Controller von vor
        0.443 zeigt zuerst „wie an der Bearbeitung“ (und bleibt damit, wie er ist)."""
        from . import kuehlung as kl
        from . import werkzeuge as wz

        wahl = self.wahl_kuehlung
        tc = self.wahl_tc.currentData()
        gewaehlt = kl.gewaehlt(tc)
        wahl.clear()
        if gewaehlt is None:
            wahl.addItem(tr("kuehlart.wie_bearbeitung"), None)
        else:
            art = kl.vorgabe(tc, *self._bibliothek_und_magazin())
            wahl.addItem(tr("bs.kuehlung.vorgabe", art=wz.kuehlart_text(art)), "")
        for art in wz.KUEHLARTEN:
            wahl.addItem(wz.kuehlart_text(art), art)
        wahl.setCurrentIndex(max(wahl.findData(gewaehlt), 0) if gewaehlt else 0)

    def _bibliothek_und_magazin(self):
        """(Bibliothek, Magazin des Jobs) für die Vorgabe der Kühlart – einmal gelesen; (None,
        None) ohne Werkzeugverwaltung: Dann ist die Vorgabe „außen“."""
        if self._bib_magazin is None:
            from . import magazin as mg
            from . import werkzeuge as wz

            try:
                bibliothek = wz.Bibliothek.laden()
                self._bib_magazin = (bibliothek, mg.des_jobs(self.job, bibliothek))
            except Exception:  # noqa: BLE001 – die Auswahl geht auch ohne das Magazin
                self._bib_magazin = (None, None)
        return self._bib_magazin

    def _kuehlung_geaendert(self):
        """Die neu gewählte Kühlart ("" die Vorgabe) – None, wenn sie bleibt, wie sie ist."""
        from . import kuehlung as kl

        if self.wahl_kuehlung is None:
            return None
        art = self.wahl_kuehlung.currentData()
        if art is None or art == (kl.gewaehlt(self.wahl_tc.currentData()) or ""):
            return None
        return art

    def _kuehlung_schreiben(self, art):
        """Die Kühlart an alle Controller des Jobs mit der T-Nummer des gewählten Werkzeugs –
        wie „Bestückung“, die sie je Werkzeug führt."""
        from . import kuehlung as kl

        tc = self.wahl_tc.currentData()
        kl.setze([c for c in self.job.Tools.Group if c.ToolNumber == tc.ToolNumber], art)

    def _baue_zeile(self, zeilen, name, typ, einheit_breite=0):
        """Eine Zeile je Eigenschaft: Haken, Drehfeld oder Zahlenfeld mit Einheit. Der Tooltip
        ist der Satz, den die Operation selbst zu ihrer Eigenschaft führt."""
        hilfe = self.objekt.getDocumentationOfProperty(name) or ""
        wert = getattr(self.objekt, name)
        faktor = 1.0
        zeile = None
        if typ == BOOL:
            feld = QtGui.QCheckBox()
            feld.setChecked(bool(wert))
            feld.toggled.connect(lambda _v: self._aenderungsstand())
            vorher = bool(wert)
        elif typ == ENUM:
            feld = QtGui.QComboBox()
            eintraege = list(self.objekt.getEnumerationsOfProperty(name) or ())
            for schluessel in eintraege:
                label_fn = ENUM_TEXTE.get(schluessel)
                feld.addItem(label_fn() if label_fn is not None else str(schluessel), schluessel)
            aktuell = str(wert)
            idx = feld.findData(aktuell)
            if idx >= 0:
                feld.setCurrentIndex(idx)
            feld.currentIndexChanged.connect(lambda _i: self._auswahl_geaendert())
            vorher = aktuell
        elif typ in GANZZAHLEN:
            feld = QtGui.QSpinBox()
            if typ == "App::PropertyPercent":
                feld.setRange(0, 100)
                feld.setSuffix(" %")
            else:
                feld.setRange(-1000000, 1000000)
            feld.setValue(int(wert))
            feld.valueChanged.connect(lambda _v: self._aenderungsstand())
            vorher = int(wert)
            if einheit_breite:
                zeile = QtGui.QHBoxLayout()
                zeile.setContentsMargins(0, 0, 0, 0)
                zeile.setSpacing(6)
                zeile.addWidget(feld, 1)
                platz = QtGui.QLabel("")
                platz.setMinimumWidth(einheit_breite)
                zeile.addWidget(platz)
        else:
            feld = QtGui.QLineEdit()
            feld.setValidator(Zahlenpruefer(feld, mit_minus=typ in ZAHLEN_MIT_MINUS))
            gezeigt, faktor, einheit = _anzeige(self.objekt, name)
            feld.setText(zahl_zeigen(gezeigt))
            feld.setPlaceholderText(tr("op_panel.auto") if name in AUTO_FELDER else "0")
            feld.textChanged.connect(lambda _t: self._aenderungsstand())
            vorher = feld.text()
            if einheit or einheit_breite:
                zeile = QtGui.QHBoxLayout()
                zeile.setContentsMargins(0, 0, 0, 0)
                zeile.setSpacing(6)
                zeile.addWidget(feld, 1)
                lbl_einh = QtGui.QLabel(einheit)
                lbl_einh.setStyleSheet(f"color: {farben.GRAU};")
                if einheit_breite:
                    lbl_einh.setMinimumWidth(einheit_breite)
                zeile.addWidget(lbl_einh)
        feld.setToolTip(hilfe)
        text = QtGui.QLabel(beschriftung(name))
        text.setToolTip(hilfe)
        if typ == ENUM:
            # Die Auswahl über die ganze Breite, die Beschriftung darüber: Neben ihr passte
            # „Entlang (Zeilen längs der Schräge)“ nur knapp (191 von 202 px) und mit größerer
            # Schrift nicht mehr. Reicht auch das nicht: „…“ und der ganze Text im Tooltip.
            zeilen.addRow(text)
            zeilen.addRow(ganzer_text(feld))
            self.lbl_ohne_wirkung = QtGui.QLabel()
            self.lbl_ohne_wirkung.setWordWrap(True)
            self.lbl_ohne_wirkung.setStyleSheet(f"color: {farben.GRAU};")
            self.lbl_ohne_wirkung.hide()
            zeilen.addRow(self.lbl_ohne_wirkung)
        else:
            zeilen.addRow(text, zeile if zeile is not None else feld)
        teile = [text, feld]
        if zeile is not None:
            teile += [zeile.itemAt(i).widget() for i in range(1, zeile.count())]
        self.zeilen[name] = (zeilen, teile)
        self.felder[name] = (typ, feld, faktor, vorher)

    def _auswahl_geaendert(self):
        self._wirkung_zeigen()
        self._aenderungsstand()

    def _wirkung_zeigen(self):
        """Zeigt nur die Zeilen, die mit der gewählten Auswahl (Strategie) etwas an der Bahn
        ändern – was die Operation selbst als wirkungslos nennt (`ohne_wirkung` an ihrem Proxy),
        steht nicht da, und die graue Zeile unter der Auswahl sagt, was und warum. Ein Wert, der
        so nicht zu sehen ist, bleibt, wie er ist."""
        frage = getattr(getattr(self.objekt, "Proxy", None), "ohne_wirkung", None)
        if frage is None or self.lbl_ohne_wirkung is None:
            return
        wahl = {n: f.currentData() for n, (typ, f, _fak, _v) in self.felder.items() if typ == ENUM}
        ohne = [name for name in frage(wahl) if name in self.zeilen and name not in wahl]
        for name, (zeilen, teile) in self.zeilen.items():
            if name in wahl:
                continue
            an = name not in ohne
            for teil in teile:
                teil.setVisible(an)
            if hasattr(zeilen, "setRowVisible"):  # Qt ab 6.4: auch der Abstand der Zeile fällt weg
                zeilen.setRowVisible(teile[0], an)
        if ohne:
            namen = [n for n in self.zeilen if n in ohne]  # in der Reihenfolge des Fensters
            texte = [
                f.currentText() for _n, (typ, f, _fak, _v) in self.felder.items() if typ == ENUM
            ]
            self.lbl_ohne_wirkung.setText(
                tr(
                    "op_panel.ohne_wirkung",
                    wahl=" · ".join(texte),
                    felder=", ".join(beschriftung(n) for n in namen),
                )
            )
        self.lbl_ohne_wirkung.setVisible(bool(ohne))

    def _aenderungsstand(self):
        """Zeigt unter den Feldern dezent an, wie viele Änderungen OK übernehmen wird."""
        if self.lbl_aenderungen is None:
            return
        if self.lbl_abgelehnt is not None:
            self.lbl_abgelehnt.hide()
        anzahl = len(self._aenderungen()) + (1 if self._kuehlung_geaendert() is not None else 0)
        if anzahl <= 0:
            self.lbl_aenderungen.hide()
        elif anzahl == 1:
            self.lbl_aenderungen.setText(tr("op_panel.aenderung_eins"))
            self.lbl_aenderungen.show()
        else:
            self.lbl_aenderungen.setText(tr("op_panel.aenderungen", n=anzahl))
            self.lbl_aenderungen.show()

    def _tc_werte_zeigen(self):
        if self.wahl_tc is None:
            return
        text = _schnittwerte_text(self.wahl_tc.currentData())
        self.lbl_tc_werte.setText(text)
        self.lbl_tc_werte.setVisible(bool(text))

    def _werkzeug_in_werkstatt(self):
        """Öffnet die Werkstatt beim gewählten Werkzeug (nach seiner T-Nummer)."""
        from . import gui_werkstatt

        tc = self.wahl_tc.currentData() if self.wahl_tc is not None else None
        gui_werkstatt.oeffnen(
            "werkzeuge", werkzeug_nummer=int(tc.ToolNumber) if tc is not None else None
        )

    def getStandardButtons(self):  # noqa: N802 – Name von FreeCAD
        return QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel

    def modifyStandardButtons(self, leiste):  # noqa: N802 – Name von FreeCAD
        """„OK“ und „Abbrechen“ in der Sprache des Addons – Qt beschriftet sie sonst in der
        Sprache von FreeCAD („Cancel“ unter deutschen Feldern)."""
        for welcher, text in (
            (QtGui.QDialogButtonBox.Ok, tr("op_panel.knopf.ok")),
            (QtGui.QDialogButtonBox.Cancel, tr("op_panel.knopf.abbrechen")),
        ):
            knopf_ = leiste.button(welcher)
            if knopf_ is not None:
                knopf_.setText(text)
                if welcher == QtGui.QDialogButtonBox.Ok:
                    knopf_.setStyleSheet(primaer_knopf_stil())

    def _aenderungen(self):
        """[(Name, neuer Wert)] – nur, was der Benutzer wirklich geändert hat. Ein unberührtes
        Feld schreibt nichts zurück: Sein Text ist gerundet, der Wert dahinter nicht."""
        ergebnis = []
        if self.wahl_tc is not None:
            tc = self.wahl_tc.currentData()
            if tc is not None and tc is not self.objekt.ToolController:
                ergebnis.append(("ToolController", tc))
        if self.haken_aktiv is not None:
            aktiv = self.haken_aktiv.isChecked()
            if aktiv != bool(self.objekt.Active):
                ergebnis.append(("Active", aktiv))
        for name, (typ, feld, faktor, vorher) in self.felder.items():
            if typ == BOOL:
                jetzt = wert = feld.isChecked()
            elif typ == ENUM:
                jetzt = wert = feld.currentData()
            elif typ in GANZZAHLEN:
                jetzt = wert = feld.value()
            else:
                jetzt = feld.text()
                if jetzt == vorher:
                    continue
                try:
                    wert = zahl_lesen(jetzt) * faktor
                except ValueError:  # nur „-“ oder „,“ getippt: bleibt, wie es war
                    continue
            if jetzt != vorher:
                ergebnis.append((name, wert))
        return ergebnis

    def uebernehmen(self):
        """Schreibt die Änderungen in EINER Transaktion und rechnet neu; ohne Änderung geschieht
        nichts. Scheitert es, bleibt die Operation, wie sie war, und der Fehler geht weiter –
        auch, wenn die Operation mit den neuen Werten keine Bahn rechnet und das selbst sagt
        (`abgelehnt` an ihrem Proxy, schruppen3d): Abgelehnt mit ihrem Satz."""
        aenderungen = self._aenderungen()
        kuehlung = self._kuehlung_geaendert()
        if not aenderungen and kuehlung is None:
            return
        dokument = self.objekt.Document
        bahn = getattr(self.objekt, "Path", None)
        saetze_vorher = int(bahn.Size) if bahn is not None else 0
        dokument.openTransaction(tr("op_panel.transaktion", name=self.objekt.Label))
        try:
            for name, wert in aenderungen:
                setattr(self.objekt, name, wert)
            if kuehlung is not None:
                self._kuehlung_schreiben(kuehlung)
            dokument.recompute()
            grund = getattr(getattr(self.objekt, "Proxy", None), "abgelehnt", None)
            if grund:
                raise Abgelehnt(grund)
        except Abgelehnt:
            dokument.abortTransaction()
            proxy = self.objekt.Proxy
            if int(self.objekt.Path.Size) != saetze_vorher:
                # Das Zurücknehmen brachte die Bahn nicht wieder: mit den alten Werten neu rechnen.
                self.objekt.touch()
                dokument.recompute()
            else:
                proxy.abgelehnt = None
            raise
        except Exception:
            dokument.abortTransaction()
            raise
        dokument.commitTransaction()

    def im_assistenten_oeffnen(self):
        """Schließt dieses Fenster ohne zu ändern und öffnet die Operation im Assistenten."""
        objekt = self.objekt
        self.reject()

        def oeffnen():
            from . import gui_vierachs_operation as gvo

            gvo.bearbeiten(objekt, voll=True)

        # erst, wenn FreeCAD dieses Aufgabenfenster wirklich geschlossen hat
        QtCore.QTimer.singleShot(0, oeffnen)

    def accept(self):
        try:
            self.uebernehmen()
        except Abgelehnt as grund:  # der Satz sagt, was stattdessen geht; das Fenster bleibt
            self.lbl_abgelehnt.setText(str(grund))
            self.lbl_abgelehnt.show()
            return False
        except Exception as fehler:  # noqa: BLE001 – sagen, was nicht ging; das Fenster bleibt
            FreeCAD.Console.PrintError(f"CAM-Addon: {self.objekt.Label} ändern: {fehler}\n")
            QtGui.QMessageBox.warning(
                self.form,
                tr("vo.bearbeiten"),
                tr("op_panel.fehler", name=self.objekt.Label, fehler=str(fehler)),
            )
            return False
        OperationPanel.offen = None
        FreeCADGui.Control.closeDialog()
        return True

    def reject(self):
        OperationPanel.offen = None
        FreeCADGui.Control.closeDialog()
        return True
