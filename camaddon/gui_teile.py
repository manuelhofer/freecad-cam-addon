# SPDX-License-Identifier: LGPL-2.1-or-later
"""Kleine Bausteine, die die Dialoge des Addons teilen.

Fette Beschriftung für Pflichtfelder, Knopf, Feld mit Einheit, rote
Hinweiszeile und das Grau für gerechnete oder geerbte Werte – einmal hier,
damit jeder Dialog gleich aussieht (P-2026-09-25-54). Dazu das ruhige
Mausrad: Auswahllisten, Drehfelder und Regler verstellt es nur, wenn sie den
Fokus haben (ruhiges_mausrad) – blaettere_zu, das einen Abschnitt im
Aufgabenbereich nach oben holt, und kurze_liste für lange Auswahllisten.
Aufklapptext zeigt von einem langen Satz den kurzen Teil und die Begründung
erst auf „Warum?“.
"""

import contextlib
import html
import os
import re

from PySide import QtCore, QtGui

from . import farben
from .sprache import tr

# Hell oder dunkel nach dem Theme von FreeCAD (farben.py, P-2026-10-10-42).
GRAU = QtGui.QColor(farben.GRAU)  # gerechnete oder geerbte Werte
ROT = farben.ROT  # Hinweise, was fehlt oder nicht passt
LISTE_ZEILEN = 20  # so viele Einträge zeigt eine lange Auswahlliste auf einmal


def fett(text):
    """Beschriftung in Fettschrift – so sind Pflichtfelder markiert."""
    beschriftung = QtGui.QLabel(text)
    schrift = beschriftung.font()
    schrift.setBold(True)
    beschriftung.setFont(schrift)
    return beschriftung


def weiter(titel, text, knopf_text, aktion, eltern=None):
    """Eine Meldung, die den nächsten Schritt gleich anbietet: der Knopf `knopf_text` ruft
    `aktion()`, „Schließen“ lässt es. Statt „Zuerst X anlegen“ mit nur OK (Manuel, 2026-10-10:
    „ein Knopf ‚Anlegen‘ oder ‚Jetzt starten‘, so dass der Benutzer im Flow weitermachen kann“)."""
    meldung = QtGui.QMessageBox(eltern)
    meldung.setIcon(QtGui.QMessageBox.Information)
    meldung.setWindowTitle(titel)
    meldung.setText(text)
    los = meldung.addButton(knopf_text, QtGui.QMessageBox.AcceptRole)
    meldung.addButton(tr("weiter.schliessen"), QtGui.QMessageBox.RejectRole)
    meldung.setDefaultButton(los)
    meldung.exec()
    if meldung.clickedButton() is los:
        aktion()


def job_waehlen(titel, text, jobs, eltern=None):
    """Which of `jobs`? The last one – the newest – is preselected; None on "Cancel"."""
    frage = QtGui.QInputDialog(eltern)
    frage.setWindowTitle(titel)
    frage.setLabelText(text)
    frage.setComboBoxItems([job.Label for job in jobs])
    wahl = frage.findChild(QtGui.QComboBox)
    wahl.setCurrentIndex(len(jobs) - 1)
    frage.setOkButtonText(tr("weiter.los"))
    frage.setCancelButtonText(tr("weiter.schliessen"))
    return jobs[wahl.currentIndex()] if frage.exec() else None


def rueckfrage(eltern, titel, text, knoepfe=None, vorgabe=None):
    """Eine Rückfrage wie QMessageBox.question – gibt den gewählten Standardknopf zurück –, nur
    sind Ja / Nein / Speichern / Verwerfen / Abbrechen in der Sprache des Addons beschriftet:
    Qt nimmt sonst die Sprache von FreeCAD („Save / Discard / Cancel“ unter deutscher Frage)."""
    kasten = QtGui.QMessageBox
    meldung = kasten(eltern)
    meldung.setIcon(kasten.Question)
    meldung.setWindowTitle(titel)
    meldung.setText(text)
    meldung.setStandardButtons(knoepfe if knoepfe is not None else kasten.Yes | kasten.No)
    if vorgabe is not None:
        meldung.setDefaultButton(vorgabe)
    for welcher, text_knopf in (
        (kasten.Yes, tr("frage.ja")),
        (kasten.No, tr("frage.nein")),
        (kasten.Save, tr("frage.speichern")),
        (kasten.Discard, tr("frage.verwerfen")),
        (kasten.Cancel, tr("ws_hub.knopf.abbrechen")),
    ):
        k = meldung.button(welcher)
        if k is not None:
            k.setText(text_knopf)
    meldung.exec()
    gewaehlt = meldung.clickedButton()
    # Esc oder das Kreuz: wie bei Qt der Knopf zum Ablehnen.
    return meldung.standardButton(gewaehlt) if gewaehlt is not None else kasten.Cancel


