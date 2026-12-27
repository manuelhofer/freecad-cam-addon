# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Maschine fährt die Bahn eines Jobs ab (W-001, Stufe 4b) – der Rechenkern.

Aus der Bahn werden Stationen: je Punkt die Zeit seit Beginn des Jobs, die
Operation und der Satz, der Punkt im Programm und die Stellungen aller Achsen
dort – gerechnet wie in reichweite.py. Zwischen zwei Stationen fährt die
Maschine geradlinig in ihren Achsen; stellungen_bei(zeit) liefert sie zu jeder
Zeit. Dafür sind die Stationen dichter als in der Reichweite: Kreise in
Schritten von höchstens KREIS_SCHRITT, nach einem Bohrzyklus der Rückzug.

Zeit (spezifikation_simulation.md, 4b): Vorschubsätze mit F aus der Bahn –
FreeCAD schreibt mm/s –, ohne F mit VORSCHUB_ERSATZ und einem Hinweis; nach G93
ist F 1 ÷ Zeit des Satzes (vierachs_bahn);
Eilgang je Achse aus der Maschine, die langsamste Achse bestimmt; Beschleunigung je Achse
aus der Maschine (4d, fahrzeit: Trapezprofil, anhalten um Eilgänge und an Ecken, sonst
durchfahren) – fehlt sie, 1 m/s² bzw. 1 U/s².

