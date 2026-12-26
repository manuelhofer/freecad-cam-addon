# SPDX-License-Identifier: LGPL-2.1-or-later
"""Materialprüfung für Kugelschlichten auf von oben erreichbaren Flächen im Quader.

Die Kugelmitte bleibt beim Anstellen erhalten. Ihr Schnitt mit einem senkrechten
Materialstrahl wird über die ganze Strecke gerechnet, nicht nur an Bahnpunkten.
Das ist unabhängig vom Planer und verfolgt das Material nach den vorherigen
Operationen. Das Modellraster hat eine eigene, feinere Vernetzung.

Der Höhenquader kann keine Hinterschnitte oder beliebigen Rohteilformen darstellen;
solche Jobs werden ausdrücklich abgewiesen. Rasterwerte sind keine Zertifizierung
einer beliebigen kontinuierlichen CAD-Fläche. Auflösung und Unsicherheit gehören
deshalb zum Ergebnis; die Grathöhe wird durch diese Unsicherheit nicht vergrößert.
"""

import hashlib
import math
import time
from dataclasses import dataclass, field

import FreeCAD
import numpy as np
import Part

from . import bahn as bn
from . import hoehenfeld as hf
from . import job_schnittwerte as js
from . import pruefstand as ps
from . import restmaterial as rm
from . import shape_caches
from . import vierachs_flaechen as vf
from . import vierachs_schlichten as vs
from . import werkzeuge as wz
from .job_operationen import operationen_von
from .sprache import tr

RASTER = 0.1  # mm, zusätzlich im Test mit halbem Raster geprüft
NETZ = 0.001  # mm, unabhängig von der Vernetzung der Bahn
HOEHEN_MERKEN = 3  # so viele Soll-Höhenfelder bleiben gemerkt (Teil, Flächen, Raster)
# Beide mit der Form in jedem Eintrag: Solange er da ist, gehört ihre Kennung keiner anderen.
# (Kennung des Teils, Flächen) -> (Form, Toleranz, Netz, Auswahl, Dreiecke) – eins
_netz_gemerkt = {}
_hoehen_gemerkt = {}  # (Kennung des Teils, Toleranz, Flächen, Raster) -> (Form, (Soll, Maske))
shape_caches.register(_netz_gemerkt, _hoehen_gemerkt)
SEHNENFEHLER = 0.001  # mm, nur für konservative Zusammenfassung der Prüfkapseln
# Ab so vielen Zellen rechnet deckung() im Rechenkern. Bis 0.447.0 ab 500 (aus der Zeit des
# Programmstarts, ~2 ms). Gemessen 2026-12-11 (1600 Bahnpunkte): Schon bei 50 Zellen ist der Kern
# schneller (der Python-Weg kostet 10 bis 70 ms für sein Gitter, der Kern unter 2 ms); die
# Schwelle mit Abstand darüber. Die Zahl ist in beiden Wegen dieselbe (test_kern).
KERN_AB_ZELLEN = 150
KERN_STUECKE = 8  # in höchstens so vielen Aufrufen – für Fortschritt und Abbrechen
KERN_ZELLEN_JE_STUECK = 500  # und je Aufruf mindestens so viele Zellen
ZELLE_FEIN = 0.5  # mm – Gitterzellen der Deckung (deckung_stueck), höchstens r/4
NAH_FAKTOR = (
    1.5  # deckung: erst Kapseln näher als so viel mal √(2 r h) (mehr als der halbe Zeilenabstand)
)
NC_RESERVE = 0.00011  # mm: Steuerungsglättung 0,0001 plus Reserve für sechs Ausgabestellen


@dataclass
class Messung:
    """Material- und Lastbefunde eines Laufs; Längen in mm, Volumen in mm³."""

    rest: float = math.inf
    einschnitt: float = 0.0
    eilgang_abtrag: float = 0.0
    schnell_abtrag: float = 0.0
    schnellweg: float = 0.0
    luftweg: float = 0.0
    vorschubweg: float = 0.0
    volumen: float = 0.0
    last_max: float = 0.0  # mm², Volumen pro Weg, über 3 mm gemittelt
    eintauchungen: int = 0
    luftzuege: int = 0
    rampenwinkel_max: float = 0.0
    eintritte: list = field(default_factory=list)
    eilgaenge: list = field(default_factory=list)
    raster: float = RASTER
    unsicherheit: float = NETZ
    flaechenzellen: int = 0
    ungedeckt: int = 0
    gruende: list = field(default_factory=list)

    @property
    def luftanteil(self):
        """Anteil des Vorschubwegs, auf dem kein Material abgetragen wurde."""
        return self.luftweg / max(self.vorschubweg, 1e-12)


def kugelschnitt(xs, ys, von, nach, radius):
    """Unterster Schnitt der gesamten Kugelstrecke mit den Strahlen bei xs/ys.

    Minimiert z(t) − sqrt(R² − |xy(t) − xy(Strahl)|²) analytisch über 0 ≤ t ≤ 1.
    Dadurch bleiben zwischen zwei Bahnpunkten keine künstlichen Lücken.
    """
    a, b = np.asarray(von), np.asarray(nach)
    d = b - a
    dx, dy = xs - a[0], ys - a[1]
    quer2 = float(d[0] ** 2 + d[1] ** 2)
    if quer2 < 1e-20:
        innen = radius**2 - dx**2 - dy**2
        return np.where(innen >= 0, min(a[2], b[2]) - np.sqrt(np.maximum(innen, 0)), np.inf)
    t0 = (dx * d[0] + dy * d[1]) / quer2
    rho2 = np.maximum(0.0, dx**2 + dy**2 - t0**2 * quer2)
    innen = radius**2 - rho2
    t = t0 - d[2] * np.sqrt(np.maximum(innen, 0) / (quer2 * float(d @ d)))
    t = np.clip(t, 0.0, 1.0)
    innen = radius**2 - (dx - t * d[0]) ** 2 - (dy - t * d[1]) ** 2
    return np.where(innen >= 0, a[2] + t * d[2] - np.sqrt(np.maximum(innen, 0)), np.inf)