def auswahl_fragen(eltern, titel, text, eintraege, aktuell=0, frei=False):
    """Wie QInputDialog.getItem – gibt (gewählter Text, bestätigt) zurück –, nur sind OK und
    Abbrechen in der Sprache des Addons beschriftet (Qt nähme die von FreeCAD)."""
    frage = QtGui.QInputDialog(eltern)
    frage.setWindowTitle(titel)
    frage.setLabelText(text)
    frage.setComboBoxItems(list(eintraege))
    frage.setComboBoxEditable(bool(frei))
    if 0 <= aktuell < len(eintraege):
        frage.setTextValue(eintraege[aktuell])
    frage.setOkButtonText(tr("frage.ok"))
    frage.setCancelButtonText(tr("ws_hub.knopf.abbrechen"))
    bestaetigt = frage.exec() == QtGui.QDialog.Accepted
    return frage.textValue(), bestaetigt


def knopf(text, tooltip, aktion):
    """Knopf, der `aktion()` ohne Argument aufruft; Enter in einem Feld löst ihn nicht aus."""
    k = QtGui.QPushButton(text)
    k.setToolTip(tooltip)
    k.setAutoDefault(False)
    k.clicked.connect(lambda: aktion())
    return k


def knopfleiste_beschriften(leiste):
    """Beschriftet OK / Anwenden / Abbrechen / Schließen einer QDialogButtonBox in der Sprache
    des Addons – sonst nimmt Qt die Sprache von FreeCAD („Cancel“ / „Close“ unter deutschen
    Feldern)."""
    box = QtGui.QDialogButtonBox
    for welcher, schluessel in (
        (box.Ok, "ws_hub.knopf.ok"),
        (box.Apply, "ws_hub.knopf.anwenden"),
        (box.Cancel, "ws_hub.knopf.abbrechen"),
        (box.Close, "weiter.schliessen"),
    ):
        k = leiste.button(welcher)
        if k is not None:
            k.setText(tr(schluessel))
    return leiste


def neuer_look():
    """Zeigen die Fenster den neuen Look (Karten, blauer Hauptknopf)? Nur mit dem Haken
    „Beta-Funktionen zeigen“ (Manuel, 2026-12-18: „die Verbesserungen in der GUI in die Beta“) –
    ohne ihn bleiben die gewohnten Fenster, wie sie waren. Der Look stammt aus Neons Fassung
    (P-2026-12-16-02 bis -53). Gefragt wird beim Aufbau eines Fensters: Nach dem Umschalten gilt
    er für jedes Fenster, das danach geöffnet wird."""
    erzwungen = os.environ.get("CAMADDON_LOOK")  # für Szenarien: „neu“ oder „alt“
    if erzwungen in ("neu", "alt"):
        return erzwungen == "neu"
    try:
        from . import gui_bearbeitung_beta  # erst hier: es lädt selbst gui_teile

        return bool(gui_bearbeitung_beta.beta_an())
    except Exception:  # ohne FreeCAD-Parameter (Prüfungen ohne Oberfläche): der gewohnte Look
        return False


def _rahmen_gewohnt(objektname, klasse="QFrame"):
    """Ohne Beta: ein dünner Rahmen in den Farben des Themes – dort, wo die Karte einen
    Gruppenrahmen (QGroupBox) ersetzt und der Abschnitt sonst keinen Rand mehr hätte."""
    return f"{klasse}#{objektname} {{ border: 1px solid palette(mid); border-radius: 3px; }}"


def stil_setzen(element, stil):
    """`element.setStyleSheet(stil)`, aber nur, wenn sich der Stil ändert. Qt vergleicht nicht selbst
    und poliert bei jedem Setzen das Element mit allen Kindern neu – in den Schritten der Bearbeitung
    kostete das je Klick 0,16 s für die Strategiekarten, die ihren Stil gar nicht wechselten."""
    if element.styleSheet() != stil:
        element.setStyleSheet(stil)