Läuft ohne Oberfläche.
"""

import bisect
import math
from dataclasses import dataclass, field

from . import einheiten, export
from . import fahrzeit as fz
from . import job_schnittwerte as js
from . import maschine as m
from . import messstopp as ms
from . import reichweite as rw
from . import uebergang as ug
from .kette import LINEAR
from .sprache import tr
from .werkstoffe import mit_dezimalzeichen

KREIS_SCHRITT = 5.0  # Grad je Station auf einem Kreisbogen
VORSCHUB_ERSATZ = 1000.0  # mm/min, wenn die Bahn keinen Vorschub hat
# Fehlt ein Kennwert der Maschine: wie bei der Übergabe an CAM.
EILGANG_ERSATZ = export.VORGABE_EILGANG  # mm/min
DREH_ERSATZ = export.VORGABE_DREHGESCHWINDIGKEIT  # U/min
BESCHLEUNIGUNG_ERSATZ = export.VORGABE_BESCHLEUNIGUNG  # m/s²
DREHBESCHLEUNIGUNG_ERSATZ = export.VORGABE_DREHBESCHLEUNIGUNG  # U/s²
REVOLVER_BESCHLEUNIGUNG = 1e9  # Grad/s² – die Schaltzeit steckt schon im Tempo
REVOLVER_ERSATZ = 0.5  # s für eine halbe Umdrehung ohne eingetragene Schaltzeit


@dataclass
class Station:
    """Ein Punkt der Bahn mit seiner Zeit."""

    zeit: float  # s seit Beginn des Jobs
    operation: int  # Index in Abfahrt.operationen
    satz: int  # der wievielte Befehl der Operation (ab 1)
    punkt: tuple  # (x, y, z) im Job
    rund: dict  # Rundachsen im Programm: {"A": …, "B": …, "C": …}
    # Je Achse in Abfahrt.achsen die Stellung – None, wo die Achse hier nicht
    # mitfährt. Das Ganze None: Die Linearachsen erreichen den Punkt nicht.
    stellungen: tuple | None
    eilgang: bool  # die Bewegung hierher
    # Eine Fahrt der Maschine, die nicht im Programm steht (Spezifikation Simulation 13):
    # HOME zum Home-Punkt oder von ihm weg, WECHSEL zum Werkzeugwechselpunkt, UEBERGANG ohne
    # Wechselpunkt hinüber zur nächsten Operation; "" die Bahn.
    ziel: str = ""


HOME = "home"
WECHSEL = "wechsel"
UEBERGANG = "uebergang"


@dataclass
class OperationAbfahrt:
    """Was zu einer Operation gehört: Werkzeug, Aufnahme, Länge, ihre Stationen."""

    name: str
    tc: object  # Werkzeug-Controller
    aufnahme: object  # Werkzeugaufnahme
    laenge: float  # mm, vom Bezugspunkt (gerader Halter: der Aufnahme) bis zur Spitze
    erste: int  # Index ihrer ersten Station
    saetze: int  # Befehle ihrer Bahn
    art: str = ""  # die Art der CAM-Operation: „Adaptive“, „Deburr“ … (js.operationsart)
    lage: object = None  # Lage des Bezugspunkts in der Aufnahme (halter.lage); None: gerade
    ebene: str = ""  # in einer geschwenkten Ebene (3+2): ihre Rundachsen („A−30 C0“)
    # Hielt der Halter die Spitze höher als die Schneide allein (vierachs_operation.anstoss_von):
    # (heraus, mindestens, a von, a bis) – für „Kollision prüfen“; leer sonst.
    anstoss: tuple = ()
    # In geschwenkter Lage: so weit liegt der Nullpunkt des Programms vom Nullpunkt des Jobs
    # (reichweite.Pruefung.versatz) – die Punkte der Stationen zählen von dort; None: keiner.
    versatz: tuple = None
    # Wovon „Spitze im Programm“ zählt, wenn nicht vom Nullpunkt des Jobs (bezug_text): „Z 0 oben
    # auf dem Mantel“ …; leer: vom Nullpunkt des Jobs.
    bezug: str = ""
    # Das Rohr im Futter auf dem Rundtisch unter der 5-Achs-Transformation
    # (postprozessor.rohr_unter_transformation_im_job): Das Programm zählt von G54 an der Stirn
    # der Stange, so weit (dx, dy, dz, im Job) vom Nullpunkt des Jobs – in geschwenkter Lage die
    # Spitze am Werkstück (`werkstueck_ab`, Kinematik.am_werkstueck), sonst die Spitze wie
    # bisher, um ihn verschoben (`programm_ab`). None: wie bisher.
    werkstueck_ab: tuple = None
    programm_ab: tuple = None

    @property
    def einspannung(self):
        """Wie das Werkzeug in der Aufnahme sitzt (reichweite.Einspannung)."""
        return rw.Einspannung(self.laenge, self.lage)


def bezug_text(op, job, versatz, pruefung):
    """Wovon die Punkte der Operation im Programm zählen, in Worten fürs Prüffenster – „“, wenn
    vom Nullpunkt des Jobs. An der 4. Achse Z 0 oben auf dem Mantel (wie das Programm); das Rohr
    im Futter auf dem Rundtisch in geschwenkter Lage vom Nullpunkt nach dem Schwenken. Schreibt
    die Steuerung des Jobs es ungeschwenkt unter ihrer 5-Achs-Transformation
    (postprozessor.rohr_unter_transformation_im_job), zählt ihr Programm von der Stirn der
    Stange – in geschwenkter Lage am Werkstück (OperationAbfahrt.werkstueck_ab), sonst um sie
    verschoben (OperationAbfahrt.programm_ab): So zeigt „Spitze im Programm“ dieselben Zahlen
    wie das Programm, und die Zeile sagt, wovon sie zählen."""
    from . import vierachs_operation as vo
    from . import vierachs_rohteil as vr

    try:
        if vr.im_tischfutter(job):
            from . import einrichtblatt as eb
            from . import postprozessor as pp

            s = eb.steuerung_des_jobs(job)
            vorn = vr.stirn_oben(job) or 0.0
            werte = {"befehl": pp.transformation_name(s), "vorn": eb._zahl(vorn), "mm": eb._mm()}
            if vo.ist_rundum(op) and vo.schwenk(op):
                if pp.rohr_unter_transformation_im_job(job, s):
                    return tr("ab.bezug.trafo_geschwenkt", **werte)
                return tr("ab.bezug.geschwenkt")
            if pp.rohr_unter_transformation_im_job(job, s) and vorn > 1e-6:
                return tr("ab.bezug.stirn_stange", **werte)
            return ""
        if versatz is not None and pruefung.vierte_achse():
            return tr("ab.bezug.mantel")
    except Exception:  # noqa: BLE001 – ohne ihn fehlt nur der Zusatz in der Zeile
        return ""
    return ""


def _programm_ab(op, job):
    """(OperationAbfahrt.werkstueck_ab, OperationAbfahrt.programm_ab) der Operation: unter der
    5-Achs-Transformation der Weg zur Stirn der Stange (vierachs_rohteil.stirn_weg) – an der
    Operation in geschwenkter Lage als Spitze am Werkstück, an den übrigen als Verschiebung."""
    from . import vierachs_operation as vo
    from . import vierachs_rohteil as vr

    try:
        if not vr.im_tischfutter(job):
            return None, None
        from . import einrichtblatt as eb
        from . import postprozessor as pp

        weg = vr.stirn_weg(job)
        if weg is None or not pp.rohr_unter_transformation_im_job(job, eb.steuerung_des_jobs(job)):
            return None, None
        if vo.ist_rundum(op) and vo.schwenk(op):
            return tuple(weg), None
        return None, (tuple(weg) if any(abs(w) > 1e-9 for w in weg) else None)
    except Exception:  # noqa: BLE001 – ohne ihn zählt die Spitze wie bisher
        return None, None


def programm_nullpunkt_text(job, pruefung):
    """Ein Satz unter dem Nullpunkt im Prüffenster: wo G54 im Programm liegt, wenn nicht am
    Nullpunkt des Jobs – an der 4. Achse oben auf dem Mantel, das Rohr im Futter auf dem
    Rundtisch nach dem Schwenken oder (unter der 5-Achs-Transformation) an der Stirn der Stange;
    „“ sonst."""
    from . import einrichtblatt as eb
    from . import vierachs_rohteil as vr

    try:
        if vr.im_tischfutter(job):
            from . import postprozessor as pp

            s = eb.steuerung_des_jobs(job)
            if pp.rohr_unter_transformation_im_job(job, s):
                vorn = vr.stirn_oben(job) or 0.0
                return tr(
                    "rw.nullpunkt.trafo",
                    befehl=pp.transformation_name(s),
                    vorn=eb._zahl(vorn),
                    mm=eb._mm(),
                )
            return tr("rw.nullpunkt.geschwenkt")
        mantel = vr.mantel_oben(job)
        if mantel is not None and pruefung is not None and pruefung.vierte_achse():
            return tr(
                "rw.nullpunkt.mantel", r=eb._zahl(mantel), d=eb._zahl(2.0 * mantel), mm=eb._mm()
            )
    except Exception:  # noqa: BLE001 – ohne ihn fehlt nur der Satz
        return ""
    return ""


def _anstoss(op):
    """OperationAbfahrt.anstoss der Operation – leer, wenn sie keinen kennt."""
    from . import vierachs_operation as vo

    try:
        return vo.anstoss_von(op)
    except Exception:  # noqa: BLE001 – ohne ihn fehlt nur der Satz zum Ausspannen
        return ()


# So viele Stationen rechnen am_werkstueck_schritte und das Ende von abfahrt_schritte am Stück
# (am Nasen-Testteil höchstens ~30 ms, P-2026-10-18-66).
STATIONEN_AM_STUECK = 20000


@dataclass
class Abfahrt:
    """Die Stationen eines Jobs auf einer Maschine – abfahrt() baut sie."""

    pruefung: object  # reichweite.Pruefung
    achsen: list  # die Achsen, die sich bewegen, in der Reihenfolge der Kette
    stationen: list = field(default_factory=list)
    operationen: list = field(default_factory=list)
    hinweise: list = field(default_factory=list)
    luecken: list = field(default_factory=list)  # [reichweite.Luecke] – operations left out
    werkzeugwechsel: int = 0  # so oft wechselt das Werkzeug (für die Wechselzeit)
    wechselzeit: float = 0.0  # s je Wechsel, in den Zeiten der Stationen enthalten
    wechsel_vor: set = field(default_factory=set, repr=False)  # Stationen nach einem Wechsel
    nullpunkt: object = None  # Vector von der Werkstückaufnahme zum Nullpunkt des Jobs
    _zeiten: list = field(default_factory=list, repr=False)
    _wirksam: list = field(default_factory=list, repr=False)
    _kinematiken: dict = field(default_factory=dict, repr=False)
    _am_werkstueck: list = field(default=None, repr=False)  # am_werkstueck(), einmal gerechnet

    def kinematik(self, operation):
        """Die Kinematik (kinematik.Kinematik) für das Werkzeug der Operation mit diesem
        Index – Spitze und Achsen ineinander umrechnen."""
        from .kinematik import Kinematik

        if operation not in self._kinematiken:
            op = self.operationen[operation]
            self._kinematiken[operation] = Kinematik(
                self.pruefung, op.aufnahme, op.einspannung, self.nullpunkt, op.versatz
            )
        return self._kinematiken[operation]

    @property
    def dauer(self):
        """Die ganze Zeit in s."""
        return self.stationen[-1].zeit if self.stationen else 0.0

    def anteile(self):
        """(Vorschub, Eilgang) in s – wie viel der Zeit die Maschine im Vorschub fährt und wie
        viel im Eilgang (Manuel, 2026-10-03: „die Bearbeitung dauert rechnerisch … min“)."""
        vorschub = eilgang = 0.0
        for i, (davor, station) in enumerate(
            zip(self.stationen, self.stationen[1:], strict=False), start=1
        ):
            dauer = station.zeit - davor.zeit
            if i in self.wechsel_vor:  # der Wechsel selbst ist keine Fahrt
                dauer -= self.wechselzeit
            if station.eilgang:
                eilgang += dauer
            else:
                vorschub += dauer
        return vorschub, eilgang

    def dauer_je_operation(self):
        """[(Name, s)] je Operation in ihrer Reihenfolge – die Fahrt zu ihr (Home, Wechselpunkt)
        zählt zu ihr."""
        zeiten = [0.0] * len(self.operationen)
        for davor, station in zip(self.stationen, self.stationen[1:], strict=False):
            if 0 <= station.operation < len(zeiten):
                zeiten[station.operation] += station.zeit - davor.zeit
        return [(op.name, zeit) for op, zeit in zip(self.operationen, zeiten, strict=True)]

    def index_bei(self, zeit):
        """Die letzte Station, deren Zeit höchstens `zeit` ist (0 davor)."""
        return max(bisect.bisect_right(self._zeiten, zeit) - 1, 0)

    def wirksam(self, index):
        """Die Stellungen an Station `index`, wie die Maschine dort steht: Wo eine Achse
        nicht mitfährt oder der Punkt nicht erreichbar ist, gilt die Stellung davor
        (None: noch keine)."""
        return self._wirksam[index]

    def stellungen_felder(self, auswahl):
        """{Achse: Feld der Stellungen} an den Stationen `auswahl` (Indizes), wie die Maschine
        dort steht – NaN, wo eine Achse noch keine hat. Für Kinematik.am_werkstueck_felder."""
        import numpy as np

        zeilen = [self._wirksam[i] for i in np.asarray(auswahl).tolist()]
        feld = np.array(zeilen, dtype=float).reshape(len(zeilen), len(self.achsen))  # None: NaN
        return {a: feld[:, k] for k, a in enumerate(self.achsen)}

    def zwischen(self, index):
        """(Operation davor, Operation danach) – gehört der Weg zur Station `index` zum Übergang
        zwischen zwei Operationen (weg von der einen, zum Wechselpunkt, hinüber, hin zur nächsten)?
        Sonst None."""
        s, nummer = self.stationen, self.stationen[index].operation
        aussen = (WECHSEL, UEBERGANG)
        if index and s[index - 1].operation != nummer:
            return s[index - 1].operation, nummer
        if s[index].ziel not in aussen and not (index and s[index - 1].ziel in aussen):
            return None
        i = index - 1  # auf dem Hinweg liegt vor ihr kein Punkt der eigenen Bahn
        while i >= 0 and s[i].operation == nummer and s[i].ziel in aussen:
            i -= 1
        if i < 0:
            return None
        if s[i].operation != nummer:
            return s[i].operation, nummer
        danach = next((x.operation for x in s[index:] if x.operation != nummer), None)
        return None if danach is None or s[index].ziel not in aussen else (nummer, danach)

    def anfang(self, index):
        """(Zeit, Punkt im Programm), wo der Weg zur Station `index` beginnt. Gehört sie zu einer
        anderen Operation als die davor, zählt der Punkt für deren Werkzeug: Die Maschine steht noch
        dort, die neue Spitze reicht um den Unterschied der Längen weiter hinunter – und der Weg
        beginnt erst nach dem Wechsel."""
        davor, station = self.stationen[index - 1], self.stationen[index]
        zeit = davor.zeit + (self.wechselzeit if index in self.wechsel_vor else 0.0)
        if davor.operation == station.operation:
            return zeit, davor.punkt
        return zeit, self.kinematik(station.operation).programm(self.stellungen_an(index - 1))

    def anfaenge(self):
        """{Station: Punkt am Werkstück} – je Operation nach der ersten: wo ihr Werkzeug am Anfang des
        Wegs zu ihrer ersten Station steht (anfang). Ohne die, auf deren Weg eine Rundachse dreht; der
        Revolver steht schon auf dem Platz des neuen Werkzeugs.
        """
        ergebnis = {}
        for i in range(1, len(self.stationen)):
            davor, station = self.stationen[i - 1], self.stationen[i]
            if davor.operation == station.operation or station.stellungen is None:
                continue
            von, nach = self.stellungen_an(i - 1), self.stellungen_an(i)
            dreht = False
            for achse in [a for a in nach if a.art != LINEAR]:
                if self.pruefung.programmbuchstabe(achse) is None:  # Revolver, Spindel
                    von[achse] = nach[achse]
                elif abs(math.remainder(nach[achse] - von.get(achse, 0.0), 360.0)) > 1e-6:
                    dreht = True
            if dreht:
                continue
            lage = self.kinematik(station.operation).am_werkstueck(von)
            ergebnis[i] = tuple(float(c) for c in lage)
        return ergebnis

    def stellungen_an(self, index):
        """{Achse: Stellung} an Station `index`, wie die Maschine dort steht."""
        return {
            achse: w
            for achse, w in zip(self.achsen, self._wirksam[index], strict=True)
            if w is not None
        }

    def stellungen_bei(self, zeit):
        """{Achse: Stellung} zur Zeit `zeit`, zwischen zwei Stationen geradlinig."""
        if not self.stationen:
            return {}
        i = self.index_bei(zeit)
        von = self._wirksam[i]
        if i + 1 >= len(self.stationen):
            werte = von
        else:
            nach = self._wirksam[i + 1]
            t0, t1 = self.stationen[i].zeit, self.stationen[i + 1].zeit
            if i + 1 in self.wechsel_vor:
                # Erst wird gewechselt – die Maschine steht am Wechselpunkt –, dann fährt sie im
                # Eilgang los. Über beides verteilt kroch sie zum Startpunkt (Manuel, 2026-12-13).
                t0 = min(t0 + self.wechselzeit, t1)
            anteil = min(max((zeit - t0) / (t1 - t0), 0.0), 1.0) if t1 > t0 else 1.0
            werte = [
                a if b is None else b if a is None else a + anteil * (b - a)
                for a, b in zip(von, nach, strict=True)
            ]
        return {achse: w for achse, w in zip(self.achsen, werte, strict=True) if w is not None}

    def station_von(self, ueberschreitung):
        """Die Station an der Stelle einer Überschreitung der Reichweite
        (reichweite.Ueberschreitung) – oder None."""
        punkt = ueberschreitung.punkt
        ziel = (punkt["X"], punkt["Y"], punkt["Z"])
        for nummer, op in enumerate(self.operationen):
            if op.name != ueberschreitung.operation:
                continue
            naechste = self.operationen[nummer + 1 :]
            ende = naechste[0].erste if naechste else len(self.stationen)
            for index in range(op.erste, ende):
                station = self.stationen[index]
                if math.dist(station.punkt, ziel) < 1e-6 and all(
                    abs(station.rund.get(b, 0.0) - punkt[b]) < 1e-6 for b in rw.RUNDACHSEN
                ):
                    return index
        return None

    def am_werkstueck(self):
        """Je Station, wo die Spitze am Werkstück steht, in Koordinaten des Jobs: ihr Punkt –
        mit Rundachsen um sie gedreht (ohne TCPM, kinematik.Kinematik.am_werkstueck). So
        zeigt FreeCAD die Bahn: um das Teil herum, und sie dreht sich mit ihm. Einmal gerechnet
        und gemerkt – das Bild, der Abtrag und die Kollision fragen danach; nicht verändern."""
        return rw.zu_ende(self.am_werkstueck_schritte())

    def am_werkstueck_schritte(self):
        """am_werkstueck() als Schritte (ein Generator, das Ergebnis kommt mit StopIteration): je
        STATIONEN_AM_STUECK Stationen hält es an – so rechnet das Prüffenster es im Takt. Im Block
        je Operation alle Stationen auf einmal (Kinematik.am_werkstueck_felder): Je Station mit
        Placements stand das Prüffenster am Simultanbeispiel 1,6 s still, am Nasen-Testteil
        (330 000 Stationen) rechneten dafür die Nebenrechner; jetzt 0,4 s im Takt
        (P-2026-10-18-66)."""
        if self._am_werkstueck is not None and len(self._am_werkstueck) == len(self.stationen):
            return self._am_werkstueck
        import numpy as np

        ergebnis = []
        for anfang in range(0, len(self.stationen), STATIONEN_AM_STUECK):
            block = self.stationen[anfang : anfang + STATIONEN_AM_STUECK]
            # Ohne Drehung der Punkt selbst – im Job: Zählt das Programm von einem anderen
            # Nullpunkt (OperationAbfahrt.versatz: an der 4. Achse Z vom Mantel oben, Ø 50 sonst
            # 25 mm zu tief im Abtrag), mit dem Versatz dazu.
            punkte = [self._im_job(station) for station in block]
            dreht = [
                i
                for i, station in enumerate(block)
                if station.stellungen is not None and any(station.rund.values())
            ]
            if dreht:
                dreht = np.array(dreht)
                nummern = np.array([block[i].operation for i in dreht.tolist()])
                for nummer in np.unique(nummern).tolist():
                    auswahl = dreht[nummern == nummer]
                    gedreht = self.kinematik(nummer).am_werkstueck_felder(
                        self.stellungen_felder(auswahl + anfang)
                    )
                    for i, punkt in zip(auswahl.tolist(), gedreht.tolist(), strict=True):
                        punkte[i] = tuple(punkt)
            ergebnis.extend(punkte)
            yield
        self._am_werkstueck = ergebnis
        return ergebnis

    def _im_job(self, station):
        """Der Punkt der Station (im Programm) im Job, die Rundachsen auf 0: plus den Versatz
        ihrer Operation (OperationAbfahrt.versatz) – ohne einen der Punkt selbst."""
        nummer = station.operation
        if nummer is None or not 0 <= nummer < len(self.operationen):
            return station.punkt
        versatz = self.operationen[nummer].versatz
        if versatz is None:
            return station.punkt
        return tuple(float(p) + float(v) for p, v in zip(station.punkt, versatz, strict=True))

    def spitze(self, index, stellungen):
        """Wo die Spitze bei `stellungen` ({Achse: Stellung}, etwa so, wie die Maschine an
        Station `index` wirklich steht) im Programm steht: {"X": …, "Y": …, "Z": …} und die
        Rundachsen – für den Abspieler (4e)."""
        operation = self.stationen[index].operation
        kinematik = self.kinematik(operation)
        op = self.operationen[operation] if 0 <= operation < len(self.operationen) else None
        if op is not None and op.werkstueck_ab is not None:
            # Unter der Transformation: die Spitze im Werkstück, ab G54 an der Stirn der Stange.
            x, y, z = (
                p - float(d)
                for p, d in zip(kinematik.am_werkstueck(stellungen), op.werkstueck_ab, strict=True)
            )
        else:
            x, y, z = kinematik.programm(stellungen)
            if op is not None and op.programm_ab is not None:
                x, y, z = (p - float(d) for p, d in zip((x, y, z), op.programm_ab, strict=True))
        werte = {"X": x, "Y": y, "Z": z}
        werte.update(kinematik.rundachsen(stellungen))
        return werte

    def soll(self, index):
        """Wo die Spitze an Station `index` im Programm stehen soll ({"X": …, "Y": …, "Z": …} und
        die Rundachsen) – wie spitze(), nur aus dem Punkt der Bahn statt aus den Stellungen."""
        station = self.stationen[index]
        werte = rw._programmpunkt(station.punkt, station.rund)
        op = self.operationen[station.operation] if station.operation is not None else None
        if op is not None and op.werkstueck_ab is not None:
            kinematik = self.kinematik(station.operation)
            stellungen = kinematik.stellungen(station.punkt, station.rund)
            if stellungen is not None:
                punkt = kinematik.am_werkstueck(stellungen)
                for k, p, d in zip("XYZ", punkt, op.werkstueck_ab, strict=True):
                    werte[k] = float(p) - float(d)
        elif op is not None and op.programm_ab is not None:
            for k, d in zip("XYZ", op.programm_ab, strict=True):
                werte[k] = float(werte[k]) - float(d)
        return werte

    def _fertig(self):
        """Zeiten für die Suche und die wirksamen Stellungen je Station."""
        rw.zu_ende(self._fertig_schritte())

    def _fertig_schritte(self):
        """_fertig als Schritte: je STATIONEN_AM_STUECK Stationen hält es an. Eine Station mit
        allen Achsen übernimmt ihre Stellungen, wie sie sind (am Nasen-Testteil 0,18 s am Stück,
        P-2026-10-18-66)."""
        self._zeiten = [s.zeit for s in self.stationen]
        letzte = (None,) * len(self.achsen)
        self._wirksam = wirksam = []
        for i, station in enumerate(self.stationen, start=1):
            stellungen = station.stellungen
            if stellungen is not None:
                if None in stellungen:
                    letzte = tuple(
                        alt if neu is None else neu
                        for alt, neu in zip(letzte, stellungen, strict=True)
                    )
                else:
                    letzte = tuple(stellungen)
            wirksam.append(letzte)
            if i % STATIONEN_AM_STUECK == 0:
                yield


def abfahrt(pruefung, job, nullpunkt_des_jobs=None, bibliothek=None):
    """Die Stationen aller aktiven Operationen des Jobs auf der Maschine der Prüfung – am Stück
    (abfahrt_schritte)."""
    return rw.zu_ende(abfahrt_schritte(pruefung, job, nullpunkt_des_jobs, bibliothek))


def abfahrt_schritte(pruefung, job, nullpunkt_des_jobs=None, bibliothek=None):
    """Die Stationen aller aktiven Operationen des Jobs auf der Maschine der Prüfung – als
    Schritte (ein Generator, die Abfahrt kommt mit StopIteration): je reichweite.TAKT_SCHRITTE
    Schritte hält es an, so rechnet das Prüffenster einen großen Job im Takt (P-2026-10-11-41).

    Operationen, die die Prüfung übergeht (kein Werkzeug-Controller, kein
    Platz am Revolver, zu viele Linearachsen, eine Rundachse, die die Maschine
    nicht hat), fehlen – das sagt schon die Reichweite (reichweite.Pruefung.pruefe_job).
    Eine überschrittene Grenze lässt nichts aus: Sie ist eine Station, der Abspieler
    hält dort an (4a/4b); nur das Programm lässt die Operation aus (postprozessor).
    """
    from . import maschinenzugang as mz
    from . import postprozessor as pp
    from . import schwenken as sw
    from . import simultan_operation as so
    from . import vierachs_operation as vo

    if nullpunkt_des_jobs is None:
        nullpunkt_des_jobs = rw.nullpunkt(job, pruefung)
    ergebnis = Abfahrt(pruefung, achsen=[], nullpunkt=nullpunkt_des_jobs)
    if pruefung.werkstueckaufnahme is None:
        return ergebnis
    vorbereitet = []
    bewegt = set()  # die Achsen, die für eine der benutzten Werkzeugaufnahmen fahren
    alle = rw.operationen_mit_ebene(job)
    leer = [pp.ohne_arbeit(op) for op, _ebene in alle]
    for (op, ebene), ohne_arbeit in zip(alle, leer, strict=True):
        tc = getattr(op, "ToolController", None)
        aufnahme = pruefung.werkzeugaufnahme(getattr(tc, "ToolNumber", 0)) if tc else None
        if aufnahme is None:
            ergebnis.luecken += (
                rw.luecke_ohne_platz(op, getattr(tc, "ToolNumber", 0))
                if tc
                else rw.luecke_ohne_werkzeug(op)
            )
            continue
        if ohne_arbeit and not all(leer):
            # Nichts zu fräsen: Das Programm lässt sie aus, samt ihrem Werkzeugwechsel.
            ergebnis.hinweise.append(tr("pp.hinweis.leer", name=op.Label))
            continue
        linear, _drehachsen = pruefung.achsen_fuer(aufnahme)
        if len(linear) > 3:
            ergebnis.luecken += rw.luecke_nicht_fahrbar(op)
            continue
        eingespannt = rw.einspannung(tc, bibliothek)
        versatz = None  # in geschwenkter Lage: vom Nullpunkt nach dem Schwenken (unten)
        try:
            # In einer geschwenkten Ebene die Sätze ohne Schwenkzyklus (3+2, schwenken).
            m_bahn = sw.Maschine(pruefung, aufnahme, eingespannt, nullpunkt_des_jobs)
            if ebene is None and so.ist_simultan(op):
                programm = so.programm(op, m_bahn)
                befehle = programm.befehle
                if programm.hinweis:
                    ergebnis.hinweise.append(f"{op.Label}: {programm.hinweis}")
            else:
                befehle = pruefung.befehle(op, ebene, aufnahme, eingespannt, nullpunkt_des_jobs)
            # In geschwenkter Lage zählen die Sätze vom Nullpunkt nach dem Schwenken.
            if ebene is None:
                versatz = pruefung.versatz(op, aufnahme, eingespannt, nullpunkt_des_jobs)
            # Ohne Ebene liest unten dieselbe Bahn noch einmal (ohne Start): einmal gelesen für
            # beide – am 4-Achs-Testteil 330 000 Schritte (P-2026-10-11-11).
            schritte = None
            if ebene is None:
                unbekannt = []
                schritte = []
                for stueck in rw.teile(pruefung.schritte(befehle, unbekannt.append, True)):
                    schritte.extend(stueck)
                    yield
            grund = mz.bahn_grund(
                m_bahn,
                befehle,
                op.Label,
                grenzen=False,
                schritte=None if schritte is None else (schritte, unbekannt),
                versatz=versatz,
                werkzeug=mz.werkzeug_text(op),
            )
            if grund:
                ergebnis.hinweise.append(
                    f"{op.Label}: " + tr("pp.hinweis.simultan_ausgelassen", grund=grund)
                )
                ergebnis.luecken += rw.luecke_nicht_fahrbar(op)
                continue
        except ValueError as fehler:
            ergebnis.hinweise.append(
                f"{op.Label}: " + tr("pp.hinweis.simultan_ausgelassen", grund=str(fehler))
            )
            ergebnis.luecken += rw.luecke_nicht_fahrbar(op)
            continue
        vorbereitet.append(
            (op, tc, aufnahme, eingespannt, linear, befehle, ebene, schritte, versatz)
        )
        bewegt.update(pruefung.gefahrene_achsen(aufnahme))
    _zurueck_schwenken(pruefung, vorbereitet, nullpunkt_des_jobs)
    ergebnis.achsen = [a for a in pruefung.kette.achsen if a in bewegt]
    index = {a: i for i, a in enumerate(ergebnis.achsen)}
    tempo = _tempo(pruefung.maschine, ergebnis.achsen)
    beschleunigung = _beschleunigung(pruefung.maschine, ergebnis.achsen)
    linear_achsen = [a.art == LINEAR for a in ergebnis.achsen]

    vorher = None  # (Punkt, Rundachsen, wirksame Stellungen) der letzten Station
    saetze = []  # fahrzeit.Satz je Station nach der ersten – die Zeiten kommen zum Schluss
    # Home- und Wechselpunkt der Maschine (Spezifikation Simulation 13): Mit einem Home-Punkt
    # beginnt und endet das Abfahren dort, vor jedem Werkzeugwechsel fährt die Maschine zum
    # Wechselpunkt – zuerst die Achse, die das Werkzeug vom Teil wegzieht, und zurück zuerst
    # die anderen.
    home = _heimat(pruefung.maschine, ergebnis.achsen, "Home")
    # Der Wechselpunkt in MKS (wie der Verfahrweg; leer: der Home-Punkt) – oder in WKS: die
    # Spitze des Werkzeugs, ab dem Nullpunkt des Jobs, je Achse mit eigenem Wechselpunkt; die
    # anderen bleiben stehen (Manuel, 2026-10-03: „sollte MKS sein … oder wechselbar“).
    wechsel_wks = {}
    if m.wechsel_bezug(pruefung.maschine) == m.WECHSEL_WKS:
        wechsel_wks = _wechsel_wks(pruefung.maschine, ergebnis.achsen)
        wechsel = (None,) * len(ergebnis.achsen)
    else:
        wechsel = tuple(
            w if w is not None else h
            for w, h in zip(
                _heimat(pruefung.maschine, ergebnis.achsen, "Wechsel"), home, strict=True
            )
        )
    fraese = not _ist_drehmaschine(pruefung)  # an der Drehmaschine zieht X weg
    zuerst = _rueckzug(pruefung.maschine, ergebnis.achsen, fraese)
    # Die Wege zwischen zwei Operationen wie im Programm (uebergang): Wann es zum Wechselpunkt
    # fährt, hängt an der Steuerung.
    steuerung = _steuerung(job)
    vorlage = steuerung.wechselpunkt_wks if wechsel_wks else steuerung.wechselpunkt_mks
    mit_punkt = bool(steuerung.wechselpunkt and vorlage)  # schreibt das Programm ihn?
    einstiege = [_einstieg(eintrag, fraese) for eintrag in vorbereitet]
    hoechste = max((e.z for e in einstiege if e.z is not None), default=None)
    dreh_hoch = max((e.z for e in einstiege if e.z is not None and e.dreht), default=None)

    def anfahren(stellungen, nummer, ziel, rund=None, eilgang=True):
        """Eine Station außerhalb der Bahn: die Maschine im Eilgang auf `stellungen`
        (None: die Achse bleibt), ihr Punkt im Programm aus der Kinematik der Operation. `rund`: die
        Rundachsen, auf die es dabei dreht; None: Sie bleiben."""
        nonlocal vorher
        wirksam = _wirksam(vorher, stellungen, len(index))
        if vorher is not None:
            saetze.append(
                fz.Satz(0.0, 0.0, 0.0, fest=_eilgangzeit(vorher[2], wirksam, tempo, beschleunigung))
            )
        werte = {a: w for a, w in zip(ergebnis.achsen, wirksam, strict=True) if w is not None}
        punkt = tuple(ergebnis.kinematik(nummer).programm(werte))
        if rund is None:
            rund = vorher[1] if vorher is not None else dict.fromkeys(rw.RUNDACHSEN, 0.0)
        ergebnis.stationen.append(Station(0.0, nummer, 0, punkt, rund, stellungen, eilgang, ziel))
        vorher = (punkt, rund, wirksam)

    def zurueckziehen(nach, nummer, ziel):
        """Zum Wechsel- oder Home-Punkt: erst die Achse, die wegzieht, dann alle."""
        if not any(n is not None for n in nach):
            return
        erst = tuple(n if z else None for n, z in zip(nach, zuerst, strict=True))
        if any(n is not None for n in erst):  # hat die wegziehende Achse keinen Wert: gleich alle
            anfahren(erst, nummer, ziel)
        anfahren(nach, nummer, ziel)

    def hoehe(z, nummer, loeser, linearachsen, eilgang=True, auch_tiefer=False):
        """Die wegziehende Achse auf `z` (im Programm der Operation `nummer`, mit ihrem Werkzeug),
        alles andere bleibt – nur hinauf, außer mit `auch_tiefer`."""
        steht = {a: w for a, w in zip(ergebnis.achsen, vorher[2], strict=True) if w is not None}
        x, y, jetzt = ergebnis.kinematik(nummer).programm(steht)
        geloest, _dreh = loeser(vorher[1])
        if geloest is None or abs(z - jetzt) < 1e-6 or (z < jetzt and not auch_tiefer):
            return
        werte = geloest.werte(x, y, z)
        stellungen = [None] * len(index)
        for achse, wert in zip(linearachsen, werte, strict=True):
            if achse in index and zuerst[index[achse]]:
                stellungen[index[achse]] = wert
        anfahren(tuple(stellungen), nummer, UEBERGANG, eilgang=eilgang)

    def erreichbar(ziel):
        """Fährt das Programm diesen Wechselpunkt an? An der Fräse nur mit Z – ohne ginge es auf
        Arbeitshöhe quer."""
        zieht = any(w is not None and z for w, z in zip(ziel, zuerst, strict=True))
        return any(w is not None for w in ziel) and (zieht or not fraese)

    anflug = False  # die nächste Station kommt vom Home- oder Wechselpunkt
    anflug_von = HOME  # woher sie kommt (Station.ziel)
    vorheriger_tc = None
    gewechselt = []  # je Werkzeugwechsel die Station, vor der er dauert (Wechselzeit)
    davor = None  # (Lösung, Linearachsen) der Operation davor – für den Wechselpunkt in WKS
    nummer_davor = 0  # an welcher Stelle in `vorbereitet` die Operation davor stand
    for nummer_ab, eintrag in enumerate(vorbereitet):
        op, tc, aufnahme, eingespannt, linear, befehle, ebene, schritte, versatz = eintrag
        del eintrag
        vorbereitet[nummer_ab] = None  # die Schritte dieser Operation nicht länger als nötig
        geschwenkt = ebene is not None
        loesung = pruefung.loeser(aufnahme, eingespannt, rw._plus(nullpunkt_des_jobs, versatz))
        nummer = len(ergebnis.operationen)
        # Zum Wechselpunkt, wo das Programm es tut (uebergang.drives_to_change_point): mit einem
        # neuen Werkzeug, und wo jede Bearbeitung hinter ihrer Sprungmarke ein vollständiger
        # Einstieg ist (D-4). Sonst hebt es auf die höhere der beiden Höhen und fährt dort hinüber.
        # Gewechselt wird nur, wo sich das Werkzeug ändert (die Wechselzeit). Der Messstopp fährt
        # selbst zum Wechselpunkt (unten), und wer schon von dort kommt, muss nicht noch einmal.
        einstieg = einstiege[nummer_ab]
        messstopp = ms.ist_messstopp(op)
        if nummer:
            neues = getattr(tc, "ToolNumber", None) != getattr(vorheriger_tc, "ToolNumber", None)
            einfach = einstieg.einfach and einstiege[nummer_davor].einfach
            neuer_einstieg = neues or (steuerung.marken and steuerung.einstieg_je_marke)
            hoch = None  # so hoch muss es sein, bevor es quer geht (im Programm der davor)
            if einfach and vorher is not None:
                am_job = einstiege[nummer_davor].versatz
                # Um wie viel es länger ist, weiß das Programm nur aus der Werkzeugverwaltung.
                laenger = 0.0
                if neues:
                    laenger = pp._laenger(
                        *(
                            pp._einspannung_des_controllers(c, bibliothek)[3]
                            for c in (vorheriger_tc, tc)
                        )
                    )
                hoch = ug.travel_height(vorher[0][2] + am_job, einstieg.z, laenger) - am_job
            if messstopp:
                dorthin = neues
            else:
                # In einer Ebene fährt es immer hin (das Programm in derselben Ebene ohne
                # Sprungmarken nicht: spezifikation_simulation 13, offen).
                dorthin = (fraese and not einfach) or ug.drives_to_change_point(steuerung, neues)
            if not anflug:
                unten = hoch if hoechste is None or hoch is None else max(hoch, hoechste - am_job)
                ziel = _wechsel_ziel(wechsel, wechsel_wks, vorher, davor, index, unten)
                if dorthin and mit_punkt and erreichbar(ziel):
                    zurueckziehen(ziel, nummer - 1, WECHSEL)
                    anflug, anflug_von = True, WECHSEL
                elif not messstopp and hoch is not None:
                    hoehe(hoch, nummer - 1, *davor)
                    if einstieg.z is not None or (einstieg.quer and neuer_einstieg):
                        anflug, anflug_von = True, UEBERGANG
            if neues:
                gewechselt.append(len(ergebnis.stationen))
        nummer_davor = nummer_ab
        vorheriger_tc = tc
        davor = (loesung, linear)
        ergebnis.operationen.append(
            OperationAbfahrt(
                op.Label,
                tc,
                aufnahme,
                eingespannt.laenge,
                len(ergebnis.stationen),
                len(befehle),
                js.operationsart(op),
                eingespannt.lage,
                _ebene_text(ebene, pruefung, aufnahme) if geschwenkt else "",
                _anstoss(op),
                versatz,
                "" if geschwenkt else bezug_text(op, job, versatz, pruefung),
                *((None, None) if geschwenkt else _programm_ab(op, job)),
            )
        )
        if nummer == 0 and any(h is not None for h in home):
            anfahren(home, nummer, HOME)
            anflug = True
        elif nummer == 0 and fraese and _von_oben(op, geschwenkt, wechsel_wks, wechsel, zuerst):
            # Eine 4-Achs-Operation zuerst: Das Programm fährt vor dem ersten Wechsel zum
            # Wechselpunkt und kommt von dort oben an den ersten Punkt (
            # uebergang.across_then_down) – so auch hier, damit die Kollision das Hinunterfahren sieht.
            anfahren(wechsel, nummer, WECHSEL)
            anflug, anflug_von = True, WECHSEL
        if messstopp and vorher is not None:
            # Zum Messen weg vom Teil: an den Wechselpunkt, wie der Postprozessor ihn schreibt
            # (Spezifikation Strategien 12.4, an Manuels Siemens F_HOME) – ohne einen nur Z hoch.
            if anflug:  # schon dort (mit einem anderen Werkzeug gewechselt)
                anfahren((None,) * len(index), nummer, WECHSEL)
                continue
            unten = vorher[0][2]
            if hoechste is not None:
                unten = max(unten, hoechste - einstieg.versatz)
            ziel = _wechsel_ziel(wechsel, wechsel_wks, vorher, davor, index, unten)
            if mit_punkt and erreichbar(ziel):
                zurueckziehen(ziel, nummer, WECHSEL)
                anflug, anflug_von = True, WECHSEL
            elif einstieg.stopp_z is not None:
                hoehe(einstieg.stopp_z, nummer, loesung, linear)
            continue
        if nummer and vorher is not None and einstieg.einfach:
            # Ohne eigenes Wort für die Rundachse ist sie für 0 gerechnet: Das Programm dreht sie davor
            # zurück (uebergang.rotary_zero), bevor es quer geht und schon mit dem neuen Werkzeug –
            # hinter einer Sprungmarke auch, wenn sie schon dort steht.
            verdreht = any(abs(math.remainder(w, 360.0)) > 1e-6 for w in vorher[1].values())
            je_marke = steuerung.marken and steuerung.einstieg_je_marke
            if dreh_hoch is not None and not einstieg.dreht and einstiege[nummer_davor].einfach:
                if (verdreht or je_marke) and (anflug_von == UEBERGANG or wechsel_wks):
                    frei = max(dreh_hoch, dreh_hoch if einstieg.z is None else einstieg.z)
                    hoehe(frei - einstieg.versatz, nummer, loesung, linear)
                if verdreht:
                    null = {b: 360.0 * round(w / 360.0) for b, w in vorher[1].items()}
                    _geloest, dreh = loesung(null)
                    stellungen = [None] * len(index)
                    for achse, wert in dreh.items():
                        if achse in index:
                            stellungen[index[achse]] = wert
                    anfahren(tuple(stellungen), nummer, anflug_von, null)
            for z, eilgang in einstieg.erst_z:  # ihr erster Satz fährt nur Z: hier, dann quer
                hoehe(z, nummer, loesung, linear, eilgang, auch_tiefer=True)
                anflug = False
        ohne_vorschub = False
        # In einer Ebene beginnt die Operation dort, wo die davor endete: hoch auf die
        # Schwenkhöhe, schwenken – das fährt die Maschine mit, und die Kollision prüft es.
        # Ebenso in geschwenkter Lage („C, A auf 90°“, vierachs_operation.schwenk).
        schwenkt = geschwenkt or bool(vo.schwenk(op))
        start = vorher[:2] if schwenkt and vorher is not None else None
        # Ein Eilgang, für die Kollision in Schritte geteilt (eine Rundachse in 1°), fährt die
        # Maschine in einem Zug: einmal anfahren, einmal bremsen – nicht an jedem Schritt (das
        # Zurückschwenken nach dem Wegkippen dauerte so 15,8 statt 1,7 s).
        eil_schritt, eil_anfang, eil_bisher = None, None, 0.0
        if schritte is None or start is not None:
            schritte = rw._bahn(befehle, lambda _name: None, rueckzug=True, start=start)
        for stueck in rw.teile(schritte):
            for schritt in stueck:
                # _punkte gibt je Punkt die Rundachsen des Schritts: eine Lösung für alle.
                geloest, dreh = loesung(schritt.rund)
                for punkt, rund in _punkte(schritt, geloest):
                    stellungen = _stellungen(geloest, dreh, punkt, linear, index)
                    if anflug_von == UEBERGANG and anflug and stellungen is not None:
                        # Schon auf der Höhe des ersten Punkts: hinüber ist der erste Satz selbst.
                        anflug = any(
                            z and s is not None and w is not None and abs(s - w) > 1e-6
                            for z, s, w in zip(zuerst, stellungen, vorher[2], strict=True)
                        )
                    if anflug and stellungen is not None:
                        # Vom Home- oder Wechselpunkt: erst die anderen Achsen über den Punkt, die
                        # wegziehende bleibt oben. Steht sie nicht ganz oben, dreht die Rundachse
                        # wie im Programm zuletzt, auf der sicheren Höhe (uebergang.across_then_down).
                        zuletzt = [False] * len(index)
                        if einstieg.einfach and (anflug_von == UEBERGANG or wechsel_wks):
                            zuletzt = [
                                a.art != LINEAR and pruefung.programmbuchstabe(a) is not None
                                for a in ergebnis.achsen
                            ]
                        dreht_noch = any(
                            r and s is not None and w is not None and abs(s - w) > 1e-6
                            for r, s, w in zip(zuletzt, stellungen, vorher[2], strict=True)
                        )
                        bleibt = zuletzt if dreht_noch else [False] * len(index)
                        anfahren(
                            tuple(
                                None if z or b else s
                                for s, z, b in zip(stellungen, zuerst, bleibt, strict=True)
                            ),
                            nummer,
                            anflug_von,
                            vorher[1] if dreht_noch else rund,
                        )
                        if dreht_noch:
                            anfahren(
                                tuple(
                                    None if b else s
                                    for s, b in zip(stellungen, bleibt, strict=True)
                                ),
                                nummer,
                                anflug_von,
                            )
                    anflug = False
                    wirksam = _wirksam(vorher, stellungen, len(index))
                    if vorher is not None:
                        geteilt = schritt.eilgang and schritt.anteil < 1.0 - 1e-12
                        if not geteilt:
                            eil_schritt = None
                        if geteilt:
                            # Ein Teil eines Eilgangs, in dem eine Rundachse dreht (reichweite._bahn
                            # teilt ihn in DREH_SCHRITT): die Zeit vom Anfang des Satzes bis hier.
                            if eil_schritt != schritt.satz:
                                eil_schritt, eil_anfang, eil_bisher = schritt.satz, vorher[2], 0.0
                            bis_hier = _eilgangzeit(eil_anfang, wirksam, tempo, beschleunigung)
                            saetze.append(
                                fz.Satz(0.0, 0.0, 0.0, fest=max(bis_hier - eil_bisher, 0.0))
                            )
                            eil_bisher = max(bis_hier, eil_bisher)
                        elif schritt.eilgang:
                            eilgang = _eilgangzeit(vorher[2], wirksam, tempo, beschleunigung)
                            saetze.append(fz.Satz(0.0, 0.0, 0.0, fest=eilgang))
                        elif schritt.invers and schritt.vorschub > 0:
                            # G93: F = 1 ÷ Zeit des Satzes in Minuten, FreeCAD führt es ÷ 60 –
                            # der Satz dauert 1 ÷ F Sekunden, jeder Schritt seinen Anteil; schneller
                            # als im Eilgang fährt keine Achse. Nicht vom Stand in den Stand: Die
                            # Sätze einer Spirale gehen ineinander über – so gerechnet dauerte sie
                            # siebenmal so lang (test_vierachs_pruefen, P-2026-10-01-34).
                            hoechstens = _eilgangzeit_ohne_anfahren(vorher[2], wirksam, tempo)
                            fest = max(schritt.anteil / schritt.vorschub, hoechstens)
                            saetze.append(fz.Satz(0.0, 0.0, 0.0, fest=fest))
                        else:
                            vorschub = schritt.vorschub * 60.0  # mm/min
                            if vorschub <= 0:
                                ohne_vorschub = True
                                vorschub = VORSCHUB_ERSATZ
                            saetze.append(
                                _vorschubsatz(
                                    vorher,
                                    punkt,
                                    rund,
                                    wirksam,
                                    vorschub,
                                    _eilgangzeit(vorher[2], wirksam, tempo, beschleunigung),
                                    tempo,
                                    beschleunigung,
                                    linear_achsen,
                                )
                            )
                    ergebnis.stationen.append(
                        Station(0.0, nummer, schritt.satz, punkt, rund, stellungen, schritt.eilgang)
                    )
                    vorher = (punkt, rund, wirksam)
            yield
        if ohne_vorschub:
            gezeigt = f"{einheiten.gerundet(VORSCHUB_ERSATZ, einheiten.VORSCHUB):g}"
            ergebnis.hinweise.append(
                tr(
                    "ab.ohne_vorschub",
                    operation=op.Label,
                    vorschub=f"{gezeigt} {einheiten.einheit(einheiten.VORSCHUB)}",
                )
            )
    if ergebnis.operationen:
        zurueckziehen(home, len(ergebnis.operationen) - 1, HOME)
    zeit = 0.0
    dauert = m.wechselzeit(pruefung.maschine)
    wechsel_vor = set(gewechselt) if dauert > 0 else set()
    for i, (station, dauer) in enumerate(
        zip(ergebnis.stationen[1:], fz.zeiten(saetze), strict=True), start=1
    ):
        zeit += dauer + (dauert if i in wechsel_vor else 0.0)
        station.zeit = zeit
        if i % STATIONEN_AM_STUECK == 0:
            yield
    ergebnis.werkzeugwechsel = len(gewechselt)
    ergebnis.wechselzeit, ergebnis.wechsel_vor = dauert, wechsel_vor
    yield from ergebnis._fertig_schritte()
    return ergebnis


def _zurueck_schwenken(pruefung, vorbereitet, nullpunkt_des_jobs):
    """In geschwenkter Lage („C, A auf 90°“): Wo es danach ohne sie weitergeht (eine Operation
    ungeschwenkt, oder das Ende), schwenkt das Programm zurück – hoch, über C, die festen
    Rundachsen auf 0 (postprozessor._schwenken_aus). Dieselben Sätze kommen ans Ende der
    Operation, so fährt die Prüfung sie mit; sonst stand A dort weiter auf −90, und eine Operation
    danach (die Stirn von oben planen) lief mit gekipptem Tisch (Zweifler 2026-11-14)."""
    from . import schwenken as sw
    from . import vierachs_operation as vo

    for k, eintrag in enumerate(vorbereitet):
        op, tc, aufnahme, eingespannt, linear, befehle, ebene, schritte, versatz = eintrag
        fest = vo.schwenk(op) if ebene is None and vo.ist_rundum(op) else {}
        if not fest:
            continue
        if k + 1 < len(vorbereitet):
            naechste, ebene_danach = vorbereitet[k + 1][0], vorbereitet[k + 1][6]
            if ebene_danach is None and vo.ist_rundum(naechste) and vo.schwenk(naechste) == fest:
                continue  # weiter in derselben Lage – die nächste schwenkt selbst (schon dort)
        maschine = sw.Maschine(pruefung, aufnahme, eingespannt, nullpunkt_des_jobs)
        zurueck = sw.zurueck_aus_der_lage(sw.schwenkung_der_operation(op, maschine))
        if zurueck:
            vorbereitet[k] = (
                op, tc, aufnahme, eingespannt, linear, befehle + zurueck, ebene, None, versatz
            )  # fmt: skip


def dauer_text(sekunden):
    """Eine Dauer, wie man sie sagt: „2 h 40 min“, „12 min“, „2,5 min“, „45 s“."""
    s = max(sekunden, 0.0)
    zeichen = einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT
    if s >= 3600.0:
        stunden, rest = divmod(round(s / 60.0), 60)
        return tr("zeit.stunden", h=int(stunden), min=int(rest))
    if s >= 600.0:
        return tr("zeit.minuten", min=f"{s / 60.0:.0f}")
    if s >= 60.0:
        return tr("zeit.minuten", min=mit_dezimalzeichen(f"{s / 60.0:.1f}", zeichen))
    return tr("zeit.sekunden", s=f"{s:.0f}")


def zeit_text(sekunden):
    """„1:05,3“ – Minuten und Sekunden mit einer Nachkommastelle."""
    minuten, rest = divmod(max(sekunden, 0.0), 60.0)
    zeichen = einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT
    return mit_dezimalzeichen(f"{int(minuten)}:{rest:04.1f}", zeichen)


def _punkte(schritt, geloest):
    """Die Punkte eines Schritts: ein Punkt – oder die Stationen auf einem Kreisbogen, ohne
    sein Ende (das kommt als eigener Schritt): in Schritten von höchstens KREIS_SCHRITT und
    dort, wo eine Achse umkehrt. An diesen Stellen misst die Reichweite, wie weit eine
    Achse fährt; so ist jede Überschreitung auch eine Station."""
    if schritt.art == "punkt":
        yield schritt.ort, schritt.rund
        return
    bogen = schritt.ort
    anzahl = max(1, math.ceil(abs(math.degrees(bogen.winkel)) / KREIS_SCHRITT))
    anteile = [k / anzahl for k in range(1, anzahl)]
    if geloest is not None:
        for t in bogen.anteile(geloest.s):
            if all(abs(t - schon) > 1e-9 for schon in anteile):
                anteile.append(t)
    for t in sorted(anteile):
        yield bogen.bei(t), schritt.rund


def _stellungen(geloest, dreh, punkt, linear, index):
    """Die Stellungen als Tupel je Achse – None, wenn die Linearachsen nicht hinkommen."""
    if geloest is None or not geloest.erreichbar(*punkt):
        return None
    werte = [None] * len(index)
    for achse, wert in zip(linear, geloest.werte(*punkt), strict=True):
        werte[index[achse]] = wert
    for achse, wert in dreh.items():
        if achse in index:
            werte[index[achse]] = wert
    return tuple(werte)


def _wirksam(vorher, stellungen, anzahl):
    """Wie die Maschine an dieser Station steht (siehe Abfahrt.wirksam)."""
    if stellungen is not None and None not in stellungen:
        return stellungen  # alle Achsen gestellt: wie sie sind (am Nasen-Testteil 330 000-mal)
    alt = vorher[2] if vorher is not None else (None,) * anzahl
    if stellungen is None:
        return alt
    return tuple(a if n is None else n for a, n in zip(alt, stellungen, strict=True))


def _eilgangzeit(von, nach, tempo, beschleunigung):
    """Jede Achse fährt mit ihrem Eilgang und ihrer Beschleunigung vom Stand in den Stand;
    die langsamste bestimmt die Zeit."""
    wege = [
        b - a if a is not None and b is not None else None for a, b in zip(von, nach, strict=True)
    ]
    return fz.eilgangzeit(wege, tempo, beschleunigung)


def _eilgangzeit_ohne_anfahren(von, nach, tempo):
    """_eilgangzeit ohne Beschleunigung – jede Achse gleich mit ihrem Eilgang: der längste Weg
    durch sein Tempo (fahrzeit.trapez mit a = 0), ohne den Umweg über die allgemeine Rechnung.
    Für die Sätze in G93 fragt abfahrt() das je Station (am 4-Achs-Testteil 330 000-mal)."""
    zeit = 0.0
    for a, b, t in zip(von, nach, tempo, strict=True):
        if a is None or b is None:
            continue
        weg = abs(b - a)
        if weg <= fz.GLEICH_WEG:
            continue
        zeit = max(zeit, weg / t if t > 0 else math.inf)
    return zeit


def _vorschubsatz(vorher, punkt, rund, wirksam, vorschub, eilgang, tempo, beschleunigung, linear):
    """Der Satz im Vorschub für fahrzeit: der Weg der Spitze (dreht sich nur eine Rundachse,
    ihr Winkel), das Tempo aus dem Vorschub (mm/min) – schneller als im Eilgang fährt keine
    Achse –, die Beschleunigung der langsamsten Achse, die mitfährt, und die Richtung in den
    Achsen. Ohne Weg (ein Revolver, der zwischen zwei Operationen schwenkt) kostet der Satz
    die Zeit des Eilgangs."""
    weg = math.dist(vorher[0], punkt)
    drehweg = math.sqrt(sum((rund[b] - vorher[1].get(b, 0.0)) ** 2 for b in rw.RUNDACHSEN))
    strecke = max(weg, drehweg)
    if strecke <= 1e-9:
        return fz.Satz(0.0, 0.0, 0.0, fest=eilgang)
    richtung = tuple(
        (b - a) if a is not None and b is not None else 0.0
        for a, b in zip(vorher[2], wirksam, strict=True)
    )
    faehrt = [abs(d) > 1e-9 for d in richtung]
    langsamste = max(
        (abs(d) / schnell for d, schnell, mit in zip(richtung, tempo, faehrt, strict=True) if mit),
        default=0.0,
    )
    schnell = vorschub / 60.0
    if langsamste > 0:
        schnell = min(schnell, strecke / langsamste)
    a_bahn = min(
        (a for a, mit, lin in zip(beschleunigung, faehrt, linear, strict=True) if mit and lin),
        default=None,
    )
    if a_bahn is None:  # nur Rundachsen – oder keine Achse (der Punkt ist nicht erreichbar)
        a_bahn = min((a for a, mit in zip(beschleunigung, faehrt, strict=True) if mit), default=0.0)
    return fz.Satz(
        strecke,
        schnell,
        a_bahn,
        richtung if any(faehrt) else None,
        richtung if any(faehrt) else None,
    )


def _heimat(maschine, achsen, eigenschaft):
    """Je Achse die Stellung des Home-Punkts (`eigenschaft` "Home") oder des Wechselpunkts
    ("Wechsel") aus der Betriebsart Linear – None, wo keiner eingetragen ist."""
    betriebsarten = m.betriebsarten(maschine)
    ergebnis = []
    for achse in achsen:
        ba = next(
            (b for b in betriebsarten if b.Gelenk == achse.gelenk and b.Art == m.ART_LINEAR),
            None,
        )
        gesetzt = achse.art == LINEAR and ba is not None and getattr(ba, eigenschaft + "An", False)
        ergebnis.append(float(getattr(ba, eigenschaft)) if gesetzt else None)
    return tuple(ergebnis)


def _wechsel_wks(maschine, achsen):
    """{Achse: (Index im Programmpunkt X/Y/Z, Wert)} der Linearachsen mit eigenem Wechselpunkt,
    wenn er in WKS zählt – der Wert die Stelle der Spitze im Programm (mm; X der Drehmaschine
    als Radius, wie gespeichert)."""
    betriebsarten = m.betriebsarten(maschine)
    ergebnis = {}
    for achse in achsen:
        ba = next(
            (b for b in betriebsarten if b.Gelenk == achse.gelenk and b.Art == m.ART_LINEAR),
            None,
        )
        if achse.art != LINEAR or ba is None or not getattr(ba, "WechselAn", False):
            continue
        buchstabe = m.programmname(ba)[:1].upper()
        if buchstabe in "XYZ":
            ergebnis[achse] = ("XYZ".index(buchstabe), float(ba.Wechsel))
    return ergebnis


@dataclass
class _Einstieg:
    """Womit eine Operation beginnt – für den Weg von der davor (abfahrt)."""

    einfach: bool  # an der Fräse von oben, ohne Ebene und geschwenkte Lage (Abschnitt.von_oben)
    z: float | None = None  # ihre erste sichere Höhe, vom Nullpunkt des Jobs (uebergang)
    versatz: float = 0.0  # so viel höher zählt der Job als ihr Programm (Z)
    dreht: bool = False  # fährt sie eine Rundachse?
    quer: bool = False  # kann sie von oben über ihren ersten Punkt kommen (uebergang)?
    erst_z: list = field(default_factory=list)  # beginnt sie nur mit Z: [(Z, Eilgang)]
    stopp_z: float | None = None  # ein Messstopp: so hoch fährt er


def _einstieg(eintrag, fraese):
    from . import postprozessor as pp
    from . import vierachs_operation as vo

    op, _tc, _aufnahme, _eingespannt, _linear, befehle, ebene, _schritte, versatz = eintrag
    anfang = [pp._befehl(b) for b in befehle[: pp.ANFANG_SAETZE]]
    einfach = fraese and ebene is None and not vo.schwenk(op)
    dz = float(versatz[2]) if versatz is not None else 0.0
    if ms.ist_messstopp(op):
        hoehen = [float(w["Z"]) for name, w in anfang if name.upper() in ug.RAPID and "Z" in w]
        return _Einstieg(einfach, versatz=dz, stopp_z=hoehen[-1] if hoehen else None)
    z = ug.entry_height(anfang) if einfach else None
    dreht = einfach and any(b in w for _name, w in anfang for b in ug.ROTARY)
    quer = einfach and ug.begins_across(anfang)
    erst_z = ug.z_first(anfang) if einfach else []
    return _Einstieg(einfach, None if z is None else z + dz, dz, dreht, quer, erst_z)


def _steuerung(job):
    """Die Steuerung, für die „Programm schreiben“ den Job schreibt."""
    from . import einrichtblatt as eb
    from . import postprozessor as pp

    try:
        steuerung = eb.steuerung_des_jobs(rw.grundjob_von(job))
    except Exception:  # noqa: BLE001 – eine kaputte Einstellung: wie ohne Wahl
        steuerung = pp.steuerung(pp.VORGABE)
    if steuerung.dialekt == "mpr":  # woodWOP fährt selbst frei, das Programm sagt nichts davon
        steuerung = pp.steuerung(pp.VORGABE)
    return steuerung


def _ist_drehmaschine(pruefung):
    """Eine Drehmaschine – wie das Programm sie erkennt (postprozessor.maschineninfo)."""
    from . import maschinenspeicher as msp

    art = msp.beschreibe(pruefung.verfahren.assembly, pruefung.maschine).art
    if art == msp.UNBEKANNT:
        return m.x_im_durchmesser(pruefung.maschine)
    return art == msp.DREHMASCHINE


def _wechsel_ziel(mks, wks, vorher, davor, index, mindestens=None):
    """Die Stellungen zum Werkzeugwechsel: in MKS `mks`; in WKS (`wks` nicht leer) der Punkt der
    Spitze, an dem die Operation davor endete, mit den Werten des Wechselpunkts, gelöst mit
    ihrem Werkzeug – nur die Achsen mit eigenem Wechselpunkt fahren, an der Fräse Z nie tiefer als
    `mindestens` (wie im Programm)."""
    if not wks or vorher is None or davor is None:
        return mks
    loesung, linear = davor
    punkt = list(vorher[0])
    for stelle, wert in wks.values():
        punkt[stelle] = wert if stelle != 2 or mindestens is None else max(wert, mindestens)
    geloest, _dreh = loesung(vorher[1])
    if geloest is None:
        return mks
    werte = list(mks)
    for achse, wert in zip(linear, geloest.werte(*punkt), strict=True):
        if achse in wks and achse in index:
            werte[index[achse]] = wert
    return tuple(werte)


def _von_oben(op, geschwenkt, wechsel_wks, wechsel, zuerst):
    """Kommt `op` als erste Operation vom Wechselpunkt oben (abfahrt)? Wie im Programm
    (uebergang.across_then_down): eine 4-Achs-Operation ohne Schwenken, der Wechselpunkt
    in MKS mit der Achse, die wegzieht (an der Fräse Z). Andere Operationen beginnen wie bisher an
    ihrem ersten Punkt; das Hinabfahren dorthin zeigt die Prüfung nicht (offen)."""
    from . import vierachs_operation as vo

    if geschwenkt or wechsel_wks or vo.schwenk(op) or not vo.ist_rundum(op):
        return False
    return any(w is not None and z for w, z in zip(wechsel, zuerst, strict=True))


def _rueckzug(maschine, achsen, fraese):
    """Je Achse, ob sie zum Wechsel- und Home-Punkt zuerst fährt: an der Fräse Z – das Werkzeug
    hoch –, an der Drehmaschine X – das Werkzeug vom Teil weg."""
    buchstabe = "Z" if fraese else "X"
    betriebsarten = m.betriebsarten(maschine)
    ergebnis = []
    for achse in achsen:
        ba = next(
            (b for b in betriebsarten if b.Gelenk == achse.gelenk and b.Art == m.ART_LINEAR),
            None,
        )
        name = (ba.NcName or "").strip().upper() if ba is not None else ""
        ergebnis.append(achse.art == LINEAR and name.startswith(buchstabe))
    return tuple(ergebnis)


def _beschleunigung(maschine, achsen):
    """Je Achse ihre Beschleunigung: mm/s² bzw. Grad/s² – aus der Maschine (m/s², U/s²), fehlt
    sie, die Vorgabe; der Revolver praktisch sofort (seine Schaltzeit steckt im Tempo)."""
    betriebsarten = m.betriebsarten(maschine)
    ergebnis = []
    for achse in achsen:
        eigene = {b.Art: b for b in betriebsarten if b.Gelenk == achse.gelenk}
        if achse.art == LINEAR:
            ba = eigene.get(m.ART_LINEAR)
            ergebnis.append(((ba.Beschleunigung if ba else 0) or BESCHLEUNIGUNG_ERSATZ) * 1000.0)
        elif m.ART_REVOLVER in eigene:
            ergebnis.append(REVOLVER_BESCHLEUNIGUNG)
        else:
            ba = eigene.get(m.ART_POSITIONIEREN)
            ergebnis.append(((ba.Beschleunigung if ba else 0) or DREHBESCHLEUNIGUNG_ERSATZ) * 360.0)
    return ergebnis


def _tempo(maschine, achsen):
    """Je Achse, wie schnell sie im Eilgang fährt: mm/s bzw. Grad/s."""
    betriebsarten = m.betriebsarten(maschine)
    ergebnis = []
    for achse in achsen:
        eigene = {b.Art: b for b in betriebsarten if b.Gelenk == achse.gelenk}
        if achse.art == LINEAR:
            ba = eigene.get(m.ART_LINEAR)
            ergebnis.append(((ba.Eilgang if ba else 0) or EILGANG_ERSATZ) / 60.0)
        elif m.ART_REVOLVER in eigene:
            schaltzeit = eigene[m.ART_REVOLVER].Schaltzeit or REVOLVER_ERSATZ
            ergebnis.append(180.0 / schaltzeit)
        else:
            ba = eigene.get(m.ART_POSITIONIEREN)
            ergebnis.append(((ba.Geschwindigkeit if ba else 0) or DREH_ERSATZ) * 6.0)
    return ergebnis


def _ebene_text(ebene, pruefung, aufnahme):
    """Die Rundachsen der Ebene, wie die Steuerung sie zeigt („A−60 B0“, schwenken.text_steuerung)
    – ohne Maschine wie im Job."""
    from . import schwenken as sw

    rund = sw.rundachsen_von(ebene)
    try:
        zeichen = {}
        _linear, dreh = pruefung.achsen_fuer(aufnahme)
        for achse in pruefung._dreh_wege(aufnahme, dreh, {}):
            buchstabe = pruefung.programmbuchstabe(achse)
            if buchstabe is not None:
                from . import verfahren as vf

                zeichen[buchstabe] = vf.programm_vorzeichen(achse, pruefung.verfahren.kette)
        return (
            sw.text_steuerung(rund, zeichen=zeichen) if rund else getattr(ebene, "Rundachsen", "")
        )
    except Exception:  # noqa: BLE001 – ohne Kette: wie im Job
        return getattr(ebene, "Rundachsen", "")
