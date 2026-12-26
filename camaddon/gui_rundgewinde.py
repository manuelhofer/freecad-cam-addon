# SPDX-License-Identifier: LGPL-2.1-or-later
"""Der Block „Rundgewinde“ im 4-Achs-Assistenten (gui_vierachs, Schritt 2; W-043).

Manuel, 2026-11-21: „erst die rundung 3 tief .. dann ... in einzelschritten die rundungen an den
oberkanten ... auch mit kugelfräsern ... hinten wird dann abgestochen ... 3 mm (einstellbar)
drüber“. Ein Teil mit einem Rundgewinde bekommt das Angebot von selbst: Das Erkennen
(rundgewinde.erkennen, Schnitte des Modells) läuft auf einem Nebenrechner, sobald Schritt 2
gefüllt wird; ist ein Gewinde da, erscheint der Haken angehakt – mit der Kugel für die Rundung,
dem Weg für die Kanten (Radienfräser, wenn einer mit dem Radius der Kanten da ist, sonst die
Kugel in Einzelschritten), Überlauf und Kammhöhe hinter „Werte ändern“. Die Vorschau
(rundgewinde.vorschau) rechnet ebenfalls auf einem Nebenrechner und zeigt die Bahnen farbig im
Teil (gui_bahnvorschau): Rundung blau, Kanten orange; dazu ein Satz mit Bahnen und Zeit.

Fehlt ein Werkzeug, sagt ein gelber Satz, was anzulegen ist, mit dem Knopf zur
Werkzeugverwaltung (Arbeitsregeln: „Der nächste Schritt ist ein Knopf“).

Der Block hängt sich an wenigen Stellen in gui_vierachs ein: Aufbau, Füllen, Vorschau, Anlegen,
was die Stange hinten braucht, Schließen. Im Hauptfaden rechnet er nichts Schweres: Bahnen und
Erkennen laufen in Nebenrechnern (an Manuels Teil Erkennen 3,4 s, die Vorschau 1–2 s).
"""

import contextlib
import html
import math
from types import SimpleNamespace

import FreeCAD
import numpy as np
from PySide import QtCore, QtGui

from . import einheiten
from . import fraeserform as ff
from . import job_schnittwerte as js
from . import rundgewinde as rg
from . import rundgewinde_operation as ro
from . import vierachs_huelle as vh
from . import vierachs_operation as vo
from . import vierachs_rohteil as vr
from . import werkzeuge as wz
from .gui_teile import knopf
from .gui_zahlen import groesse_lesen, groesse_zeigen
from .sprache import tr

FARBE_RUNDUNG = 0  # gui_bahnvorschau.FARBEN: blau
FARBE_KANTEN = 1  # orange
ANZEIGE_GRAD = 10.0  # so dicht wird die Wendel im Teil gezeichnet (die Bahn hat 90°-Schritte)
STANGE_GLEICH = 0.05  # mm – so wenig größer als das Gewinde gilt die Stange als „schon rund“


def ist_kugel(werkzeug):
    form = ff.von_werkzeug(werkzeug)
    return form is not None and form.nur_kugel


def ist_radienfraeser(werkzeug):
    return werkzeug.art == wz.RADIENFRAESER and ff.von_werkzeug(werkzeug) is not None