def primaer_knopf_stil():
    """Ruhiger, deutlich sichtbarer Primärknopf (helles und dunkles Theme) – ohne Beta der
    gewohnte Knopf (leerer Stil)."""
    if not neuer_look():
        return ""
    # Gesperrt: ohne das Blau, flach und mit gestricheltem Rand – die Schrift bleibt lesbar
    # (4,5 : 1 auf ihrem Feld; vorher 2,9 dunkel und 3,2 hell, Durchsicht 2026-12-19).
    if farben.dunkel():
        deakt_bg, deakt_rand = "#3a404a", "#7f8896"
    else:
        deakt_bg, deakt_rand = "#e2e8f0", "#94a3b8"
    deakt_fg = farben.abheben(
        "#7f8896" if farben.dunkel() else "#64748b", farben.rgb(deakt_bg), 4.5
    )
    return (
        "QPushButton { background-color: #2563eb; color: #ffffff; font-weight: bold;"
        " border: 1px solid #1d4ed8; border-radius: 5px; padding: 5px 12px; min-width: 0px; }"
        "QPushButton:hover { background-color: #1d4ed8; border-color: #1e40af; }"
        "QPushButton:pressed { background-color: #1e40af; }"
        f"QPushButton:disabled {{ background-color: {deakt_bg}; color: {deakt_fg};"
        f" font-weight: normal; border: 1px dashed {deakt_rand}; }}"
    )


def verweis(ziel, text, farbe=None, auf=None):
    """Ein Verweis für ein Etikett: `<a …>` mit dem Ziel `ziel` (wird hier maskiert) und dem
    Text `text` (fertiges HTML). Die eine Stelle, an der Verweise in den Fenstern des Addons
    gebaut werden – jeder Verweis trägt seine Farbe selbst: Ein QLabel nimmt sie sonst aus der
    Palette der ANWENDUNG (die eigene oder die des Fensters wirkt nicht; nachgemessen in Qt 6.12),
    und die färbt das Theme von FreeCAD blass hellblau – auf hellem Grund schlecht zu lesen. Die
    Palette der Anwendung bleibt unberührt. Besuchte Verweise kennt QLabel nicht: eine Farbe.

    Ohne Angabe `farben.VERWEIS` (gegen den Grund der Dialoge gewählt; reicht auch auf den
    Karten, die in beiden Themes weiter vom Blau weg liegen als der Grund). `auf` (r, g, b):
    Der Verweis steht auf einem eigenen Grund – gegen DIESEN gewählt. `farbe`: fertig gewählte
    Farbe, etwa die des Satzes, in dem der Verweis steht.

    Die Farbe steht vor dem Ziel, damit `href="ziel">Text</a>` zusammenbleibt (danach suchen
    Fenster und Szenarien)."""
    if not farbe:
        farbe = farben.VERWEIS if auf is None else farben.verweisfarbe(auf)
    return (
        f'<a style="color: {farbe}; text-decoration: underline;"'
        f' href="{html.escape(str(ziel))}">{text}</a>'
    )


def karte_stil(objektname, statt_gruppe=False):
    """Ruhige, gerundete Abschnittskarte (helles und dunkles Theme). Ohne Beta kein Stil –
    mit `statt_gruppe` (die Karte steht, wo vorher ein Gruppenrahmen war) ein dünner Rahmen."""
    if not neuer_look():
        return _rahmen_gewohnt(objektname) if statt_gruppe else ""
    if farben.dunkel():
        return (
            f"QFrame#{objektname} {{ background: #2b3038; border: 1px solid #3f4754;"
            " border-radius: 6px; }"
        )
    return (
        f"QFrame#{objektname} {{ background: #f8fafc; border: 1px solid #dbe2ea;"
        " border-radius: 6px; }"
    )


def akzent_karte_stil(objektname, statt_gruppe=False):
    """Gerundete Karte mit linkem blauem Akzentrand für aktive Strategien und Hinweise – ohne
    Beta wie karte_stil."""
    if not neuer_look():
        return _rahmen_gewohnt(objektname) if statt_gruppe else ""
    if farben.dunkel():
        return (
            f"QFrame#{objektname} {{ background: #262e3a;"
            " border: 1px solid #3c4a5e;"
            " border-left: 3px solid #60a5fa; border-radius: 6px; }"
        )
    return (
        f"QFrame#{objektname} {{ background: #f2f6ff;"
        " border: 1px solid #c7d7f4;"
        " border-left: 3px solid #2563eb; border-radius: 6px; }"
    )


def mit_einheit(feld, einheit):
    """Feld mit der Einheit rechts daneben; `zeile.einheit` ist die Beschriftung der Einheit
    (für den Wechsel zwischen mm und inch)."""
    zeile = QtGui.QWidget()
    aufbau = QtGui.QHBoxLayout(zeile)
    aufbau.setContentsMargins(0, 0, 0, 0)
    aufbau.addWidget(feld)
    zeile.einheit = QtGui.QLabel(einheit)
    aufbau.addWidget(zeile.einheit)
    return zeile


