# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rohteil und Fertigteil in der Simulation (Spezifikation W-003, Stufe V3g).

Manuel (2026-09-29): „haben wir eine rohteil und fertigteil vergleich in der
‚simualtion‘“.

Die Stange als Radien über (a, φ): r[i, j] – wie weit das Material an der Stelle a_i
längs der Achse unter dem Winkel φ_j reicht (SCHRITT_A × SCHRITT_PHI, wie die
Hüllfläche in vierachs_huelle: φ = 0 in Richtung `radial`, rechtshändig um `laengs`).
Ein radiales Werkzeug – der Fräser von „Rundum schruppen“ und „Rundum schlichten“ zeigt
von außen auf die Achse – nimmt weg, was in ihm liegt: Steht seine Spitze auf dem Radius
r beim Winkel φ_t und der Stelle a_t, trifft ein Strahl aus der Achse unter φ_j
(Δ = φ_j − φ_t, d = a_i − a_t längs) die Stirn des Fräsers (fraeserform: z(ℓ) über der
Spitze im Abstand ℓ von seiner Achse) bei ρ · cos Δ = r + z(ℓ), ℓ = √(d² + (ρ · sin Δ)²);
dort endet das Material. Beim Schaftfräser ist z = 0: ρ = r / cos Δ, solange
r · |tan Δ| ≤ √(R² − d²). Sonst sucht es ℓ von z = 0 aus schrittweise – ℓ wächst mit z,
so kommt es von unten an die erste Lösung heran. Zwischen zwei Punkten der Bahn fährt der
Fräser in Schritten von höchstens TEILSCHRITT am Umfang; die Schritte eines Stücks rechnet
es zusammen.

Steht die Werkzeugachse um q quer versetzt neben dem Strahl („Plan indexiert“, V4c – die
Rundachse steht auf φ_t, der Fräser fährt mit dem Y), ist r die Höhe der Spitze längs der
Werkzeugachse, und der Strahl trifft die Stirn im Abstand ℓ = √(d² + (ρ · sin Δ − q)²) von
ihr – sonst alles gleich.

Am Ende der Vergleich mit dem fertigen Teil (vergleiche): seine Radien im selben
Raster (die Hüllfläche einer Scheibe von einer halben Rasterweite, vierachs_huelle),
je Zelle der Rest darüber – grün bis Aufmaß + 0,1 mm, gelb darüber, rot ab Aufmaß
+ 1 mm; verglichen wird mit dem Aufmaß der letzten Bearbeitung. Blau, wo mehr als
0,05 mm im Teil fehlen – das liest es genau auf dem Strahl (Scheibe GENAU): Neben einer
Wand sähe die breitere Scheibe schon die Wand, und was der Kugelfräser dort weg nahm,
fehlte scheinbar im Teil. An einer scharfen Kante und an den Enden ist erst blau, was
tiefer liegt als die halbe Änderung zur Nachbarzelle – dort weiß das Raster nicht genau, wo
das Teil liegt. Wo das Teil nicht rund um die Achse liegt (manche Strahlen einer Stelle
haben es vor sich, andere nur dahinter oder gar nicht), vergleicht es gar nicht: Ein Fräser nah an der Achse nähme auf
einem Strahl weg, was zwischen Achse und Teil liegt, und für die Stange mit einem Radius je
Strahl fehlte dann das Teil dahinter (Manuels Testteil, P-2026-09-30-44).

Mit gewählten Flächen (V4, bei allen Rundum-Operationen des Jobs) färbt der Vergleich nur
sie: Was nicht gewählt ist, bleibt Stange und zählt nicht als „zu viel stehen geblieben“ –
nur Blau, im Teil, gilt überall.

Das Rohteil im Quader (W-006 S3d, 2,5D): dieselbe Idee von oben – der Quader als Höhen über
(x, y): h[i, j], wie hoch das Material an der Stelle (x_i, y_j) noch steht (SCHRITT_XY im
Raster). Ein Werkzeug, das senkrecht von oben kommt (die Werkzeugachse zeigt am Werkstück nach
+z), nimmt weg, was in ihm liegt: Steht seine Spitze bei (x_t, y_t, z_t), bleibt in der Zelle
im Abstand ℓ von der Werkzeugachse höchstens z_t + z(ℓ) stehen (dieselbe Stirn z(ℓ) wie
rundum). Jede Operation des Jobs trägt ab – auch FreeCADs eigene –, so weit das Addon die
Form ihres Fräsers kennt, sonst als Schaftfräser mit seinem Durchmesser. Der Vergleich am
Ende: die Oberseite des Teils im selben Raster (hoehenfeld.hoehen – das höchste Dreieck über
der Zelle), je Zelle der Rest darüber, die Farben und die gewählten Flächen wie rundum. Was
unter einem Überhang liegt, kennt ein Höhenfeld nicht – 2,5D von oben.

Läuft ohne Oberfläche; numpy gehört zu FreeCAD.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import formteile as ft
from . import fraeserform as ff
from . import uhren
from . import vierachs_huelle as vh
from .job_operationen import operationen_von

SCHRITT_A = 0.5  # mm – Raster längs der Achse
SCHRITT_PHI = 1.0  # Grad – Raster rundum
SCHRITT_XY = 0.5  # mm – Raster des Quaders (2,5D)
EILGANG_SCHWELLE = 0.1  # mm – so viel Material darf ein Eilgang (im Raster) streifen
TEILSCHRITT = 0.5  # mm – so fein fährt der Fräser zwischen zwei Punkten der Bahn
TEILSCHRITTE_JE_BLOCK = 50000  # so viele Teilschritte rechnet fahre_stuecke() auf einmal
TEILSCHRITTE_IM_TAKT = 10000  # so viele zwischen zwei yield in fahre_stuecke_schritte()
# Ab so vielen Teilschritten fährt fahre_stuecke_schritte() in Streifen auf den Nebenrechnern.
VERTEILT_AB_TEILSCHRITTE = 100000
# Ab so vielen Teilschritten fährt der Rechenkern (cam-kernel) den Quader ab – immer.
KERN_AB_TEILSCHRITTE = 2000
# Darunter, wenn das Feld klein genug ist (Quader._kern_ab): Über den Dauerläufer kostet der Weg
# zum Kern nur noch, das Feld hin und zurück zu schicken (gemessen 2026-12-11: 0,09 ms bei 2601
# Zellen, 0,8 ms bei 90 601, 4,5 ms bei 641 601 – etwa 7 µs je 1000 Zellen), ein Teilschritt in
# Python 6 bis 20 µs. Der Schnittpunkt liegt bei einem Teilschritt je 1000 Zellen (Kugel, am
# ungünstigsten) – die Schwelle mit Faktor 3 darüber: ein Teilschritt je KERN_ZELLEN_JE_TEILSCHRITT
# Zellen, nie unter KERN_AB_TEILSCHRITTE_MINDESTENS. Dort ist der Kern an jedem gemessenen Feld 2-
# bis 20-mal schneller (auf 6 Kerne begrenzt gleich). Einzelne kurze Sätze (pruefstand.messen,
# Freiwege Satz für Satz) bleiben in Python – für die lohnt nur ein Feld, das im Kern liegt.
KERN_ZELLEN_JE_TEILSCHRITT = 300
KERN_AB_TEILSCHRITTE_MINDESTENS = 64
# Ab so vielen Teilschritten fährt der Rechenkern die Stange ab (Rechnung 24, im Dauerläufer –
# ohne Programmstart, deshalb schon bei wenigen) …
KERN_AB_TEILSCHRITTE_STANGE = 64
# … an einer großen Stange aber erst ab einem Teilschritt je so vielen Zellen (Stange._kern_ab):
# Auch hier geht das ganze Feld hin und zurück (0,33 ms bei 29 160 Zellen, 1,2 ms bei 144 360).
# Gemessen 2026-12-11: Schnittpunkt für den Schaft bei einem Teilschritt je 500 Zellen, für die
# Kugel je 150 (ihr Python-Weg ist der schnellste), für den Torus je 2000. Mit 64 allein war der
# Kern an der Kugel bis zu sechsmal langsamer (0,19 statt 1,2 ms).
KERN_ZELLEN_JE_TEILSCHRITT_STANGE = 100
STATIONEN_JE_SCHRITT = 4000  # so viele Stationen zwischen zwei yield in bis_station_schritte()
GENAU = 1e-3  # mm – mit einer so kleinen Scheibe liest der Vergleich das Teil auf dem Strahl
SUCHSCHRITTE = 30  # so oft rückt ein Strahl höchstens an die Stirn heran
TABELLE = 4096  # so viele Stücke hat die Stirn zum Nachschlagen
ZELLEN_JE_BLOCK = 200000  # so viele Zellen rechnet es auf einmal

# Vergleich mit dem fertigen Teil
GRUEN_BIS = 0.1  # mm über dem Aufmaß
# mm – so viel zu hoch kann der Anfang einer umgespannten Aufspannung stehen (_anfang_umgespannt:
# materialstand sucht in ihr von oben in Stufen EBENE_SCHRITT 0,25 mm, eine Stufe Reserve dazu)
ANFANG_VORBEHALT = 0.5
ROT_AB = 1.0  # mm über dem Aufmaß
BLAU_AB = 0.05  # mm im Teil
FASE_SPIEL = 0.05  # mm – so viel tiefer als die Fase darf „Entgraten“ gehen (Raster)
RING_SPIEL = 0.05  # mm – so viel weiter als die Spitze des Gewindefräsers zählt sein Ring
OHNE_TEIL, GRUEN, GELB, ROT, BLAU = range(5)  # Werte in Vergleich.farbe


