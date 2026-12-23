# SPDX-License-Identifier: LGPL-2.1-or-later
"""Den vorhandenen Rohteil-/Sollteil-Vergleich auch für geprüfte Simultankugeln nutzen.

Die Darstellung bleibt ein Höhenquader. Unterstützt ist derselbe von oben
erreichbare Fall wie beim Simultanvergleich, mit senkrechter Vorbearbeitung.
Die Kugelmitte folgt jedoch der tatsächlichen Maschinenkinematik. Das Bild
ersetzt weder die feinere Qualitätsprüfung noch die Kollisionsprüfung.
"""

import numpy as np

from . import kern
from . import restmaterial as rm
from . import simultan_abtrag as sa
from .job_operationen import operationen_von

# Ab so vielen Strecken hintereinander mit demselben Werkzeug rechnet der Rechenkern
# (Rechnung 16, wie simultan_abtrag._volumina_im_kern). Gemessen 2026-12-11: Das Feld geht jedes
# Mal hin und zurück – bei 14 641 Zellen liegt der Schnittpunkt bei 10 Strecken, bei 90 601 bei
# 25 (15 Strecken: Kern 0,84 statt 0,54 ms). 16 lag also auf dem Schnittpunkt; mit Abstand: 48.
KERN_AB_STRECKEN = 48


class SimultanRestbild(rm.QuaderAbtrag):
    """Ein Abtrag für den vorhandenen Abspieler, einschließlich Rückwärtsfahren."""

    vorschau_simultan = True

    def bis_station(self, index):
        """Die kontinuierlichen Kugel-/Schaftstrecken bis zur gewünschten Station abtragen."""
        index = min(max(0, index), self.letzte())
        if index + 1 < self.bis:
            self.quader.zuruecksetzen()
            self.bis = 0
        mit_kern = kern.bereit()
        q = self.quader
        k = max(1, self.bis)
        while k <= index:
            if not (
                self.gueltig[k - 1]
                and self.gueltig[k]
                and self.operation[k - 1] == self.operation[k]
            ):
                k += 1
                continue
            # Die Kette gültiger Strecken derselben Operation ab hier – im Kern auf einmal.
            nummer = int(self.operation[k])
            ende = k
            while (
                ende + 1 <= index
                and self.gueltig[ende + 1]
                and int(self.operation[ende + 1]) == nummer
            ):
                ende += 1
            form = self.fraeser[nummer]
            ergebnis = None
            if mit_kern and ende - k + 1 >= KERN_AB_STRECKEN:
                ergebnis = kern.strecken_abtragen(
                    q.x, q.y, q.h, q.z_von, q._schritt, self.punkte[k - 1 : ende + 1],
                    form.radius, form.nur_kugel,
                )  # fmt: skip
            if ergebnis is not None:
                q.h[...] = ergebnis[0]
            else:
                for j in range(k, ende + 1):
                    self._strecke(self.punkte[j - 1], self.punkte[j], form)
            k = ende + 1
        self.bis = max(self.bis, index + 1)

    def _strecke(self, a, b, form):
        q = self.quader
        hier = sa._ausschnitt(q, a, b, form.radius)
        xs, ys = np.meshgrid(q.x[hier[0]], q.y[hier[1]], indexing="ij")
        if form.nur_kugel:
            unten = sa.kugelschnitt(
                xs, ys, a + (0, 0, form.radius), b + (0, 0, form.radius), form.radius
            )
        else:
            unten = sa.schaftschnitt(xs, ys, a, b, form.radius)
        np.minimum(q.h[hier], np.maximum(q.z_von, unten), out=q.h[hier])


def fuer(abfahrt, job, spitzen):
    """Materialbild für geprüftes Kugelschlichten; None bei ungeeigneter Bearbeitung."""
    from . import reichweite as rw
    from . import schlichten3d as s3
    from . import schwenken as sw
    from . import vierachs_flaechen as vf
    from . import vierachs_schlichten as vs
    from .kinematik import Kinematik

    if sw.ist_ebene(job) or not abfahrt.stationen:
        return None
    operationen = operationen_von(job)
    if not any(
        o.Active and s3.ist_schlichten3d(o) and float(getattr(o, "BahnGrathoehe", 0)) > 0
        for o in operationen
    ):
        return None
    stock = getattr(getattr(job, "Stock", None), "Shape", None)
    if stock is None or stock.isNull():
        return None
    box = stock.BoundBox
    if abs(stock.Volume - box.XLength * box.YLength * box.ZLength) > 1e-5:
        return None
    formen = [o.Shape for o in job.Model.Group if hasattr(o, "Shape") and not o.Shape.isNull()]
    if len(formen) != 1:
        return None
    original = {o.Label: o for o in operationen}
    fraeser, laenger = {}, {}
    gewaehlt = []
    for i, op in enumerate(abfahrt.operationen):
        if op.tc is None:
            continue
        form = vs.form_des_controllers(op.tc)
        quelle = original.get(op.name)
        if quelle is None or form is None or not (form.nur_kugel or form.eben):
            return None
        if not form.nur_kugel and (getattr(quelle, "Anstellen", False) or op.ebene):
            return None
        fraeser[i] = form
        laenger[i] = Kinematik(
            abfahrt.pruefung, op.aufnahme, rw.Einspannung(op.laenge + 1, op.lage), abfahrt.nullpunkt
        )
        gewaehlt.append(list(getattr(quelle, "Flaechen", ())))
    if not fraeser:
        return None
    punkte = np.asarray(spitzen, dtype=float).copy()
    gueltig = np.zeros(len(abfahrt.stationen), dtype=bool)
    nummern = np.array([s.operation for s in abfahrt.stationen], dtype=int)
    # Die Richtung des Werkzeugs je Station: zur Spitze eines 1 mm längeren – je Operation für
    # alle Stationen zugleich (je Station stand das Prüffenster am Beispiel 1 s still, P-66).
    hinten = np.full((len(abfahrt.stationen), 3), np.nan)
    gestellt = np.array([s.stellungen is not None for s in abfahrt.stationen], dtype=bool)
    for i, kinematik in laenger.items():
        auswahl = np.flatnonzero((nummern == i) & gestellt)
        if len(auswahl):
            hinten[auswahl] = kinematik.am_werkstueck_felder(abfahrt.stellungen_felder(auswahl))
    for k, s in enumerate(abfahrt.stationen):
        form = fraeser.get(s.operation)
        if form is None or s.stellungen is None:
            continue
        p = punkte[k].copy()
        richtung = p - hinten[k]
        if not form.nur_kugel:
            # Schwenken über dem Rohteil schneidet nichts; dort darf die Richtung wechseln.
            # Einen schrägen Schaft im Material kann der Höhenquader nicht darstellen.
            im_material = (
                p[2] < box.ZMax + form.radius
                and box.XMin - form.radius <= p[0] <= box.XMax + form.radius
                and box.YMin - form.radius <= p[1] <= box.YMax + form.radius
            )
            if im_material and np.linalg.norm(richtung - (0, 0, 1)) > 1e-6:
                return None
        else:
            punkte[k] = p + form.radius * richtung - (0, 0, form.radius)
        gueltig[k] = True
    flaechen = set().union(*(vf.nummern(n) for n in gewaehlt)) if all(gewaehlt) else None
    aufmass = next(
        (float(o.Aufmass) for o in reversed(operationen) if o.Active and hasattr(o, "Aufmass")), 0.0
    )
    quader = rm.Quader(box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax)
    return SimultanRestbild(quader, punkte, nummern, gueltig, fraeser, aufmass, formen, flaechen)