def hinweiszeile(text=""):
    """Rote Zeile unter den Feldern: was fehlt oder nicht passt, als Satz."""
    zeile = QtGui.QLabel(text)
    zeile.setWordWrap(True)
    zeile.setStyleSheet(f"color: {ROT};")
    zeile.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
    return zeile


# Die Naht zwischen kurzem Satz und Begründung: Was in einem Satz der Oberfläche zwischen NAHT_AUF
# und NAHT_ZU steht, ist Begründung – ein Aufklapptext zeigt sie erst auf „Warum?“. Die Zeichen
# stehen in den Sprachdateien oder kommen beim Zusammensetzen dazu (begruendung); wer so einen
# Satz woanders zeigt (Meldung, Tooltip), nimmt sie mit ohne_naht heraus.
NAHT_AUF, NAHT_ZU = "[[", "]]"
_NAHT = re.compile(r"\[\[(.*?)\]\]", re.DOTALL)
_HTML = re.compile(r"<(?:a|b|i|br|span|font)\b")
VERWEIS_AUFKLAPPEN = "aufklappen:"  # der Verweis „Warum?“ / „Weniger“ im Aufklapptext
# Bis hierher (Zeichen ohne Marken, gut zwei Zeilen im Aufgabenbereich) bleibt ein Satz ganz
# stehen, auch mit Naht – erst darüber klappt die Begründung weg.
AUFKLAPPEN_AB = 130


def begruendung(text):
    """`text` als Begründung markiert – hinter den kurzen Satz gehängt."""
    return f"{NAHT_AUF}{text}{NAHT_ZU}" if text else ""


def ohne_naht(text):
    """Der ganze Satz, kurzer Teil und Begründung, ohne die Zeichen der Naht."""
    return (text or "").replace(NAHT_AUF, "").replace(NAHT_ZU, "")


def kurz_und_gruende(text):
    """(kurzer Satz, [Begründungen]) eines Satzes mit Naht. Die Begründungen als eigene Sätze:
    ohne das Satzzeichen, mit dem sie am kurzen Satz hingen, groß begonnen, mit Punkt am Ende."""
    text = text or ""
    gruende = []
    for grund in _NAHT.findall(text):
        grund = grund.strip().lstrip("–-:;,. ").strip()
        if not grund:
            continue
        if not grund.startswith(("<", "„", "“", '"')):
            grund = grund[0].upper() + grund[1:]
        if grund[-1] not in ".!?…>":
            grund += "."
        gruende.append(grund)
    return _NAHT.sub("", text), gruende