class Stange:
    """Die Radien des Materials über (a, φ) – anfangs die ganze Stange."""

    def __init__(self, radius, a_von, a_bis, schritt_a=SCHRITT_A, schritt_phi=SCHRITT_PHI):
        anzahl_a = max(2, int(math.ceil((a_bis - a_von) / schritt_a - 1e-9)) + 1)
        self.a = a_von + schritt_a * np.arange(anzahl_a)
        self.phi = vh.raster_phi(schritt_phi)
        self.radius = float(radius)
        self.r = np.full((anzahl_a, len(self.phi)), self.radius)
        self._schritt_a = float(schritt_a)
        self._schritt_phi = math.radians(schritt_phi)

    def zuruecksetzen(self):
        self.r.fill(self.radius)

    def gitter(self):
        """(Radius, a_von, a_bis, Schritt längs, Schritt rundum in Grad) – Stange(*gitter()) hat
        dasselbe Raster (für die Nebenrechner, stueck_stange)."""
        return (
            self.radius, float(self.a[0]), float(self.a[-1]), self._schritt_a,
            math.degrees(self._schritt_phi),
        )  # fmt: skip

    def _kern_ab(self):
        """Ab so vielen Teilschritten fährt der Rechenkern diese Stange ab – je größer das Feld,
        desto mehr (KERN_ZELLEN_JE_TEILSCHRITT_STANGE)."""
        return max(KERN_AB_TEILSCHRITTE_STANGE, self.r.size // KERN_ZELLEN_JE_TEILSCHRITT_STANGE)

    def fahre(self, von, nach, fraeser):
        """Der Fräser fährt von `von` nach `nach` – je (a, r, φ in Grad am Teil) – und nimmt
        weg, was er dabei trifft (den Anfang nicht: der kam mit dem Stück davor). `fraeser`:
        seine Form (fraeserform.Form) oder der Radius eines Schaftfräsers."""
        self.fahre_stuecke([von], [nach], fraeser)

    def fahre_stuecke(self, von, nach, fraeser):
        """Wie fahre(), für viele Stücke auf einmal: `von` und `nach` je (n, 3) – oder (n, 4)
        mit dem Versatz quer (vierachs_bahn.Punkt.q) als viertem Wert. Wie herum er sie
        fährt, ist gleich – weg ist, was irgendein Schritt trifft.

        Blockweise, höchstens TEILSCHRITTE_JE_BLOCK Teilschritte zugleich: Das Minimum je Zelle
        hängt nicht von der Reihenfolge ab, das Ergebnis bleibt gleich – nur der Speicher
        bleibt klein (vorher 195 MB für 1,1 Millionen Teilschritte am großen Teil, W-006
        S1, P-2026-09-30-77)."""
        von, nach = _mit_versatz(von), _mit_versatz(nach)
        if not len(von):
            return
        bogen = np.abs(np.radians(nach[:, 2] - von[:, 2])) * np.maximum(von[:, 1], nach[:, 1])
        gerade = np.abs(nach[:, [0, 1, 3]] - von[:, [0, 1, 3]]).max(axis=1)
        weg = np.maximum(bogen, gerade)
        anzahl = np.maximum(1, np.ceil(weg / TEILSCHRITT)).astype(np.int64)
        summe = np.cumsum(anzahl)
        if summe[-1] >= self._kern_ab():
            from . import kern

            if kern.bereit():  # Rechnung 24: dieselben Teilschritte, dieselben Strahlen
                neu = kern.stange_abtragen(
                    self.a, self.r, self.radius, von, nach, fraeser, TEILSCHRITT
                )
                if neu is not None:
                    self.r[...] = neu
                    return
        start = 0
        while start < len(von):
            ziel = summe[start] - anzahl[start] + TEILSCHRITTE_JE_BLOCK
            ende = max(int(np.searchsorted(summe, ziel, "right")), start + 1)
            self._teilschritte(von[start:ende], nach[start:ende], anzahl[start:ende], fraeser)
            start = ende
            uhren.atmen()  # nur in uhren.atmend(): das Fenster zeichnet neu

    def _teilschritte(self, von, nach, anzahl, fraeser):
        """fahre_stuecke() für einen Block: die Stücke in `anzahl` Teilschritte zerlegt."""
        stueck = np.repeat(np.arange(len(von)), anzahl)
        vorher = np.repeat(np.cumsum(anzahl) - anzahl, anzahl)
        t = ((np.arange(len(stueck)) - vorher + 1) / anzahl[stueck])[:, None]
        punkte = von[stueck] + t * (nach[stueck] - von[stueck])
        self.schnitte(punkte[:, 0], punkte[:, 1], punkte[:, 2], fraeser, punkte[:, 3])

    def schnitt(self, a_t, r_t, phi_t_grad, fraeser):
        """Nimmt weg, was der Fräser mit der Spitze bei (a_t, r_t, φ_t) trifft."""
        self.schnitte([a_t], [r_t], [phi_t_grad], fraeser)

    def schnitte(self, a_t, r_t, phi_t_grad, fraeser, q_t=None):
        """Wie schnitt(), an vielen Stellen auf einmal (Folgen gleicher Länge). `q_t`: der
        Versatz der Werkzeugachse quer zum Strahl (mm, vierachs_bahn.Punkt.q); ohne 0."""
        form = fraeser if isinstance(fraeser, ff.Form) else None
        radius = form.radius if form is not None else float(fraeser)
        a_t = np.asarray(a_t, dtype=float)
        r_t = np.asarray(r_t, dtype=float)
        phi_t = np.radians(np.asarray(phi_t_grad, dtype=float))
        q_t = np.zeros(len(a_t)) if q_t is None else np.asarray(q_t, dtype=float)
        if form is not None and form.nur_kugel:
            # Die Kugel nimmt weg, was um ihre Mitte liegt, wie das Werkzeug auch steht: als
            # stünde es auf dem Strahl durch die Mitte (q = 0). So stimmt es auch, wenn die Spitze
            # unter der Drehmitte liegt – die Querachse oder ein angestelltes Werkzeug.
            mx = (r_t + radius) * np.cos(phi_t) - q_t * np.sin(phi_t)
            my = (r_t + radius) * np.sin(phi_t) + q_t * np.cos(phi_t)
            r_t, phi_t, q_t = np.hypot(mx, my) - radius, np.arctan2(my, mx), np.zeros(len(a_t))
        drin = r_t < self.radius  # darüber trifft er nichts
        if radius <= 0 or not drin.any():
            return
        a_t, r_t, phi_t, q_t = a_t[drin], np.maximum(r_t[drin], 1e-6), phi_t[drin], q_t[drin]
        # Weiter weg trifft kein Strahl den Fräser: von q − R bis q + R quer – und, bei Versatz,
        # bis zur Werkzeugachse hin: Dort trifft der Strahl über der Spitze die Flanke (_block).
        von_winkel = np.minimum(np.arctan((q_t - radius) / r_t), 0.0)
        bis_winkel = np.maximum(np.arctan((q_t + radius) / r_t), 0.0)
        zeilen = int(math.ceil(2 * radius / self._schritt_a)) + 2
        spalten = int(math.ceil(float((bis_winkel - von_winkel).max()) / self._schritt_phi)) + 3
        je = max(1, ZELLEN_JE_BLOCK // (zeilen * spalten))
        for von in range(0, len(a_t), je):
            stellen = slice(von, von + je)
            self._block(
                a_t[stellen],
                r_t[stellen],
                phi_t[stellen],
                q_t[stellen],
                von_winkel[stellen],
                radius,
                form,
                zeilen,
                spalten,
            )

    def _block(self, a_t, r_t, phi_t, q_t, von_winkel, radius, form, zeilen, spalten):
        """schnitte() für einen Block von Stellen: je Stelle `zeilen` × `spalten` Zellen um
        ihre Spitze, in denen der Fräser liegen kann."""
        erste_zeile = np.searchsorted(self.a, a_t - radius, "left")
        zeile = erste_zeile[:, None] + np.arange(zeilen)[None, :]
        zeile_da = zeile < len(self.a)
        zeile = np.minimum(zeile, len(self.a) - 1)
        d = self.a[zeile] - a_t[:, None]  # längs von der Spitze
        zeile_da &= np.abs(d) <= radius
        schritt = self._schritt_phi
        erste_spalte = np.floor((phi_t + von_winkel) / schritt).astype(np.int64)
        spalte = erste_spalte[:, None] + np.arange(spalten)[None, :]
        delta = spalte * schritt - phi_t[:, None]  # zur Werkzeugachse
        spalte_da = np.abs(delta) < math.pi / 2 - 1e-9
        zelle = zeile[:, :, None] * len(self.phi) + (spalte % len(self.phi))[:, None, :]
        gueltig = zeile_da[:, :, None] & spalte_da[:, None, :]
        alle = self.r.reshape(-1)
        if form is None or form.eben:
            # Wo der Strahl in den Fräser kommt: durch die Ebene der Spitze – oder, mit Versatz
            # quer (Plan indexiert), darüber durch seine Flanke. Quer zur Werkzeugachse liegt der
            # Fräser von q − s bis q + s (s: seine halbe Breite in der Zeile); der Strahl ist im
            # Abstand t dort quer bei t · sin Δ und längs bei t · cos Δ, vor der Spitze nicht.
            # Ohne die Flanke stand neben einer versetzten Zeile im Modell noch Material, das die
            # Flanke längst weggenommen hatte – der Rückzug längs der Werkzeugachse fuhr dann
            # scheinbar hindurch („im Eilgang durch Rohteil“ am Drehteil, B-026).
            seitlich = np.sqrt(np.maximum(radius * radius - d * d, 0.0))[:, :, None]
            sin = np.sin(delta)[:, None, :]
            cos = np.cos(delta)[:, None, :]
            q = q_t[:, None, None]
            ab_spitze = r_t[:, None, None] / cos
            with np.errstate(divide="ignore", invalid="ignore"):
                grenze_1 = (q - seitlich) / sin
                grenze_2 = (q + seitlich) / sin
            klein = np.abs(sin) < 1e-12
            # Fast genau längs der Werkzeugachse: quer bei 0 – drin, wenn 0 im Fräser liegt (echt
            # darin: Am Rand seiner Breite, wo die Zeile ihn nur streift, ist er 0 breit – dort
            # nahm ein Strahl genau längs der Achse sonst die Wand einer Mantelnut mit).
            mitte_drin = (q - seitlich < 0.0) & (q + seitlich > 0.0)
            von = np.where(
                klein, np.where(mitte_drin, -np.inf, np.inf), np.minimum(grenze_1, grenze_2)
            )
            bis = np.where(
                klein, np.where(mitte_drin, np.inf, -np.inf), np.maximum(grenze_1, grenze_2)
            )
            eintritt = np.maximum(ab_spitze, von)
            bis_hier = np.where(eintritt <= bis + 1e-9, eintritt, np.inf)
        else:
            bis_hier = _stirn(form, r_t, d, delta, gueltig, alle[zelle], q_t)
        da = gueltig & np.isfinite(bis_hier)
        if da.any():  # eine Zelle kann mehrmals vorkommen – at() nimmt das kleinste
            np.minimum.at(alle, zelle[da], bis_hier[da])


def _stirn(form, r_t, d, delta, gueltig, steht, q_t=None):
    """Wo die Strahlen die Stirn des Fräsers (Form) mit der Spitze auf r_t treffen – ihr
    Abstand von der Achse, (Stellen, Zeilen, Spalten); inf, wo keiner trifft oder er nichts
    wegnimmt. `d`: je Stelle und Zeile längs von der Spitze, `delta`: je Stelle und Spalte
    der Winkel zur Werkzeugachse (rad); `gueltig`: die Zellen, die zählen; `steht`: bis wohin
    dort noch Material steht; `q_t`: je Stelle der Versatz der Werkzeugachse quer (mm)."""
    q_t = np.zeros(len(r_t)) if q_t is None else q_t
    cos = np.cos(delta)[:, None, :]
    if form.nur_kugel:  # der Strahl trifft die untere Hälfte der Kugel – geschlossen
        sin = np.sin(delta)[:, None, :]
        mitte = r_t[:, None, None] + form.radius  # die Mitte: so hoch, um q quer versetzt
        q = q_t[:, None, None]
        entlang = mitte * cos + q * sin  # die Mitte, auf den Strahl projiziert
        quer = mitte * sin - q * cos  # ihr Abstand vom Strahl
        innen = form.radius**2 - (d * d)[:, :, None] - quer * quer
        return np.where(innen >= 0, entlang - np.sqrt(np.maximum(innen, 0.0)), np.inf)
    # Sonst gesucht, über den Abstand ℓ von der Werkzeugachse, an dem der Strahl die Stirn
    # trifft: dort ist ℓ = F(ℓ) = √(d² + ((r_t + z(ℓ)) · tan Δ)²), davor F(ℓ) > ℓ. Die Suche
    # kommt von unten heran – bei gewölbter Stirn mit Newton (g = F − ℓ ist dann konvex: kein
    # Schritt schießt über die erste Lösung), sonst Schritt für Schritt ℓ ← F(ℓ). Jeder Schritt
    # gibt eine Stelle, vor der der Strahl die Stirn sicher nicht trifft; liegt sie schon über
    # dem, was steht, nimmt der Fräser dort nichts weg. Die erste ist die Ebene der Spitze.
    groesse = steht.shape
    ergebnis = np.full(steht.size, np.inf)
    offen = np.flatnonzero((gueltig & (r_t[:, None, None] / cos < steht)).ravel())
    if not offen.size:
        return ergebnis.reshape(groesse)
    d2 = np.broadcast_to((d * d)[:, :, None], groesse).ravel()[offen]
    tan = np.broadcast_to(np.tan(delta)[:, None, :], groesse).ravel()[offen]
    q = np.broadcast_to(q_t[:, None, None], groesse).ravel()[offen]
    unten = np.broadcast_to(r_t[:, None, None], groesse).ravel()[offen]
    cos = np.broadcast_to(cos, groesse).ravel()[offen]
    steht = steht.ravel()[offen]
    quer = np.sqrt(d2 + (unten * tan - q) ** 2)
    noch = np.arange(offen.size)
    with np.errstate(invalid="ignore", divide="ignore"):
        for _ in range(SUCHSCHRITTE):
            ell = quer[noch]
            z, steigung = _hoehe(form, ell)
            hoch = unten[noch] + z
            seitlich = hoch * tan[noch] - q[noch]  # quer von der Werkzeugachse
            weiter = np.sqrt(d2[noch] + seitlich * seitlich)  # F(ℓ)
            rho = hoch / cos[noch]
            schneidet = rho < steht[noch]
            g = weiter - ell
            fertig = schneidet & (g <= 1e-9)
            ergebnis[offen[noch[fertig]]] = rho[fertig]
            if form.konvex:
                faellt = 1.0 - seitlich * tan[noch] * steigung / weiter  # −g′
                neu = ell + g / np.where(faellt > 1e-12, faellt, 1.0)
                trifft = faellt > 1e-12  # sonst steigt g: Der Strahl verfehlt die Stirn
            else:
                neu, trifft = weiter, True
            quer[noch] = neu
            noch = noch[schneidet & ~fertig & trifft & (neu <= form.radius)]
            if not noch.size:
                break
    # Noch nicht angekommen: dort nimmt dieser Schritt nichts weg – die Nachbarn tun es.
    return ergebnis.reshape(groesse)


def _mit_versatz(punkte):
    """Punkte (n, 3) oder (n, 4) als (n, 4): a, r, φ, Versatz quer (ohne: 0)."""
    punkte = np.asarray(punkte, dtype=float)
    if punkte.size == 0:
        return np.zeros((0, 4))
    punkte = punkte.reshape(len(punkte), -1)
    if punkte.shape[1] == 3:
        punkte = np.concatenate([punkte, np.zeros((len(punkte), 1))], axis=1)
    return punkte


@lru_cache(maxsize=32)
def _profil(form):
    """Die Stirn als Tabelle (ℓ, z), gleichmäßig in u = 1 − √(1 − ℓ/R): Zum Rand hin, wo sie
    steil wird, liegen die Punkte dichter."""
    u = np.linspace(0.0, 1.0, TABELLE + 1)
    ell = form.radius * (1.0 - (1.0 - u) ** 2)
    return ell, form.hoehe(ell)


def _hoehe(form, quer):
    """z der Stirn im Abstand `quer` von der Werkzeugachse und die Steigung dort – aus der
    Tabelle (_profil), dazwischen gerade; inf außerhalb des Fräsers."""
    ell, tabelle = _profil(form)
    stelle = (1.0 - np.sqrt(np.maximum(1.0 - quer / form.radius, 0.0))) * TABELLE
    links = np.minimum(stelle.astype(np.int64), TABELLE - 1)
    breite = ell[links + 1] - ell[links]
    steigung = (tabelle[links + 1] - tabelle[links]) / breite
    anteil = np.clip(quer - ell[links], 0.0, breite)
    z = tabelle[links] + anteil * steigung
    return np.where(quer <= form.radius, z, np.inf), steigung


@dataclass
class Vergleich:
    """Was nach dem Abtragen auf dem fertigen Teil bleibt (vergleiche())."""

    rest: np.ndarray  # (n_a, n_phi) mm über dem Teil; nan, wo kein Teil ist
    farbe: np.ndarray  # (n_a, n_phi) OHNE_TEIL, GRUEN, GELB, ROT oder BLAU
    kleinster: float  # mm – so wenig bleibt (negativ: im Teil)
    groesster: float  # mm – so viel bleibt höchstens (auf den gewählten Flächen)
    nur_gewaehlte: bool = False  # nur auf den gewählten Flächen verglichen (V4)
    # ((von, bis), …) mm längs, wo das Teil nicht rund um die Achse liegt und nicht verglichen
    # wird (vergleiche()) – leer: überall verglichen.
    ohne_vergleich: tuple = ()
    # So viele Zellen sähen blau aus, liegen aber unter einem Überhang: Der Fräser kam von der Seite
    # in die Lücke zwischen Teil und Überhang, nicht ins Teil (vergleiche(..., im_teil)).
    unter_ueberhang: int = 0
    # Keine einzige Zelle verglichen (das Teil liegt nirgends rund um die Achse, oder keine der
    # gewählten Flächen ist zu sehen): kleinster und groesster sagen dann nichts – sie stehen auf 0.
    nichts_verglichen: bool = False
    # Ob es ins Teil geht, ist trotzdem bekannt: Das prüft vergleiche() am ganzen Teil, nicht nur auf
    # den gewählten Flächen (Radialbohrung: ihre Wand sieht kein Strahl aus der Achse).
    tief_verglichen: bool = True


def teilradien(netz, laengs, radial, stange, radius=SCHRITT_A / 2):
    """Die Radien des fertigen Teils im Raster der Stange – −inf, wo es keins gibt, negativ, wo
    es nur hinter der Achse liegt. Die Scheibe einer halben Rasterweite fasst, was zwischen den
    Strahlen liegt; mit `radius` GENAU liest es das Teil auf den Strahlen."""
    return vh.schaftfraeser(netz, laengs, radial, radius, stange.a, stange.phi, nur_vorne=True).r


def vergleiche(stange, teil, aufmass, genau=None, nur=None, erlaubt=None, im_teil=None):
    """Das Restmaterial gegen das fertige Teil (`teil`: teilradien()), je Zelle eingefärbt;
    `aufmass`: das Aufmaß, das stehen bleiben soll (mm). `genau`: das Teil auf den Strahlen
    (teilradien() mit GENAU) – nur was dort fehlt, ist blau. `nur`: (n_a, n_phi) die Zellen
    der gewählten Flächen – nur sie bekommen Grün, Gelb oder Rot; Blau gilt überall.
    `erlaubt`: (n_a, n_phi) mm, so tief darf es je Zelle ins Teil gehen, ohne blau zu werden –
    die Fase von „Rundum entgraten“ (Abtrag.fasen).

    Wo an einer Stelle manche Strahlen aus der Achse das Teil vor sich haben und andere nicht
    (sie sehen es nur hinter der Achse oder gar nicht), liegt es nicht rund um die Achse
    (Manuels Testteil hinten, P-2026-09-30-44) – dort vergleicht es gar nicht
    (Vergleich.ohne_vergleich): Die Stange kennt je Strahl nur einen Radius. Kommt der Fräser
    dort nah an die Achse, nimmt er auf einem Strahl weg, was zwischen Achse und Teil liegt,
    und für die Stange sähe es aus, als fehlte das Teil dahinter. Ein Rohr hat jeder Strahl
    vor sich – dort kommt kein Fräser an die Achse, es wird verglichen.

    `im_teil(zeilen, spalten, radien)` -> bool je Punkt: liegt er im Teil? Damit prüft es jede
    Zelle, die blau würde: Die Stange kennt je Strahl nur einen Radius, das Teil auf dem Strahl
    sein äußerstes Stück. Unter einem Überhang (die Arme des Geists) kommt der Fräser mit der
    Querachse von der Seite in die Lücke darunter – auf dem Strahl sah das aus, als fehlten bis
    29 mm im Teil. Liegt der tiefste Punkt des Fräsers dort nicht im Teil, vergleicht es die
    Zelle nicht (Vergleich.unter_ueberhang)."""
    with np.errstate(invalid="ignore"):
        da = teil > 0  # das Teil vor der Achse
    halb = da.any(axis=1) & ~da.all(axis=1)
    da = da & ~halb[:, None]
    genau = teil if genau is None else genau
    tief = np.where(da & np.isfinite(genau), stange.r - genau, np.nan)
    if nur is not None:
        da = da & nur
    rest = np.where(da, stange.r - teil, np.nan)
    farbe = np.full(stange.r.shape, OHNE_TEIL, dtype=np.int8)
    farbe[da & (rest <= aufmass + GRUEN_BIS)] = GRUEN
    farbe[da & (rest > aufmass + GRUEN_BIS)] = GELB
    farbe[da & (rest >= aufmass + ROT_AB)] = ROT
    # Wo sich das Teil von einer Zelle zur nächsten stark ändert – an einer scharfen Kante, an
    # den Enden –, weiß das Raster nicht genau, wo es liegt: Dort ist erst blau, was tiefer
    # liegt als die halbe Änderung zum Nachbarn (Manuels Testteil: 0,11 mm an der Kante, 0,05
    # mm auf der Stirnebene – am Körper nachgemessen kein Eindringen, P-2026-09-30-44).
    schwelle = BLAU_AB + 0.5 * _spruenge(genau)
    if erlaubt is not None:
        schwelle = schwelle + erlaubt
    with np.errstate(invalid="ignore"):
        blau = tief < -schwelle
    unter = 0
    if im_teil is not None and blau.any():
        zeilen, spalten = np.nonzero(blau)
        drin = im_teil(zeilen, spalten, stange.r[zeilen, spalten] + IM_TEIL_UEBER)
        luecke = ~np.asarray(drin, dtype=bool)
        unter = int(luecke.sum())
        if unter:
            z, s = zeilen[luecke], spalten[luecke]
            blau[z, s] = False
            tief[z, s] = np.nan
            rest[z, s] = np.nan
            da[z, s] = False
            farbe[z, s] = OHNE_TEIL
    with np.errstate(invalid="ignore"):
        farbe[blau] = BLAU
        tief = np.where(blau, tief, np.maximum(tief, -BLAU_AB))
    kleinster = float(np.nanmin(tief)) if np.isfinite(tief).any() else 0.0
    verglichen = bool(np.isfinite(rest).any())
    groesster = float(np.nanmax(rest)) if verglichen else 0.0
    return Vergleich(
        rest,
        farbe,
        kleinster,
        groesster,
        nur is not None,
        _bereiche(stange, halb),
        unter,
        not verglichen,
        bool(np.isfinite(tief).any()),
    )


IM_TEIL_UEBER = 0.02  # mm über dem tiefsten Punkt des Fräsers wird geprüft, ob er im Teil war


def im_teil(netz, laengs, radial, a_werte, phi_werte, zeilen, spalten, radien):
    """Liegen die Punkte im Teil (`netz` geschlossen) – je Punkt k auf dem Strahl φ =
    `phi_werte[spalten[k]]` (rad, cos φ · U + sin φ · V wie vierachs_huelle) bei a =
    `a_werte[zeilen[k]]` im Abstand `radien[k]` von der Achse? Gezählt, wie oft ein Strahl vom
    Punkt nach außen die Dreiecke kreuzt (ungerade: drinnen; leicht schräg, nicht genau durch
    Kanten) – je Stelle längs nur die Dreiecke, die dort liegen (am Geist ein bis zwei Prozent)."""
    l_, u_, v_ = vh.rahmen(laengs, radial)
    p = np.asarray(netz.punkte, dtype=float)
    d = np.asarray(netz.dreiecke, dtype=np.int64)
    zeilen = np.asarray(zeilen, dtype=np.int64)
    spalten = np.asarray(spalten, dtype=np.int64)
    radien = np.asarray(radien, dtype=float)
    drin = np.zeros(len(zeilen), dtype=bool)
    if not len(d) or not len(zeilen):
        return drin
    a = p @ l_
    a_dreieck = a[d]
    a_min, a_max = a_dreieck.min(axis=1), a_dreieck.max(axis=1)
    for i in np.unique(zeilen):
        k = np.flatnonzero(zeilen == i)
        a0 = float(a_werte[i])
        t = d[(a_min <= a0 + 1.0) & (a_max >= a0 - 1.0)]  # der Strahl neigt sich längs kaum
        if not len(t):
            continue
        phi = np.asarray(phi_werte, dtype=float)[spalten[k]]
        richtung = np.cos(phi)[:, None] * u_ + np.sin(phi)[:, None] * v_
        ursprung = a0 * l_ + radien[k][:, None] * richtung
        richtung = richtung + 1.3e-3 * l_ + 0.7e-3 * np.cross(l_, richtung)
        p0 = p[t[:, 0]]
        e1, e2 = p[t[:, 1]] - p0, p[t[:, 2]] - p0
        for j in range(0, len(k), 64):
            o, r = ursprung[j : j + 64, None, :], richtung[j : j + 64, None, :]
            h = np.cross(r, e2[None])
            det = np.einsum("kij,kij->ki", np.broadcast_to(e1[None], h.shape), h)
            gut = np.abs(det) > 1e-12
            inv = np.where(gut, 1.0 / np.where(gut, det, 1.0), 0.0)
            s = o - p0[None]
            uu = np.einsum("kij,kij->ki", s, h) * inv
            q = np.cross(s, np.broadcast_to(e1[None], s.shape))
            vv = np.einsum("kij,kij->ki", np.broadcast_to(r, q.shape), q) * inv
            tt = np.einsum("kij,kij->ki", np.broadcast_to(e2[None], q.shape), q) * inv
            treffer = gut & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt > 1e-9)
            drin[k[j : j + 64]] = (treffer.sum(axis=1) % 2) == 1
    return drin


def _bereiche(stange, zeilen):
    """Die zusammenhängenden Stücke der Zeilen `zeilen` ((n_a,) bool) als ((von, bis), …) mm
    längs – bis an den Rand ihrer Zellen, höchstens bis an die Enden der Stange."""
    stuecke = []
    for i in np.flatnonzero(zeilen):
        if stuecke and stuecke[-1][1] == i - 1:
            stuecke[-1][1] = i
        else:
            stuecke.append([i, i])
    halb = stange._schritt_a / 2
    a = stange.a
    return tuple(
        (float(max(a[v] - halb, a[0])), float(min(a[b] + halb, a[-1]))) for v, b in stuecke
    )


def _spruenge(teil, rundum=True):
    """(n_a, n_phi): je Zelle die größte Änderung des Teils zu einer Nachbarzelle (längs und
    rundum) – unendlich, wo ein Nachbar kein Teil hat. `rundum`: die zweite Achse läuft um
    (φ); ohne (der Quader) endet sie wie die erste."""
    with np.errstate(invalid="ignore"):
        sprung = np.zeros(teil.shape)
        if rundum:
            seitlich = (np.roll(teil, 1, axis=1), np.roll(teil, -1, axis=1))
        else:
            rand = np.full((teil.shape[0], 1), -np.inf)
            seitlich = (np.hstack([teil[:, 1:], rand]), np.hstack([rand, teil[:, :-1]]))
        oben = np.vstack([teil[1:], np.full((1, teil.shape[1]), -np.inf)])
        unten = np.vstack([np.full((1, teil.shape[1]), -np.inf), teil[:-1]])
        for nachbar in (*seitlich, oben, unten):
            sprung = np.maximum(sprung, np.abs(nachbar - teil))
    return np.where(np.isfinite(sprung), sprung, np.inf)


class Abtrag:
    """Die Stange eines 4-Achs-Jobs beim Abfahren (abfahren.Abfahrt): was bis zu einer
    Station weg ist. fuer() baut es – nur für Jobs mit runder Stange und „Rundum
    schruppen“ oder „Rundum schlichten“."""

    def __init__(
        self,
        stange,
        laengs,
        radial,
        stationen,
        fraeser,
        aufmass,
        formen,
        flaechen=None,
        fasen=None,
        boeden=None,
    ):
        self.stange = stange
        self.laengs, self.radial = laengs, radial
        # je Station (a, r, φ in Grad, fortlaufend), Operation, gültig – oder dazwischen der
        # Versatz quer q (Plan indexiert).
        if len(stationen) == 6:
            self.a, self.r, self.phi, q, self.operation, self.gueltig = stationen
        else:
            self.a, self.r, self.phi, self.operation, self.gueltig = stationen
            q = np.zeros(len(self.a))
        self._punkte = np.stack([self.a, self.r, self.phi, q], axis=1)
        # {Station: Zeile wie _punkte} – die Wege zwischen zwei Operationen (kollision setzt es).
        self.anfaenge = {}
        self.fraeser = fraeser  # je Operation (Nummer in der Abfahrt) Form oder Radius
        self.aufmass = aufmass
        self._formen = formen
        self._teil = None  # teilradien() mit der halben Rasterweite und GENAU, einmal gerechnet
        self._netz = None  # das Netz des Teils dazu (vierachs_huelle.vernetze)
        # Die Nummern der gewählten Flächen (V4) – None: alle; dazu ihre Zellen, einmal gerechnet.
        self.flaechen = flaechen
        self._nur = None
        # „Rundum entgraten“ (V4d): je Operation (Nummer), wie tief ihre Fase ins Teil geht –
        # so tief darf es dort sein, ohne blau zu werden (die Zellen, die sie trifft).
        self.fasen = dict(fasen or {})
        self._erlaubt = np.zeros(stange.r.shape)
        # „Plan indexiert“: [(vierachs_planbahn.Ebene, Part.Face)] – die Gründe, bis auf die der
        # Fräser je Strahl darf; dazu ihre Radien je Zelle, einmal gerechnet (_boden_radien).
        self.boeden = list(boeden or [])
        self._boden = None
        self.bis = 0  # abgetragen bis vor diese Station

    def letzte(self):
        """Der Index der letzten Station."""
        return len(self.a) - 1

    def bis_station(self, index):
        """Trägt ab bis einschließlich Station `index`; zurück rechnet es von vorn."""
        for _ in self.bis_station_schritte(index):
            pass

    def bis_station_schritte(self, index, je=STATIONEN_JE_SCHRITT):
        """bis_station() als Generator: nach je `je` Stationen ein `yield` – dann stimmt der Stand
        (bis), und ein neuer Sprung kann ihn übernehmen (der Abspieler, gui_abfahren: ans Ende
        des Nasen-Testteils 3 s am Stück, P-2026-10-11-60)."""
        index = min(index, len(self.a) - 1)
        if index + 1 < self.bis:
            self.stange.zuruecksetzen()
            self._erlaubt.fill(0.0)
            self.bis = 0
        start = max(self.bis, 1)
        # Viele Stationen auf einmal rechnen die Nebenrechner in Stücken (stueck_stange, das
        # Minimum der Radien) – ohne Fasen (deren Zellen merkt sich nur der Lauf der Reihe nach);
        # am Nasen-Testteil stand der Sprung ans Ende sonst 3 s auf einem Kern (Manuel,
        # 2026-10-17: „immer daran denken, dass alle Rechenkerne auch genutzt werden“).
        if (
            not self.fasen
            and index + 1 - start >= VERTEILT_AB_STATIONEN
            and verteilt_abtragen(
                self.stange, start, index, "restmaterial", "stueck_stange",
                self._punkte, self.operation, self.gueltig, self.fraeser, feld="r",
            )  # fmt: skip
        ):
            self.bis = index + 1
            return
        while start <= index:
            ende = min(index + 1, start + je)
            k = np.arange(start, ende)
            fahren = (
                self.gueltig[k - 1] & self.gueltig[k] & (self.operation[k - 1] == self.operation[k])
            )
            k = k[fahren]
            for nummer, fraeser in self.fraeser.items():
                stuecke = k[self.operation[k] == nummer]
                if nummer in self.fasen and len(stuecke):
                    vorher = self.stange.r.copy()
                    self.stange.fahre_stuecke(
                        self._punkte[stuecke - 1], self._punkte[stuecke], fraeser
                    )
                    getroffen = self.stange.r < vorher
                    np.maximum(
                        self._erlaubt,
                        np.where(getroffen, self.fasen[nummer], 0.0),
                        out=self._erlaubt,
                    )
                    continue
                self.stange.fahre_stuecke(self._punkte[stuecke - 1], self._punkte[stuecke], fraeser)
            self.bis = max(self.bis, ende)
            start = ende
            yield
        self.bis = max(self.bis, index + 1)

    def eilgaenge_ins_material(self, eilgang, schwelle=EILGANG_SCHWELLE):
        """[(Station, Tiefe in mm)] – die Eilgänge, die von der Stange etwas wegnähmen, das dort
        noch steht (_eilgaenge_im_material)."""
        return _eilgaenge_im_material(
            self.stange, "r", self._punkte, self.operation, self.gueltig, self.fraeser, eilgang,
            schwelle, self.anfaenge,
        )  # fmt: skip

    def anfaenge_als_bahn(self, anfaenge):
        """abfahren.Abfahrt.anfaenge() als Zeilen wie _punkte: (a, r, φ, q), φ wie an der Station –
        auf dem Weg dorthin dreht nichts."""
        l_, u_, v_ = vh.rahmen(self.laengs, self.radial)
        ergebnis = {}
        for k, punkt in anfaenge.items():
            phi = math.radians(self.phi[k])
            radial = u_ * math.cos(phi) + v_ * math.sin(phi)
            quer = v_ * math.cos(phi) - u_ * math.sin(phi)
            p = np.asarray(punkt, dtype=float)
            ergebnis[k] = float(p @ l_), float(p @ radial), float(self.phi[k]), float(p @ quer)
        return ergebnis

    def vergleich(self):
        """Das Restmaterial gegen das fertige Teil (Vergleich) – die Radien des Teils und, mit
        gewählten Flächen, deren Zellen rechnet es beim ersten Mal."""
        if self._teil is None:
            import Part

            form = self._formen[0] if len(self._formen) == 1 else Part.makeCompound(self._formen)
            netz = vh.vernetze(form)
            self._netz = netz
            self._teil = (
                teilradien(netz, self.laengs, self.radial, self.stange),
                teilradien(netz, self.laengs, self.radial, self.stange, GENAU),
            )
            if self.flaechen:
                from . import vierachs_flaechen as vf

                sicht = vf.sicht(
                    vf.vernetze(form), self.laengs, self.radial, self.stange.a, self.stange.phi
                )
                self._nur = np.isin(sicht.flaeche, sorted(self.flaechen))
        erlaubt = self._erlaubt if self.fasen else None
        if self.boeden:
            # Die Stange kennt je Strahl nur einen Radius: Neben den Wänden einer Nut läuft der
            # Strahl schräg durch die Wand, dann durch die Nut auf ihren Grund – weg ist auf ihm
            # alles bis zum Grund, und das ist richtig. Bis dorthin ist es nicht blau.
            if self._boden is None:
                self._boden = self._boden_radien()
            with np.errstate(invalid="ignore"):
                mehr = np.where(
                    np.isfinite(self._boden), np.maximum(self._teil[1] - self._boden, 0.0), 0.0
                )
            erlaubt = mehr if erlaubt is None else np.maximum(erlaubt, mehr)
        netz, stange = self._netz, self.stange
        return vergleiche(
            self.stange,
            self._teil[0],
            self.aufmass,
            self._teil[1],
            self._nur,
            erlaubt,
            lambda z, s, r: im_teil(netz, self.laengs, self.radial, stange.a, stange.phi, z, s, r),
        )

    def _boden_radien(self):
        """boden_radien() für diese Stange und Gründe."""
        return boden_radien(self.stange, self.laengs, self.radial, self.boeden)


def boden_radien(stange, laengs, radial, boeden):
    """(n_a, n_phi): je Zelle der Stange, wo der Strahl einen der Gründe `boeden`
    ([(vierachs_planbahn.Ebene, Part.Face)], „Plan indexiert“) innerhalb der Fläche trifft,
    sein Abstand von der Achse; sonst nan. Statt der Fläche auch die Spitze einer gebohrten
    Sackbohrung (vierachs_planbahn.Kegelgrund)."""
    import FreeCAD

    from . import vierachs_planbahn as vp

    radien = np.full(stange.r.shape, np.nan)
    l_, u_, v_ = vh.rahmen(laengs, radial)
    for ebene, flaeche in boeden:
        phi0 = math.radians(ebene.phi)
        n = u_ * math.cos(phi0) + v_ * math.sin(phi0)
        quer = np.cross(l_, n)
        delta = np.angle(np.exp(1j * (stange.phi - phi0)))
        if isinstance(flaeche, vp.Kegelgrund):
            _kegel_radien(radien, stange, flaeche, delta)
            continue
        zeilen = np.flatnonzero((stange.a >= ebene.a_von - 1e-6) & (stange.a <= ebene.a_bis + 1e-6))
        for i in zeilen:
            # Schräg zur Stange (P-2026-10-03-09) liegt die Fläche je Stelle anders hoch.
            tiefe = float(ebene.hoehe(stange.a[i]))
            with np.errstate(invalid="ignore"):
                q = tiefe * np.tan(delta)
            spalten = np.flatnonzero(
                (np.abs(delta) < math.radians(80))
                & (q >= ebene.q_von - 1e-6)
                & (q <= ebene.q_bis + 1e-6)
            )
            for j in spalten:
                p = l_ * stange.a[i] + n * tiefe + quer * q[j]
                if flaeche.isInside(FreeCAD.Vector(*(float(c) for c in p)), 1e-3, True):
                    r = tiefe / math.cos(float(delta[j]))
                    radien[i, j] = r if np.isnan(radien[i, j]) else min(radien[i, j], r)
    return radien


def _kegel_radien(radien, stange, kegel, delta):
    """Trägt in `radien` ein, wo der Strahl je Zelle die Spitze `kegel`
    (vierachs_planbahn.Kegelgrund) trifft: r mit r·cos δ = Spitze + Steigung · Abstand von der
    Achse der Bohrung – halbiert, je Zelle; Strahlen, die daneben gehen, bleiben."""
    zeilen = np.flatnonzero(np.abs(stange.a - kegel.a) <= kegel.radius + 1e-6)
    spalten = np.flatnonzero(np.abs(delta) < math.radians(80))
    if not len(zeilen) or not len(spalten):
        return
    a = (stange.a[zeilen] - kegel.a)[:, None]
    c = np.cos(delta[spalten])[None, :]
    s = np.sin(delta[spalten])[None, :]
    steigung = kegel.laenge / kegel.radius

    def f(r):
        return r * c - kegel.spitze - steigung * np.hypot(a, r * s - kegel.q)

    unten = np.zeros((len(zeilen), len(spalten)))
    oben = np.broadcast_to((max(kegel.spitze + kegel.laenge, 0.0) + 1.0) / c, unten.shape).copy()
    geht = (f(unten) <= 0) & (f(oben) >= 0)
    for _ in range(40):
        mitte = (unten + oben) / 2
        drueber = f(mitte) >= 0
        oben = np.where(drueber, mitte, oben)
        unten = np.where(drueber, unten, mitte)
    r = (unten + oben) / 2
    geht &= np.hypot(a, r * s - kegel.q) <= kegel.radius + 1e-6
    for i, j in zip(*np.nonzero(geht), strict=True):
        alt = radien[zeilen[i], spalten[j]]
        radien[zeilen[i], spalten[j]] = r[i, j] if np.isnan(alt) else min(alt, r[i, j])


def _eilgaenge_im_material(
    koerper, feld, punkte, operation, gueltig, fraeser, eilgang, schwelle, anfaenge=None
):
    """[(Station, Tiefe in mm)] – die Eilgänge (`eilgang`: je Station, ob die Maschine sie im
    Eilgang anfährt), die vom Rohteil `koerper` (Quader oder Stange; `feld`: sein Höhen- bzw.
    Radienfeld, „h“ oder „r“) mehr als `schwelle` wegnähmen: der Reihe nach auf einer eigenen
    Kopie abgefahren – die Vorschübe zwischen zwei Eilgängen gebündelt, jeder Eilgang für sich
    mit der Form seines Fräsers. Die Kollision kennt das Rohteil sonst nicht. `anfaenge`: {Station:
    Punkt} – der Weg von der Operation davor (abfahren.Abfahrt.anfaenge), mit dem neuen Werkzeug."""
    import copy

    anfaenge = anfaenge or {}

    kopie = copy.deepcopy(koerper)
    kopie.zuruecksetzen()
    vorschub = []  # Stationen, deren Stück im Vorschub noch zu fahren ist
    ergebnis = []

    def vorschub_fahren():
        if not vorschub:
            return
        stationen = np.asarray(vorschub)
        for nummer, form in fraeser.items():
            k = stationen[operation[stationen] == nummer]
            if len(k):
                kopie.fahre_stuecke(punkte[k - 1], punkte[k], form)
        vorschub.clear()

    for k in range(1, len(punkte)):
        von = punkte[k - 1 : k]
        if k in anfaenge and gueltig[k]:
            von = np.asarray(anfaenge[k], dtype=float).reshape(1, -1)
            if not eilgang[k]:  # der erste Satz der Operation ist schon Vorschub
                vorschub_fahren()
                kopie.fahre_stuecke(von, punkte[k : k + 1], fraeser[int(operation[k])])
                continue
        elif not (gueltig[k - 1] and gueltig[k] and operation[k - 1] == operation[k]):
            continue
        if not eilgang[k]:
            vorschub.append(k)
            continue
        vorschub_fahren()
        vorher = getattr(kopie, feld).copy()
        kopie.fahre_stuecke(von, punkte[k : k + 1], fraeser[int(operation[k])])
        weg = vorher - getattr(kopie, feld)
        tiefe = float(np.max(weg)) if weg.size else 0.0
        if tiefe > schwelle:
            ergebnis.append((k, tiefe))
    return ergebnis


def fuer(abfahrt, job, am_werkstueck):
    """Der Abtrag für diesen Job: die Stange (fuer_rundum) oder der Quader (fuer_quader) –
    oder None, wenn keins von beiden geht. `am_werkstueck`: je Station die Spitze am gedrehten
    Teil (abfahren.Abfahrt.am_werkstueck)."""
    abtrag = fuer_rundum(abfahrt, job, am_werkstueck)
    if abtrag is None:
        abtrag = fuer_quader(abfahrt, job, am_werkstueck)
    return abtrag


def grund_ohne(abfahrt, job, abtrag):
    """Why the rapids through standing stock are not (all) checked with `abtrag` (from fuer(), None:
    not at all) – a few words for the verdict of „Auf der Maschine prüfen“; empty when they are.
    The same conditions as fuer_quader and fuer_rundum, asked in the same order."""
    from .sprache import tr

    if abtrag is not None:
        ohne = [abfahrt.operationen[k].name for k in ohne_abtrag(abfahrt, job, abtrag)]
        if not ohne:
            return tr("lk.rohteil.seite") if getattr(abtrag, "ausgelassen", 0) else ""
        return tr("lk.rohteil.operationen", operationen=", ".join(f"„{n}“" for n in ohne))
    rohteil = getattr(job, "Stock", None)
    form = getattr(rohteil, "Shape", None)
    if form is None or form.isNull():
        return tr("lk.rohteil.fehlt")
    stange = hasattr(rohteil, "Radius") and hasattr(rohteil, "Height")
    from .schraeg_abtrag import ist_kasten

    if not (stange or ist_kasten(form)):
        return tr("lk.rohteil.kein_kasten")
    if not any(
        not o.Shape.isNull() for o in getattr(job.Model, "Group", []) if hasattr(o, "Shape")
    ):
        return tr("lk.rohteil.kein_modell")
    from . import schwenken as sw

    if sw.ist_ebene(job):
        return tr("lk.rohteil.ebene")
    if any(any(s.rund.values()) for s in abfahrt.stationen):
        # On a box a tool may lean (schraeg_abtrag) – as long as it does not come from the side.
        return tr("lk.rohteil.rundachse") if stange else tr("lk.rohteil.von_der_seite")
    return tr("lk.rohteil.schraeg")


def ohne_abtrag(abfahrt, job, abtrag):
    """[Nummern] of the operations with a path that remove nothing with `abtrag`: on a bar everything
    but „Rundum …“. Not the ring groove under the rim, which checks itself (ringnut_bahn.pruefen),
    and not a stop to measure, which only drives away from the part."""
    from . import messstopp as ms

    fahren = {s.operation for s in abfahrt.stationen if s.stellungen is not None}
    stopps = {o.Label for o in operationen_von(job) if ms.ist_messstopp(o)}
    return [
        k
        for k in sorted(fahren - set(abtrag.fraeser))
        if not _ist_ringnut(job, abfahrt.operationen[k].name)
        and abfahrt.operationen[k].name not in stopps
    ]


def fuer_rundum(abfahrt, job, am_werkstueck):
    """Das Abtrag für diesen Job – oder None, wenn das Rohteil keine runde Stange ist oder
    keine Operation „Rundum schruppen“ oder „Rundum schlichten“ darin läuft. `am_werkstueck`:
    je Station die Spitze am gedrehten Teil (abfahren.Abfahrt.am_werkstueck). Jede Operation
    trägt mit der Form ihres Fräsers ab; verglichen wird mit dem Aufmaß der letzten."""
    import FreeCAD

    from .vierachs_operation import ist_rundum

    rohteil = getattr(job, "Stock", None)
    if rohteil is None or not hasattr(rohteil, "Radius") or not hasattr(rohteil, "Height"):
        return None
    ops = {o.Label: o for o in operationen_von(job) if ist_rundum(o)}
    rundum = [
        k
        for k, op in enumerate(abfahrt.operationen)
        if op.art in operationsarten_rundum() and op.name in ops
    ]
    if not rundum or not abfahrt.stationen:
        return None
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    erste = ops[abfahrt.operationen[rundum[0]].name]
    radial = FreeCAD.Vector(erste.Werkzeugrichtung)
    a_hinten = rohteil.Placement.Base.dot(laengs)
    stange = Stange(float(rohteil.Radius), a_hinten, a_hinten + float(rohteil.Height))
    l_, u_, v_ = vh.rahmen(laengs, radial)
    punkte = np.array(am_werkstueck, dtype=float).reshape(-1, 3)
    a = punkte @ l_
    # Die Werkzeugachse zeigt aus der Richtung, auf der die Rundachse steht (im Programm
    # −Drehsinn · φ); die Spitze liegt auf ihr (r) oder quer daneben (q, Plan indexiert).
    buchstabe, drehsinn = str(erste.Rundachse), int(erste.Drehsinn) or 1
    phi = -drehsinn * np.array(
        [float(s.rund.get(buchstabe, 0.0)) for s in abfahrt.stationen], dtype=float
    )
    rad = np.radians(phi)
    u_phi = u_[None, :] * np.cos(rad)[:, None] + v_[None, :] * np.sin(rad)[:, None]
    v_phi = v_[None, :] * np.cos(rad)[:, None] - u_[None, :] * np.sin(rad)[:, None]
    r = np.einsum("ij,ij->i", punkte, u_phi)
    q = np.einsum("ij,ij->i", punkte, v_phi)
    operation = np.array([s.operation for s in abfahrt.stationen])
    fraeser = {k: _fraeser(abfahrt.operationen[k].tc) for k in rundum}
    gueltig = np.array(
        [s.stellungen is not None and s.operation in fraeser for s in abfahrt.stationen]
    )
    # Verglichen wird mit dem Aufmaß der letzten Operation, die eins hat („Rundum entgraten“
    # hat keins: es schneidet in die Kanten – so tief darf es dort gehen, Abtrag.fasen).
    from .vierachs_entgraten import ist_entgraten

    aufmass = next(
        (
            float(ops[abfahrt.operationen[k].name].Aufmass)
            for k in reversed(rundum)
            if hasattr(ops[abfahrt.operationen[k].name], "Aufmass")
        ),
        0.0,
    )
    fasen = {}
    for k in rundum:
        op = ops[abfahrt.operationen[k].name]
        if ist_entgraten(op):
            fasen[k] = float(op.Breite)
    # Haben alle Rundum-Operationen gewählte Flächen, zählt der Vergleich nur auf ihnen (V4).
    from . import vierachs_flaechen as vf
    from .vierachs_operation import flaechen as flaechen_von

    gewaehlt = [flaechen_von(ops[abfahrt.operationen[k].name]) for k in rundum]
    flaechen = set().union(*(vf.nummern(g) for g in gewaehlt)) if all(gewaehlt) else None
    formen = [
        o.Shape
        for o in getattr(job.Model, "Group", [])
        if getattr(o, "Shape", None) is not None and not o.Shape.isNull()
    ]
    if not formen:
        return None
    return Abtrag(
        stange,
        laengs,
        radial,
        (a, r, phi, q, operation, gueltig),
        fraeser,
        aufmass,
        formen,
        flaechen,
        fasen,
        _boeden(job, [ops[abfahrt.operationen[k].name] for k in rundum], laengs, radial),
    )


def _boeden(job, operationen, laengs, radial):
    """[(vierachs_planbahn.Ebene, Part.Face)] – die Flächen der „Plan indexiert“ unter
    `operationen`: ihr Grund, bis auf den der Fräser je Strahl darf (Abtrag.vergleich)."""
    from . import vierachs_planbahn as vp
    from .vierachs_operation import flaechen as flaechen_von
    from .vierachs_plan import bohrer_des_controllers, ist_plan
    from .vierachs_schlichten import _teil

    plaene = [op for op in operationen if ist_plan(op)]
    if not plaene:
        return []
    try:
        form = _teil(getattr(job.Model, "Group", []))
    except ValueError:
        return []
    l_ = tuple(float(c) for c in laengs)
    u_ = tuple(float(c) for c in radial)
    ergebnis = []
    for op in plaene:
        bohrer = bohrer_des_controllers(getattr(op, "ToolController", None))
        if bohrer is None:  # ein Bohrer fräst keine Fläche
            for ebene in vp.ebenen(form, l_, u_, flaechen_von(op)):
                ergebnis.append((ebene, ft.flaeche(form, int(ebene.name[4:]) - 1)))
        paare = vp.bohrungen(form, l_, u_, flaechen_von(op))
        namen = [e.name for e, _b in paare]
        for ebene, bohrung in paare:
            durch = namen.count(ebene.name) > 1
            ergebnis.append(vp.boden_der_bohrung(l_, u_, ebene, bohrung, bohrer, durch))
    return ergebnis


def _fraeser(tc):
    """Der Fräser eines Controllers zum Abtragen: seine Form (fraeserform) – kennt das Addon
    sie nicht, ein Schaftfräser mit seinem Durchmesser; ein Gewindebohrer mit dem kleinsten
    Kernloch, in das er darf (gewinde.kernbereich): Das Gewinde steht nicht im Modell, die Bohrung
    hat dort ihr Kernloch – mit dem Nenn-Ø wäre jedes Gewinde „im Teil“, mit Ø − Steigung (10,25)
    noch M12 im üblichen Kernloch Ø 10,2."""
    from .vierachs_schlichten import form_des_controllers

    form = form_des_controllers(tc)
    if form is not None:
        return form
    kegel = _kegel(tc)
    if kegel is not None:
        return kegel
    durchmesser = float(tc.Tool.Diameter.getValueAs("mm"))
    steigung = float(getattr(tc.Tool, "Pitch", 0.0) or 0.0)
    if 0 < steigung < durchmesser:
        from .gewinde import kernbereich

        return min(durchmesser - steigung, kernbereich(durchmesser, steigung)[0]) / 2
    return durchmesser / 2


def _kegel(tc):
    """Die Form eines Bohrers, NC-Anbohrers oder Kegelsenkers – ein Kegel mit seinem
    Spitzenwinkel (und der Spitze des Senkers); None bei anderen Werkzeugen. Als Zylinder
    gerechnet, schnitte der Anbohrer oben einen flachen Kreis von seinem ganzen Ø ins Teil."""
    from . import werkzeuge as wz
    from .werkzeuge_aus_cam import vom_controller

    werkzeug = vom_controller(tc)
    vorgabe = {wz.BOHRER: 118.0, wz.NC_ANBOHRER: 90.0, wz.KEGELSENKER: 90.0}
    if werkzeug is None or werkzeug.art not in vorgabe or werkzeug.durchmesser <= 0:
        return None
    r = werkzeug.durchmesser / 2
    winkel = werkzeug.spitzenwinkel if 0 < (werkzeug.spitzenwinkel or 0) < 180 else 0.0
    winkel = winkel or vorgabe[werkzeug.art]
    spitze = min(max(werkzeug.spitzen_d or 0.0, 0.0), 1.8 * r)
    if werkzeug.art != wz.KEGELSENKER:
        spitze = 0.0
    return ff.kegel(spitze / 2, r, (r - spitze / 2) / math.tan(math.radians(winkel / 2)))


def _zentrier_fase(op):
    """So tief (mm) geht die Fase, die „Zentrieren“ an der Bohrung lässt (ihre Eigenschaft
    „Fase“, senken.FASE breit) – 0 bei anderen Operationen. Das Modell hat dort eine scharfe
    Kante. Der NC-Anbohrer kommt aus FreeCAD als Bohrer zurück; der Winkel ist seiner."""
    from .werkzeuge_aus_cam import vom_controller

    fase = float(getattr(op, "Fase", 0.0) or 0.0)
    if fase <= 0:
        return 0.0
    werkzeug = vom_controller(getattr(op, "ToolController", None))
    winkel = getattr(werkzeug, "spitzenwinkel", 0.0) or 0.0
    winkel = winkel if 0 < winkel < 180 else 90.0
    return fase / math.tan(math.radians(winkel / 2))


def operationsarten_rundum():
    """Wie job_schnittwerte.operationsart() „Rundum schruppen“, „Rundum schlichten“, „Plan
    indexiert“, „Rundum entgraten“ und „Rundgewinde“ nennt (die Namen ihrer Module)."""
    return (
        "vierachs_operation",
        "vierachs_schlichten",
        "vierachs_plan",
        "vierachs_entgraten",
        "rundgewinde_operation",
    )


# --- Der Quader (W-006 S3d) ----------------------------------------------------------------


def _raster(von, bis, schritt):
    anzahl = max(2, int(math.ceil((bis - von) / schritt - 1e-9)) + 1)
    return von + schritt * np.arange(anzahl)


STUECKE_JE_ARBEITER = (
    2  # Stücke je Arbeiter (verteilt_abtragen) – wer früher fertig ist, nimmt das nächste
)
VERTEILT_AB_STATIONEN = 2000  # Stationen der Stange auf einmal: ab so vielen die Nebenrechner


def verteilt_abtragen(traeger, start, index, modul, funktion, punkte, *felder, feld="h"):
    """Die Stationen start … index (die Station start − 1 ist der Anfang) auf den Nebenrechnern:
    `camaddon.<modul>.<funktion>(gitter, punkte[von − 1 : bis], *felder[von − 1 : bis],
    *konstanten)` je Stück, jedes auf einem leeren Träger (Quader oder Stange, `gitter()`) mit
    demselben Raster; zurück kommt je Stück sein Feld (die Höhen `h` oder die Radien `r`), hier
    das Minimum darüber in `traeger.<feld>`. `felder`: Arrays je Station (werden mitgeschnitten)
    – und dahinter alles, was kein Array ist (Fräser, Körper), ganz. True, wenn es gerechnet hat;
    False ohne Nebenrechner oder wenn sie scheitern – dann rechnet der Aufrufer selbst
    (Abtrag.bis_station_schritte, schraeg_abtrag.SchraegAbtrag.bis_station_schritte)."""
    try:
        from . import nebenrechner as nr
    except ImportError:  # ohne FreeCAD
        return False
    if index < start:
        return False
    try:
        pool = nr.pool()
        if not pool.verfuegbar() or pool.anzahl < 2:
            return False
        anzahl = min(index + 1 - start, pool.anzahl * STUECKE_JE_ARBEITER)
        grenzen = np.linspace(start, index + 1, anzahl + 1).astype(np.int64)
        stuecke = [(int(v), int(b)) for v, b in zip(grenzen, grenzen[1:], strict=False) if b > v]
        je_station = [f for f in felder if isinstance(f, np.ndarray) and len(f) == len(punkte)]
        konstanten = [
            f for f in felder if not (isinstance(f, np.ndarray) and len(f) == len(punkte))
        ]
        gitter = traeger.gitter()
        auftraege = [
            pool.auftrag(
                modul, funktion, gitter, punkte[von - 1 : bis],
                *(f[von - 1 : bis] for f in je_station), *konstanten,
            )  # fmt: skip
            for von, bis in stuecke
        ]
        ergebnisse = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
    except nr.Fehler:
        return False
    ziel = getattr(traeger, feld)
    for wert in ergebnisse:
        np.minimum(ziel, np.asarray(wert, dtype=float), out=ziel)
    return True


def stueck_stange(gitter, punkte, operation, gueltig, fraeser):
    """Auch im Nebenrechner: die Stationen 1 … n − 1 (`punkte` (n, 4): a, r, φ, q – die erste nur
    als Anfang) auf einer ganzen Stange mit dem Raster `gitter` (Stange.gitter()) – gibt ihre
    Radien zurück (verteilt_abtragen, Abtrag.bis_station_schritte)."""
    stange = Stange(*gitter)
    punkte = np.asarray(punkte, dtype=float)
    operation = np.asarray(operation)
    gueltig = np.asarray(gueltig, dtype=bool)
    k = np.arange(1, len(punkte))
    k = k[gueltig[k - 1] & gueltig[k] & (operation[k - 1] == operation[k])]
    for nummer, form in fraeser.items():
        stuecke = k[operation[k] == nummer]
        if len(stuecke):
            stange.fahre_stuecke(punkte[stuecke - 1], punkte[stuecke], form)
    return stange.r


class Quader:
    """Die Höhen des Materials über (x, y) – anfangs der ganze Quader (das Rohteil als Kasten
    im Job: x_von … x_bis, y_von … y_bis, z_von … z_bis)."""

    def __init__(self, x_von, x_bis, y_von, y_bis, z_von, z_bis, schritt=SCHRITT_XY):
        self.x = _raster(float(x_von), float(x_bis), schritt)
        self.y = _raster(float(y_von), float(y_bis), schritt)
        self.z_von, self.z_bis = float(z_von), float(z_bis)
        self.h = np.full((len(self.x), len(self.y)), self.z_bis)
        self._schritt = float(schritt)
        # Die Höhen am Anfang, wenn das Rohteil kein Kasten ist (die Stange von vorn,
        # fuer_quader): zuruecksetzen() kehrt zu ihnen zurück; None: überall z_bis.
        self.anfang = None

    def zuruecksetzen(self):
        if self.anfang is not None:
            self.h[...] = self.anfang
        else:
            self.h.fill(self.z_bis)

    def gitter(self):
        """(x_von, x_bis, y_von, y_bis, z_von, z_bis, Schritt) – Quader(*gitter()) hat dasselbe
        Raster (für die Nebenrechner, stueck_quader)."""
        return (
            float(self.x[0]), float(self.x[-1]), float(self.y[0]), float(self.y[-1]),
            self.z_von, self.z_bis, self._schritt,
        )  # fmt: skip

    def fahre(self, von, nach, fraeser):
        """Der Fräser fährt von `von` nach `nach` – je (x, y, z) der Spitze im Job – und nimmt
        weg, was er dabei trifft (den Anfang nicht: der kam mit dem Stück davor). `fraeser`:
        seine Form (fraeserform.Form) oder der Radius eines Schaftfräsers."""
        self.fahre_stuecke([von], [nach], fraeser)

    def fahre_stuecke(self, von, nach, fraeser):
        """Wie fahre(), für viele Stücke auf einmal: `von` und `nach` je (n, 3). Blockweise
        wie Stange.fahre_stuecke – weg ist, was irgendein Teilschritt trifft."""
        for _ in self.fahre_stuecke_schritte(von, nach, fraeser, TEILSCHRITTE_JE_BLOCK):
            uhren.atmen()  # im Hauptprozess: das Fenster zeichnet neu

    def fahre_stuecke_schritte(
        self, von, nach, fraeser, je_block=TEILSCHRITTE_IM_TAKT, verteilt=True
    ):
        """fahre_stuecke() als Generator: nach je `je_block` Teilschritten ein `yield` – für
        einen Lauf aus der Ereignisschleife (materialstand.fuer_schritte: im Assistenten
        „Bearbeitung“ stand das Fenster dafür 0,85 s am Stück, P-2026-10-11-54). Das Minimum je
        Zelle hängt nicht von der Reihenfolge ab – dasselbe Ergebnis; mit `verteilt` ab
        VERTEILT_AB_TEILSCHRITTE in Streifen auf den Nebenrechnern (_streifen_fahren)."""
        von = np.asarray(von, dtype=float).reshape(-1, 3)
        nach = np.asarray(nach, dtype=float).reshape(-1, 3)
        if not len(von):
            return
        weg = np.linalg.norm(nach - von, axis=1)
        anzahl = np.maximum(1, np.ceil(weg / TEILSCHRITT)).astype(np.int64)
        summe = np.cumsum(anzahl)
        if summe[-1] >= self._kern_ab() and self._im_kern_fahren(von, nach, fraeser):
            yield
            return
        if (
            verteilt
            and summe[-1] >= VERTEILT_AB_TEILSCHRITTE
            and (yield from self._streifen_fahren(von, nach, fraeser))
        ):
            return
        start = 0
        while start < len(von):
            ziel = summe[start] - anzahl[start] + je_block
            ende = max(int(np.searchsorted(summe, ziel, "right")), start + 1)
            stueck = np.repeat(np.arange(start, ende), anzahl[start:ende])
            vorher = np.repeat(
                np.cumsum(anzahl[start:ende]) - anzahl[start:ende], anzahl[start:ende]
            )
            t = ((np.arange(len(stueck)) - vorher + 1) / anzahl[stueck])[:, None]
            punkte = von[stueck] + t * (nach[stueck] - von[stueck])
            self.schnitte(punkte[:, 0], punkte[:, 1], punkte[:, 2], fraeser)
            start = ende
            yield

    def _kern_ab(self):
        """Ab so vielen Teilschritten fährt der Rechenkern diesen Quader ab: an einem kleinen Feld
        schon bei wenigen (KERN_ZELLEN_JE_TEILSCHRITT), spätestens ab KERN_AB_TEILSCHRITTE."""
        je_feld = max(KERN_AB_TEILSCHRITTE_MINDESTENS, self.h.size // KERN_ZELLEN_JE_TEILSCHRITT)
        return min(KERN_AB_TEILSCHRITTE, je_feld)

    def _im_kern_fahren(self, von, nach, fraeser):
        """fahre_stuecke() im Rechenkern (kern.abtragen: ein Prozess, alle Kerne, dieselben
        Teilschritte und Zellen) – True, wenn es so ging; die Höhen stehen dann im Quader."""
        from . import kern

        if not kern.an():
            return False
        neu = kern.abtragen(self.x, self.y, self._schritt, self.h, von, nach, fraeser, TEILSCHRITT)
        if neu is None:
            return False
        self.h[...] = neu
        return True

    def _streifen(self, von, bis):
        """Die Zellen x[von:bis] als eigener Quader (die Höhen kopiert)."""
        neu = object.__new__(Quader)
        neu.__dict__ = self.__dict__.copy()
        neu.x = self.x[von:bis].copy()
        neu.h = self.h[von:bis].copy()
        return neu

    def _streifen_fahren(self, von, nach, fraeser):
        """fahre_stuecke() in Streifen längs x auf den Nebenrechnern – je Streifen nur die
        Stücke, deren Fräser ihn erreicht; das Minimum je Zelle ist dasselbe. Generator: True,
        wenn es so ging (die Höhen stehen dann im Quader), False ohne Nebenrechner. Am Geist in
        der 8-Eck-Stange fuhr das Fenster die Bahnen der Aufspannungen davor allein ab, während
        die Nebenrechner warteten (2026-10-12)."""
        try:
            from . import nebenrechner as nr
        except ImportError:
            return False
        try:
            pool = nr.pool()
            if not pool.verfuegbar() or pool.anzahl < 2 or len(self.x) < 16:
                return False
            form = fraeser if isinstance(fraeser, ff.Form) else None
            reichweite = (form.radius if form is not None else float(fraeser)) + 2 * self._schritt
            unten = np.minimum(von[:, 0], nach[:, 0]) - reichweite
            oben = np.maximum(von[:, 0], nach[:, 0]) + reichweite
            bereiche = nr.stuecke(len(self.x), pool.anzahl, je_arbeiter=2, mindestens=8)
            auftraege = []
            for a, b in bereiche:
                nah = (oben >= self.x[a]) & (unten <= self.x[b - 1])
                auftraege.append(
                    pool.auftrag(
                        "restmaterial", "streifen_fahren", self._streifen(a, b), von[nah],
                        nach[nah], fraeser,
                    )  # fmt: skip
                    if nah.any()
                    else None
                )
            offen = [a for a in auftraege if a is not None]
            ergebnisse = pool.warten(offen, zwischendurch=nr.ereignisse_ohne_eingaben)
        except nr.Fehler:
            return False
        yield
        hoehen = iter(ergebnisse)
        for (a, b), auftrag in zip(bereiche, auftraege, strict=True):
            if auftrag is not None:
                self.h[a:b] = next(hoehen)
        return True

    def schnitt(self, x_t, y_t, z_t, fraeser):
        """Nimmt weg, was der Fräser mit der Spitze bei (x_t, y_t, z_t) trifft."""
        self.schnitte([x_t], [y_t], [z_t], fraeser)

    def schnitte(self, x_t, y_t, z_t, fraeser):
        """Wie schnitt(), an vielen Stellen auf einmal (Folgen gleicher Länge): In der Zelle
        im Abstand ℓ von der Werkzeugachse bleibt höchstens z_t + z(ℓ) stehen – die Stirn des
        Fräsers (fraeserform), beim Schaftfräser z = 0."""
        x_t = np.asarray(x_t, dtype=float).ravel()
        y_t = np.asarray(y_t, dtype=float).ravel()
        z_t = np.asarray(z_t, dtype=float).ravel()
        if not len(x_t):
            return
        form = fraeser if isinstance(fraeser, ff.Form) else None
        radius = form.radius if form is not None else float(fraeser)
        if radius <= 0:
            return
        m = int(math.ceil(radius / self._schritt + 1e-9))
        breite = 2 * m + 1
        je_block = max(1, ZELLEN_JE_BLOCK // (breite * breite))
        versatz = np.arange(-m, m + 1)
        n_x, n_y = self.h.shape
        for start in range(0, len(x_t), je_block):
            xs, ys, zs = (v[start : start + je_block] for v in (x_t, y_t, z_t))
            ii = np.rint((xs - self.x[0]) / self._schritt).astype(np.int64)[:, None] + versatz
            jj = np.rint((ys - self.y[0]) / self._schritt).astype(np.int64)[:, None] + versatz
            drin_i = (ii >= 0) & (ii < n_x)
            drin_j = (jj >= 0) & (jj < n_y)
            ii = np.clip(ii, 0, n_x - 1)
            jj = np.clip(jj, 0, n_y - 1)
            dx = self.x[ii] - xs[:, None]  # (K, w)
            dy = self.y[jj] - ys[:, None]
            l2 = dx[:, :, None] ** 2 + dy[:, None, :] ** 2  # (K, w, w)
            if form is None or form.eben:
                tiefe = np.where(l2 <= radius * radius + 1e-9, zs[:, None, None], np.inf)
            else:
                z, _steigung = _hoehe(form, np.sqrt(l2))
                tiefe = zs[:, None, None] + z
            zellen_i = np.broadcast_to(ii[:, :, None], l2.shape)
            zellen_j = np.broadcast_to(jj[:, None, :], l2.shape)
            drin = drin_i[:, :, None] & drin_j[:, None, :] & np.isfinite(tiefe)
            drin &= tiefe < self.h[zellen_i, zellen_j]
            if drin.any():
                np.minimum.at(self.h, (zellen_i[drin], zellen_j[drin]), tiefe[drin])


def streifen_fahren(streifen, von, nach, fraeser):
    """Auf einem Nebenrechner: Quader.fahre_stuecke() an einem Streifen – seine Höhen."""
    for _ in streifen.fahre_stuecke_schritte(
        von, nach, fraeser, TEILSCHRITTE_JE_BLOCK, verteilt=False
    ):
        pass
    return streifen.h


def teilhoehen(netz, quader):
    """Die Oberseite des fertigen Teils im Raster des Quaders – −inf, wo es keins gibt
    (hoehenfeld.hoehen: das höchste Dreieck über der Zelle). Ein Knoten genau auf einer Kante
    zählt nicht (`innen`): Auf der Linie einer Wand gehört er zur Oberseite wie zum Boden – die
    Kontur führt den Fräser genau bis an die Wand, und der Vergleich meldete dort 15 mm „ins
    Teil“ (W-006 S3e). Seine Nachbarn bekommen damit die Schwelle der Außenkante (_spruenge).

    Ein Knoten auf einer inneren Kante der Vernetzung – zwei Dreiecke derselben Fläche – fiele
    mit `innen` durch die Fläche auf die nächste darunter: Er bekommt die Höhe, die ringsum dicht
    neben ihm überall gleich ist. Am Absatz des Prüfstands lag im Netz des Wochen-Builds ein
    Knoten der oberen Fläche (z 25) so und zählte als Boden (z 0) – die Zelle 1,5 mm daneben galt
    damit nicht mehr als „neben der Wand“ und meldete den Saum, den das Aufmaß dort lässt, als 6
    mm Rest (P-2026-10-10-43; wie teilhoehen_kanten, P-2026-10-01-27)."""
    from . import hoehenfeld as hf

    teil = hf.hoehen(netz, quader.x, quader.y, innen=True)
    nah = 2.0 * max(float(getattr(netz, "toleranz", hf.TOLERANZ)), 0.005)
    ringsum = [
        hf.hoehen(netz, quader.x + dx, quader.y + dy)
        for dx, dy in ((nah, 0.0), (-nah, 0.0), (0.0, nah), (0.0, -nah))
    ]
    hoechste = np.maximum.reduce(ringsum)
    tiefste = np.minimum.reduce(ringsum)
    durchgefallen = np.isfinite(tiefste) & (hoechste - tiefste < 1e-6) & ~(teil > tiefste - 1e-6)
    return np.where(durchgefallen, tiefste, teil)


def teilhoehen_kanten(netz, quader):
    """(teil, erlaubt) für den Vergleich im Quader: die Oberseite des Teils je Zelle – dicht an
    einer Kante (näher als zweimal die Toleranz des Netzes) die höchste Fläche dort – und je
    Zelle, wie tief es dort ins Teil darf, ohne blau zu werden: 0, nur dicht an einer Kante bis
    auf die tiefste Fläche dort (eine Wand: bis auf ihren Boden; der Rand des Teils: beliebig).
    Das Netz ist ein Vieleck in der runden Wand – der Fräser, der genau bis an den Kreis fährt,
    nimmt eine Zelle auf dem Kreis weg, die nach dem Netz noch zur Oberseite gehört: auf Manuels
    Platte „20 mm im Teil“ am Rand der Tasche. Und umgekehrt (B-008, Manuels Testteil): Eine
    Zelle, deren Mitte um ein Haar neben der Wand liegt (0,007 mm), erreicht der Fräser, der
    genau an der Wand entlangfährt, gerade nicht – „12 mm stehen geblieben“ auf einer einzigen
    Zelle. So dicht an der Kante gilt deshalb beides: stehen darf es bis zur höheren Fläche, weg
    sein bis zur tieferen. Mit `innen` allein fiel dagegen eine Zelle auf einer inneren Kante
    der Vernetzung – zwei Dreiecke derselben Fläche – durch die Fläche auf die nächste darunter
    (dort die Unterseite: „bis 51 mm stehen geblieben“ mitten auf der Oberseite;
    P-2026-10-01-27)."""
    from . import hoehenfeld as hf

    alle = hf.hoehen(netz, quader.x, quader.y)
    nah = 2.0 * max(float(getattr(netz, "toleranz", hf.TOLERANZ)), 0.005)
    tiefste = alle.copy()
    hoechste = alle.copy()
    for dx, dy in ((nah, 0.0), (-nah, 0.0), (0.0, nah), (0.0, -nah)):
        daneben = hf.hoehen(netz, quader.x + dx, quader.y + dy)
        tiefste = np.minimum(tiefste, daneben)
        hoechste = np.maximum(hoechste, daneben)
    # Neben dem Teil bleibt „kein Teil“ – was dort vom Rohteil steht, ist kein Rest.
    teil = np.where(np.isfinite(alle), hoechste, alle)
    kante = np.isfinite(teil) & (tiefste < teil - 1e-6)
    erlaubt = np.zeros(alle.shape)
    erlaubt[kante] = teil[kante] - tiefste[kante]
    return teil, erlaubt


def vergleiche_quader(quader, teil, aufmass, nur=None, erlaubt=None, vorbehalt=None):
    """Das Restmaterial im Quader gegen das fertige Teil (`teil`: teilhoehen()), je Zelle
    eingefärbt – wie vergleiche(), von oben: der Rest ist h − Teil. `nur`: (n_x, n_y) die
    Zellen der gewählten Flächen; `erlaubt`: (n_x, n_y) mm, so tief darf es je Zelle ins
    Teil, ohne blau zu werden; `vorbehalt`: (n_x, n_y) mm, so viel Rest je Zelle zählt nicht
    (der vorsichtig gerechnete Anfang einer umgespannten Aufspannung)."""
    da = np.isfinite(teil)
    tief = np.where(da, quader.h - teil, np.nan)
    if nur is not None:
        da = da & nur
    rest = np.where(da, quader.h - teil, np.nan)
    if vorbehalt is not None:
        with np.errstate(invalid="ignore"):
            rest = np.where(rest > 0.0, np.maximum(rest - vorbehalt, 0.0), rest)
    farbe = np.full(quader.h.shape, OHNE_TEIL, dtype=np.int8)
    farbe[da & (rest <= aufmass + GRUEN_BIS)] = GRUEN
    farbe[da & (rest > aufmass + GRUEN_BIS)] = GELB
    farbe[da & (rest >= aufmass + ROT_AB)] = ROT
    schwelle = BLAU_AB + 0.5 * _spruenge(teil, rundum=False)
    if erlaubt is not None:
        schwelle = schwelle + erlaubt
    with np.errstate(invalid="ignore"):
        blau = tief < -schwelle
        farbe[blau] = BLAU
        tief = np.where(blau, tief, np.maximum(tief, -BLAU_AB))
    kleinster = float(np.nanmin(tief)) if np.isfinite(tief).any() else 0.0
    groesster = float(np.nanmax(rest)) if da.any() else 0.0
    return Vergleich(
        rest,
        farbe,
        kleinster,
        groesster,
        nur is not None,
        nichts_verglichen=not da.any(),
        tief_verglichen=bool(np.isfinite(tief).any()),
    )


class QuaderAbtrag:
    """Das Rohteil eines Jobs im Quader beim Abfahren (abfahren.Abfahrt): was bis zu einer
    Station weg ist. fuer_quader() baut es – für Jobs mit einem Kasten als Rohteil, deren
    Werkzeuge senkrecht von oben kommen."""

    def __init__(
        self,
        quader,
        punkte,
        operation,
        gueltig,
        fraeser,
        aufmass,
        formen,
        flaechen=None,
        fasen=None,
        ringe=None,
    ):
        self.quader = quader
        self.punkte = np.asarray(punkte, dtype=float).reshape(-1, 3)  # je Station die Spitze
        # {Station: Punkt} – für die Prüfung der Wege zwischen zwei Operationen (kollision setzt es).
        self.anfaenge = {}
        self.operation, self.gueltig = operation, gueltig
        self.fraeser = fraeser  # je Operation (Nummer in der Abfahrt) Form oder Radius
        self.aufmass = aufmass
        self._formen = formen
        self._teil = None  # teilhoehen_kanten(), einmal gerechnet
        self._erlaubt = None
        # Die Nummern der gewählten Flächen – None: alle; dazu ihre Zellen, einmal gerechnet.
        self.flaechen = flaechen
        self._nur = None
        # „Entgraten“: je Operation (Nummer), wie tief ihre Fase unter die Kante geht – so tief
        # darf es in den Zellen, die sie trifft, ins Teil gehen, ohne blau zu werden (wie
        # „Rundum entgraten“ bei der Stange).
        self.fasen = dict(fasen or {})
        self._fasen_erlaubt = np.zeros(quader.h.shape)
        # „Gewinde fräsen“: je Operation (Nummer) die Kreise [(x, y, r)] um die Bohrungen, bis zu
        # denen die Spitze des Zahns reicht – dort darf sie ins Teil (das Gewinde steht nicht im
        # Modell), daneben nicht.
        self.ringe = {k: list(v) for k, v in (ringe or {}).items() if v}
        self._ring_zellen = {}
        self.bis = 0  # abgetragen bis vor diese Station

    def letzte(self):
        """Der Index der letzten Station."""
        return len(self.punkte) - 1

    def bis_station(self, index):
        """Trägt ab bis einschließlich Station `index`; zurück rechnet es von vorn."""
        for _ in self.bis_station_schritte(index):
            pass

    def bis_station_schritte(self, index, je=STATIONEN_JE_SCHRITT):
        """bis_station() als Generator – wie Abtrag.bis_station_schritte. (Die Nebenrechner
        rechnen dabei schon mit: fahre_stuecke in Streifen, ab VERTEILT_AB_TEILSCHRITTE.)"""
        index = min(index, len(self.punkte) - 1)
        if index + 1 < self.bis:
            self.quader.zuruecksetzen()
            self._fasen_erlaubt.fill(0.0)
            self.bis = 0
        start = max(self.bis, 1)
        while start <= index:
            ende = min(index + 1, start + je)
            k = np.arange(start, ende)
            fahren = (
                self.gueltig[k - 1] & self.gueltig[k] & (self.operation[k - 1] == self.operation[k])
            )
            k = k[fahren]
            for nummer, fraeser in self.fraeser.items():
                stuecke = k[self.operation[k] == nummer]
                if not len(stuecke):
                    continue
                merken = nummer in self.fasen or nummer in self.ringe
                vorher = self.quader.h.copy() if merken else None
                self.quader.fahre_stuecke(self.punkte[stuecke - 1], self.punkte[stuecke], fraeser)
                if vorher is not None:
                    getroffen = self.quader.h < vorher - 1e-9
                    if nummer in self.fasen:
                        np.maximum(
                            self._fasen_erlaubt,
                            np.where(getroffen, self.fasen[nummer], 0.0),
                            out=self._fasen_erlaubt,
                        )
                    if nummer in self.ringe:
                        self._fasen_erlaubt[getroffen & self._in_ringen(nummer)] = np.inf
            self.bis = max(self.bis, ende)
            start = ende
            yield
        self.bis = max(self.bis, index + 1)

    @staticmethod
    def anfaenge_als_bahn(anfaenge):
        """abfahren.Abfahrt.anfaenge() in den Koordinaten der Bahn: im Job, wie `punkte`."""
        return dict(anfaenge)

    def eilgaenge_ins_material(self, eilgang, schwelle=EILGANG_SCHWELLE):
        """[(Station, Tiefe in mm)] – die Eilgänge, die Material wegnähmen, das dort noch steht
        (_eilgaenge_im_material)."""
        return _eilgaenge_im_material(
            self.quader, "h", self.punkte, self.operation, self.gueltig, self.fraeser, eilgang,
            schwelle, self.anfaenge,
        )  # fmt: skip

    def _in_ringen(self, nummer):
        """Die Zellen in den Kreisen der Operation `nummer` (ringe) – einmal gerechnet."""
        zellen = self._ring_zellen.get(nummer)
        if zellen is None:
            zellen = np.zeros(self.quader.h.shape, dtype=bool)
            x, y = self.quader.x[:, None], self.quader.y[None, :]
            for mx, my, r in self.ringe[nummer]:
                zellen |= (x - mx) ** 2 + (y - my) ** 2 <= (r + RING_SPIEL) ** 2
            self._ring_zellen[nummer] = zellen
        return zellen

    def vergleich(self):
        """Das Restmaterial gegen das fertige Teil (Vergleich) – die Oberseite des Teils und,
        mit gewählten Flächen, deren Zellen rechnet es beim ersten Mal."""
        if self._teil is None:
            import Part

            from . import hoehenfeld as hf
            from . import vierachs_flaechen as vf

            form = self._formen[0] if len(self._formen) == 1 else Part.makeCompound(self._formen)
            fnetz = vf.vernetze(form)
            self._teil, self._erlaubt = teilhoehen_kanten(fnetz.netz, self.quader)
            if self.flaechen:
                drin = np.isin(fnetz.flaeche, sorted(self.flaechen))
                nur = vh.Netz(fnetz.netz.punkte, fnetz.netz.dreiecke[drin], fnetz.netz.toleranz)
                self._nur = np.isfinite(hf.hoehen(nur, self.quader.x, self.quader.y, innen=True))
        erlaubt = self._erlaubt
        if self.fasen or self.ringe:
            erlaubt = np.maximum(erlaubt, self._fasen_erlaubt)
        vorbehalt = None
        anfang = getattr(self.quader, "anfang_umgespannt", None)
        if anfang is not None and anfang.shape == self.quader.h.shape:
            # Umgespannt: Wo diese Aufspannung nichts genommen hat, steht der Stand nach den
            # Aufspannungen davor – um bis zu ANFANG_VORBEHALT zu hoch gerechnet (eine Stufe
            # EBENE_SCHRITT Reserve, die Nachbarzelle, das Raster zwischen den Lagen). Das ist
            # kein Rest: An der umgespannten Platte war sonst die ganze in Aufspannung 1 fertige
            # Außenwand gelb bis orange („0,00 … 0,50 mm“, 1589 Zellen gelb), und der echte
            # Bund unten fiel darin nicht auf (Alltagsteile Runde 2, 2026-11-28).
            with np.errstate(invalid="ignore"):
                unberuehrt = self.quader.h >= anfang - 1e-6
            vorbehalt = np.where(unberuehrt, ANFANG_VORBEHALT, 0.0)
        return vergleiche_quader(
            self.quader, self._teil, self.aufmass, self._nur, erlaubt=erlaubt, vorbehalt=vorbehalt
        )


def _werkzeug_von_oben(abfahrt, nummer, letzte=False):
    """Kommt das Werkzeug der Operation `nummer` am Werkstück senkrecht von oben – die Spitze
    unten, der Halter in +z des Jobs? Gelesen an der ersten erreichbaren Station (mit `letzte`
    an der letzten): Wäre das Werkzeug 1 mm länger, rückte die Spitze um 1 mm vom Halter weg –
    von oben nach −z."""
    from . import reichweite as rw
    from .kinematik import Kinematik

    op = abfahrt.operationen[nummer]
    reihe = range(len(abfahrt.stationen))
    index = next(
        (
            i
            for i in (reversed(reihe) if letzte else reihe)
            if abfahrt.stationen[i].operation == nummer
            and abfahrt.stationen[i].stellungen is not None
        ),
        None,
    )
    if index is None:
        return False
    stellungen = abfahrt.stellungen_an(index)
    laenger = Kinematik(
        abfahrt.pruefung, op.aufnahme, rw.Einspannung(op.laenge + 1.0, op.lage), abfahrt.nullpunkt
    )
    spitze = np.array(abfahrt.kinematik(nummer).am_werkstueck(stellungen))
    richtung = np.array(laenger.am_werkstueck(stellungen)) - spitze
    return richtung[2] < -1.0 + 1e-6


def _anfang_umgespannt(job, quader):
    """Die Höhen am Anfang (je Zelle des Quaders) für einen umgespannten Job
    (schwenken.ist_umspannen): was die Aufspannungen davor übrig ließen – der Materialstand vor
    seiner ersten Operation, in seiner Lage. None für jeden anderen Job. Bis 0.398.0 begann das
    Prüfen jeder Aufspannung beim vollen Block: Am Winkel stand nach der zweiten „0,00 … 49,00 mm
    rot“, obwohl die erste das Material schon geräumt hatte (Alltagsteile Runde 2, 2026-11-28)."""
    from . import schwenken as sw

    if not sw.ist_umspannen(job):
        return None
    try:
        from . import materialstand as mst

        ops = mst.operationen_vor(job)
        stand = mst.fuer(job, vor=ops[0]) if ops else None
    except Exception:  # noqa: BLE001 – ohne Stand wie bisher: der volle Block
        return None
    if stand is None:
        return None
    q = stand.quader
    if len(q.x) < 2 or len(q.y) < 2:
        return None
    i = np.clip(np.rint((quader.x - q.x[0]) / (q.x[1] - q.x[0])).astype(int), 0, len(q.x) - 1)
    j = np.clip(np.rint((quader.y - q.y[0]) / (q.y[1] - q.y[0])).astype(int), 0, len(q.y) - 1)
    h = q.h[np.ix_(i, j)]
    aussen = (
        (quader.x[:, None] < q.x[0] - 1e-6)
        | (quader.x[:, None] > q.x[-1] + 1e-6)
        | (quader.y[None, :] < q.y[0] - 1e-6)
        | (quader.y[None, :] > q.y[-1] + 1e-6)
    )
    h = np.where(aussen | ~np.isfinite(h), quader.z_von, h)
    return np.clip(h, quader.z_von, quader.z_bis)


def fuer_quader(abfahrt, job, am_werkstueck):
    """Der Abtrag im Quader für diesen Job – oder None, wenn das Rohteil kein Kasten ist (aus
    dem Modell oder mit Maßen), eine Rundachse fährt, oder ein Werkzeug nicht senkrecht von
    oben kommt. Jede Operation mit Werkzeug trägt mit dessen Form ab; verglichen wird mit dem
    Aufmaß der letzten, die eins hat, und – haben alle Operationen gewählte Flächen – nur
    auf ihnen."""
    rohteil = getattr(job, "Stock", None)
    form = getattr(rohteil, "Shape", None)
    if form is None or form.isNull():
        return None
    # Die Stange an der Drehmaschine, von vorn gefräst (W-025): ihre Achse längs z des Jobs, die
    # Werkzeuge axial – wie von oben in einen Kasten, nur ist außerhalb des Kreises nichts
    # (Manuel, 2026-10-18, am Messspitzenhalter: „kein abtrag vom rohteil“ – fuer_rundum kennt
    # nur die Rundum-Operationen, bis 0.274.1 blieb die Stange beim Abfahren unberührt). C darf
    # dabei drehen: um die Achse des Werkzeugs, es bleibt von oben.
    stange = hasattr(rohteil, "Radius") and hasattr(rohteil, "Height")
    if stange:
        import FreeCAD

        achse = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
        if abs(abs(achse.z) - 1.0) > 1e-6:
            return None
    elif not (hasattr(rohteil, "ExtZpos") or hasattr(rohteil, "Length")):
        return None
    if not abfahrt.stationen or not abfahrt.operationen:
        return None
    if not stange and any(any(s.rund.values()) for s in abfahrt.stationen):
        return None
    fraeser = {}
    for k, op in enumerate(abfahrt.operationen):
        if op.tc is None or getattr(op.tc, "Tool", None) is None:
            continue
        if _ist_ringnut(job, op.name):
            # Die Ringnut liegt unter dem Rand: Im Quader von oben trüge ihre Scheibe den Rand
            # darüber ab und hieße „im Teil“. Sie trägt hier nichts ab; ob Scheibe, Hals und Schaft
            # frei sind, prüft ringnut_bahn.pruefen im Schnitt r–z, räumlich die Kollision.
            continue
        if not any(s.operation == k and s.stellungen is not None for s in abfahrt.stationen):
            # Fährt nichts ab – ein Messstopp hebt nur Z – und trägt nichts ab. Bis 0.126.0 hieß
            # das „nicht von oben“: Mit einem Messstopp im Job blieb das Rohteil stehen.
            continue
        if not _werkzeug_von_oben(abfahrt, k) or (
            stange and not _werkzeug_von_oben(abfahrt, k, letzte=True)
        ):
            return None
        fraeser[k] = _fraeser(op.tc)
    if not fraeser:
        return None
    ops = {o.Label: o for o in operationen_von(job)}
    operation = np.array([s.operation for s in abfahrt.stationen])
    gueltig = np.array(
        [s.stellungen is not None and s.operation in fraeser for s in abfahrt.stationen]
    )
    aufmass = next(
        (
            float(ops[abfahrt.operationen[k].name].Aufmass)
            for k in sorted(fraeser, reverse=True)
            if hasattr(ops.get(abfahrt.operationen[k].name), "Aufmass")
        ),
        0.0,
    )
    from . import vierachs_flaechen as vf
    from .vierachs_operation import flaechen as flaechen_von

    formen = [
        o.Shape
        for o in getattr(job.Model, "Group", [])
        if getattr(o, "Shape", None) is not None and not o.Shape.isNull()
    ]
    if not formen:
        return None
    # Verglichen wird auf den gewählten ebenen Flächen nach oben – hat eine Operation nur
    # Wände (Kontur), zählt sie wie eine ohne Wahl: dann überall.
    gewaehlt = [
        (
            _ebene_namen(formen[0], flaechen_von(ops[abfahrt.operationen[k].name]))
            if abfahrt.operationen[k].name in ops
            else ()
        )
        for k in sorted(fraeser)
    ]
    flaechen = set().union(*(vf.nummern(g) for g in gewaehlt)) if all(gewaehlt) else None
    box = form.BoundBox
    quader = Quader(box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax)
    if stange:
        # Je Zelle die Oberkante der Stange (aus ihrem Netz, am Rand lieber Material als keins –
        # nicht eingezogen wie im Materialstand: Dort fehlte dem Vergleich der Saum am Mantel,
        # „bis 52 mm im Teil“); außerhalb des Kreises ihre Unterkante – dort steht nichts.
        from . import hoehenfeld as hf
        from . import vierachs_flaechen as vf

        netz = vf.vernetze(form, hf.VORSCHAU_TOLERANZ).netz
        oben = hf.hoehen(netz, quader.x, quader.y)
        quader.anfang = np.where(np.isfinite(oben), oben, quader.z_von)
        quader.zuruecksetzen()
    anfang = _anfang_umgespannt(job, quader)
    if anfang is not None:
        quader.anfang = anfang if quader.anfang is None else np.minimum(quader.anfang, anfang)
        quader.zuruecksetzen()
        quader.anfang_umgespannt = quader.anfang.copy()
    from . import entgraten3d as e3op
    from .entgraten import eindringtiefe, ist_entgraten
    from .gewindefraesen import ist_gewindefraesen
    from .gewindefraesen import ringe as gewinde_ringe

    fasen = {}
    ringe = {}
    for k in fraeser:
        op = ops.get(abfahrt.operationen[k].name)
        if op is not None and ist_entgraten(op):
            fasen[k] = eindringtiefe(op) + FASE_SPIEL
        elif op is not None and e3op.ist_entgraten3d(op):
            fasen[k] = e3op.eindringtiefe(op) + FASE_SPIEL
        elif op is not None and _zentrier_fase(op) > 0:
            fasen[k] = _zentrier_fase(op) + FASE_SPIEL
        elif op is not None and ist_gewindefraesen(op):
            ringe[k] = gewinde_ringe(op, job)
    return QuaderAbtrag(
        quader, am_werkstueck, operation, gueltig, fraeser, aufmass, formen, flaechen, fasen, ringe
    )


def _ist_ringnut(job, name):
    """Ist die Operation `name` des Jobs eine „Ringnut fräsen“ (ringnut) – oder fräst sie sonst
    unter dem Rand (das Fertigfräsen der schrägen Bohrung, schraege_bohrung)?"""
    from .ringnut import ist_ringnut
    from .schraege_bohrung import ist_unter_dem_rand

    ops = operationen_von(job)
    return any(o.Label == name and (ist_ringnut(o) or ist_unter_dem_rand(o)) for o in ops)


def _ebene_namen(form, namen):
    """Die Namen aus `namen` („Face3“ …), die ebene Flächen nach oben sind."""
    from . import hoehenfeld as hf

    return tuple(e.name for e in hf.ebenen_oben(form, list(namen))) if namen else ()


# --- Darstellung (ohne Coin: Felder, die gui_abfahren in die Ansicht gibt) ---------------

SCHWERE = {OHNE_TEIL: 0, GRUEN: 1, GELB: 2, ROT: 3, BLAU: 4}  # was in einem Block zählt


def darstellung(stange, zeilen=2, spalten=2):
    """(Punkte, Anzahl längs, Anzahl rundum) fürs Bild: die Oberfläche der Stange im Job, je
    `zeilen` × `spalten` Zellen ein Punkt – der tiefste Radius darin; rundum geschlossen
    (der erste Winkel noch einmal am Ende)."""
    r = _bloecke(stange.r, zeilen, spalten, np.min)
    a = stange.a[: r.shape[0] * zeilen : zeilen]
    phi = stange.phi[: r.shape[1] * spalten : spalten]
    phi = np.append(phi, phi[0] + 2 * math.pi)
    r = np.concatenate([r, r[:, :1]], axis=1)
    return a, phi, r


def farben(vergleich, zeilen=2, spalten=2):
    """Die Farbe je Punkt von darstellung(): die schwerste im Block (Blau vor Rot …)."""
    schwere = np.vectorize(SCHWERE.get)(vergleich.farbe)
    block = _bloecke(schwere, zeilen, spalten, np.max)
    zurueck = {v: k for k, v in SCHWERE.items()}
    farbe = np.vectorize(zurueck.get)(block)
    return np.concatenate([farbe, farbe[:, :1]], axis=1)


def _bloecke(werte, zeilen, spalten, wie):
    n_a = werte.shape[0] // zeilen
    n_phi = werte.shape[1] // spalten
    beschnitten = werte[: n_a * zeilen, : n_phi * spalten]
    return wie(beschnitten.reshape(n_a, zeilen, n_phi, spalten), axis=(1, 3))


def darstellung_quader(quader, zeilen=1, spalten=1):
    """(x, y, h) fürs Bild: die Oberseite des Quaders im Job, je `zeilen` × `spalten` Zellen
    ein Punkt – die tiefste Höhe darin."""
    h = _bloecke(quader.h, zeilen, spalten, np.min)
    x = quader.x[: h.shape[0] * zeilen : zeilen]
    y = quader.y[: h.shape[1] * spalten : spalten]
    return x, y, h


def farben_quader(vergleich, zeilen=1, spalten=1):
    """Die Farbe je Punkt von darstellung_quader(): die schwerste im Block."""
    schwere = np.vectorize(SCHWERE.get)(vergleich.farbe)
    block = _bloecke(schwere, zeilen, spalten, np.max)
    zurueck = {v: k for k, v in SCHWERE.items()}
    return np.vectorize(zurueck.get)(block)
