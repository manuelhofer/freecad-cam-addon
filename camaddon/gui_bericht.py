# SPDX-License-Identifier: LGPL-2.1-or-later
"""Der Bericht nach „An CAM übergeben“: was angekommen ist und was nicht.

Die Sätze stammen aus export.Bericht; hier werden sie nur gezeigt.
"""

from PySide import QtGui

from . import farben, symbol
from .gui_teile import knopfleiste_beschriften, neuer_look
from .sprache import tr

FENSTER_GROESSE = (540, 440)  # Breite, Höhe in Pixeln


class BerichtFenster(QtGui.QDialog):
    """Zeigt den Bericht einer Übergabe, dazu die gespeicherte Datei."""

    def __init__(self, eltern, name, bericht):
        super().__init__(eltern)
        self.setWindowTitle(tr("dialog.uebergeben"))
        self.setWindowIcon(QtGui.QIcon(symbol("camaddon.svg")))
        self.resize(*FENSTER_GROESSE)
        dunkel = farben.dunkel()
        hintergrund = "#23272e" if dunkel else "#ffffff"
        textfarbe = "#e2e8f0" if dunkel else "#1e293b"
        rand = "rgba(255, 255, 255, 34)" if dunkel else "rgba(0, 0, 0, 28)"
        self.text = QtGui.QTextBrowser()
        # Eigener Grund, Rand und Textfarbe nur im neuen Look – sonst zeichnet das Theme das Feld.
        neu = neuer_look()
        if neu:
            self.text.setStyleSheet(
                f"QTextBrowser {{ background-color: {hintergrund}; color: {textfarbe};"
                f" border: 1px solid {rand}; border-radius: 6px; padding: 10px 14px; }}"
            )
        farbe = f"color: {textfarbe}; " if neu else ""
        self.text.document().setDefaultStyleSheet(
            f"body {{ {farbe}font-size: 10pt; }}"
            "h4 { font-size: 10.5pt; margin-top: 10px; margin-bottom: 4px; }"
            "p, li { margin-bottom: 5px; }"
        )
        self.text.setHtml(_als_html(name, bericht))
        knoepfe = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Close)
        knopfleiste_beschriften(knoepfe)
        knoepfe.rejected.connect(self.close)
        aufbau = QtGui.QVBoxLayout(self)
        aufbau.setContentsMargins(12, 12, 12, 12)
        aufbau.setSpacing(8)
        aufbau.addWidget(self.text, 1)
        aufbau.addWidget(knoepfe)


def _als_html(name, bericht):
    """Erfolg und wo die Maschine in CAM steht, dann die drei Listen des Berichts."""
    return "".join(
        [
            f"<p><b>{tr('uebergeben.erfolg', name=name)}</b></p>",
            f"<p>{tr('uebergeben.wo')}</p>",
            _abschnitt(tr("uebergeben.angekommen"), bericht.uebertragen),
            _abschnitt(tr("uebergeben.pruefen"), bericht.zu_pruefen),
            _abschnitt(tr("uebergeben.nur_im_dokument"), bericht.nicht_uebertragen),
            f"<p><small>{tr('uebergeben.datei', datei=str(bericht.datei))}</small></p>",
        ]
    )


def _abschnitt(titel, saetze):
    """Überschrift mit Aufzählung – oder nichts, wenn es keine Sätze gibt."""
    if not saetze:
        return ""
    punkte = "".join(f"<li>{satz}</li>" for satz in saetze)
    return f"<h4>{titel}</h4><ul>{punkte}</ul>"