class Aufklapptext(QtGui.QLabel):
    """Ein umbrochener Satz in einer Farbe, der seine Begründung erst auf Klick zeigt (Manuel,
    2026-12-19: lange Erklärungen als kurzer Satz, das Warum dahinter). Ohne Naht im Text – oder
    ist der ganze Satz kürzer als AUFKLAPPEN_AB – ein gewöhnliches Etikett. Sonst steht der kurze
    Teil da, dahinter der Verweis „Warum?“ (`frage`); ein Klick, die Leertaste oder Enter auf dem
    Verweis (er ist mit Tab erreichbar) zeigt die Begründungen darunter, „Weniger“ nimmt sie
    wieder weg.

    text() bleibt der ganze Satz ohne die Zeichen der Naht; roh() ist er, wie er gesetzt wurde.
    Der Verweis kommt auch über linkActivated (Ziel VERWEIS_AUFKLAPPEN) – wer das Signal selbst
    verbindet, lässt dieses Ziel aus. Nicht mit setOpenExternalLinks(True) zusammen: Dann öffnet
    Qt die Verweise selbst, und „Warum?“ klappt nichts auf."""

    def __init__(self, text="", farbe=None):
        super().__init__()
        self._roh = ""
        self._farbe = farbe
        self._offen = False
        self._format = self.textFormat()
        self._bedienung = self.textInteractionFlags()
        self.frage = tr("teile.warum")  # der Verweis im zugeklappten Zustand
        self.aufbereiten = None  # Funktion(text): der gezeigte Text, etwa mit Verweisen darin
        self.setWordWrap(True)
        if farbe:
            super().setStyleSheet(f"color: {farbe};")
        self.linkActivated.connect(self._verweis)
        self.setText(text)

    def setText(self, text):  # noqa: N802 – Qt-Name
        self._roh = text or ""
        self._zeigen()

    def text(self):
        return ohne_naht(self._roh)

    def roh(self):
        """Der Satz mit den Zeichen der Naht – um ihn zu ergänzen und wieder zu setzen."""
        return self._roh

    def setStyleSheet(self, stil):  # noqa: N802 – Qt-Name
        super().setStyleSheet(stil)
        farbe = re.search(r"(?<![-\w])color:\s*([^;]+)", stil or "")
        farbe = farbe.group(1).strip() if farbe else None
        if farbe != self._farbe:
            self._farbe = farbe
            self._zeigen()

    def setTextFormat(self, art):  # noqa: N802 – Qt-Name
        self._format = art
        self._zeigen()

    def setTextInteractionFlags(self, bedienung):  # noqa: N802 – Qt-Name
        self._bedienung = bedienung
        self._zeigen()

    def begruendungen(self):
        """Die Begründungen, die der Verweis aufklappt – leer, wenn der Satz ganz dasteht."""
        gruende = kurz_und_gruende(self._roh)[1]
        lang = len(html.unescape(re.sub(r"<[^>]+>", "", ohne_naht(self._roh))))
        return gruende if gruende and lang > AUFKLAPPEN_AB else []

    def aufgeklappt(self):
        return self._offen and bool(self.begruendungen())

    def aufklappen(self, an=True):
        """Die Begründung zeigen oder wieder wegnehmen."""
        if bool(an) != self._offen:
            self._offen = bool(an)
            self._zeigen()

    def keyPressEvent(self, ereignis):  # noqa: N802 – Qt-Name
        if ereignis.key() == QtCore.Qt.Key_Space and self.begruendungen():
            self.aufklappen(not self._offen)
            return
        super().keyPressEvent(ereignis)

    def _verweis(self, ziel):
        if str(ziel or "") == VERWEIS_AUFKLAPPEN:
            self.aufklappen(not self._offen)

    def _zeigen(self):
        gruende = self.begruendungen()
        if not gruende:
            gezeigt = ohne_naht(self._roh)
            super().setTextFormat(self._format)
            super().setTextInteractionFlags(self._bedienung)
        else:
            marken = bool(_HTML.search(self._roh))

            def als_html(stueck):
                return stueck if marken else html.escape(stueck, quote=False).replace("\n", "<br>")

            kurz = kurz_und_gruende(self._roh)[0].rstrip()
            wort = tr("teile.weniger") if self._offen else self.frage
            # In der Farbe des Satzes, wenn er eine hat (roter Hinweis, Schrift auf einer Leiste):
            # Die ist schon gegen ihren Grund gewählt.
            gezeigt = f"{als_html(kurz)}&nbsp;&nbsp;" + verweis(
                VERWEIS_AUFKLAPPEN, html.escape(wort), self._farbe
            )
            if self._offen:
                gezeigt += "".join(f"<br>{als_html(grund)}" for grund in gruende)
            super().setTextFormat(QtCore.Qt.RichText)
            super().setTextInteractionFlags(
                self._bedienung
                | QtCore.Qt.LinksAccessibleByMouse
                | QtCore.Qt.LinksAccessibleByKeyboard
            )
        if self.aufbereiten is not None:
            gezeigt = self.aufbereiten(gezeigt)
        super().setText(gezeigt)


class UmbruchHaken(QtGui.QCheckBox):
    """Ein Haken, dessen Beschriftung umbricht, statt rechts abgeschnitten zu werden (QCheckBox
    kann das nicht selbst). Der Text bekommt je nach Breite Zeilenwechsel an den Wortgrenzen –
    gezeichnet und gestylt wird er wie jeder Haken des Themes, und seine Höhe ist die des
    umbrochenen Texts. text() bleibt der ganze Satz ohne die Zeilenwechsel."""

    def __init__(self, text=""):
        super().__init__()
        self._ganz = ""
        regel = self.sizePolicy()
        regel.setHorizontalPolicy(QtGui.QSizePolicy.Preferred)  # darf schmaler als der Satz sein
        self.setSizePolicy(regel)
        self.setText(text)

    def setText(self, text):  # noqa: N802 – Qt-Name
        self._ganz = text or ""
        self._brechen()

    def text(self):
        return self._ganz

    def _breite(self, text):
        return self.fontMetrics().size(QtCore.Qt.TextShowMnemonic, text).width()

    def _daneben(self):
        """Die Breite, die Kästchen, Abstand und Rand über den Text hinaus brauchen."""
        gezeigt = QtGui.QCheckBox.text(self)
        return max(QtGui.QCheckBox.sizeHint(self).width() - self._breite(gezeigt), 0)

    def _brechen(self):
        """Setzt den Satz mit Zeilenwechseln, sodass er in die jetzige Breite passt – ohne
        Breite (noch nicht im Fenster) in einer Zeile."""
        neu = self._ganz
        if self.width() > 0 and self.testAttribute(QtCore.Qt.WA_Resized):
            platz = max(self.width() - self._daneben(), 60)
            zeilen, zeile = [], ""
            for wort in self._ganz.split(" "):
                probe = f"{zeile} {wort}" if zeile else wort
                if zeile and self._breite(probe) > platz:
                    zeilen.append(zeile)
                    zeile = wort
                else:
                    zeile = probe
            neu = "\n".join([*zeilen, zeile])
        if neu != QtGui.QCheckBox.text(self):
            QtGui.QCheckBox.setText(self, neu)  # ruft updateGeometry: die neue Höhe gilt

    def resizeEvent(self, ereignis):  # noqa: N802 – Qt-Name
        super().resizeEvent(ereignis)
        self._brechen()

    def minimumSizeHint(self):  # noqa: N802 – Qt-Name
        wort = max((self._breite(w) for w in self._ganz.split(" ")), default=0)
        return QtCore.QSize(wort + self._daneben(), QtGui.QCheckBox.sizeHint(self).height())