class Block:
    """Haken, Werkzeuge, Werte und Vorschau des Rundgewindes in Schritt 2."""

    def __init__(self, panel, aufbau, haken, grau, gelb, klappbar, reihen_klasse):
        self.panel = panel
        self.gewinde = None
        self.kennung = ""
        self._schluessel = None
        self._auftrag = None
        self._vorschau_auftrag = None
        self._vorschau_nummer = 0
        self._stufen_ab = None  # damit rechnete die letzte Vorschau (_stufen_ab_jetzt)
        self.ergebnis = None  # rundgewinde.Vorschau
        self.minuten = 0.0  # its feed time, for the total in the panel
        self._von_hand = False
        self._setzt = False
        self._fuellt = False
        self._kugeln = []
        self._radien = []
        self._anzeige = None  # gui_bahnvorschau.Bahnvorschau
        self._uhr = QtCore.QTimer()
        self._uhr.setSingleShot(True)
        self._uhr.setInterval(300)
        self._uhr.timeout.connect(self._vorschau_rechnen)

        self.karte = aufbau.parentWidget()
        self.haken = haken(tr("rg.gui.haken"), tr("rg.gui.haken.tooltip"), self._umgeschaltet)
        self.grund = grau()
        reihen = reihen_klasse()
        self.reihen = reihen

        def _combo():
            wahl = QtGui.QComboBox()
            wahl.setSizeAdjustPolicy(QtGui.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            wahl.setMinimumContentsLength(10)
            wahl.setSizePolicy(QtGui.QSizePolicy.Expanding, QtGui.QSizePolicy.Fixed)
            return wahl

        self.wahl_kugel = _combo()
        self.wahl_kugel.currentIndexChanged.connect(lambda _i: self._gewaehlt())
        reihen.reihe(tr("rg.gui.kugel"), tr("rg.gui.kugel.tooltip"), self.wahl_kugel)
        self.wahl_weg = _combo()
        self.wahl_weg.addItem(tr("rg.gui.weg.radien"), rg.RADIENFRAESER)
        self.wahl_weg.addItem(tr("rg.gui.weg.kugel"), rg.KUGEL)
        self.wahl_weg.currentIndexChanged.connect(lambda _i: self._weg_gewaehlt())
        reihen.reihe(tr("rg.gui.weg"), tr("rg.gui.weg.tooltip"), self.wahl_weg)
        self.wahl_radien = _combo()
        self.wahl_radien.currentIndexChanged.connect(lambda _i: self._gewaehlt())
        reihen.reihe(tr("rg.gui.radien"), tr("rg.gui.radien.tooltip"), self.wahl_radien)
        self._radien_etikett = reihen._beschriftungen[-1]
        self.felder = {}
        for name, text, tooltip in (
            ("ueberlauf", tr("rg.gui.ueberlauf"), tr("rg.gui.ueberlauf.tooltip")),
            ("kammhoehe", tr("rg.gui.kammhoehe"), tr("rg.gui.kammhoehe.tooltip")),
            ("zustellung", tr("rg.gui.zustellung"), tr("rg.gui.zustellung.tooltip")),
        ):
            feld = panel._zahlenfeld(tooltip)
            feld.textChanged.disconnect()
            feld.textChanged.connect(lambda _t: self.vorschau_starten())
            self.felder[name] = feld
            from .gui_teile import mit_einheit

            reihen.reihe(text, tooltip, mit_einheit(feld, einheiten.einheit(einheiten.LAENGE)))
        self.widget = reihen.widget
        klappbar(self.widget, self.wahl_kugel)
        self.ergebnis_text = grau()
        self.gelb = gelb()
        self.knopf_werkzeug = knopf(
            tr("rg.gui.werkzeug_anlegen"),
            tr("rg.gui.werkzeug_anlegen.tooltip"),
            lambda: panel.werkzeugverwaltung(),
        )
        aufbau.addWidget(self.knopf_werkzeug)
        self._sichtbar(False)

    # --- Zustand -------------------------------------------------------------------------

    def an(self):
        """Ist das Rundgewinde angehakt (und erkannt)?"""
        return self.gewinde is not None and self.haken.isVisible() and self.haken.isChecked()

    def _sichtbar(self, an):
        if isinstance(self.karte, QtGui.QFrame):
            self.karte.setVisible(an)
        for w in (self.haken, self.grund, self.ergebnis_text):
            w.setVisible(an)
        self.widget.setVisible(an and self.haken.isChecked())
        self.widget.setEnabled(an and self.haken.isChecked())
        if not an:
            self.gelb.hide()
            self.knopf_werkzeug.hide()
            self._anzeige_weg()

    def _umgeschaltet(self, an):
        if not self._setzt:
            self._von_hand = True
        self.widget.setVisible(bool(an))
        self.widget.setEnabled(bool(an))
        if an:
            self.vorschau_starten()
        else:
            self.ergebnis_text.setText("")
            self.gelb.hide()
            self.knopf_werkzeug.hide()
            self._anzeige_weg()
        self.panel._umgeschaltet()  # Abstände, Stange hinten, Knöpfe

    def _haken_setzen(self, an):
        self._setzt = True
        try:
            self.haken.setChecked(bool(an))
        finally:
            self._setzt = False

    # --- Erkennen --------------------------------------------------------------------------

    def pruefen(self):
        """Für ein neues Modell das Gewinde erkennen – auf einem Nebenrechner (ohne einen hier);
        das Ergebnis kommt über _angekommen."""
        from . import nebenrechner as nr
        from . import vierachs_achsen as va
        from . import vierachs_vorschau as vv

        panel = self.panel
        if panel.job is None or panel.zu_aendern is not None:
            return
        try:
            modell = vr.modell(panel.job)
            achse = panel.achse()
            schluessel = (panel.job.Name, vh.form_kennung(modell.Shape), tuple(achse.laengs))
        except Exception:  # noqa: BLE001 – ohne Modell kein Angebot
            return
        if schluessel == self._schluessel:
            self.fuellen()
            return
        if self._auftrag is not None and not self._auftrag.erledigt:
            if getattr(self._auftrag, "_schluessel", None) == schluessel:
                return
            self._auftrag.abbrechen()
        self._auftrag = None
        argumente = (tuple(achse.laengs), tuple(va.radial(achse)))
        pool = nr.pool()
        if pool.verfuegbar():
            try:
                auftrag = pool.auftrag(
                    "vierachs_vorschau",
                    "rundgewinde",
                    pool.kopie(panel.doc, wiederverwenden=True),
                    panel.job.Name,
                    *argumente,
                )
            except nr.NichtVerfuegbar:
                auftrag = None
            if auftrag is not None:
                auftrag._schluessel = schluessel
                auftrag.bei_fertig = lambda a: self._angekommen(schluessel, a)
                self._auftrag = auftrag
                return
        try:
            ergebnis = vv.rundgewinde(panel.doc, panel.job.Name, *argumente)
        except Exception as fehler:  # noqa: BLE001 – ohne Erkennen kein Angebot
            FreeCAD.Console.PrintLog(f"CAM-Addon: Rundgewinde erkennen: {fehler}\n")
            ergebnis = (None, "")
        self._uebernehmen(schluessel, ergebnis)

    def _angekommen(self, schluessel, auftrag):
        if self.panel.geschlossen or auftrag is not self._auftrag:
            return
        self._auftrag = None
        ergebnis = auftrag.ergebnis if auftrag.fehler is None else (None, "")
        if auftrag.fehler is not None:
            FreeCAD.Console.PrintLog(f"CAM-Addon: Rundgewinde erkennen: {auftrag.fehler}\n")
        self._uebernehmen(schluessel, ergebnis)

    def _uebernehmen(self, schluessel, ergebnis):
        g, kennung = ergebnis
        self._schluessel = schluessel
        self.gewinde, self.kennung = g, kennung
        if g is None or not g.durchgehend:
            self.gewinde = None
            self._sichtbar(False)
            self.panel._knoepfe_beschriften()
            return
        self.grund.setText(self._grund_text(g))
        if not self._von_hand:
            self._haken_setzen(True)
        self._sichtbar(True)
        # Die Stange ist schon so rund wie das Gewinde: Rundum schruppen und schlichten hätten
        # nichts zu tun als die Nut nachzufahren – aus, solange man sie nicht von Hand setzt.
        if self.an() and self.panel.stange().durchmesser / 2 <= g.r_aussen + STANGE_GLEICH:
            if not self.panel._schruppen_von_hand:
                self.panel._schruppen_setzen(False)
            if not self.panel._schlichten_von_hand:
                self.panel._schlichten_setzen(False)
        self.fuellen()
        # Erst jetzt zählt der Haken (sichtbar): Stange hinten, „Die Stange muss … ragen“, Knöpfe.
        self.panel._umgeschaltet()

    def _grund_text(self, g):
        richtung = tr("va.wendel.rechts") if g.steigung > 0 else tr("va.wendel.links")
        b = rg.bereiche(g)
        return tr(
            "rg.gui.grund",
            steigung=groesse_zeigen(round(abs(g.steigung), 3), einheiten.LAENGE),
            richtung=richtung,
            tiefe=groesse_zeigen(round(g.tiefe, 2), einheiten.LAENGE),
            kante=groesse_zeigen(round(b.kantenradius, 2), einheiten.LAENGE),
        )

    # --- Werkzeuge -------------------------------------------------------------------------

    def fuellen(self):
        """Kugeln und Radienfräser mit Schnittwerten für den Werkstoff; vorgewählt die größte
        Kugel, die in den Grund passt, und ein Radienfräser mit dem Radius der Kanten – fehlt er,
        die Kugel in Einzelschritten."""
        g = self.gewinde
        panel = self.panel
        if g is None or panel.bibliothek is None:
            return
        werkstoff = panel.werkstoff()
        alle = [w for w in panel._sortiert() if panel._passende_einsaetze(w, werkstoff)]
        passt = rg.kugel_passt(g)
        self._kugeln = [w for w in alle if ist_kugel(w)]
        self._radien = [w for w in alle if ist_radienfraeser(w)]
        kante = rg.bereiche(g).kantenradius
        vorher_k = self.kugel()
        vorher_r = self.radienfraeser()

        def kugel_rang(i):
            w = self._kugeln[i]
            r = w.durchmesser / 2
            return (r > passt + rg.TOLERANZ / 2, -r if r <= passt + rg.TOLERANZ / 2 else r, i)

        def radien_rang(i):
            form = ff.von_werkzeug(self._radien[i])
            hohl = [s for s in form.stuecke if s.art == ff.HOHL]
            abweichung = abs(hohl[0].radius - kante) if hohl else math.inf
            return (abweichung > max(0.02, 0.05 * kante), abweichung, i)

        self._fuellt = True
        try:
            self.wahl_kugel.clear()
            for w in self._kugeln:
                self.wahl_kugel.addItem(panel._zeile(w))
            if self._kugeln:
                kennungen = [w.kennung for w in self._kugeln]
                if vorher_k is not None and vorher_k.kennung in kennungen:
                    self.wahl_kugel.setCurrentIndex(kennungen.index(vorher_k.kennung))
                else:
                    self.wahl_kugel.setCurrentIndex(min(range(len(self._kugeln)), key=kugel_rang))
            self.wahl_radien.clear()
            for w in self._radien:
                self.wahl_radien.addItem(panel._zeile(w))
            radien_passt = False
            if self._radien:
                kennungen = [w.kennung for w in self._radien]
                if vorher_r is not None and vorher_r.kennung in kennungen:
                    wahl = kennungen.index(vorher_r.kennung)
                else:
                    wahl = min(range(len(self._radien)), key=radien_rang)
                self.wahl_radien.setCurrentIndex(wahl)
                radien_passt = not radien_rang(wahl)[0]
            if not self._weg_von_hand:
                weg = rg.RADIENFRAESER if radien_passt else rg.KUGEL
                self.wahl_weg.setCurrentIndex(self.wahl_weg.findData(weg))
            for name, wert in (("ueberlauf", rg.UEBERLAUF), ("kammhoehe", rg.KAMMHOEHE)):
                self.felder[name].setPlaceholderText(groesse_zeigen(wert, einheiten.LAENGE))
            self.felder["zustellung"].setPlaceholderText(
                groesse_zeigen(self._ap_vorschlag(), einheiten.LAENGE)
            )
        finally:
            self._fuellt = False
        self._weg_zeigen()
        self.vorschau_starten()

    _weg_von_hand = False

    def _weg_gewaehlt(self):
        if self._fuellt:
            return
        self._weg_von_hand = True
        self._weg_zeigen()
        self.vorschau_starten()

    def _weg_zeigen(self):
        mit_radien = self.weg() == rg.RADIENFRAESER
        self.wahl_radien.setVisible(mit_radien)
        self._radien_etikett.setVisible(mit_radien)

    def _gewaehlt(self):
        if self._fuellt:
            return
        self.felder["zustellung"].setPlaceholderText(
            groesse_zeigen(self._ap_vorschlag(), einheiten.LAENGE)
        )
        self.vorschau_starten()

    def kugel(self):
        i = self.wahl_kugel.currentIndex()
        return self._kugeln[i] if 0 <= i < len(self._kugeln) else None

    def radienfraeser(self):
        i = self.wahl_radien.currentIndex()
        return self._radien[i] if 0 <= i < len(self._radien) else None

    def weg(self):
        return self.wahl_weg.currentData() or rg.KUGEL

    def kantenwerkzeug(self):
        """Das Werkzeug für die Kanten: der Radienfräser oder die Kugel der Rundung."""
        return self.radienfraeser() if self.weg() == rg.RADIENFRAESER else self.kugel()

    def _einsatz(self, werkzeug, arten):
        """Der Einsatz des Werkzeugs für den Werkstoff: die erste der `arten`, sonst der erste."""
        if werkzeug is None:
            return None
        einsaetze = self.panel._passende_einsaetze(werkzeug, self.panel.werkstoff())
        for art in arten:
            for e in einsaetze:
                if e.art == art:
                    return e
        return einsaetze[0] if einsaetze else None

    def einsatz_kugel(self):
        return self._einsatz(self.kugel(), (wz.SCHLICHTEN, wz.SCHRUPPEN))

    def einsatz_kanten(self):
        if self.weg() == rg.RADIENFRAESER:
            return self._einsatz(self.radienfraeser(), (wz.VERRUNDEN, wz.SCHLICHTEN))
        return self.einsatz_kugel()

    def _ap_vorschlag(self):
        """Die Tiefe je Stufe: ap des Einsatzes der Kugel, ohne einen ein Zehntel ihres Ø."""
        einsatz, kugel = self.einsatz_kugel(), self.kugel()
        if einsatz is not None and einsatz.ap > 0:
            return float(einsatz.ap)
        return round(0.1 * kugel.durchmesser, 2) if kugel is not None else 0.3

    def _wert(self, name, vorschlag):
        text = self.felder[name].text().strip()
        if text:
            try:
                return groesse_lesen(text, einheiten.LAENGE)
            except ValueError:
                pass
        return vorschlag

    def ueberlauf(self):
        return self._wert("ueberlauf", rg.UEBERLAUF)

    def kammhoehe(self):
        return self._wert("kammhoehe", rg.KAMMHOEHE)

    def zustellung(self):
        return self._wert("zustellung", self._ap_vorschlag())

    # --- Vorschau ---------------------------------------------------------------------------

    def vorschau_starten(self):
        if self._fuellt:
            return
        self.ergebnis = None
        self.minuten = 0.0
        self.panel._summe_zeigen()
        self._vorschau_nummer += 1
        if self._vorschau_auftrag is not None and not self._vorschau_auftrag.erledigt:
            self._vorschau_auftrag.abbrechen()
        self._vorschau_auftrag = None
        if self.an():
            self.ergebnis_text.setText(tr("va.vorschau.rechnet"))
            self._uhr.start()
        self.panel._knoepfe_beschriften()

    def _stufen_ab_jetzt(self, enden):
        """Ab welchem Radius die Rundung stuft – wie die Operation es nach „Anlegen“ rechnet
        (rundgewinde_operation.stufen_ab): Vor ihr laufen das angehakte „Rundum schruppen“ und,
        was schon im Job steht."""
        panel = self.panel
        geschruppt = ro.geschruppt_davor(None, panel.job)
        fraeser = panel.fraeser()
        form = ff.von_werkzeug(fraeser) if fraeser is not None else None
        if panel._gewaehlt()[0] and form is not None and not panel.flaechen():
            _sicherheit, ueberlauf, abstand = panel._abstaende()
            geschruppt.append(
                rg.Geschruppt(
                    form,
                    panel._wert("steigung"),
                    panel._wert("aufmass"),
                    ueberlauf,
                    abstand,
                    panel._halter_fuer(fraeser),
                )
            )
        kugel = ff.von_werkzeug(self.kugel())
        return ro.stufen_ab(panel.job, self.gewinde, kugel, enden, geschruppt)

    def schruppen_geaendert(self):
        """Im Fenster änderte sich etwas am Schruppen: Die Vorschau rechnet neu, wenn die Rundung
        dadurch woanders beginnt."""
        if self._fuellt or not self.an() or self.kugel() is None or self._stufen_ab is None:
            return
        try:
            jetzt = self._stufen_ab_jetzt(self._enden(self.kugel()))
        except ValueError:
            return  # den Satz dazu zeigt das Schruppen
        if abs(jetzt - self._stufen_ab) > 1e-6:
            self.vorschau_starten()

    def _enden(self, werkzeug):
        panel = self.panel
        laengs = FreeCAD.Vector(panel.achse().laengs)
        laengs.normalize()
        radius, a_hinten, a_vorne = vo.stange(panel.job, laengs)
        sicherheit, _ueberlauf, abstand = panel._abstaende()
        return rg.Enden(
            stange_radius=max(radius, self.gewinde.r_aussen),
            a_stange_vorne=a_vorne,
            a_futter=a_hinten + vr.spannlaenge_fuer_bahn(panel.job),
            ueberlauf=self.ueberlauf(),
            sicherheit=sicherheit,
            abstand_futter=abstand,
            halter=panel._halter_fuer(werkzeug),
        )

    def bedarf(self):
        """[(Überlauf, Radius, Halter, Abstand)] wie gui_vierachs._bedarf_hinten – die Mitte des
        Fräsers fährt den Überlauf plus seinen Radius hinter das Teil (rundgewinde.bahn_enden)."""
        if not self.an():
            return []
        abstand = self.panel._wert("abstand_futter")
        ergebnis = []
        for w in (self.kugel(), self.kantenwerkzeug()):
            if w is not None:
                r = w.durchmesser / 2
                ergebnis.append((self.ueberlauf() + r, r, self.panel._halter_fuer(w), abstand))
        return ergebnis

    def _vorschau_rechnen(self):
        from . import gui_vierachs as gv
        from . import nebenrechner as nr

        panel = self.panel
        if panel.geschlossen or not self.an() or panel.seite != 2:
            return
        self.gelb.hide()
        self.knopf_werkzeug.hide()
        kugel = self.kugel()
        if kugel is None or self.einsatz_kugel() is None:
            self._fehlt(tr("rg.gui.fehlt_kugel", d=self._passt_text()))
            return
        kanten = self.kantenwerkzeug()
        if kanten is None or self.einsatz_kanten() is None:
            self._fehlt(tr("rg.gui.fehlt_radien"))
            kanten = None
        if panel.vermessung is not None and not gv._gleiche_stange(
            panel.stange(), panel._stange_jetzt
        ):
            panel._anwenden()  # die Stange ragt so weit heraus, wie die Fräser hinten brauchen
            panel._ausspannen_zeigen()
        try:
            enden_kugel = self._enden(kugel)
            enden_kugel.r_oben = self._stufen_ab = self._stufen_ab_jetzt(enden_kugel)
            argumente = (
                self.gewinde,
                ff.von_werkzeug(kugel),
                ff.von_werkzeug(kanten) if kanten is not None else None,
                self.weg(),
                self.zustellung(),
                float(getattr(self.einsatz_kugel(), "ae", 0.0) or 0.0),
                self.kammhoehe(),
                enden_kugel,
                self._enden(kanten if kanten is not None else kugel),
            )
        except ValueError as fehler:
            self._zeigen(rg.Vorschau(satz=str(fehler)))
            return
        nummer = self._vorschau_nummer
        pool = nr.pool()
        if pool.verfuegbar():
            try:
                auftrag = pool.auftrag("rundgewinde", "vorschau", *argumente)
                auftrag.bei_fertig = lambda a: self._vorschau_angekommen(nummer, a)
                self._vorschau_auftrag = auftrag
                return
            except nr.NichtVerfuegbar:
                pass
        self._zeigen(rg.vorschau(*argumente))

    def _vorschau_angekommen(self, nummer, auftrag):
        if nummer != self._vorschau_nummer or self.panel.geschlossen:
            return
        self._vorschau_auftrag = None
        if auftrag.fehler is not None:
            if auftrag.abgebrochen:
                return
            FreeCAD.Console.PrintWarning(f"CAM-Addon: Rundgewinde-Vorschau: {auftrag.fehler}\n")
            self._zeigen(rg.Vorschau(satz=str(auftrag.fehlersatz or auftrag.fehler)))
            return
        self._zeigen(auftrag.ergebnis)

    def _passt_text(self):
        passt = rg.kugel_passt(self.gewinde)
        return groesse_zeigen(math.floor(2 * passt * 100 + 1e-6) / 100, einheiten.LAENGE)

    def _fehlt(self, satz):
        """Ein gelber Satz, was anzulegen ist, und der Knopf zur Werkzeugverwaltung."""
        self.gelb.setText(html.escape(satz, quote=False))
        self.gelb.show()
        self.knopf_werkzeug.show()
        self.ergebnis_text.setText("")
        self.panel._knoepfe_beschriften()

    def _zeigen(self, ergebnis):
        """Bahnen und Zeit ins Fenster, die Bahnen farbig ins Teil."""
        self.ergebnis = ergebnis
        if ergebnis.satz:
            self.ergebnis_text.setText("")
            self._anzeige_weg()
            self._fehlt(ergebnis.satz)
            return
        minuten = self._minuten(ergebnis.rundung, self.kugel(), self.einsatz_kugel())
        text = tr(
            "rg.gui.ergebnis_rundung",
            bahnen=f"{ergebnis.rundung.wendel_bahnen}",
            stufen=f"{ergebnis.stufen}",
        )
        if ergebnis.kanten is not None:
            minuten += self._minuten(ergebnis.kanten, self.kantenwerkzeug(), self.einsatz_kanten())
            text += " " + tr("rg.gui.ergebnis_kanten", bahnen=f"{ergebnis.kanten.wendel_bahnen}")
        text += " " + tr("rg.gui.ergebnis_zeit", zeit=_zeit_text(minuten))
        self.minuten = minuten
        self.ergebnis_text.setText(text)
        self.panel._summe_zeigen()
        if ergebnis.satz_kanten:
            self._fehlt(ergebnis.satz_kanten)
        self._anzeige_zeigen(ergebnis)
        self.panel._knoepfe_beschriften()

    def _minuten(self, bahn, werkzeug, einsatz):
        from . import vierachs_bahn as vb

        if bahn is None or werkzeug is None or einsatz is None:
            return 0.0
        _n, vorschub, _s = js.werte_im_job(werkzeug, einsatz, self.panel.job)
        if vorschub <= 0:
            return 0.0
        return vb.dauer(
            bahn,
            vorschub,
            freivorschub=self.panel._freivorschub(),
            fraeser_radius=werkzeug.durchmesser / 2,
            turning_speed=self.panel._turning_speed(),
        )

    # --- Im Teil zeigen -----------------------------------------------------------------------

    def _anzeige_zeigen(self, ergebnis):
        from . import gui_bahnvorschau as gb
        from . import vierachs_achsen as va

        panel = self.panel
        try:
            achse = panel.achse()
            l_, u_, v_ = vh.rahmen(tuple(achse.laengs), tuple(va.radial(achse)))
            bahnen, farben = [], []
            for bahn, farbe in ((ergebnis.rundung, FARBE_RUNDUNG), (ergebnis.kanten, FARBE_KANTEN)):
                if bahn is None:
                    continue
                bahnen.append(SimpleNamespace(punkte=_im_raum(bahn.punkte, l_, u_, v_)))
                farben.append(gb.farbe(farbe))
            if self._anzeige is None:
                self._anzeige = gb.Bahnvorschau(panel.doc)
            self._anzeige.zeigen("rundgewinde", bahnen, farben=farben)
        except Exception as fehler:  # noqa: BLE001 – ohne 3D-Ansicht nur der Satz
            FreeCAD.Console.PrintLog(f"CAM-Addon: Rundgewinde zeigen: {fehler}\n")

    def _anzeige_weg(self):
        if self._anzeige is not None:
            self._anzeige.weg()

    def rechnet_noch(self):
        """Rechnet der Block noch – Erkennen, die Uhr nach einer Eingabe oder die Vorschau?"""
        return self._uhr.isActive() or any(
            a is not None and not a.erledigt for a in (self._auftrag, self._vorschau_auftrag)
        )

    def fertig_rechnen(self):
        """Vor „Anlegen“: die Vorschau zu Ende rechnen (der Nebenrechner, sonst hier) – gibt
        zurück, ob es damit geht."""
        from . import nebenrechner as nr

        if not self.an():
            return True
        if self.ergebnis is None:
            if self._uhr.isActive():
                self._uhr.stop()
                self._vorschau_rechnen()
            auftrag = self._vorschau_auftrag
            if auftrag is not None and not auftrag.erledigt:
                # Ein Fehler kommt über _vorschau_angekommen ins Fenster.
                with contextlib.suppress(Exception):
                    nr.pool().warten([auftrag], zwischendurch=nr.ereignisse_ohne_eingaben)
        return self.kann_anlegen()

    def schliessen(self):
        self._uhr.stop()
        for auftrag in (self._auftrag, self._vorschau_auftrag):
            if auftrag is not None and not auftrag.erledigt:
                auftrag.abbrechen()
        self._anzeige_weg()

    # --- Anlegen -----------------------------------------------------------------------------

    def kann_anlegen(self):
        """Ohne Haken immer; sonst mit Kugel, Einsatz und einer Vorschau ohne Fehler."""
        if not self.an():
            return True
        e = self.ergebnis
        return (
            self.kugel() is not None
            and self.einsatz_kugel() is not None
            and e is not None
            and not e.satz
        )

    def anlegen(self, achse):
        """Legt „Rundgewinde Rundung“ und – wenn es geht – „Rundgewinde Kanten“ an (in der
        Transaktion des Assistenten). Gibt die Operationen zurück."""
        panel = self.panel
        sicherheit, _ueberlauf, abstand = panel._abstaende()
        abstaende = (self.ueberlauf(), abstand, sicherheit)
        kugel, einsatz = self.kugel(), self.einsatz_kugel()
        tc = js.controller_ohne_transaktion(
            panel.doc, panel.job, kugel, einsatz, panel.werkstoff(), panel._programmnummer(kugel)
        )
        angelegt = [
            ro.lege_an(
                panel.job,
                tc,
                achse,
                ro.RUNDUNG,
                self.gewinde,
                self.kennung,
                zustellung=self.zustellung(),
                seitlich=float(getattr(einsatz, "ae", 0.0) or 0.0),
                kammhoehe=self.kammhoehe(),
                abstaende=abstaende,
                halter=panel._halter_fuer(kugel),
            )
        ]
        e = self.ergebnis
        if e is not None and e.kanten is not None:
            werkzeug, einsatz_k = self.kantenwerkzeug(), self.einsatz_kanten()
            tc_k = tc
            if werkzeug is not kugel or einsatz_k is not einsatz:
                tc_k = js.controller_ohne_transaktion(
                    panel.doc,
                    panel.job,
                    werkzeug,
                    einsatz_k,
                    panel.werkstoff(),
                    panel._programmnummer(werkzeug),
                )
            angelegt.append(
                ro.lege_an(
                    panel.job,
                    tc_k,
                    achse,
                    ro.KANTEN,
                    self.gewinde,
                    self.kennung,
                    kammhoehe=self.kammhoehe(),
                    weg=self.weg(),
                    abstaende=abstaende,
                    halter=panel._halter_fuer(werkzeug),
                )
            )
        return angelegt


def _zeit_text(minuten):
    from .gui_vierachs import _zeit_text as zeit

    return zeit(minuten)


def _im_raum(punkte, l_, u_, v_):
    """Die Punkte der Bahn (a, r, φ) als Punkte im Raum (x, y, z, eilgang) für
    gui_bahnvorschau – die Wendel zwischen zwei Punkten der Bahn in ANZEIGE_GRAD-Schritten."""
    aus = []
    vorher = None
    for p in punkte:
        if vorher is not None and not p.eilgang:
            schritte = max(1, int(math.ceil(abs(p.phi - vorher.phi) / ANZEIGE_GRAD)))
        else:
            schritte = 1
        for k in range(1, schritte + 1):
            t = k / schritte
            if vorher is None:
                a, r, phi = p.a, p.r, p.phi
            else:
                a = vorher.a + t * (p.a - vorher.a)
                r = vorher.r + t * (p.r - vorher.r)
                phi = vorher.phi + t * (p.phi - vorher.phi)
            w = math.radians(phi)
            q = l_ * a + r * (math.cos(w) * u_ + math.sin(w) * v_)
            aus.append(SimpleNamespace(x=float(q[0]), y=float(q[1]), z=float(q[2]),
                                       eilgang=bool(p.eilgang)))  # fmt: skip
        vorher = p
    return aus


__all__ = ["Block", "np"]