def _abtragen(x, y, h, z_von, schritt, von, nach, form, i_von, i_bis):
    """Das Segment `von` → `nach` senkt die Höhen `h` (Zeilen i_von … i_bis des Rasters x, y –
    h hat nur diese Zeilen); gibt das Volumen zurück, das es dort nahm."""
    ix, iy = _ausschnitt_xy(x, y, von, nach, form.radius)
    a, e = max(ix.start, i_von), min(ix.stop, i_bis)
    if a >= e:
        return 0.0
    teil = (slice(a - i_von, e - i_von), iy)
    vorher = h[teil].copy()
    # Spalte und Zeile statt eines Gitters: dieselben Werte, ohne 73 000 meshgrid-Aufrufe am
    # Folge-Vergleich (3,3 s; P-2026-10-11-98).
    xs, ys = x[a:e][:, None], y[iy][None, :]
    if form.nur_kugel:
        unten = kugelschnitt(
            xs, ys, von + (0, 0, form.radius), nach + (0, 0, form.radius), form.radius
        )
    else:
        unten = schaftschnitt(xs, ys, von, nach, form.radius)
    np.minimum(h[teil], np.maximum(z_von, unten), out=h[teil])
    return float((vorher - h[teil]).sum()) * schritt**2


def _volumina_im_kern(q, punkte, form):
    """Das Volumen je Segment, q.h danach gesenkt – im Rechenkern (Rechnung 16,
    kernel/src/sweep.rs: dieselben Formeln wie kugelschnitt/schaftschnitt, in Streifen auf allen
    Kernen). None bei wenigen Segmenten oder ohne Kern: Dann die Nebenrechner oder fahren()
    selbst."""
    from . import kern

    if len(punkte) - 1 < KERN_AB_SEGMENTE or not kern.bereit():
        return None
    ecken = np.array([(p.x, p.y, p.z) for p in punkte], dtype=float)
    ergebnis = kern.strecken_abtragen(
        q.x, q.y, q.h, q.z_von, q._schritt, ecken, form.radius, form.nur_kugel
    )
    if ergebnis is None:
        return None
    q.h[...] = ergebnis[0]
    return ergebnis[1]