def blaettere_zu(widget):
    """Blättert den umgebenden Rollbereich – etwa den Aufgabenbereich –, bis `widget` oben
    steht, oder so weit es geht."""
    bereich = widget.parentWidget()
    while bereich is not None and not isinstance(bereich, QtGui.QScrollArea):
        bereich = bereich.parentWidget()
    if bereich is None or bereich.widget() is None:
        return
    bereich.verticalScrollBar().setValue(widget.mapTo(bereich.widget(), QtCore.QPoint()).y())


def grau(text):
    """Tabellenzelle in Grau – für gerechnete oder geerbte Werte."""
    zelle = QtGui.QTableWidgetItem(text)
    zelle.setForeground(GRAU)
    return zelle


def bild_hintergrund(maler, rechteck, radius=6.0, hell=False):
    """Zeichnet eine ruhige, gerundete Zeichenfläche für Werkzeug-, Eingriffs-, Halter-,
    Spannmittel- und Winkelbilder – im dunklen Theme dunkel statt weiß (QPalette.Base bleibt
    in FreeCAD Dark auf Weiß). Mit `hell=True` immer weiß (z. B. fürs gedruckte Einrichtblatt)."""
    flaeche = QtCore.QRectF(rechteck).adjusted(0.5, 0.5, -0.5, -0.5)
    if farben.dunkel() and not hell:
        fuellung = QtGui.QColor("#2a2d32")
        rand = QtGui.QColor(255, 255, 255, 42)
    else:
        fuellung = QtGui.QColor("#ffffff")
        rand = QtGui.QColor(0, 0, 0, 34)
    maler.save()
    maler.setRenderHint(QtGui.QPainter.Antialiasing)
    maler.setBrush(fuellung)
    maler.setPen(QtGui.QPen(rand, 1.0))
    maler.drawRoundedRect(flaeche, radius, radius)
    maler.restore()


class _RadNurMitFokus(QtCore.QObject):
    """Das Mausrad verstellt ein Feld nur, wenn es den Fokus hat.

    Sonst verstellt man beim Blättern im Aufgabenfenster oder in einer
    Tabelle aus Versehen einen Wert – so kam wohl das „P10“ in Manuels
    Revolverplatz (P-2026-09-26-52). Das Rad geht dann an den Rollbalken des
    Bereichs darüber: Aufgabenfenster oder Tabelle blättern weiter. Selbst
    weitergereicht – im Wochen-Build rollte das Aufgabenfenster sonst nicht.
    """

    def eventFilter(self, feld, ereignis):
        if ereignis.type() != QtCore.QEvent.Wheel or feld.hasFocus():
            return False
        balken = _rollbalken_darueber(feld, ereignis.angleDelta())
        if balken is None:
            ereignis.ignore()  # nichts zu blättern
            return True
        # Geht der Bereich gerade zu, ist sein Rollbalken schon weg – das Feld bekommt das
        # Rad trotzdem nicht.
        with contextlib.suppress(RuntimeError):
            QtCore.QCoreApplication.sendEvent(balken, ereignis)
        ereignis.accept()  # erledigt – nicht noch einmal über die Eltern
        return True


