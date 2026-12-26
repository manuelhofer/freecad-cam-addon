# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Programm schreiben“ – der Postprozessor des Addons mit seinem Fenster (W-005, S1–S3).

Manuel (2026-10-03): „ich möchte nicht den Postprozessor-Generator von FreeCAD nutzen … ich
hätte gern einen guten Postprozessor-Manager“; FreeCADs „Nachbearbeitung“ brach in 1.1.4 mit
„Post processor not identified“ ab. Das Fenster: Job, die Maschine des Jobs mit dem, was der
Postprozessor von ihr weiß, die Steuerung (gemerkt am Job und je Maschine), links ihre
Einstellungen in Gruppen – Haken mit einem Satz Erklärung, die Befehle zum Ändern, gelb, was der
Maschinenhersteller festlegt (gemerkt je Steuerung; Manuel, 2026-10-03: „die Optionen im
Postprozessor besser beschreiben, darstellen, mit Haken machen“) –, rechts die Vorschau der
ersten Sätze, unten „Speichern“. Die Maschine ist wählbar – jede offene, auch ungespeichert, und
die gemerkten (Manuel, 2026-10-03: seine neue Drehmaschine war offen, aber nicht gespeichert,
und das Fenster schrieb „Keine Maschine am Job“).
"""

import html
import json
import os
import re

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

from . import PARAMETER_PFAD, farben, symbol
from . import job_schnittwerte as js
from . import maschinenspeicher as msp
from . import n_eck as ne
from . import postprozessor as pp
from . import programm_rechnen as pr
from . import reichweite as rw
from .gui_hilfe import kopfzeile
from .gui_meldungen import MessageBar
from .gui_teile import (
    blaettere_zu,
    fenster_merken,
    knopf,
    knopfleiste_beschriften,
    primaer_knopf_stil,
    ruhiges_mausrad,
    verweis,
)
from .gui_zahlen import zahlenformat
from .job_operationen import operationen_von
from .sprache import tr

EIGENSCHAFT_STEUERUNG = pp.EIGENSCHAFT_STEUERUNG  # am Job: die Kennung der Steuerung
EIGENSCHAFT_DATEI = pp.EIGENSCHAFT_DATEI  # am Job: wohin sein Programm zuletzt kam
EIGENSCHAFT_NUMMER = pp.EIGENSCHAFT_NUMMER  # am Job: seine Programmnummer (Fanuc „O1234“)
VORSCHAU_SAETZE = 300  # so viele Bewegungssätze zeigt die Vorschau
GELB = farben.GELB

# Die Gruppen der Einstellungen: (Gruppe, Anker in der Hilfe, Haken und Befehle darin).
GRUPPEN = (
    (
        "programm",
        "programm",
        (
            "kommentare",
            "werkzeugliste",
            "nur_ascii",
            "grossbuchstaben",
            "satznummern",
            "leerzeichen",
            "boegen",
            "kopf",
            "kopf_drehmaschine",
            "kopf_drehen",
            "nullpunkt_setzen",
            "nullpunkt",
            "nullpunkt_weitere",
            "rohteil",
            "rohteil_fraesen",
            "rohteil_drehen",
            "durchmesser_ein",
            "radius_ein",
            "ende",
        ),
    ),
    (
        "wechsel",
        "wechsel",
        (
            "vor_wechsel",
            "wechsel_fraesen",
            "werkzeug_vorwahl",
            "vorwahl",
            "nach_wechsel",
            "laenge_ein",
            "wechsel_drehen",
            "laenge_ein_drehen",
            "wechselpunkt",
            "wechselpunkt_mks",
            "wechselpunkt_wks",
            "laenge_wieder",
        ),
    ),
    (
        "spindel",
        "spindel",
        (
            "spindel_ein",
            "spindel_aus",
            "hochlauf_warten",
            "verweilen",
            "angetrieben_ein",
            "angetrieben_aus",
            "kuehlung",
            "kuehlung_flut",
            "kuehlung_nebel",
            "kuehlung_aus",
            "kuehlung_innen",
            "kuehlung_innen_aus",
            "kuehlung_luft",
            "kuehlung_luft_aus",
            "tuer_auf",
            "tuer_zu",
            "meldung",
            "meldung_aus",
        ),
    ),
    (
        "c_achse",
        "c_achse",
        ("c_achse", "c_ein", "c_aus", "transmit", "transmit_ein", "transmit_aus"),
    ),
    ("rundachse", "rundachse", ("rundachse_plus", "rundachse_minus")),
    ("vorschub", "vorschub", ("g93", "vorschub_zeit", "vorschub_minute", "vorschub_minute_drehen")),
    (
        "schwenken",
        "schwenken",
        ("schwenkzyklus", "rohr_ungeschwenkt", "schwenken", "schwenken_aus"),
    ),
    ("simultan", "simultan", ("tcpm", "tcpm_ein", "tcpm_aus")),
    (
        "bohren",
        "bohren",
        (
            "bohrzyklen",
            "bohren",
            "bohren_verweilen",
            "tiefbohren",
            "spaenebrechen",
            "reiben",
            "gewinde_synchron",
            "gewinde",
            "gewinde_vorher",
            "gewinde_ausgleich",
        ),
    ),
    ("glaetten", "glaetten", ()),
    # Nur, wenn der Job eine Dichtnut hobelt (_hat_hobeln): der Spindelwinkel je Satz (Grundweg)
    # und der Haken, mit dem die Spindel als Rundachse ohne Halt mitfährt.
    (
        "hobeln",
        "hobeln",
        (
            "spindel_winkel_vor",
            "spindel_winkel_satz",
            "spindel_m20",
            "spindel_achse",
            "spindel_achse_ein",
            "spindel_achse_satz",
            "spindel_achse_aus",
            # An der Drehmaschine statt der Spindel der Werkzeugantrieb (hobeln_drehmaschine).
            "werkzeug_winkel_vor",
            "werkzeug_winkel_satz",
            "werkzeug_achse_ein",
            "werkzeug_achse_satz",
            "werkzeug_achse_aus",
        ),
    ),
)
HOBELN_FELDER = set(GRUPPEN[-1][2])
# Was nur an der Drehmaschine bzw. nur an der Fräse gilt – sonst nicht gezeigt.
NUR_DREHEN = {
    "rohteil_drehen",
    "durchmesser_ein",
    "radius_ein",
    "kopf_drehmaschine",
    "kopf_drehen",
    "wechsel_drehen",
    "laenge_ein_drehen",
    "angetrieben_ein",
    "angetrieben_aus",
    "vorschub_minute_drehen",
    "c_achse",
    "c_ein",
    "c_aus",
    "transmit",
    "transmit_ein",
    "transmit_aus",
}
NUR_FRAESEN = {
    "boegen",
    "rohteil_fraesen",
    "werkzeug_vorwahl",
    "vorwahl",
    "tcpm",
    "tcpm_ein",
    "tcpm_aus",
    "wechsel_fraesen",
    "laenge_ein",
    "vorschub_minute",
    "schwenkzyklus",
    "rohr_ungeschwenkt",
    "schwenken",
    "schwenken_aus",
    "bohren",
    "bohren_verweilen",
    "tiefbohren",
    "spaenebrechen",
    "reiben",
    "gewinde",
    "gewinde_vorher",
    "gewinde_ausgleich",
}
# Was es im Heidenhain-Klartext nicht gibt (die Satznummern schreibt er immer, die Länge nimmt
# TOOL CALL mit, G93 und die Bohrzyklen übersetzt er selbst) – nicht gezeigt.
NUR_GCODE = {
    "nur_ascii",  # Klartext immer in ASCII
    "grossbuchstaben",
    "rohteil",
    "rohteil_fraesen",
    "rohteil_drehen",
    "satznummern",
    "g93",
    "vorschub_zeit",
    "vorschub_minute",
    "vorschub_minute_drehen",
    "laenge_ein",
    "laenge_ein_drehen",
    "laenge_wieder",
    "kopf_drehmaschine",
    "bohren",
    "bohren_verweilen",
    "tiefbohren",
    "spaenebrechen",
    "reiben",
    "gewinde",
    "gewinde_vorher",
    "gewinde_ausgleich",
}
# Was es nur im Heidenhain-Klartext gibt.
NUR_KLARTEXT = {"bohrzyklen"}
# Befehle, die nur mit ihrem Haken gelten.
HAKEN_VON = {
    "vorwahl": "werkzeug_vorwahl",
    "nullpunkt": "nullpunkt_setzen",
    "nullpunkt_weitere": "nullpunkt_setzen",
    "verweilen": "hochlauf_warten",
    "rohteil_fraesen": "rohteil",
    "rohteil_drehen": "rohteil",
    "laenge_wieder": "wechselpunkt",
    "wechselpunkt_mks": "wechselpunkt",
    "wechselpunkt_wks": "wechselpunkt",
    "kuehlung_flut": "kuehlung",
    "kuehlung_nebel": "kuehlung",
    "kuehlung_aus": "kuehlung",
    "kuehlung_innen": "kuehlung",
    "kuehlung_innen_aus": "kuehlung",
    "kuehlung_luft": "kuehlung",
    "kuehlung_luft_aus": "kuehlung",
    "c_ein": "c_achse",
    "c_aus": "c_achse",
    "transmit_ein": "transmit",
    "transmit_aus": "transmit",
    "vorschub_zeit": "g93",
    "vorschub_minute": "g93",
    "vorschub_minute_drehen": "g93",
    "schwenken": "schwenkzyklus",
    "schwenken_aus": "schwenkzyklus",
    "tcpm_ein": "tcpm",
    "tcpm_aus": "tcpm",
    "spindel_achse_ein": "spindel_achse",
    "spindel_achse_satz": "spindel_achse",
    "spindel_achse_aus": "spindel_achse",
    "werkzeug_achse_ein": "spindel_achse",
    "werkzeug_achse_satz": "spindel_achse",
    "werkzeug_achse_aus": "spindel_achse",
}


def _fett(widget, fett):
    """Fett, was der Benutzer geändert hat."""
    schrift = widget.font()
    schrift.setBold(bool(fett))
    widget.setFont(schrift)


def gruppen_titel(gruppe):
    return {
        "programm": tr("pp.gruppe.programm"),
        "wechsel": tr("pp.gruppe.wechsel"),
        "spindel": tr("pp.gruppe.spindel"),
        "c_achse": tr("pp.gruppe.c_achse"),
        "rundachse": tr("pp.gruppe.rundachse"),
        "vorschub": tr("pp.gruppe.vorschub"),
        "schwenken": tr("pp.gruppe.schwenken"),
        "simultan": tr("pp.gruppe.simultan"),
        "bohren": tr("pp.gruppe.bohren"),
        "glaetten": tr("pp.gruppe.glaetten"),
        "hobeln": tr("pp.gruppe.hobeln"),
    }[gruppe]


def _erklaerung(text, einruecken=False, farbe=None):
    """Erklärung mit lesbarer Theme-Schriftfarbe (oder Kennzeichnungsfarbe), umbrochen."""
    zeile = QtGui.QLabel(text)
    zeile.setWordWrap(True)
    zeile.setStyleSheet(
        (f"color: {farbe};" if farbe else "") + (" margin-left: 22px;" if einruecken else "")
    )
    return zeile


def _hobelt(job):
    """Hat der Job (oder eine seiner Ebenen) eine Operation „Dichtnut hobeln“?"""
    if job is None:
        return False
    try:
        from . import hobeln as hop
    except ImportError:  # ohne CAM-Workbench: keine Operationen des Addons
        return False
    ops = operationen_von(job)
    while ops:
        op = ops.pop()
        if hop.ist_hobeln(op):
            return True
        ops.extend(operationen_von(op))  # Ebenen (3+2)
    return False


def _parameter():
    return FreeCAD.ParamGet(PARAMETER_PFAD)


ERKLAERUNGEN = "ProgrammErklaerungen"  # Parameter: die Erklärsätze unter den Einstellungen (aus)


def erklaerungen_an():
    """Stehen die Erklärungen unter jeder Einstellung? Vorbelegt nicht (Manuel, 2026-11-11: „ohh
    man muss ich das jetzt alles wirklich lesen“ – es waren über 2000 Wörter): Jede steht als
    Tooltip an ihrer Einstellung, und die Vorschau zeigt gelb, was eine Änderung bewirkt."""
    return _parameter().GetBool(ERKLAERUNGEN, False)


def gespeicherte_aenderungen(kennung):
    """{Feld: Wert} – was der Benutzer an dieser Steuerung geändert hat: Befehle (Text), Haken,
    Toleranz und Glätten (pp.gueltige_aenderungen)."""
    try:
        werte = json.loads(_parameter().GetString(f"Steuerung_{kennung}", "") or "{}")
    except ValueError:
        return {}
    return pp.gueltige_aenderungen(werte) if isinstance(werte, dict) else {}


def aenderungen_merken(kennung, aenderungen):
    _parameter().SetString(f"Steuerung_{kennung}", json.dumps(aenderungen, ensure_ascii=False))


def steuerung_des_jobs(job):
    """Die Kennung der Steuerung: am Job gemerkt, sonst die für seine Maschine zuletzt
    gewählte, sonst die zuletzt gewählte, sonst LinuxCNC."""
    kennung = getattr(job, EIGENSCHAFT_STEUERUNG, "") if job is not None else ""
    if kennung in pp.STEUERUNGEN:
        return kennung
    try:
        je_maschine = json.loads(_parameter().GetString("SteuerungJeMaschine", "") or "{}")
    except ValueError:
        je_maschine = {}
    pfad = rw.gemerkte_maschine(job) if job is not None else ""
    kennung = je_maschine.get(os.path.normcase(pfad)) if pfad else None
    if kennung in pp.STEUERUNGEN:
        return kennung
    kennung = _parameter().GetString("SteuerungZuletzt", pp.VORGABE)
    return kennung if kennung in pp.STEUERUNGEN else pp.VORGABE


def datei_vorschlag(job, s):
    """Wohin das Programm kommt: dorthin, wo es für diesen Job zuletzt gespeichert wurde (mit der
    Endung der Steuerung `s`); sonst in den Ordner, in den zuletzt ein Programm für seine
    Maschine kam (etwa die Freigabe der Maschine); sonst neben das Dokument (pp.dateiname)."""
    vorschlag = pp.dateiname(job, s)
    gemerkt = getattr(job, EIGENSCHAFT_DATEI, "") if job is not None else ""
    if gemerkt and os.path.isdir(os.path.dirname(gemerkt)):
        stamm = os.path.splitext(os.path.basename(gemerkt))[0]
        if s.dialekt == "klartext":  # der Name steht im BEGIN/END PGM
            from . import klartext as kt

            stamm = kt.pgm_name(stamm)
        return os.path.join(os.path.dirname(gemerkt), stamm + s.endung)
    pfad = rw.gemerkte_maschine(job) if job is not None else ""
    ordner = _ordner_je_maschine().get(os.path.normcase(pfad)) if pfad else None
    if ordner and os.path.isdir(ordner):
        return os.path.join(ordner, os.path.basename(vorschlag))
    return vorschlag


def datei_merken(job, pfad):
    """Merkt, wohin das Programm des Jobs gespeichert wurde – am Job (ausgeblendete
    Eigenschaft) und den Ordner je Maschine (datei_vorschlag)."""
    if job is None or not pfad:
        return
    if EIGENSCHAFT_DATEI not in job.PropertiesList:
        job.addProperty(
            "App::PropertyString", EIGENSCHAFT_DATEI, "CAM-Addon", tr("pp.eigenschaft.datei")
        )
        job.setEditorMode(EIGENSCHAFT_DATEI, 2)
    if getattr(job, EIGENSCHAFT_DATEI) != pfad:
        setattr(job, EIGENSCHAFT_DATEI, pfad)
    maschine = rw.gemerkte_maschine(job)
    if maschine:
        ordner = _ordner_je_maschine()
        ordner[os.path.normcase(maschine)] = os.path.dirname(pfad)
        _parameter().SetString("ProgrammOrdnerJeMaschine", json.dumps(ordner))


def programmnummer_des_jobs(job):
    """Die Programmnummer, die sich der Job gemerkt hat – sonst 1."""
    return max(1, int(getattr(job, EIGENSCHAFT_NUMMER, 1) or 1)) if job is not None else 1


def programmnummer_merken(job, nummer):
    """Merkt die Programmnummer am Job (ausgeblendete Eigenschaft)."""
    if job is None:
        return
    if EIGENSCHAFT_NUMMER not in job.PropertiesList:
        job.addProperty(
            "App::PropertyInteger", EIGENSCHAFT_NUMMER, "CAM-Addon", tr("pp.eigenschaft.nummer")
        )
        job.setEditorMode(EIGENSCHAFT_NUMMER, 2)
    if getattr(job, EIGENSCHAFT_NUMMER) != int(nummer):
        setattr(job, EIGENSCHAFT_NUMMER, int(nummer))


def _ordner_je_maschine():
    try:
        return json.loads(_parameter().GetString("ProgrammOrdnerJeMaschine", "") or "{}")
    except ValueError:
        return {}


def steuerung_merken(job, kennung):
    """Merkt die Steuerung am Job (ausgeblendete Eigenschaft), je Maschine und als letzte."""
    if job is not None:
        if EIGENSCHAFT_STEUERUNG not in job.PropertiesList:
            job.addProperty(
                "App::PropertyString", EIGENSCHAFT_STEUERUNG, "CAM-Addon", tr("pp.eigenschaft")
            )
            job.setEditorMode(EIGENSCHAFT_STEUERUNG, 2)
        if getattr(job, EIGENSCHAFT_STEUERUNG) != kennung:
            setattr(job, EIGENSCHAFT_STEUERUNG, kennung)
        pfad = rw.gemerkte_maschine(job)
        if pfad:
            try:
                je_maschine = json.loads(_parameter().GetString("SteuerungJeMaschine", "") or "{}")
            except ValueError:
                je_maschine = {}
            je_maschine[os.path.normcase(pfad)] = kennung
            _parameter().SetString("SteuerungJeMaschine", json.dumps(je_maschine))
    _parameter().SetString("SteuerungZuletzt", kennung)


class BefehlProgrammSchreiben:
    """Befehl: das NC-Programm eines Jobs mit dem Postprozessor des Addons schreiben."""

    def GetResources(self):
        return {
            "Pixmap": symbol("programm.svg"),
            "MenuText": tr("befehl.programm.titel"),
            "ToolTip": tr("befehl.programm.tooltip"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        from .gui_job_schnittwerte import dokument_mit_job
        from .gui_reichweite import job_fuer

        dokument = dokument_mit_job(tr("pp.titel"), tr("pp.kein_job"))
        if dokument is None:
            return
        jobs = js.jobs(dokument)
        dialog = ProgrammDialog(jobs, job_fuer(jobs))
        dialog.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        dialog.show()


def abschnitte_mit_maschine(job, gewaehlt):
    """pp.abschnitte des Jobs mit der gewählten Maschine (programm_rechnen.abschnitte_und_kette)."""
    return pr.abschnitte_und_kette(job, gewaehlt)[0]


def _rohteil(job):
    """((xmin, ymin, zmin), (xmax, ymax, zmax)) des Rohteils im Job – fürs BLK FORM im Klartext;
    None ohne."""
    try:
        box = job.Stock.Shape.BoundBox
    except AttributeError:
        return None
    if not box.isValid():
        return None
    return (box.XMin, box.YMin, box.ZMin), (box.XMax, box.YMax, box.ZMax)


_abschnitte_und_kette = pr.abschnitte_und_kette
_maschine_je_operation = pr.maschine_je_operation


def _hinweis_banner_stil():
    """Sanft gelb getöntes Warnbanner über der NC-Vorschau (hell und dunkel)."""
    bg = "rgba(242, 201, 76, 28)" if farben.dunkel() else "rgba(185, 119, 14, 20)"
    rand = "rgba(242, 201, 76, 105)" if farben.dunkel() else "rgba(185, 119, 14, 90)"
    return (
        f"QFrame#ppHinweisBanner {{ background-color: {bg}; border: 1px solid {rand};"
        " border-radius: 6px; }"
    )


def aenderung_grund():
    """Der gelbe Grund der Zeilen, die eine Einstellung eben geändert hat (#rrggbb)."""
    return "#4d4300" if farben.dunkel() else "#fff2a8"


class _NcHervorheber(QtGui.QSyntaxHighlighter):
    """Hebt Kommentare, Eilgang (G0/FMAX), Arbeitsvorschub (G1/G2/G3), Werkzeug-/M-Befehle,
    Nullpunkte (G54–G59) und Sprungmarken in der NC-Vorschau farbig hervor – hell und dunkel.
    Ändert nur Schriftfarbe und -stärke, nie den Hintergrund (gelbe Änderungszeilen bleiben)."""

    def __init__(self, dokument, feld=None):
        super().__init__(dokument)
        dunkel = farben.dunkel()
        # Die Farben stehen auf zwei Gründen: dem des Feldes, wie das Theme ihn malt, und dem
        # gelben der geänderten Zeilen (aenderung_grund) – auf beiden mindestens 4,5 : 1 (auf dem
        # dunklen Gelb #6b5d00 standen Blau und Violett mit 2,6 und 2,5 : 1).
        gruende = [farben.rgb(aenderung_grund())]
        if feld is not None:
            feld.ensurePolished()
            basis = feld.palette().color(QtGui.QPalette.Base)
            if (basis.lightness() < 128) == dunkel:
                gruende.append((basis.red(), basis.green(), basis.blue()))

        def _fmt(farbe, fett=False, kursiv=False):
            for grund in gruende:
                farbe = farben.abheben(farbe, grund, 4.5)
            f = QtGui.QTextCharFormat()
            f.setForeground(QtGui.QColor(farbe))
            if fett:
                f.setFontWeight(QtGui.QFont.Bold)
            if kursiv:
                f.setFontItalic(True)
            return f

        self._regeln = (
            (
                re.compile(r"\b(?:G0?[123]|G8[1-9]|CYCL\s+DEF|CYCL\s+CALL)\b"),
                _fmt("#60a5fa" if dunkel else "#1d4ed8"),
            ),
            (
                re.compile(r"\b(?:G0?0|FMAX)\b"),
                _fmt("#fbbf24" if dunkel else "#b45309", fett=True),
            ),
            (
                re.compile(r"\bG5[4-9]\b"),
                _fmt("#2dd4bf" if dunkel else "#0f766e", fett=True),
            ),
            (
                re.compile(r"\b(?:T\d+|TOOL\s+CALL|M\d+|S\d+|D\d+|H\d+)\b"),
                _fmt("#c084fc" if dunkel else "#7e22ce", fett=True),
            ),
            (
                re.compile(r"^\s*(?:[A-Z_][A-Z0-9_]*:|LBL\s+\S+)"),
                _fmt("#f8fafc" if dunkel else "#0f172a", fett=True),
            ),
            (
                # Keine Funktionsaufrufe wie Siemens WORKPIECE(...) oder CYCLE81(...) als Kommentar.
                re.compile(r";.*$|(?<![A-Za-z0-9_])\([^)]*\)|^\s*\*.*$"),
                _fmt("#86efac" if dunkel else "#2e7d32", kursiv=True),
            ),
        )

    def highlightBlock(self, text):  # noqa: N802 – Qt-Name
        for muster, fmt in self._regeln:
            for treffer in muster.finditer(text):
                self.setFormat(treffer.start(), treffer.end() - treffer.start(), fmt)


class ProgrammDialog(QtGui.QDialog):
    """Job, Maschine, Steuerung, Befehle, Vorschau, Datei – und „Speichern“."""

    offen = None  # für die Szenarien

    def __init__(self, jobs, job, eltern=None):
        super().__init__(eltern or FreeCADGui.getMainWindow())
        ProgrammDialog.offen = self
        self.jobs = list(jobs)
        self.job = job
        self.info = pp.Maschineninfo()
        self._maschinen = []  # [(Name, Pfad, Dokument)] – pp.maschinen_zur_wahl()
        self._ungespeichert = False  # die gewählte Maschine liegt in keiner Datei
        self.gespeichert = ""  # die zuletzt gespeicherte Datei – für „Ordner öffnen“
        self._teile = None  # die Abschnitte des Jobs, je gewählter Maschine einmal gerechnet
        self._ohne_kette = False  # eine Ebene ohne die Kette einer 5-Achs-Maschine gerechnet
        # Große Jobs rechnet ein Nebenrechner (programm_rechnen, P-2026-10-11-50): je ein Auftrag
        # für die Vorschau und fürs Speichern – das Fenster nimmt dabei Klicks an.
        self._auftraege = {}  # "vorschau" / "speichern" -> nebenrechner.Auftrag
        self._gross_fuer = (None, False)  # (Job, ab IM_HINTERGRUND_AB Sätzen?)
        self._fuellt = False
        self.haken = {}  # Haken der Einstellungen: Feld → QCheckBox (Szenarien)
        self.felder = {}  # Befehle: Feld → (Name, Eingabe)
        self.glaetten_haken = {}  # Kennung → QCheckBox
        self.feld_toleranz = None
        self.setWindowTitle(tr("pp.titel"))
        fenster_merken(self, "Programm", (1180, 840))
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.addWidget(kopfzeile(tr("pp.titel"), "programm"))
        self._erklaer_zeilen = []  # die Erklärsätze der Einstellungen (_erklaer)
        self._vorschau_text = None  # die gezeigte Vorschau – für „was hat sich geändert“
        self._zeige_aenderung = False  # die nächste Vorschau markiert, was anders ist
        self.kopf_erklaerung = QtGui.QLabel(tr("pp.erklaerung"))
        self.kopf_erklaerung.setWordWrap(True)
        aufbau.addWidget(self.kopf_erklaerung)
        self.kopf_erklaerung.setVisible(erklaerungen_an())

        raster = QtGui.QGridLayout()
        self.wahl_job = QtGui.QComboBox()
        for j in self.jobs:
            self.wahl_job.addItem(j.Label)
        self.wahl_job.currentIndexChanged.connect(self._job_gewaehlt)
        raster.addWidget(QtGui.QLabel(tr("pp.job")), 0, 0)
        raster.addWidget(self.wahl_job, 0, 1)
        self.wahl_maschine = QtGui.QComboBox()
        self.wahl_maschine.setToolTip(tr("pp.maschine.wahl.tooltip"))
        self.wahl_maschine.currentIndexChanged.connect(self._maschine_gewaehlt)
        self.maschine_text = QtGui.QLabel()
        self.maschine_text.setWordWrap(True)
        spalte = QtGui.QVBoxLayout()
        spalte.addWidget(self.wahl_maschine)
        spalte.addWidget(self.maschine_text)
        raster.addWidget(QtGui.QLabel(tr("pp.maschine")), 1, 0, QtCore.Qt.AlignTop)
        raster.addLayout(spalte, 1, 1)
        self.wahl_steuerung = QtGui.QComboBox()
        for kennung, s in pp.STEUERUNGEN.items():
            self.wahl_steuerung.addItem(s.name, kennung)
        self.wahl_steuerung.setToolTip(tr("pp.steuerung.tooltip"))
        self.wahl_steuerung.currentIndexChanged.connect(self._steuerung_gewaehlt)
        raster.addWidget(QtGui.QLabel(tr("pp.steuerung")), 2, 0)
        raster.addWidget(self.wahl_steuerung, 2, 1)
        # An der Stirnseite der Drehmaschine: wie C hilft, wo Y nicht reicht (stirnseite; Manuel,
        # 2026-10-05: „beides sollte auswählbar sein“) – je Job.
        from . import stirnseite as st

        self.wahl_stirn = QtGui.QComboBox()
        self.wahl_stirn.addItem(tr("pp.stirn.mit"), st.MIT)
        self.wahl_stirn.addItem(tr("pp.stirn.schritte"), st.SCHRITTE)
        self.wahl_stirn.setToolTip(tr("pp.stirn.tooltip"))
        self.wahl_stirn.currentIndexChanged.connect(self._stirn_gewaehlt)
        self.stirn_titel = QtGui.QLabel(tr("pp.stirn"))
        raster.addWidget(self.stirn_titel, 3, 0)
        raster.addWidget(self.wahl_stirn, 3, 1)
        raster.setColumnStretch(1, 1)
        aufbau.addLayout(raster)
        # What does not fit in the job, with the button that fixes it (gui_meldungen).
        self.meldungen = MessageBar(self)
        self.meldungen.changed.connect(self._job_geaendert)
        aufbau.addWidget(self.meldungen)

        # Links die Einstellungen der Steuerung in Gruppen, rechts die Vorschau.
        teiler = QtGui.QSplitter(QtCore.Qt.Horizontal)
        links = QtGui.QWidget()
        links.setMinimumWidth(360)
        links_aufbau = QtGui.QVBoxLayout(links)
        links_aufbau.setContentsMargins(0, 0, 0, 0)
        self.einstellungen = QtGui.QScrollArea()
        # FreeCAD färbt den Dialog per Theme, während die Systempalette dunkel
        # bleiben kann. Der Rollbereich soll diesen Dialoghintergrund durchlassen.
        self.einstellungen.setStyleSheet("QScrollArea { background: transparent; }")
        self.einstellungen.setWidgetResizable(True)
        self.einstellungen.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        links_aufbau.addWidget(self.einstellungen, 1)
        self.knopf_zuruecksetzen = knopf(
            tr("pp.zuruecksetzen"), tr("pp.zuruecksetzen.tooltip"), self.zuruecksetzen
        )
        links_aufbau.addWidget(self.knopf_zuruecksetzen, 0, QtCore.Qt.AlignRight)
        teiler.addWidget(links)
        rechts = QtGui.QWidget()
        rechts_aufbau = QtGui.QVBoxLayout(rechts)
        rechts_aufbau.setContentsMargins(6, 0, 0, 0)
        rechts_aufbau.setSpacing(6)
        self._hinweis_banner = QtGui.QFrame()
        self._hinweis_banner.setObjectName("ppHinweisBanner")
        self._hinweis_banner.setStyleSheet(_hinweis_banner_stil())
        banner_aufbau = QtGui.QVBoxLayout(self._hinweis_banner)
        banner_aufbau.setContentsMargins(10, 6, 10, 6)
        self.hinweise = QtGui.QLabel()
        self.hinweise.setWordWrap(True)
        self.hinweise.setStyleSheet(f"color: {GELB};")
        self.hinweise.setTextFormat(QtCore.Qt.RichText)
        self.hinweise.linkActivated.connect(lambda ziel: self.feld_zeigen(ziel.split(":", 1)[1]))
        banner_aufbau.addWidget(self.hinweise)
        # „T3 sits on no tool drive“: straight to that station in “Edit machine”.
        self._ohne_antrieb = None  # (T, its spindle only lacks a number) – Programm.ohne_antrieb
        self.knopf_platz = knopf("", tr("pp.platz.tooltip"), self.platz_bearbeiten)
        self.knopf_platz.hide()
        banner_aufbau.addWidget(self.knopf_platz, 0, QtCore.Qt.AlignLeft)
        # Tilted planes without a swivel cycle: straight to the field for the work offset.
        self.knopf_nullpunkt = knopf(
            tr("el.knopf"), tr("el.knopf.tooltip"), self.nullpunkt_eintragen
        )
        self.knopf_nullpunkt.hide()
        banner_aufbau.addWidget(self.knopf_nullpunkt, 0, QtCore.Qt.AlignLeft)
        self._hinweis_banner.hide()
        rechts_aufbau.addWidget(self._hinweis_banner)
        kopf = QtGui.QHBoxLayout()
        kopf.addWidget(QtGui.QLabel(f"<b>{tr('pp.vorschau')}</b>"))
        kopf.addStretch(1)
        # Zeigen statt beschreiben: Was eine Einstellung bewirkt, steht gelb in der Vorschau.
        self.aenderung_text = QtGui.QLabel()
        self.aenderung_text.hide()
        kopf.addWidget(self.aenderung_text)
        self.knopf_kopieren = knopf(
            tr("pp.kopieren"), tr("pp.kopieren.tooltip"), self.vorschau_kopieren
        )
        self.knopf_kopieren.setStyleSheet("QPushButton { min-width: 0px; padding: 3px 10px; }")
        kopf.addWidget(self.knopf_kopieren)
        rechts_aufbau.addLayout(kopf)
        self.vorschau = QtGui.QPlainTextEdit()
        self.vorschau.setReadOnly(True)
        schrift = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont)
        self.vorschau.setFont(schrift)
        self.vorschau.setLineWrapMode(QtGui.QPlainTextEdit.NoWrap)
        self._hervorheber = _NcHervorheber(self.vorschau.document(), self.vorschau)
        rechts_aufbau.addWidget(self.vorschau, 1)
        teiler.addWidget(rechts)
        teiler.setStretchFactor(0, 5)
        teiler.setStretchFactor(1, 6)
        teiler.setSizes([460, 680])
        aufbau.addWidget(teiler, 1)

        zeile = QtGui.QHBoxLayout()
        # Die Programmnummer je Job (Fanuc, Haas, Mazak „O1234“) – nur, wo der Kopf eine hat.
        self.text_nummer = QtGui.QLabel(tr("pp.nummer"))
        self.text_nummer.setToolTip(tr("pp.nummer.tooltip"))
        zeile.addWidget(self.text_nummer)
        self.feld_nummer = QtGui.QSpinBox()
        self.feld_nummer.setToolTip(tr("pp.nummer.tooltip"))
        self.feld_nummer.valueChanged.connect(self._nummer_geaendert)
        zeile.addWidget(self.feld_nummer)
        zeile.addWidget(QtGui.QLabel(tr("pp.datei")))
        self.feld_datei = QtGui.QLineEdit()
        # Klartext: der Name im BEGIN/END PGM folgt der Datei – die Vorschau zeigt ihn neu.
        self.feld_datei.editingFinished.connect(self._datei_geaendert)
        zeile.addWidget(self.feld_datei, 1)
        knopf_datei = knopf("…", tr("pp.datei.waehlen"), self._datei_waehlen)
        knopf_datei.setStyleSheet("QPushButton { min-width: 0px; padding: 4px 10px; }")
        zeile.addWidget(knopf_datei)
        aufbau.addLayout(zeile)
        self.ergebnis = QtGui.QLabel()
        self.ergebnis.setWordWrap(True)
        aufbau.addWidget(self.ergebnis)
        knoepfe = knopfleiste_beschriften(QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Close))
        # Nach dem Speichern: der Ordner im Dateimanager – zum Kopieren auf Stick oder Freigabe.
        self.knopf_ordner = knoepfe.addButton(tr("pp.ordner"), QtGui.QDialogButtonBox.ActionRole)
        self.knopf_ordner.setToolTip(tr("pp.ordner.tooltip"))
        self.knopf_ordner.clicked.connect(self.ordner_oeffnen)
        self.knopf_ordner.hide()
        self.knopf_speichern = knoepfe.addButton(
            tr("pp.speichern"), QtGui.QDialogButtonBox.ActionRole
        )
        self.knopf_speichern.setToolTip(tr("pp.speichern.tooltip"))
        self.knopf_speichern.setStyleSheet(primaer_knopf_stil())
        self.knopf_speichern.clicked.connect(self.speichern)
        knoepfe.rejected.connect(self.reject)
        aufbau.addWidget(knoepfe)
        ruhiges_mausrad(self)
        self.wahl_job.setCurrentIndex(max(0, self.jobs.index(job) if job in self.jobs else 0))
        self._job_gewaehlt(self.wahl_job.currentIndex())

    # --- Job, Maschine, Steuerung ---------------------------------------------------------

    def _job_gewaehlt(self, index):
        if not 0 <= index < len(self.jobs):
            return
        self.job = self.jobs[index]
        from .gui_reichweite import job_merken

        job_merken(self.job)
        self._fuellt = True
        try:
            self._maschinen_fuellen()
            kennung = steuerung_des_jobs(self.job)
            self.wahl_steuerung.setCurrentIndex(max(0, self.wahl_steuerung.findData(kennung)))
        finally:
            self._fuellt = False
        self._steuerung_gewaehlt()

    def _maschinen_fuellen(self, bearbeitet=None):
        """Die Maschinen zur Wahl – gewählt die, die sich der Job gemerkt hat; hat er keine, die
        erste offene (auch ungespeichert); sonst „keine“. `bearbeitet` (name, file, document): the
        machine just edited instead – found by its document, else its file, by name only if neither
        is there: two machines may have the same name."""
        self._maschinen = pp.maschinen_zur_wahl()
        pfad = rw.gemerkte_maschine(self.job)
        gleich = [lambda _n, p, _d: msp.gleiche_datei(p, pfad)]
        if bearbeitet is not None:
            name_b, datei_b, dok_b = bearbeitet
            gleich = [
                lambda _n, _p, d: d is not None and d is dok_b,
                lambda _n, p, _d: msp.gleiche_datei(p, datei_b),
                lambda n, _p, _d: n == name_b,
                *gleich,
            ]
        gewaehlt = next(
            (k for passt in gleich for k, e in enumerate(self._maschinen) if passt(*e)), None
        )
        if gewaehlt is None and pfad and os.path.isfile(pfad):
            self._maschinen.append((os.path.splitext(os.path.basename(pfad))[0], pfad, None))
            gewaehlt = len(self._maschinen) - 1
        if gewaehlt is None:
            gewaehlt = next(
                (k for k, (_n, _p, d) in enumerate(self._maschinen) if d is not None), None
            )
        self.wahl_maschine.blockSignals(True)
        try:
            self.wahl_maschine.clear()
            self.wahl_maschine.addItem(tr("pp.maschine.keine_wahl"))
            for name, pfad_, dok in self._maschinen:
                if dok is not None and not pfad_:
                    name = f"{name} – {tr('pp.maschine.nicht_gespeichert')}"
                self.wahl_maschine.addItem(name)
            self.wahl_maschine.setCurrentIndex(0 if gewaehlt is None else gewaehlt + 1)
        finally:
            self.wahl_maschine.blockSignals(False)
        self._maschine_gewaehlt()

    def maschine_waehlen(self, name):
        """Wählt die Maschine mit diesem Namen (wie in der Liste, ohne Zusatz) – für die
        Szenarien; gibt zurück, ob es sie gibt."""
        for k, (n, _p, _d) in enumerate(self._maschinen):
            if n == name:
                self.wahl_maschine.setCurrentIndex(k + 1)
                return True
        return False

    def _maschine_gewaehlt(self, *_):
        """Was der Postprozessor von der gewählten Maschine weiß; gewählt mit Datei, merkt sich
        der Job sie (wie beim Prüfen)."""
        k = self.wahl_maschine.currentIndex() - 1
        self._ungespeichert = False
        self._teile = None
        if 0 <= k < len(self._maschinen):
            _name, pfad, dok = self._maschinen[k]
            if dok is not None:
                self.info = pp.maschineninfo_dokument(dok)
            else:
                self.info = pp.maschineninfo_datei(pfad)
            self._ungespeichert = not pfad
            if pfad and not self._fuellt and self.job is not None:
                rw.merke_maschine(self.job, pfad)
        else:
            self.info = pp.Maschineninfo()
        self.maschine_text.setText(self._maschine_beschreiben())
        self._stirn_zeigen()
        if not self._fuellt:
            self._einstellungen_bauen()
            self.vorschau_rechnen()

    def _stirn_zeigen(self):
        """Die Wahl für die Stirnseite – nur an einer Drehmaschine mit C an der Hauptspindel,
        gewählt, was sich der Job gemerkt hat."""
        from . import stirnseite as st

        da = self.info.stirn is not None and self.job is not None
        self.stirn_titel.setVisible(da)
        self.wahl_stirn.setVisible(da)
        if da:
            self.wahl_stirn.blockSignals(True)
            try:
                self.wahl_stirn.setCurrentIndex(
                    max(0, self.wahl_stirn.findData(st.modus(self.job)))
                )
            finally:
                self.wahl_stirn.blockSignals(False)

    def _stirn_gewaehlt(self, *_):
        from . import stirnseite as st

        if self.job is None or self._fuellt:
            return
        st.setze_modus(self.job, self.wahl_stirn.currentData() or st.MIT)
        self._teile = None  # die Abschnitte neu – sie tragen den Modus
        self.vorschau_rechnen()

    def _maschine_beschreiben(self):
        i = self.info
        if not i.name:
            return tr("pp.maschine.keine")
        teile = [tr("pp.maschine.drehen") if i.drehmaschine else tr("pp.maschine.fraesen")]
        if i.drehmaschine:
            teile.append(tr("pp.maschine.x_d") if i.x_durchmesser else tr("pp.maschine.x_r"))
        rundachsen = dict(i.rundachsen)
        if i.drehmaschine and (i.hauptspindel_name or "C" in rundachsen):
            teile.append(
                tr(
                    "pp.maschine.hauptspindel",
                    s=i.hauptspindel_name or "–",
                    c=rundachsen.pop("C", "–"),
                )
            )
        for buchstabe, name in sorted(rundachsen.items()):
            teile.append(tr("pp.maschine.rundachse", buchstabe=buchstabe, name=name))
        # Wie die Rundachsen zählen (Manuel, 2026-10-05: „dass die Leute die Möglichkeiten
        # haben, die sie benötigen, um richtig einstellen zu können“).
        nach_din = [n for b, n in sorted(i.rundachsen.items()) if i.nach_din.get(b, True)]
        gegen_din = [n for b, n in sorted(i.rundachsen.items()) if not i.nach_din.get(b, True)]
        if nach_din:
            teile.append(tr("pp.maschine.nach_din", achsen=", ".join(nach_din)))
        if gegen_din:
            teile.append(tr("pp.maschine.gegen_din", achsen=", ".join(gegen_din)))
        if i.angetrieben:
            je_antrieb = {}
            for t, n in sorted(i.angetrieben.items()):
                je_antrieb.setdefault(n, []).append(t)
            plaetze = ", ".join(
                (f"T{t[0]}" if len(t) == 1 else f"T{t[0]}…T{t[-1]}")
                + f" → S{n}"
                + (f" ({i.antrieb_c[n]})" if n in i.antrieb_c else "")
                for n, t in je_antrieb.items()
            )
            teile.append(tr("pp.maschine.angetrieben", plaetze=plaetze))
        if i.wechselpunkt:
            punkt = " ".join(
                f"{b} {(w * 2.0 if b == 'X' and i.drehmaschine and i.x_durchmesser else w):g}"
                for b, w in sorted(i.wechselpunkt.items())
            )
            bezug = "WKS" if i.wechsel_wks else "MKS"
            teile.append(tr("pp.maschine.wechselpunkt", punkt=punkt, bezug=bezug))
        else:
            teile.append(tr("pp.maschine.ohne_wechselpunkt"))
        text = f"{i.name} – " + " · ".join(teile)
        if self._ungespeichert:
            text += "\n" + tr("pp.maschine.ungespeichert")
        return text

    def kennung(self):
        return self.wahl_steuerung.currentData() or pp.VORGABE

    def steuerung(self):
        return pp.steuerung(self.kennung(), gespeicherte_aenderungen(self.kennung()))

    def _steuerung_gewaehlt(self, *_):
        if not self._fuellt:
            steuerung_merken(self.job, self.kennung())
        self._einstellungen_bauen()
        self.feld_datei.setText(datei_vorschlag(self.job, self.steuerung()))
        self.vorschau_rechnen()

    def _nummer_zeigen(self):
        """Das Feld Programmnummer: nur, wenn der Kopf der Steuerung eine hat ({nummer}), mit ihrer
        höchsten Nummer und der des Jobs."""
        s = self.steuerung()
        da = bool(s.programmnummer_max) and "{nummer" in s.kopf + s.kopf_drehmaschine
        self.text_nummer.setVisible(da)
        self.feld_nummer.setVisible(da)
        if da:
            self.feld_nummer.blockSignals(True)
            self.feld_nummer.setRange(1, s.programmnummer_max)
            self.feld_nummer.setValue(min(programmnummer_des_jobs(self.job), s.programmnummer_max))
            self.feld_nummer.blockSignals(False)

    def _nummer_geaendert(self, wert):
        programmnummer_merken(self.job, wert)
        self.vorschau_rechnen()

    # --- Einstellungen ------------------------------------------------------------------

    def _zeigen(self, feld):
        """Gilt die Einstellung an der gewählten Maschine? Drehmaschine oder Fräse, der
        Wechselpunkt in MKS oder WKS."""
        drehen = self.info.drehmaschine
        if (feld in NUR_DREHEN and not drehen) or (feld in NUR_FRAESEN and drehen):
            return False
        if feld in HOBELN_FELDER:
            # Nur, wo der Job hobelt – sonst wären es sechs Zeilen, die nichts bewirken.
            # An der Drehmaschine richtet der Werkzeugantrieb die Klinge aus (werkzeug_…), an der
            # Fräse die Spindel (spindel_…); der Haken „Spindel als Rundachse“ gilt für beide.
            s = self.steuerung()
            if s.dialekt == "mpr" or not self._hat_hobeln():
                return False
            if feld != "spindel_achse" and feld.startswith("spindel_") == drehen:
                return False
            if feld == "spindel_m20":
                return s.dialekt == "klartext"  # M19 oder M20: nur Heidenhain (Zyklus 13)
            if feld.endswith(("_achse_ein", "_achse_satz", "_achse_aus")):
                return not pp.spindel_achse_grund(s)  # wo es nicht geht: nur der graue Haken
            return True
        if feld in NUR_GCODE and self.steuerung().dialekt == "klartext":
            return False
        if feld in NUR_KLARTEXT and self.steuerung().dialekt != "klartext":
            return False
        if feld == "leerzeichen":
            return self.steuerung().ohne_leerzeichen_moeglich
        if feld in ("nullpunkt_setzen", "nullpunkt", "nullpunkt_weitere"):
            # woodWOP kennt kein G54; der Klartext wählt jeden Bezugspunkt mit Zyklus 247.
            dialekt = self.steuerung().dialekt
            return dialekt != "mpr" and not (feld == "nullpunkt_weitere" and dialekt == "klartext")
        if feld in ("gewinde_synchron", "gewinde_ausgleich"):
            # Nur, wo synchron und mit Ausgleichsfutter verschieden geschrieben wird (Haas nicht).
            return self.steuerung().gewinde_waehlbar()
        if feld in ("transmit", "transmit_ein", "transmit_aus"):
            # Nur, wo die Vorlage die Transformation kennt (Siemens): Fanuc G12.1 und Haas G112
            # fahren X und C mit X je nach Parameter im Radius oder Durchmesser – nicht gebaut.
            return bool(pp.steuerung(self.kennung()).transmit_ein)
        if feld == "rohr_ungeschwenkt":
            # Nur, wo die Steuerung das Rohr im Futter unter ihrer 5-Achs-Transformation fahren
            # kann (Siemens TRAORI, Heidenhain M128) – vorbelegt an
            # (postprozessor.Steuerung.rohr_ungeschwenkt).
            return bool(pp.steuerung(self.kennung()).rohr_transformation)
        if feld == "wechselpunkt_mks":
            return not self.info.wechsel_wks
        if feld == "wechselpunkt_wks":
            return self.info.wechsel_wks
        return True

    def _einstellungen_bauen(self):
        """Die Einstellungen der gewählten Steuerung, in Gruppen – neu je Steuerung und
        Maschine (nur, was dort gilt)."""
        s = self.steuerung()
        geaendert = gespeicherte_aenderungen(self.kennung())
        self.haken, self.felder, self.glaetten_haken = {}, {}, {}
        self.feld_toleranz = None
        inhalt = QtGui.QWidget()
        inhalt.setMinimumWidth(0)
        aufbau = QtGui.QVBoxLayout(inhalt)
        # Rechter Rand schützt Felder und „Erklärungen zeigen“ vor dem Rollbalken.
        aufbau.setContentsMargins(6, 6, 16, 6)
        self._erklaer_zeilen = []
        titel = QtGui.QLabel(f"<b>{tr('pp.einstellungen', steuerung=s.name)}</b>")
        titel.setToolTip(tr("pp.einstellungen.erklaerung"))
        # Umbrochen: „Einstellungen für Heidenhain TNC 640/620/320 (Klartext)“ (341 px) neben
        # „Erklärungen zeigen“ machte die Spalte 499 px breit bei 436 sichtbar – sie rollte zur
        # Seite, links und rechts abgeschnitten (szenario_hobeln, Bild 7, 15.11.).
        titel.setWordWrap(True)
        zeile = QtGui.QHBoxLayout()
        zeile.addWidget(titel, 1)
        self.haken_erklaerungen = QtGui.QCheckBox(tr("pp.erklaerungen.zeigen"))
        self.haken_erklaerungen.setToolTip(tr("pp.erklaerungen.zeigen.tooltip"))
        self.haken_erklaerungen.setChecked(erklaerungen_an())
        self.haken_erklaerungen.toggled.connect(self._erklaerungen_schalten)
        zeile.addWidget(self.haken_erklaerungen)
        aufbau.addLayout(zeile)
        self._erklaer(aufbau, tr("pp.einstellungen.erklaerung"))
        for gruppe, anker, felder in GRUPPEN:
            sichtbar = [f for f in felder if self._zeigen(f)]
            if gruppe != "glaetten" and not sichtbar:
                continue
            kasten = QtGui.QFrame()
            kasten.setFrameShape(QtGui.QFrame.StyledPanel)
            kasten_aufbau = QtGui.QVBoxLayout(kasten)
            kasten_aufbau.addWidget(kopfzeile(gruppen_titel(gruppe), "programm", anker))
            if gruppe == "glaetten":
                self._glaetten_bauen(kasten_aufbau, s, geaendert)
            for feld in sichtbar:
                if feld in pp.HAKEN:
                    self._haken_bauen(kasten_aufbau, feld, s, geaendert)
                else:
                    self._feld_bauen(kasten_aufbau, feld, s, geaendert)
            aufbau.addWidget(kasten)
        self._erklaer(aufbau, tr("pp.befehle.hinweis"))
        aufbau.addStretch(1)
        self.einstellungen.setWidget(inhalt)
        # setWidget schaltet die Qt-Hintergrundfüllung wieder ein; deshalb danach.
        inhalt.setAutoFillBackground(False)
        ruhiges_mausrad(inhalt)
        self._abhaengige_schalten()

    def _erklaer(self, aufbau, text, einruecken=False, farbe=None):
        """Ein Erklärsatz unter einer Einstellung – zu sehen nur mit dem Haken „Erklärungen
        zeigen“; sonst steht er als Tooltip an der Einstellung."""
        zeile = _erklaerung(text, einruecken, farbe)
        aufbau.addWidget(zeile)
        zeile.setVisible(erklaerungen_an())
        self._erklaer_zeilen.append(zeile)
        return zeile

    def _erklaerungen_schalten(self, an):
        _parameter().SetBool(ERKLAERUNGEN, bool(an))
        self.kopf_erklaerung.setVisible(bool(an))
        for zeile in self._erklaer_zeilen:
            zeile.setVisible(bool(an))

    def _haken_bauen(self, aufbau, feld, s, geaendert):
        name, erklaerung = pp.haken_text(feld)
        haken = QtGui.QCheckBox(name)
        haken.setChecked(bool(getattr(s, feld)))
        _fett(haken, feld in geaendert)
        haken.toggled.connect(lambda an, f=feld: self.option_setzen(f, bool(an)))
        haken.setToolTip(erklaerung)
        aufbau.addWidget(haken)
        self._erklaer(aufbau, erklaerung, einruecken=True)
        self.haken[feld] = haken
        if feld == "spindel_achse":
            grund = pp.spindel_achse_grund(s)
            if grund:
                # Grau, mit dem Grund in einem Satz darunter (immer zu sehen – sonst fragte man,
                # warum der Haken nicht geht).
                haken.setEnabled(False)
                haken.setToolTip(grund)
                aufbau.addWidget(_erklaerung(grund, True, GELB))
            elif not pp.STEUERUNGEN[s.kennung].spindel_achse_satz:
                self._erklaer(aufbau, tr("pp.haken.spindel_achse.eintragen"), True, GELB)

    def _hat_hobeln(self):
        """Hobelt der Job eine Dichtnut (hobeln.ist_hobeln) – gemerkt je Job."""
        if getattr(self, "_hobeln_fuer", (None, False))[0] is not self.job:
            self._hobeln_fuer = (self.job, _hobelt(self.job))
        return self._hobeln_fuer[1]

    def _feld_bauen(self, aufbau, feld, s, geaendert):
        name, erklaerung = pp.feld_text(feld)
        titel = QtGui.QLabel(name)
        _fett(titel, feld in geaendert)
        farbe = None
        if feld in s.vom_hersteller:
            titel.setStyleSheet(f"color: {GELB};")
            erklaerung = f"{erklaerung} {tr('pp.feld.hersteller')}"
            farbe = GELB
        if feld == "spindel_achse_satz" and pp.spindel_achse_warnung(s):
            erklaerung = f"{erklaerung} {pp.spindel_achse_warnung(s)}"  # Fanuc: Roll-over
        text = getattr(s, feld).replace("\n", " | ")
        schrift = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont)
        if feld == "wechselpunkt_mks" and s.wechselpunkt_vorschlaege:
            # Zur Wahl, was die Steuerung dafür hat (Siemens: SUPA, F_HOME, G75), frei änderbar.
            eingabe = QtGui.QComboBox()
            eingabe.setEditable(True)
            eingabe.addItems(list(s.wechselpunkt_vorschlaege))
            eingabe.setEditText(text)
            eingabe.lineEdit().setFont(schrift)
            eingabe.activated.connect(
                lambda _i, f=feld, e=eingabe: self._eingabe_fertig(f, e.currentText())
            )
            eingabe.lineEdit().editingFinished.connect(
                lambda f=feld, e=eingabe: self._eingabe_fertig(f, e.currentText())
            )
        else:
            eingabe = QtGui.QLineEdit(text)
            eingabe.setFont(schrift)
            eingabe.editingFinished.connect(
                lambda f=feld, e=eingabe: self._eingabe_fertig(f, e.text())
            )
        # Ein langer Befehl zeigt seinen Anfang („O{nummer:04d} …“), nicht sein Ende.
        zeile = eingabe.lineEdit() if isinstance(eingabe, QtGui.QComboBox) else eingabe
        zeile.setCursorPosition(0)
        eingabe.setToolTip(erklaerung)
        titel.setToolTip(erklaerung)
        aufbau.addWidget(titel)
        aufbau.addWidget(eingabe)
        self._erklaer(aufbau, erklaerung, farbe=farbe)
        self.felder[feld] = (titel, eingabe)

    def _glaetten_bauen(self, aufbau, s, geaendert):
        if not s.glaetten_angebot:
            aufbau.addWidget(_erklaerung(tr("pp.glaetten.keine")))
            return
        an = {g.kennung for g in s.glaetten_an()}
        for g in s.glaetten_angebot:
            name, erklaerung = pp.glaetten_text(s.kennung, g.kennung)
            haken = QtGui.QCheckBox(name)
            haken.setChecked(g.kennung in an)
            _fett(haken, "glaetten" in geaendert and (g.kennung in an) != g.an)
            haken.toggled.connect(lambda _an: self._glaetten_umgeschaltet())
            haken.setToolTip(erklaerung)
            aufbau.addWidget(haken)
            self._erklaer(aufbau, erklaerung, einruecken=True)
            if g.option:
                aufbau.addWidget(_erklaerung(tr("pp.option.erklaerung"), True, GELB))
            self.glaetten_haken[g.kennung] = haken
        if any("{toleranz}" in g.befehl for g in s.glaetten_angebot):
            zeile = QtGui.QHBoxLayout()
            beschriftung = QtGui.QLabel(tr("pp.glaetten.toleranz"))
            _fett(beschriftung, "toleranz" in geaendert)
            zeile.addWidget(beschriftung)
            feld = QtGui.QDoubleSpinBox()
            feld.setLocale(zahlenformat())
            feld.setDecimals(3)
            feld.setRange(*pp.TOLERANZ_BEREICH)
            feld.setSingleStep(0.005)
            feld.setSuffix(" mm")
            feld.setValue(s.toleranz)
            feld.valueChanged.connect(lambda wert: self.option_setzen("toleranz", float(wert)))
            zeile.addWidget(feld)
            zeile.addStretch(1)
            aufbau.addLayout(zeile)
            self._erklaer(aufbau, tr("pp.glaetten.toleranz.erklaerung"))
            self.feld_toleranz = feld

    def _abhaengige_schalten(self):
        """Befehle, deren Haken aus ist, sind grau – sie stehen dann nicht im Programm."""
        for feld, (titel, eingabe) in self.felder.items():
            haken = self.haken.get(HAKEN_VON.get(feld))
            an = haken is None or haken.isChecked()
            titel.setEnabled(an)
            eingabe.setEnabled(an)

    def _eingabe_fertig(self, feld, text):
        text = text.replace(" | ", "\n")
        if text != getattr(self.steuerung(), feld):
            self.befehl_setzen(feld, text)

    def _glaetten_umgeschaltet(self):
        self.option_setzen(
            "glaetten", [k for k, haken in self.glaetten_haken.items() if haken.isChecked()]
        )

    def befehl_setzen(self, feld, text):
        """Ändert einen Befehl der gewählten Steuerung (gemerkt je Steuerung)."""
        self.option_setzen(feld, text)
        if feld in self.felder:
            titel, eingabe = self.felder[feld]
            _fett(titel, feld in gespeicherte_aenderungen(self.kennung()))
            gezeigt = getattr(self.steuerung(), feld).replace("\n", " | ")
            if isinstance(eingabe, QtGui.QComboBox):
                eingabe.setEditText(gezeigt)
                eingabe.lineEdit().setCursorPosition(0)
            elif eingabe.text() != gezeigt:
                eingabe.setText(gezeigt)
                eingabe.setCursorPosition(0)  # wieder der Anfang des Befehls, nicht sein Ende

    def option_setzen(self, feld, wert):
        """Ändert eine Einstellung der gewählten Steuerung – Befehl, Haken, Toleranz oder die
        Liste der Befehle zum Glätten; gleich wie vorbelegt: nicht gemerkt."""
        vorgabe_s = pp.STEUERUNGEN[self.kennung()]
        if feld == "glaetten":
            vorgabe = [g.kennung for g in vorgabe_s.glaetten_angebot if g.an]
            gleich = sorted(wert) == sorted(vorgabe)
        elif feld == "toleranz":
            gleich = abs(float(wert) - vorgabe_s.toleranz) < 1e-9
        else:
            gleich = wert == getattr(vorgabe_s, feld)
        aenderungen = gespeicherte_aenderungen(self.kennung())
        if gleich:
            aenderungen.pop(feld, None)
        else:
            aenderungen[feld] = list(wert) if feld == "glaetten" else wert
        aenderungen_merken(self.kennung(), aenderungen)
        if feld in self.haken:
            _fett(self.haken[feld], not gleich)
        self._abhaengige_schalten()
        self._zeige_aenderung = True  # die Vorschau zeigt gelb, was diese Einstellung bewirkt
        self.vorschau_rechnen()

    def zuruecksetzen(self):
        """Alle Einstellungen der gewählten Steuerung wie vorbelegt."""
        aenderungen_merken(self.kennung(), {})
        self._einstellungen_bauen()
        self.vorschau_rechnen()

    # --- Vorschau und Speichern ---------------------------------------------------------

    def _programm(self, vorschau=None):
        if self._teile is None:
            k = self.wahl_maschine.currentIndex() - 1
            gewaehlt = self._maschinen[k] if 0 <= k < len(self._maschinen) else None
            self._teile, self._ohne_kette = _abschnitte_und_kette(self.job, gewaehlt)
        s = self.steuerung()
        programm = pp.programm(
            self._teile,
            s,
            self.info,
            self.job.Label,
            vorschau,
            datei=self.feld_datei.text().strip(),
            rohteil=_rohteil(self.job),
            einrichten=ne.einrichten_text(self.job),
            nummer=programmnummer_des_jobs(self.job),
        )
        if self._ohne_kette and not (s.schwenkzyklus and s.schwenken):
            # Sonst stillschweigend: der gedachte Tisch A, C um den Nullpunkt (schwenken).
            programm.hinweise.append(tr("pp.hinweis.ebene_ohne_kette"))
        programm.hinweise.extend(pr.nullpunkt_hinweis(self.job, self._teile, s))
        return programm

    def _gross(self):
        """Rechnet ein Nebenrechner (ab programm_rechnen.IM_HINTERGRUND_AB Sätzen im Job)?"""
        from . import nebenrechner as nr

        if self.job is None:
            return False
        job, gross = self._gross_fuer
        if job is not self.job:
            gross = _saetze_im_job(self.job) >= pr.IM_HINTERGRUND_AB
            self._gross_fuer = (self.job, gross)
        return gross and nr.pool().verfuegbar()

    def _im_hintergrund(self, art, vorschau, nachlesen, fertig):
        """Gibt programm_rechnen.programm einem Nebenrechner (der Auftrag `art` davor endet);
        `fertig(Ergebnis)` bekommt seine Antwort – None, wenn er scheiterte. False ohne Pool."""
        from . import nebenrechner as nr

        self._abbrechen(art)
        k = self.wahl_maschine.currentIndex() - 1
        gewaehlt = self._maschinen[k] if 0 <= k < len(self._maschinen) else None
        pool = nr.pool()
        try:
            maschine = None
            if gewaehlt is not None:
                _name, pfad, dok = gewaehlt
                maschine = pool.kopie(dok, wiederverwenden=True) if dok is not None else pfad
            auftrag = pool.auftrag(
                "programm_rechnen",
                "programm",
                pool.kopie(self.job.Document, wiederverwenden=True),
                self.job.Name,
                maschine,
                self.steuerung(),
                self.info,
                vorschau,
                datei=self.feld_datei.text().strip(),
                rohteil=_rohteil(self.job),
                nachlesen=nachlesen,
                nummer=programmnummer_des_jobs(self.job),
            )
        except nr.Fehler:
            return False
        auftrag.bei_fertig = lambda a: self._angekommen(art, a, fertig)
        self._auftraege[art] = auftrag
        return True

    def _angekommen(self, art, auftrag, fertig):
        if self._auftraege.get(art) is not auftrag:
            return  # abgelöst
        del self._auftraege[art]
        if auftrag.fehler is None:
            fertig(auftrag.ergebnis)
        elif not auftrag.abgebrochen:
            FreeCAD.Console.PrintWarning(
                f"CAM-Addon: Programm auf dem Nebenrechner gescheitert, rechne hier: "
                f"{auftrag.fehler}\n"
            )
            fertig(None)

    def _abbrechen(self, art=None):
        """Nimmt einen laufenden Auftrag (`art`, ohne: alle) zurück."""
        for name in [art] if art else list(self._auftraege):
            auftrag = self._auftraege.pop(name, None)
            if auftrag is not None and not auftrag.erledigt:
                auftrag.abbrechen()

    def rechnet(self):
        """Rechnet gerade ein Nebenrechner für das Fenster? (Für die Szenarien.)"""
        return bool(self._auftraege)

    def vorschau_rechnen(self):
        if self.job is None:
            return
        self.meldungen.show_for(self.job)
        self._nummer_zeigen()
        if self._gross() and self._im_hintergrund(
            "vorschau", VORSCHAU_SAETZE, False, self._vorschau_angekommen
        ):
            self.vorschau.setPlainText(tr("pp.rechnet"))
            self.ergebnis.setText("")
            return
        programm = self._programm(VORSCHAU_SAETZE)
        self._vorschau_zeigen(programm.text, programm.hinweise, programm.ohne_antrieb)

    def _job_geaendert(self):
        """A button of the messages changed the job: read it again."""
        self._teile = None
        self._gross_fuer = (None, False)
        self.vorschau_rechnen()

    def _vorschau_angekommen(self, ergebnis):
        if ergebnis is None:  # der Nebenrechner scheiterte: hier
            programm = self._programm(VORSCHAU_SAETZE)
            self._vorschau_zeigen(programm.text, programm.hinweise, programm.ohne_antrieb)
            return
        text = "\n".join(ergebnis["zeilen"]) + "\n"
        self._vorschau_zeigen(text, ergebnis["hinweise"], ergebnis["ohne_antrieb"])

    def _vorschau_zeigen(self, text, hinweise, ohne_antrieb=()):
        vorher = self._vorschau_text if self._zeige_aenderung else None
        self._zeige_aenderung = False
        self.vorschau.setPlainText(text)
        self._vorschau_text = text
        self._aenderung_markieren(vorher, text)
        self.hinweise.setText("<br>".join(self._hinweis_html(h) for h in hinweise))
        self._hinweis_banner.setVisible(bool(hinweise))
        self.hinweise.setVisible(bool(hinweise))
        self.knopf_nullpunkt.setVisible(tr("el.hinweis") in hinweise)
        self._ohne_antrieb = ohne_antrieb[0] if ohne_antrieb else None
        if self._ohne_antrieb is not None:
            platz, ohne_nummer = self._ohne_antrieb
            self.knopf_platz.setText(
                tr("pp.platz.spindel") if ohne_nummer else tr("pp.platz.eintragen", t=platz)
            )
        self.knopf_platz.setVisible(self._ohne_antrieb is not None)
        self.ergebnis.setText("")

    def platz_bearbeiten(self):
        """The button at “T3 sits on no tool drive”: “Edit machine” at the station of the tool – or at
        its spindle, if only the number in the NC name is missing. After OK the program is written
        anew."""
        from . import gui_maschinen

        k = self.wahl_maschine.currentIndex() - 1
        if self._ohne_antrieb is None or not 0 <= k < len(self._maschinen):
            return
        name, pfad, dok = self._maschinen[k]
        platz, ohne_nummer = self._ohne_antrieb

        def danach(dokument):
            try:
                self._maschinen_fuellen((name, pfad, dokument))
                self.raise_()
            except RuntimeError:  # the window was closed meanwhile
                pass

        gui_maschinen.platz_bearbeiten(self, pfad, dok, platz, ohne_nummer, danach)

    def _hinweis_html(self, hinweis):
        """A note – with a link to the setting it asks for: a command the machine builder decides, or
        the missing one for the coolant."""
        from . import werkzeuge as wz

        s = self.steuerung()
        satz = html.escape(hinweis, quote=False).replace("\n", "<br>")
        for feld in self.felder:
            name = pp.feld_text(feld)[0]
            gemeint = feld in s.vom_hersteller and hinweis == tr(
                "pp.hinweis.hersteller", befehl=name, steuerung=s.name
            )
            if feld in ("kuehlung_innen", "kuehlung_luft"):
                art = wz.kuehlart_text(feld.split("_")[1])
                gemeint = gemeint or hinweis == tr(
                    "pp.hinweis.kuehlung_fehlt", art=art, feld=name, steuerung=s.name
                )
            if gemeint:
                return f"{satz} {verweis(f'feld:{feld}', html.escape(tr('pp.feld.zeigen')))}"
        return satz

    def feld_zeigen(self, feld):
        """Scrolls the settings on the left to `feld` and puts the cursor into it."""
        titel, eingabe = self.felder[feld]
        blaettere_zu(titel)
        eingabe.setFocus()

    def nullpunkt_eintragen(self):
        """The button at “the planes hang on the work offset”: “Check on the machine” at its field.
        This window steps aside and comes back with the new program when that one closes."""
        from . import gui_reichweite

        def danach():
            try:
                if ProgrammDialog.offen not in (None, self):
                    self.close()  # meanwhile written anew from “Check on the machine”
                    return
                self.show()
                self.raise_()
                ProgrammDialog.offen = self
                self._teile = None
                self._zeige_aenderung = True
                self.vorschau_rechnen()
            except (RuntimeError, ReferenceError):  # the window or the document is gone
                pass

        if gui_reichweite.nullpunkt_eintragen(self.jobs, self.job, danach):
            self.hide()

    def vorschau_kopieren(self):
        """Kopiert die gezeigte NC-Vorschau in die Zwischenablage und bestätigt kurz am Knopf."""
        text = self.vorschau.toPlainText()
        if not text:
            return
        QtGui.QApplication.clipboard().setText(text)
        self.knopf_kopieren.setText(tr("pp.kopiert"))

        def zurueck():
            try:
                self.knopf_kopieren.setText(tr("pp.kopieren"))
            except RuntimeError:  # Dialog inzwischen geschlossen
                pass

        QtCore.QTimer.singleShot(1500, zurueck)

    def _aenderung_markieren(self, vorher, text):
        """Nach einer geänderten Einstellung: die Zeilen der Vorschau, die jetzt neu oder anders
        sind, gelb hinterlegt, die erste in Sicht – und daneben, wie viele es sind und wie viele
        entfallen. So zeigt das Fenster, was ein Haken bewirkt, statt es zu beschreiben. `vorher`
        None: nichts zu vergleichen (anderer Job, andere Steuerung)."""
        import difflib

        self.vorschau.setExtraSelections([])
        self.aenderung_text.hide()
        if vorher is None:
            return
        alt, neu = vorher.splitlines(), text.splitlines()
        zeilen, weg = [], 0
        vergleich = difflib.SequenceMatcher(None, alt, neu, autojunk=False)
        for art, i1, i2, j1, j2 in vergleich.get_opcodes():
            if art in ("replace", "insert"):
                zeilen.extend(range(j1, j2))
            if art in ("replace", "delete"):
                weg += max(0, (i2 - i1) - (j2 - j1))
        if not zeilen and not weg:
            self.aenderung_text.setText(tr("pp.aenderung.keine"))
            self.aenderung_text.show()
            return
        farbe = QtGui.QColor(aenderung_grund())
        marken = []
        dokument = self.vorschau.document()
        for nummer in zeilen:
            marke = QtGui.QTextEdit.ExtraSelection()
            marke.format.setBackground(farbe)
            marke.format.setProperty(QtGui.QTextFormat.FullWidthSelection, True)
            marke.cursor = QtGui.QTextCursor(dokument.findBlockByNumber(nummer))
            marken.append(marke)
        self.vorschau.setExtraSelections(marken)
        if zeilen:
            self.vorschau.setTextCursor(QtGui.QTextCursor(dokument.findBlockByNumber(zeilen[0])))
            self.vorschau.centerCursor()
        # Einzahl und Mehrzahl getrennt („1 Zeile“, nicht „1 Zeilen“); beides: die Sätze hintereinander.
        saetze = []
        if zeilen:
            saetze.append(
                tr("pp.aenderung.neu.eins", neu=1)
                if len(zeilen) == 1
                else tr("pp.aenderung.neu", neu=len(zeilen))
            )
        if weg or not zeilen:
            saetze.append(
                tr("pp.aenderung.weg.eins", weg=1) if weg == 1 else tr("pp.aenderung.weg", weg=weg)
            )
        satz = " ".join(saetze)
        self.aenderung_text.setText(satz)
        self.aenderung_text.show()

    def _datei_waehlen(self):
        s = self.steuerung()
        pfad, _filter = QtGui.QFileDialog.getSaveFileName(
            self, tr("pp.datei.waehlen"), self.feld_datei.text(), f"*{s.endung};;*"
        )
        if pfad:
            self.feld_datei.setText(pfad)
            self._datei_geaendert()

    def _datei_geaendert(self):
        if self.job is not None and self.steuerung().dialekt == "klartext":
            self.vorschau_rechnen()

    def speichern(self):
        """Schreibt das ganze Programm in die Datei; gibt den Pfad zurück (None, wenn es nicht
        ging – der Grund steht im Fenster)."""
        pfad = self.feld_datei.text().strip()
        if not pfad:
            self._datei_waehlen()
            pfad = self.feld_datei.text().strip()
            if not pfad:
                return None
        if self._gross() and self._im_hintergrund(
            "speichern", None, True, lambda e: self._speichern_angekommen(pfad, e)
        ):
            self.ergebnis.setStyleSheet("")
            self.ergebnis.setText(tr("pp.rechnet"))
            self.knopf_speichern.setEnabled(False)
            return None
        programm = self._programm()
        # Nachgelesen, wie die Steuerung es läse: Werkzeuglänge, Spindel, Vorschub, Kreise.
        befunde, saetze = pp.nachlesen(programm, self.steuerung(), self.info)
        groesse = pp.groesse_text(programm, self.steuerung())
        return self._schreiben(pfad, programm.zeilen, programm.saetze, befunde, saetze, groesse)

    def _speichern_angekommen(self, pfad, ergebnis):
        self.knopf_speichern.setEnabled(True)
        if ergebnis is None:  # der Nebenrechner scheiterte: hier
            programm = self._programm()
            befunde, saetze = pp.nachlesen(programm, self.steuerung(), self.info)
            groesse = pp.groesse_text(programm, self.steuerung())
            self._schreiben(pfad, programm.zeilen, programm.saetze, befunde, saetze, groesse)
            return
        self._schreiben(
            pfad,
            ergebnis["zeilen"],
            ergebnis["saetze"],
            ergebnis["befunde"],
            ergebnis["nachgelesen"],
            ergebnis["groesse"],
        )

    def _schreiben(self, pfad, zeilen, saetze_bewegung, befunde, saetze, groesse):
        """Schreibt die Zeilen in die Datei und sagt im Fenster, was gespeichert und was beim
        Nachlesen aufgefallen ist; gibt den Pfad zurück (None, wenn es nicht ging)."""
        try:
            # woodWOP (MPR) läuft unter Windows: dort CR LF.
            ende = "\r\n" if pfad.lower().endswith(".mpr") else "\n"
            with open(pfad, "w", encoding="utf-8", newline="\n") as datei:
                datei.write(ende.join(zeilen) + ende)
        except OSError as fehler:
            self.ergebnis.setText(tr("pp.fehler.speichern", fehler=str(fehler)))
            self.ergebnis.setStyleSheet(f"color: {farben.ROT};")
            return None
        steuerung_merken(self.job, self.kennung())
        datei_merken(self.job, pfad)
        self.gespeichert = pfad
        self.knopf_ordner.show()
        self.ergebnis.setStyleSheet(f"color: {farben.ROT};" if befunde else "")
        self.ergebnis.setText(
            tr("pp.gespeichert", datei=pfad, saetze=saetze_bewegung, zeilen=len(zeilen))
            + "\n"
            + pp.nachgelesen_text(befunde, saetze)
            + "".join("\n" + x for x in [groesse] if x)
        )
        return pfad

    def ordner_oeffnen(self):
        """Der Ordner der zuletzt gespeicherten Datei im Dateimanager des Systems."""
        ordner = os.path.dirname(self.gespeichert or self.feld_datei.text().strip())
        if ordner and os.path.isdir(ordner):
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(ordner))

    def done(self, ergebnis):
        ProgrammDialog.offen = None
        self._abbrechen()
        super().done(ergebnis)


def _saetze_im_job(job):
    """So viele Sätze haben die Operationen des Jobs (Path.Size – ohne die Sätze zu lesen)."""
    from . import job_schnittwerte as js

    anzahl = 0
    for op in js.operationen(job):
        pfad = getattr(op, "Path", None)
        anzahl += int(getattr(pfad, "Size", 0) or 0)
    return anzahl