def _volumina_verteilt(q, punkte, form):
    """Das Volumen je Segment (Feld, len(punkte) − 1), q.h danach gesenkt – in Streifen längs x
    auf den Nebenrechnern (abtrag_streifen). None bei wenigen Segmenten oder ohne Nebenrechner:
    Dann trägt fahren() selbst ab."""
    n = len(punkte) - 1
    if n < STREIFEN_AB or len(q.x) < 8:
        return None
    try:
        from . import nebenrechner as nr

        pool = nr.pool()
        if not pool.verfuegbar() or pool.anzahl < 2:
            return None
        ecken = np.array([(p.x, p.y, p.z) for p in punkte], dtype=float)
        anzahl = min(pool.anzahl, max(2, len(q.x) // 8))
        grenzen = np.linspace(0, len(q.x), anzahl + 1).round().astype(int)
        schluessel = "abtrag-" + hashlib.blake2b(ecken.tobytes(), digest_size=12).hexdigest()
        gemeinsam = pool.gemeinsam(schluessel, (q.x, q.y, ecken))
        art = (bool(form.nur_kugel), float(form.radius))
        auftraege = [
            pool.auftrag(
                "simultan_abtrag",
                "abtrag_streifen",
                gemeinsam,
                q.h[a:e].copy(),
                int(a),
                int(e),
                float(q.z_von),
                float(q._schritt),
                art,
            )
            for a, e in zip(grenzen[:-1], grenzen[1:], strict=True)
            if e > a
        ]
        ergebnisse = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
        pool.vergessen(schluessel)
    except Exception as fehler:  # noqa: BLE001 – dann eben hier
        FreeCAD.Console.PrintLog(f"CAM-Addon: Abtrag verteilt: {fehler}\n")
        return None
    volumina = np.zeros(n)
    for (a, e), (vol, h) in zip(
        ((a, e) for a, e in zip(grenzen[:-1], grenzen[1:], strict=True) if e > a),
        ergebnisse,
        strict=True,
    ):
        volumina += vol
        q.h[a:e] = h
    return volumina


@dataclass(frozen=True)
class _Form:
    """Was abtrag_streifen() vom Fräser braucht."""

    nur_kugel: bool
    radius: float


def abtrag_streifen(gemeinsam, h, i_von, i_bis, z_von, schritt, art):
    """Im Nebenrechner: alle Segmente der Bahn (`gemeinsam`: x, y, Punkte) nacheinander über den
    Zeilen i_von … i_bis des Rasters (`h`) – (Volumen je Segment, h danach)."""
    x, y, ecken = gemeinsam
    form = _Form(*art)
    h = np.array(h, dtype=float)
    volumina = np.zeros(len(ecken) - 1)
    # Nur die Segmente, deren Ausschnitt den Streifen trifft (wie _ausschnitt, ± Radius).
    x_lo = np.minimum(ecken[:-1, 0], ecken[1:, 0]) - form.radius
    x_hi = np.maximum(ecken[:-1, 0], ecken[1:, 0]) + form.radius
    drin = np.flatnonzero((x_hi >= x[i_von] - schritt) & (x_lo <= x[i_bis - 1] + schritt))
    for i in drin:
        volumina[i] = _abtragen(x, y, h, z_von, schritt, ecken[i], ecken[i + 1], form, i_von, i_bis)
    return volumina, h


def _ausschnitt_xy(x, y, a, b, radius):
    """_ausschnitt() mit den Achsen des Rasters statt des Quaders."""
    ix = np.searchsorted(x, [min(a[0], b[0]) - radius, max(a[0], b[0]) + radius], side="left")
    iy = np.searchsorted(y, [min(a[1], b[1]) - radius, max(a[1], b[1]) + radius], side="left")
    return slice(max(0, ix[0]), min(len(x), ix[1] + 1)), slice(
        max(0, iy[0]), min(len(y), iy[1] + 1)
    )


def _ausschnitt(q, a, b, radius):
    ix = np.searchsorted(q.x, [min(a[0], b[0]) - radius, max(a[0], b[0]) + radius], side="left")
    iy = np.searchsorted(q.y, [min(a[1], b[1]) - radius, max(a[1], b[1]) + radius], side="left")
    return slice(max(0, ix[0]), min(len(q.x), ix[1] + 1)), slice(
        max(0, iy[0]), min(len(q.y), iy[1] + 1)
    )


def schaftschnitt(xs, ys, von, nach, radius):
    """Kontinuierlicher Schnitt der ebenen Stirn eines senkrechten Schaftfräsers."""
    a, b = np.asarray(von), np.asarray(nach)
    d = b - a
    dx, dy = xs - a[0], ys - a[1]
    quer2 = float(d[0] ** 2 + d[1] ** 2)
    if quer2 < 1e-20:
        return np.where(dx**2 + dy**2 < radius**2 - 1e-8, min(a[2], b[2]), np.inf)
    t0 = (dx * d[0] + dy * d[1]) / quer2
    rho2 = np.maximum(0.0, dx**2 + dy**2 - t0**2 * quer2)
    halb = np.sqrt(np.maximum(0, radius**2 - rho2) / quer2)
    t = np.clip(t0 + (halb if d[2] < 0 else -halb), 0, 1)
    naechster = np.clip(t0, 0, 1)
    drin = (dx - naechster * d[0]) ** 2 + (dy - naechster * d[1]) ** 2 < radius**2 - 1e-8
    return np.where(drin, a[2] + t * d[2], np.inf)


# Ab so vielen Segmenten trägt fahren() in Streifen längs x auf den Nebenrechnern ab
# (P-2026-10-11-105): Was ein Segment nimmt, hängt nur vom Stand derselben Zelle davor ab – jeder
# Streifen fährt alle Segmente in ihrer Reihenfolge über seinen Zellen, die Volumina addieren sich.
STREIFEN_AB = 3000
# Ab so vielen Segmenten trägt fahren() im Rechenkern ab. Nachgemessen 2026-12-11 über den
# Dauerläufer: Der Schnittpunkt wächst mit dem Feld, das jedes Mal hin und zurück geht – 5 Segmente
# bei 2601 Zellen, 25 bei 90 601, also etwa eines je 3600 Zellen. Die Felder der Simultan-Planung
# haben RASTER 0,1 mm und damit 100 000 Zellen und mehr: Dort liegt 200 mit dem gewohnten Abstand
# über dem Schnittpunkt – die Schwelle bleibt.
KERN_AB_SEGMENTE = 200


def fahren(q, punkte, form, ae, ap, eintauchwinkel=90.0, fortschritt=None):
    """Material sequenziell abtragen und Vorschub, Last und Eilgang unabhängig messen."""
    if not (form.nur_kugel or form.eben):
        raise ValueError(tr("s5p.fehler.abtragform"))
    m = Messung(raster=q._schritt)
    fenster = []
    zug_volumen, zug_schnittweg = 0.0, 0.0
    volumina = _volumina_im_kern(q, punkte, form)
    if volumina is None:
        volumina = _volumina_verteilt(q, punkte, form)
    for i, (a, b) in enumerate(zip(punkte, punkte[1:], strict=False)):
        _meldung(fortschritt, i, len(punkte))
        von, nach = np.array((a.x, a.y, a.z)), np.array((b.x, b.y, b.z))
        if volumina is not None:
            volumen = float(volumina[i])
        else:
            volumen = _abtragen(q.x, q.y, q.h, q.z_von, q._schritt, von, nach, form, 0, len(q.x))
        weg = bn.weg(a, b)
        if b.eilgang:
            if zug_schnittweg > 1e-6 and zug_volumen < 1e-9:
                m.luftzuege += 1
            zug_volumen, zug_schnittweg = 0.0, 0.0
            m.eilgang_abtrag += volumen
            if volumen > 1e-7 and len(m.eilgaenge) < 10:
                m.eilgaenge.append((tuple(von), tuple(nach), volumen))
            fenster.clear()
            continue
        zug_volumen += volumen
        if b.anteil <= 1.0 + 1e-8:
            zug_schnittweg += weg
        if b.anteil > 1.0 + 1e-8:
            m.schnell_abtrag += volumen
            if volumen < 1e-9:
                m.schnellweg += weg
                fenster.clear()
                continue
        m.volumen += volumen
        m.vorschubweg += weg
        if volumen < 1e-9:
            m.luftweg += weg
        if math.hypot(b.x - a.x, b.y - a.y) < 1e-7 and b.z < a.z - 1e-6 and volumen > 1e-9:
            m.eintauchungen += 1
            if len(m.eintritte) < 10:
                m.eintritte.append((tuple(von), tuple(nach), volumen))
        if form.eben and volumen > 1e-7 and b.z < a.z - 1e-7:
            winkel = math.degrees(math.atan2(a.z - b.z, math.hypot(b.x - a.x, b.y - a.y)))
            m.rampenwinkel_max = max(m.rampenwinkel_max, winkel)
        if weg > 1e-9:
            fenster.append((weg, volumen))
            laenge = sum(f[0] for f in fenster)
            while len(fenster) > 1 and laenge - fenster[0][0] >= ps.BREIT_FENSTER:
                laenge -= fenster.pop(0)[0]
            if laenge >= ps.BREIT_FENSTER:
                m.last_max = max(m.last_max, sum(f[1] for f in fenster) / laenge)
    if zug_schnittweg > 1e-6 and zug_volumen < 1e-9:
        m.luftzuege += 1
    if m.luftzuege:
        m.gruende.append(tr("s5p.fehler.luftzug"))
    if m.eilgang_abtrag > 1e-7:
        m.gruende.append(tr("s5p.fehler.eilgang", volumen=f"{m.eilgang_abtrag:.3f}"))
    if m.schnell_abtrag > 1e-7:
        m.gruende.append(tr("s5p.fehler.schnell", volumen=f"{m.schnell_abtrag:.3f}"))
    if m.eintauchungen:
        m.gruende.append(tr("s5p.fehler.eintritt"))
    if m.rampenwinkel_max > eintauchwinkel + 1e-6:
        m.gruende.append(
            tr(
                "s5p.fehler.rampe",
                winkel=f"{m.rampenwinkel_max:.3f}",
                grenze=f"{eintauchwinkel:.3f}",
            )
        )
    if m.last_max > ae * ap + 1e-6:
        m.gruende.append(tr("s5p.fehler.last", last=f"{m.last_max:.3f}", grenze=f"{ae * ap:.3f}"))
    if m.luftanteil > ps.LUFT_ZULAESSIG:
        m.gruende.append(tr("s5p.fehler.luft", anteil=f"{m.luftanteil * 100:.1f}"))
    return m


class Pruefstand:
    """Unabhängiger Höhenquader für die Materialfolge vor einer Schlichtoperation."""

    def __init__(self, job, operation, bibliothek, raster=RASTER, fortschritt=None):
        form = vs._teil(job.Model.Group)
        stock = job.Stock.Shape
        box = stock.BoundBox
        if abs(stock.Volume - box.XLength * box.YLength * box.ZLength) > 1e-5:
            raise ValueError(tr("s5p.fehler.abtragform"))
        self.quader = rm.Quader(box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax, raster)
        self.form = form
        self.fortschritt = fortschritt
        # Eine sehr dünne Randzelle kann bei grober Vernetzung eine falsche Normale
        # erhalten. Feinere Vernetzung muss sie auflösen; nie eine Zelle still verwerfen.
        # Welche Feinheit das Teil braucht, hängt nur an Teil und Flächen – gemerkt mit dem Netz:
        # Der Vergleich legt je Werkzeug und Raster einen Prüfstand an, und vf.vernetze hatte das
        # feine Netz bis dahin oft schon wieder losgelassen (am Freiformbeispiel vier Netze zu je
        # 7,5 s statt zwei, 2026-12-12).
        wahl = (vf.kennung(form), tuple(sorted(vf.nummern(list(operation.Flaechen)))))
        gemerkt = _netz_gemerkt.get(wahl)
        if gemerkt is not None:
            _form, toleranz, fnetz, gewaehlt, self.dreiecke = gemerkt
        else:
            for toleranz in (NETZ, NETZ / 2, NETZ / 4):
                fnetz = vf.vernetze(form, toleranz)
                gewaehlt = np.isin(fnetz.flaeche, vf.nummern(list(operation.Flaechen)))
                self.dreiecke = fnetz.netz.punkte[fnetz.netz.dreiecke[gewaehlt]]
                n = np.cross(
                    self.dreiecke[:, 1] - self.dreiecke[:, 0],
                    self.dreiecke[:, 2] - self.dreiecke[:, 0],
                )
                if len(n) and not np.any(np.abs(n[:, 2]) < 0.05 * np.linalg.norm(n, axis=1)):
                    break
            else:
                raise ValueError(tr("s5p.fehler.abtragform"))
            _netz_gemerkt.clear()  # eins: das feine Netz ist groß
            _netz_gemerkt[wahl] = (form, toleranz, fnetz, gewaehlt, self.dreiecke)
        self.unsicherheit = toleranz
        # Soll und Maske sind teuer (am Freiformbeispiel je 2–5 s) und hängen nur an Netz, Flächen
        # und Raster – gemerkt für den nächsten Vergleich desselben Teils.
        schluessel = (
            vf.kennung(form),
            toleranz,
            tuple(sorted(vf.nummern(list(operation.Flaechen)))),
            self.quader.x[0],
            self.quader.x[-1],
            len(self.quader.x),
            self.quader.y[0],
            self.quader.y[-1],
            len(self.quader.y),
        )
        gemerkt = _hoehen_gemerkt.get(schluessel, (None, None))[1]
        if gemerkt is None:
            from . import vierachs_huelle as vh

            soll = hf.hoehen(fnetz.netz, self.quader.x, self.quader.y)
            nur = vh.Netz(fnetz.netz.punkte, fnetz.netz.dreiecke[gewaehlt], toleranz)
            gemerkt = (soll, hf.hoehen(nur, self.quader.x, self.quader.y) > hf.KEIN_TREFFER / 2)
            _hoehen_gemerkt[schluessel] = (form, gemerkt)
            while len(_hoehen_gemerkt) > HOEHEN_MERKEN:
                del _hoehen_gemerkt[next(iter(_hoehen_gemerkt))]
        self.soll, self.nur = gemerkt
        self.vorher = []
        aktive = [o for o in operationen_von(job) if getattr(o, "Active", True)]
        if not aktive or aktive[-1] != operation:
            raise ValueError(tr("s5p.fehler.letzte"))
        for op in operationen_von(job):
            if op == operation:
                break
            if not getattr(op, "Active", True):
                continue
            from .ringnut import ist_ringnut
            from .schraege_bohrung import ist_unter_dem_rand

            if ist_ringnut(op) or ist_unter_dem_rand(op):
                # Unter dem Rand: von oben nimmt sie nichts weg – als Zylinder auf dem Höhenfeld
                # gefahren, fehlte der Rand über der Nut bis Ø 2·(e + D/2) (wie materialstand).
                continue
            if getattr(op, "Anstellen", False) or getattr(op, "Wegkippen", False):
                raise ValueError(tr("s5p.fehler.abtragform"))
            toolform = vs.form_des_controllers(op.ToolController)
            einsatz = einsatz_von(op.ToolController, bibliothek)
            if toolform is None or einsatz is None:
                raise ValueError(tr("s5p.fehler.einsatz"))
            punkte = _pfad(op)
            w = js.werkzeug_von(op.ToolController, bibliothek)
            messung = fahren(
                self.quader,
                punkte,
                toolform,
                einsatz.ae,
                einsatz.ap,
                eintauchwinkel=w.eintauchwinkel,
                fortschritt=fortschritt,
            )
            self.vorher.append((op.Label, messung))
        self.start = self.quader.h.copy()

    def messen(self, punkte, toolform, einsatz, grathoehe, aufmass=0.0):
        """Vom tatsächlichen Materialstand starten; Rest überall und Einschnitt am Modell."""
        self.quader.h[:] = self.start
        m = fahren(
            self.quader, punkte, toolform, einsatz.ae, einsatz.ap, fortschritt=self.fortschritt
        )
        m.unsicherheit = self.unsicherheit
        rest = self.quader.h - self.soll
        da = self.soll > hf.KEIN_TREFFER / 2
        m.einschnitt = float(np.min(rest[da])) if da.any() else -math.inf
        m.rest = float(np.max(rest[self.nur])) if self.nur.any() else math.inf
        # Vernetzungsunsicherheit verbraucht einen Teil der Vorgabe; sie erhöht sie nicht.
        if m.rest + m.unsicherheit > grathoehe + aufmass:
            m.gruende.append(tr("s5p.fehler.rest", rest=f"{m.rest + m.unsicherheit:.4f}"))
        if m.einschnitt < -self.unsicherheit:
            m.gruende.append(tr("s5p.fehler.einschnitt", tiefe=f"{-m.einschnitt:.4f}"))
        m.flaechenzellen = len(self.dreiecke)
        m.ungedeckt = deckung(
            self.dreiecke,
            punkte,
            toolform.radius,
            grathoehe + aufmass,
            unsicherheit=self.unsicherheit,
            fortschritt=self.fortschritt,
        )
        if m.ungedeckt:
            m.gruende.append(tr("s5p.fehler.deckung", anzahl=m.ungedeckt))
        return m


def _pfad(op):
    """CAM-Pfad als kurze Geraden; die Originaloperation bleibt unverändert."""
    from . import reichweite as rw

    ergebnis = []
    unbekannt = []
    for s in rw._bahn(op.Path.Commands, unbekannt.append, rueckzug=True):
        if any(abs(w) > 1e-8 for w in s.rund.values()):
            raise ValueError(tr("s5p.fehler.abtragform"))
        if s.art == "bogen":
            anzahl = max(2, int(math.ceil(abs(s.ort.winkel) * s.ort.radius / 0.1)))
            orte = [s.ort.bei(k / anzahl) for k in range(1, anzahl + 1)]
        else:
            orte = [s.ort]
        anteil = s.vorschub / max(float(op.ToolController.HorizFeed), 1e-12)
        ergebnis.extend(bn.Punkt(s.eilgang, *p, anteil=anteil) for p in orte)
    if unbekannt:
        raise ValueError(tr("s5p.fehler.abtragform"))
    return ergebnis


def einsatz_von(tc, bibliothek):
    """Die tatsächlichen Einsatzgrenzen aus der Werkzeugverwaltung, keine Ersatzwerte."""
    gemerkt = js.gemerkter_einsatz(tc)
    w = js.werkzeug_von(tc, bibliothek) if bibliothek is not None else None
    if gemerkt is None or w is None:
        return None
    return next(
        (
            e
            for e in w.schnittwerte.get(gemerkt.werkstoff or wz.ALLE, [])
            if e.art == gemerkt.art and e.name == gemerkt.name
        ),
        None,
    )


PARALLEL_AB_STRECKEN = 200  # ab so vielen Prüfstrecken rechnen die Nebenrechner (einschnitt)
PARALLEL_AB_ZELLEN = 4000  # ab so vielen Flächenzellen rechnen die Nebenrechner (deckung)


def einschnitt(form, punkte, radius, grenze=0.00025, fortschritt=None):
    """Kleinster BRep-Abstand der ganzen Kugelstrecken zum gesamten fertigen Teil – vom Rechenkern
    (Rechnung 32), sonst in Stücken auf den Nebenrechnern (P-2026-10-09-12), sonst hier."""
    strecken = _pruefstrecken(punkte, radius, mit_original=True)
    kleinster = _einschnitt_kern(form, strecken, radius, grenze, fortschritt)
    if kleinster is not None:
        return kleinster
    if len(strecken) >= PARALLEL_AB_STRECKEN:
        kleinster = _einschnitt_verteilt(form, strecken, radius, grenze, fortschritt)
        if kleinster is not None:
            return kleinster
    return einschnitt_stueck(form, strecken, radius, grenze, fortschritt)


def _abstand_occ(form, a, b):
    """Abstand der Strecke a–b zum Teil, von OpenCascade."""
    from FreeCAD import Vector

    von, nach = Vector(*a), Vector(*b)
    linie = Part.Vertex(von) if von.distanceToPoint(nach) < 1e-9 else Part.makeLine(von, nach)
    return form.distToShape(linie)[0]


KERN_OFFEN_HOECHSTENS = 0.2  # lässt der Kern mehr Strecken offen, rechnen die Nebenrechner alles


def _abstaende_kern(form, schluessel, paare):
    """Je Strecke (a, b) ihr Abstand zum Teil: vom Kern, wo er sicher ist, sonst von OpenCascade.
    Dazu, wie viele OpenCascade rechnen musste. None, wenn der Kern nicht antwortet."""
    from . import kern

    werte = kern.streckenabstaende(schluessel, [(*a, *b) for a, b in paare])
    if werte is None:
        return None
    abstaende, offen = [], 0
    for (a, b), (zustand, abstand) in zip(paare, werte[:, :2], strict=True):
        if zustand == kern.STRECKE_SICHER:
            abstaende.append(float(abstand))
        elif zustand == kern.STRECKE_IM_TEIL:
            abstaende.append(0.0)
        else:
            offen += 1
            abstaende.append(_abstand_occ(form, a, b))
    return abstaende, offen


def _einschnitt_kern(form, strecken, radius, grenze, fortschritt):
    """einschnitt_stueck() mit den Abständen aus dem Rechenkern: dieselbe Folge von Prüfungen,
    derselbe Wert. Was der Kern nicht sicher weiß, rechnet OpenCascade. None, wenn der Kern das
    Teil nicht hat, Rechnung 32 nicht kennt oder zu viel offen lässt."""
    from . import angestellt, kern

    if not strecken:
        return None
    try:
        # Der Kern unterscheidet innen und außen am geschlossenen Netz: nur am einen Vollkörper
        # (bei mehreren, die sich durchdringen, oder losen Flächen zählte er falsch).
        if len(form.Solids) != 1 or len(form.Faces) != len(form.Solids[0].Faces):
            return None
        schluessel = angestellt._kern_schluessel(form)
        if schluessel is None:
            return None
        werte = kern.streckenabstaende(schluessel, [(*a, *b) for a, b, _original in strecken])
    except Exception:  # der Kern ist nur der schnelle Weg
        return None
    if werte is None:
        return None
    zustand = werte[:, 0]
    offen = (zustand != kern.STRECKE_SICHER) & (zustand != kern.STRECKE_IM_TEIL)
    if int(offen.sum()) > KERN_OFFEN_HOECHSTENS * len(strecken):
        return None
    kleinster = math.inf
    for i, (a, b, original) in enumerate(strecken):
        if offen[i]:
            _meldung(fortschritt, i, len(strecken))
            abstand = _abstand_occ(form, a, b)
        else:
            abstand = 0.0 if zustand[i] == kern.STRECKE_IM_TEIL else float(werte[i, 1])
        schranke = abstand - radius - SEHNENFEHLER
        if schranke < grenze:
            # Keine Freigabe aus einer ungenauen Schranke: hier alle Originalstrecken exakt.
            paare = list(zip(original, original[1:], strict=False))
            genau = _abstaende_kern(form, schluessel, paare)
            if genau is None:
                genau = ([_abstand_occ(form, u, v) for u, v in paare], len(paare))
            schranke = min(genau[0]) - radius
        kleinster = min(kleinster, schranke)
        if kleinster < grenze:
            break
    return kleinster


def einschnitt_stueck(form, strecken, radius, grenze, fortschritt=None):
    """einschnitt() für diese Prüfstrecken (a, b, Originalpunkte) – ein Stück; hört auf, sobald
    eine unter der Grenze liegt."""
    kleinster = math.inf

    def abstand(a, b):
        return _abstand_occ(form, a, b) - radius

    for i, (a, b, original) in enumerate(strecken):
        _meldung(fortschritt, i, len(strecken))
        schranke = abstand(a, b) - SEHNENFEHLER
        if schranke < grenze:
            # Keine Freigabe aus einer ungenauen Schranke: hier alle Originalstrecken exakt.
            schranke = min(abstand(u, v) for u, v in zip(original, original[1:], strict=False))
        kleinster = min(kleinster, schranke)
        if kleinster < grenze:
            break
    return kleinster


def _einschnitt_verteilt(form, strecken, radius, grenze, fortschritt):
    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    gemeinsam = nr.form_gemeinsam(pool, form)
    bereiche = nr.stuecke(len(strecken), pool.anzahl, je_arbeiter=4, mindestens=20)
    auftraege = [
        pool.auftrag(
            "simultan_abtrag", "einschnitt_stueck", gemeinsam, strecken[a:b], radius, grenze
        )
        for a, b in bereiche
    ]
    try:
        teile = pool.warten(auftraege, _zwischendurch(auftraege, fortschritt))
    except nr.Abgebrochen:
        raise ValueError(tr("s5p.fehler.unvollstaendig")) from None
    except nr.Fehler as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Kugelschnitt auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    return min(teile)


def _zwischendurch(auftraege, fortschritt):
    """Fürs Warten: Ereignisse verarbeiten und den Fortschritt melden; False bricht ab."""
    from . import nebenrechner as nr

    def rufen():
        nr.ereignisse()
        return fortschritt is None or fortschritt(nr.fortschritt_von(auftraege) * 0.99) is not False

    return rufen


def an_mitte(punkt, radius):
    """Kugelmitte einer senkrecht gespeicherten Bahn, unabhängig von der Anstellung."""
    from FreeCAD import Vector

    return Vector(punkt.x, punkt.y, punkt.z + radius)


def bahn_grathoehe(grathoehe):
    """So fein rechnet der Simultanvergleich die Bahn (BahnGrathoehe), damit deckung() sie
    annimmt: drei Viertel der verlangten Grathöhe. Geeicht an der ebenen Fläche mit der Kugel Ø 4
    (test_simultan_eichung): bei 0,02 mm misst fahren() den Kamm richtig (0,0195); deckung()
    nimmt mit ihren Reserven (NETZ, SEHNENFEHLER: 0,002 mm an der Prüfkugel, dazu die Unterteilung
    der Zellen) Zeilen bis 0,52 mm an, wenn die Dreiecke höchstens 1 mm groß sind, bis 0,50 bei
    2 mm, und lehnt Dreiecke ab 5 mm Kantenlänge immer ab. 0,75 · 0,02 = 0,015 ergibt Zeilen von
    0,49 mm. Vorher rechnete der Vergleich fest ein Viertel (0,005 mm, Zeilen 0,28 mm: am
    Freiformbeispiel 153 statt rund 88 Zeilen, das Schlichten 1,7-mal so lang; P-2026-10-09-03)."""
    return grathoehe * 0.75


def deckung(dreiecke, punkte, radius, hoehe, unsicherheit=NETZ, fortschritt=None):
    """Zählt Flächenzellen, deren Toleranzfläche nicht vollständig im Kugelschnitt liegt.

    Jede Zelle wird als GANZES geprüft: ihre drei um die erlaubte Höhe versetzten
    Ecken müssen in derselben Kapsel liegen. Kapseln sind konvex, damit auch alle
    Punkte dazwischen. Die kleinere Prüfkugel reserviert die Vernetzungsunsicherheit.
    Das ist konservativ: Eine Zelle, die mehrere Schnitte gemeinsam abdecken,
    kann durchfallen; eine bloße Probe in der Zellenmitte genügt niemals.

    Jede Zelle für sich: Viele Zellen rechnen die Nebenrechner in Stücken (P-2026-10-09-12).
    """
    strecken = _pruefstrecken(punkte, radius)
    if not strecken:
        return len(dreiecke)
    von = np.array([a for a, _b in strecken])
    nach = np.array([b for _a, b in strecken])
    if len(dreiecke) >= KERN_AB_ZELLEN:
        ungedeckt = _deckung_im_kern(dreiecke, von, nach, radius, hoehe, unsicherheit, fortschritt)
        if ungedeckt is not None:
            return ungedeckt
    if len(dreiecke) >= PARALLEL_AB_ZELLEN:
        ungedeckt = _deckung_verteilt(dreiecke, von, nach, radius, hoehe, unsicherheit, fortschritt)
        if ungedeckt is not None:
            return ungedeckt
    return deckung_stueck(dreiecke, von, nach, radius, hoehe, unsicherheit, fortschritt)


def _deckung_im_kern(dreiecke, von, nach, radius, hoehe, unsicherheit, fortschritt):
    """deckung_stueck() im Rechenkern (Rechnung 15, kernel/src/coverage.rs) – dasselbe Gitter,
    dieselbe Zahl; auf allen Kernen in einem Prozess statt in Stücken auf den Nebenrechnern (am
    Freiformbeispiel der Simultan-Planung rund 590 von 990 Rechensekunden). In Stücken, damit der
    Fortschritt weiterläuft und Abbrechen wirkt. None, wenn der Kern fehlt oder scheitert."""
    from . import kern

    if not kern.bereit():
        return None
    dreiecke = np.asarray(dreiecke, dtype=float)
    breite = max(ZELLE_FEIN, radius / 4.0)
    gedeckt = radius - unsicherheit - SEHNENFEHLER
    stuecke = max(1, min(KERN_STUECKE, len(dreiecke) // KERN_ZELLEN_JE_STUECK))
    grenzen = np.linspace(0, len(dreiecke), stuecke + 1).astype(int)
    ungedeckt = 0
    for nummer, (a, b) in enumerate(zip(grenzen[:-1], grenzen[1:], strict=True)):
        if fortschritt is not None and not fortschritt(nummer / stuecke):
            raise ValueError(tr("s5p.fehler.unvollstaendig"))
        teil = kern.kapsel_deckung(dreiecke[a:b], von, nach, breite, radius, gedeckt, hoehe, 6)
        if teil is None:
            return None
        ungedeckt += int(np.count_nonzero(teil))
    return ungedeckt


def _deckung_verteilt(dreiecke, von, nach, radius, hoehe, unsicherheit, fortschritt):
    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    kennung = hashlib.blake2b(von.tobytes() + nach.tobytes(), digest_size=16).hexdigest()
    kapseln = pool.gemeinsam("kapseln-" + kennung, (von, nach))
    bereiche = nr.stuecke(len(dreiecke), pool.anzahl, je_arbeiter=4, mindestens=500)
    auftraege = [
        pool.auftrag(
            "simultan_abtrag",
            "deckung_stueck",
            dreiecke[a:b],
            kapseln,
            None,
            radius,
            hoehe,
            unsicherheit,
        )
        for a, b in bereiche
    ]
    try:
        teile = pool.warten(auftraege, _zwischendurch(auftraege, fortschritt))
    except nr.Abgebrochen:
        raise ValueError(tr("s5p.fehler.unvollstaendig")) from None
    except nr.Fehler as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Flächenzellen auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    return sum(teile)


_kapselindex_gemerkt = (None, None)  # ((von, nach), Index) – ein Arbeiter: viele Stücke, ein Index


def _kapselindex(von, nach, rand, breite):
    """{Zelle (ix, iy): Kapseln (Indizes)} – jede Kapsel in jeder Zelle (breite × breite in XY),
    der sie näher als `rand` kommen kann; mit numpy gebaut (am Freiformbeispiel 20 000 Kapseln
    in 80 Zellen je Kapsel)."""
    unten = np.floor((np.minimum(von[:, :2], nach[:, :2]) - rand) / breite).astype(np.int64)
    oben = np.floor((np.maximum(von[:, :2], nach[:, :2]) + rand) / breite).astype(np.int64)
    spannen = oben - unten + 1
    zellen, kapseln = [], []
    for dx in range(int(spannen[:, 0].max())):
        for dy in range(int(spannen[:, 1].max())):
            welche = (spannen[:, 0] > dx) & (spannen[:, 1] > dy)
            if welche.any():
                ix = unten[welche, 0] + dx
                iy = unten[welche, 1] + dy
                zellen.append(np.stack([ix, iy], axis=1))
                kapseln.append(np.flatnonzero(welche))
    zellen = np.concatenate(zellen)
    kapseln = np.concatenate(kapseln)
    reihenfolge = np.lexsort((zellen[:, 1], zellen[:, 0]))
    zellen, kapseln = zellen[reihenfolge], kapseln[reihenfolge]
    wechsel = np.flatnonzero(np.any(np.diff(zellen, axis=0) != 0, axis=1)) + 1
    grenzen = np.concatenate([[0], wechsel, [len(zellen)]])
    return {
        (int(zellen[a, 0]), int(zellen[a, 1])): kapseln[a:b]
        for a, b in zip(grenzen[:-1], grenzen[1:], strict=True)
    }


def deckung_stueck(dreiecke, von, nach, radius, hoehe, unsicherheit=NETZ, fortschritt=None):
    """deckung() für diese Zellen gegen die Kapseln `von` → `nach` (Kugelmitten) – ein Stück. Mit
    `nach` None ist `von` das Paar (von, nach) als gemeinsame Daten eines Arbeiters.

    Die Zellen in Gruppen je Gitterzelle (ZELLE_FEIN, höchstens r/4 – so bleiben die Kapseln je
    Gruppe wenige: am Freiformbeispiel 25 statt 195 bei Zellen von r), zuerst gegen die nahen
    Kapseln (die nächste Bahn deckt die meisten), dann gegen alle, die der Gitterzelle näher als r
    kommen; was keine Kapsel ganz deckt, aber jede Ecke eine, wird geviertelt (bis Tiefe 6,
    P-2026-10-10-30)."""
    global _kapselindex_gemerkt
    if nach is None:
        kapseln = von
        von, nach = kapseln
    else:
        kapseln = (von, nach)
    weg = nach - von
    quadrat = np.maximum(np.sum(weg * weg, axis=1), 1e-20)
    breite = max(ZELLE_FEIN, radius / 4.0)
    if _kapselindex_gemerkt[0] is not kapseln or _kapselindex_gemerkt[1][0] != (breite, radius):
        nah = max(breite, NAH_FAKTOR * math.sqrt(max(2.0 * radius * hoehe, 0.0)))
        _kapselindex_gemerkt = (
            kapseln,
            (
                (breite, radius),
                _kapselindex(von, nach, radius, breite),
                _kapselindex(von, nach, min(nah, radius), breite),
            ),
        )
    _, index, index_nah = _kapselindex_gemerkt[1]
    ursprung = np.arange(len(dreiecke))
    schlecht = set()
    grenze = max(0, radius - unsicherheit - SEHNENFEHLER) ** 2
    leer = np.zeros(0, dtype=np.int64)

    def gedeckt(teil, saetze):
        """(gedeckt von einer Kapsel, jede Ecke von irgendeiner) je Zelle in `teil`."""
        ecken = dreiecke[teil] + (0, 0, hoehe)
        delta = ecken[:, None, :, :] - von[None, saetze, None, :]
        t = np.clip(
            np.sum(delta * weg[None, saetze, None, :], axis=3) / quadrat[None, saetze, None],
            0,
            1,
        )
        dist2 = np.sum((delta - t[..., None] * weg[None, saetze, None, :]) ** 2, axis=3)
        ganz = np.min(np.max(dist2, axis=2), axis=1) <= grenze
        ecken_da = np.max(np.min(dist2, axis=1), axis=1) <= grenze
        return ganz, ecken_da

    for tiefe in range(7):
        orte = np.floor(np.mean(dreiecke[:, :, :2], axis=1) / breite).astype(np.int64)
        reihenfolge = np.lexsort((orte[:, 1], orte[:, 0]))
        orte = orte[reihenfolge]
        wechsel = np.flatnonzero(np.any(np.diff(orte, axis=0) != 0, axis=1)) + 1
        grenzen = np.concatenate([[0], wechsel, [len(orte)]])
        teilen = []
        anzahl = len(grenzen) - 1
        for nummer, (a, b) in enumerate(zip(grenzen[:-1], grenzen[1:], strict=True)):
            if fortschritt is not None and not fortschritt(nummer / max(1, anzahl)):
                raise ValueError(tr("s5p.fehler.unvollstaendig"))
            zellen = reihenfolge[a:b]
            ort = (int(orte[a, 0]), int(orte[a, 1]))
            saetze = index.get(ort, leer)
            if not len(saetze):
                schlecht.update(ursprung[zellen])
                continue
            nahe = index_nah.get(ort, leer)
            for start in range(0, len(zellen), 32):
                teil = zellen[start : start + 32]
                if len(nahe) and len(nahe) < len(saetze):
                    ganz, _ecken = gedeckt(teil, nahe)  # nur das Ja zählt: ein Teil der Kapseln
                    teil = teil[~ganz]
                    if not len(teil):
                        continue
                ganz, ecken_da = gedeckt(teil, saetze)
                offen = ~ganz
                schlecht.update(ursprung[teil[offen & ~ecken_da]])
                teilen.extend(teil[offen & ecken_da])
        if not teilen:
            break
        teilen = np.asarray([i for i in teilen if ursprung[i] not in schlecht], dtype=int)
        if not len(teilen):
            break
        if tiefe == 6:
            schlecht.update(ursprung[teilen])  # unbewiesen bleibt abgewiesen
            break
        a, b, c = (dreiecke[teilen, i] for i in range(3))
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        dreiecke = np.stack(
            [
                np.stack([a, ab, ca], axis=1),
                np.stack([ab, b, bc], axis=1),
                np.stack([ca, bc, c], axis=1),
                np.stack([ab, bc, ca], axis=1),
            ],
            axis=1,
        ).reshape(-1, 3, 3)
        ursprung = np.repeat(ursprung[teilen], 4)
    return len(schlecht)


def _pruefstrecken(punkte, radius, mit_original=False):
    """Kurze Prüfkapseln zusammenfassen; der maximale Fehler verkleinert ihren Radius.

    Jeder Originalabschnitt liegt innerhalb SEHNENFEHLER der Ersatzstrecke. Wegen
    der stetigen Projektion von Anfang bis Ende gilt die Schranke auch zurück zur
    Originalbahn: die verkleinerte Prüfkapsel liegt sicher in deren Kugelsweep.
    Eilgänge und Grenzen zwischen Schnittzügen werden niemals überbrückt.
    """
    zuege, zug = [], []
    for a, b in zip(punkte, punkte[1:], strict=False):
        if b.eilgang:
            if zug:
                zuege.append(np.array(zug))
                zug = []
            continue
        if not zug:
            zug.append(tuple(an_mitte(a, radius)))
        zug.append(tuple(an_mitte(b, radius)))
    if zug:
        zuege.append(np.array(zug))
    strecken = []
    for zug in zuege:
        behalten = {0, len(zug) - 1}
        offen = [(0, len(zug) - 1)]
        while offen:
            i, j = offen.pop()
            if j <= i + 1:
                continue
            d = zug[j] - zug[i]
            delta = zug[i + 1 : j] - zug[i]
            t = np.clip(delta @ d / max(float(d @ d), 1e-20), 0, 1)
            dist2 = np.sum((delta - t[:, None] * d) ** 2, axis=1)
            k = int(np.argmax(dist2))
            if dist2[k] > SEHNENFEHLER**2:
                k += i + 1
                behalten.add(k)
                offen.extend([(i, k), (k, j)])
        indizes = sorted(behalten)
        for i, j in zip(indizes, indizes[1:], strict=False):
            strecken.append((zug[i], zug[j], zug[i : j + 1]) if mit_original else (zug[i], zug[j]))
    return strecken


def maschinenbahn(fahrt, operation, radius, mit_achsen=False, fortschritt=None, materialdaten=None):
    """Kugelmitten aus wirklichen Achsstellungen, mit Zwischenstellungen jedes NC-Satzes.

    Auch Schwenken, An-/Abfahren und Werkzeugwechsel gehören zur Prüfung. Die
    Werkzeugrichtung kommt aus derselben Vorwärtskinematik wie die Simulation.
    """
    from . import reichweite as rw
    from .kinematik import Kinematik

    op = fahrt.operationen[operation]
    kin = fahrt.kinematik(operation)
    laenger = Kinematik(
        fahrt.pruefung, op.aufnahme, rw.Einspannung(op.laenge + 1, op.lage), fahrt.nullpunkt
    )

    def kugel(stellungen, eilgang, anteil):
        p = np.asarray(kin.am_werkstueck(stellungen))
        q = np.asarray(laenger.am_werkstueck(stellungen))
        mitte = p - radius * (q - p)
        achsen.append(tuple(p - q))
        return bn.Punkt(eilgang, mitte[0], mitte[1], mitte[2] - radius, anteil=anteil)

    punkte = []
    achsen = []
    letzte = None
    for i, station in enumerate(fahrt.stationen):
        _meldung(fortschritt, i, len(fahrt.stationen))
        if station.operation != operation:
            continue
        eilgang, anteil = station.eilgang, 1.0
        if materialdaten is not None and station.satz:
            if station.satz > len(materialdaten):
                raise ValueError(tr("s5p.fehler.unvollstaendig"))
            urspruenglich_eil, feed = materialdaten[station.satz - 1]
            eilgang = eilgang or urspruenglich_eil
            anteil = feed / max(float(op.tc.HorizFeed), 1e-12)
        stellungen = fahrt.stellungen_an(i)
        if letzte is not None:
            mitte = {a: (letzte[a] + stellungen[a]) / 2 for a in stellungen}
            punkte.append(kugel(mitte, eilgang, anteil))
        punkte.append(kugel(stellungen, eilgang, anteil))
        letzte = stellungen
    return (punkte, achsen) if mit_achsen else punkte


_gemeldet = [0.0]  # wann _meldung zuletzt den Fortschritt rief (time.monotonic)
MELDEN_ALLE = 0.1  # s


def _meldung(fortschritt, i, anzahl):
    """Fortschritt je 256 Strecken – höchstens alle MELDEN_ALLE Sekunden: Der Fortschritt des
    Fensters verarbeitet die Ereignisse (zeichnet neu), in der Simultan-Planung waren das 24 von
    150 Rechensekunden, als er bei jeder 256. Strecke kam (2026-11-29)."""
    if fortschritt is None or i % 256:
        return
    jetzt = time.monotonic()
    if i and jetzt - _gemeldet[0] < MELDEN_ALLE:
        return
    _gemeldet[0] = jetzt
    if not fortschritt(i / max(1, anzahl)):
        raise ValueError(tr("s5p.fehler.unvollstaendig"))