def _rollbalken_darueber(feld, delta):
    """Der Rollbalken des nächsten Bereichs über `feld`, der in Richtung des Rads rollen kann.

    Ein Rollbereich ohne Weg (etwa einer, in den alles passt) zählt nicht.
    """
    senkrecht = abs(delta.y()) >= abs(delta.x())
    bereich = feld.parentWidget()
    while bereich is not None:
        if isinstance(bereich, QtGui.QAbstractScrollArea):
            balken = bereich.verticalScrollBar() if senkrecht else bereich.horizontalScrollBar()
            if balken.maximum() > balken.minimum():
                return balken
        bereich = bereich.parentWidget()
    return None


class RuhigerRegler(QtGui.QSlider):
    """Schieberegler, den das Mausrad nur mit Fokus bewegt – auch dort, wo das Rad
    am Filter vorbei zugestellt wird (im Wochen-Build im Aufgabenfenster)."""

    def wheelEvent(self, ereignis):
        if self.hasFocus():
            super().wheelEvent(ereignis)
        else:
            ereignis.ignore()


_rad = None  # der eine Filter für alle Felder
# Regler ja, Rollbalken nicht (auch sie sind QAbstractSlider) – die sollen blättern.
_MIT_RAD = (QtGui.QComboBox, QtGui.QAbstractSpinBox, QtGui.QSlider)


class _ListeBreit(QtCore.QObject):
    """Beim Aufklappen: die Liste so breit wie ihr längster Eintrag, nicht nur so breit wie die
    Auswahl – in einer schmalen Tabellenzelle wären die Namen sonst abgeschnitten."""

    def eventFilter(self, rahmen, ereignis):
        if ereignis.type() == QtCore.QEvent.Show:
            liste = self.parent().view()
            raender = rahmen.contentsMargins()
            breite = (
                liste.sizeHintForColumn(0)
                + 2 * liste.frameWidth()
                + liste.verticalScrollBar().sizeHint().width()
                + raender.left()
                + raender.right()
            )
            if breite > rahmen.width():
                schirm = rahmen.screen().availableGeometry()
                breite = min(breite, schirm.width())
                links = max(schirm.left(), min(rahmen.x(), schirm.right() + 1 - breite))
                rahmen.setGeometry(links, rahmen.y(), breite, rahmen.height())
        return False


class _GanzerText(QtCore.QObject):
    """Eine Auswahl, deren gewählter Text nicht ins Feld passt: zugeklappt endet er sauber mit
    „…“ statt mitten im Wort, und der Tooltip nennt ihn ganz – vor der Erklärung des Feldes."""

    def _platz(self, wahl, option):
        feld = wahl.style().subControlRect(
            QtGui.QStyle.CC_ComboBox, option, QtGui.QStyle.SC_ComboBoxEditField, wahl
        )
        platz = feld.width() - 4
        if not option.currentIcon.isNull():  # das Bild davor (Werkstoffklasse) braucht auch Platz
            platz -= option.iconSize.width() + 4
        return platz

    def eventFilter(self, wahl, ereignis):
        art = ereignis.type()
        if art not in (QtCore.QEvent.Paint, QtCore.QEvent.ToolTip) or wahl.isEditable():
            return False
        try:
            option = QtGui.QStyleOptionComboBox()
            wahl.initStyleOption(option)
            platz = self._platz(wahl, option)
            schrift = wahl.fontMetrics()
            voll = wahl.currentText()
            if platz <= 0 or schrift.horizontalAdvance(voll) <= platz:
                return False
            if art == QtCore.QEvent.ToolTip:
                text = f"{voll}\n\n{wahl.toolTip()}".strip()
                QtGui.QToolTip.showText(ereignis.globalPos(), text, wahl)
                return True
            option.currentText = schrift.elidedText(voll, QtCore.Qt.ElideRight, platz)
            maler = QtGui.QStylePainter(wahl)
            maler.drawComplexControl(QtGui.QStyle.CC_ComboBox, option)
            maler.drawControl(QtGui.QStyle.CE_ComboBoxLabel, option)
            maler.end()
            return True
        except (AttributeError, RuntimeError, TypeError):
            return False  # dann zeichnet Qt wie gewohnt


def ganzer_text(wahl):
    """Passt der gewählte Text nicht in die Auswahl `wahl`, steht er mit „…“ gekürzt da und ganz
    im Tooltip; gibt `wahl` zurück."""
    if not wahl.property("ganzer_text"):
        wahl.setProperty("ganzer_text", True)
        wahl.installEventFilter(_GanzerText(wahl))
    return wahl


def platzhalter_ganz(feld):
    """Das Eingabefeld `feld` mindestens so breit, dass sein grauer Platzhalter („leer: wie
    Home“) ganz dasteht – gerechnet aus dem Text, der Schrift und dem Rahmen des Stils, nicht
    geschätzt; gibt `feld` zurück. Nach einer anderen Sprache oder Schrift neu aufrufen."""
    try:
        feld.ensurePolished()
        schrift = feld.fontMetrics()
        raender = feld.textMargins()
        # 2 × 2: der feste Innenrand von QLineEdit; 2 für die Schreibmarke
        breite = schrift.horizontalAdvance(feld.placeholderText()) + 2 * 2 + 2
        breite += raender.left() + raender.right()
        option = QtGui.QStyleOptionFrame()
        feld.initStyleOption(option)
        groesse = feld.style().sizeFromContents(
            QtGui.QStyle.CT_LineEdit, option, QtCore.QSize(breite, schrift.height()), feld
        )
        feld.setMinimumWidth(max(feld.minimumWidth(), groesse.width()))
    except (AttributeError, RuntimeError, TypeError):
        pass  # dann bleibt das Feld, wie Qt es bemisst
    return feld


def kurze_liste(wahl, zeilen=LISTE_ZEILEN):
    """Die aufgeklappte Liste einer Auswahl höchstens `zeilen` Einträge hoch, mit Rollbalken,
    und so breit wie ihr längster Eintrag; gibt `wahl` zurück. Manche Stile (unter Linux,
    FreeCADs Themen) zeigen sonst alle Einträge auf einmal – höher als der Bildschirm, und der
    erste („Alle Werkstoffe“) ist nicht mehr zu erreichen (Manuel, 2026-10-02)."""
    wahl.setMaxVisibleItems(zeilen)
    if wahl.property("kurze_liste"):
        return wahl  # schon eingerichtet (die Werkstoffe werden neu gefüllt)
    wahl.setProperty("kurze_liste", True)
    # In diesen Stilen gilt maxVisibleItems nur mit der einfachen Liste (Qt: SH_ComboBox_Popup) –
    # die ist aber nur so breit wie die Auswahl.
    wahl.setStyleSheet("QComboBox { combobox-popup: 0; }")
    liste = wahl.view()
    # Der Rollbalken zeigt, dass unten mehr kommt; die Pfeile der großen Liste fallen weg.
    liste.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
    liste.parentWidget().installEventFilter(_ListeBreit(wahl))
    return wahl


def ruhiges_mausrad(wurzel):
    """Auswahllisten, Drehfelder und Regler in `wurzel` (und `wurzel` selbst) nehmen
    das Mausrad nur mit Fokus; gibt `wurzel` zurück.

    Auch den Fokus bekommen sie nicht mehr vom Rad, nur von einem Klick oder
    der Tabulatortaste – danach rollt das Rad den Wert wie gewohnt. Für
    Felder, die später dazukommen, noch einmal aufrufen.
    """
    global _rad
    if _rad is None:
        _rad = _RadNurMitFokus()
    felder = [wurzel] if isinstance(wurzel, _MIT_RAD) else []
    for art in _MIT_RAD:
        felder += wurzel.findChildren(art)
    for feld in felder:
        feld.setFocusPolicy(QtCore.Qt.StrongFocus)
        feld.installEventFilter(_rad)
    return wurzel


def fenster_merken(fenster, name, groesse):
    """Gibt dem Dialog `fenster` die Größe und Lage vom letzten Schließen – beim ersten Mal
    `groesse` (Breite, Höhe) – und merkt sie sich beim Schließen in den Einstellungen unter
    „Fenster<name>“ (Manuel, 2026-10-25, am Magazin: „wenn man es gezogen hat wie man es braucht
    auch so in der größe es nächste mal wieder aufbekommt“). Lag es auf einem Bildschirm, den es
    nicht mehr gibt, holt Qt es auf einen vorhandenen."""
    import FreeCAD

    from . import PARAMETER_PFAD

    fenster.resize(*groesse)
    schluessel = "Fenster" + name
    gruppe = FreeCAD.ParamGet(PARAMETER_PFAD)
    text = gruppe.GetString(schluessel, "")
    if text:
        with contextlib.suppress(Exception):  # unlesbar: wie beim ersten Mal
            fenster.restoreGeometry(QtCore.QByteArray.fromBase64(text.encode("ascii")))

    def merken(*_):
        with contextlib.suppress(Exception):
            daten = bytes(fenster.saveGeometry().toBase64()).decode("ascii")
            gruppe.SetString(schluessel, daten)

    fenster.finished.connect(merken)
