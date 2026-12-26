# SPDX-License-Identifier: LGPL-2.1-or-later
"""Der Abstand von Punkten zu einem Netz aus Dreiecken, mit numpy – als Schranke nach unten für
die Kollision (Spezifikation Strategien 16.5, Hebel 2): Das Teil wird einmal vernetzt
(`Netz`), die Dreiecke liegen in einem Gitter aus Zellen; für viele Punkte auf einmal sagt
`abstand`, wie weit jeder mindestens von der Oberfläche entfernt ist. Die Oberfläche selbst
liegt höchstens `toleranz` neben dem Netz (die Sehnen der Vernetzung), darum zieht `abstand`
sie ab. Ein Punkt, in dessen Umgebung von einer Zelle kein Dreieck liegt, ist mindestens eine
Zellenbreite entfernt – mehr sagt das Gitter nicht, und mehr braucht die Kollision nicht.

Was ein Netz nicht sagt: ob ein Punkt im Teil steckt. Die Kollision benutzt die Schranke nur
entlang einer stetigen Bewegung, die außerhalb begann – näher als die Schranke kommt ein Körper
der Oberfläche nicht, und durch sie hindurch käme er nur über einen Abstand 0, den die genaue
Rechnung vorher sieht (kollision._stelle)."""

import numpy as np

JE_TEIL = 2000  # Punkte je Teil in NetzAbstand.abstand – dazwischen atmet das Fenster
ZELLE_MINDESTENS = 2.0  # mm – kleiner lohnt sich nicht: je Punkt werden 27 Zellen gelesen
ZELLE_HOECHSTENS = 25.0  # mm – größer: zu viele Dreiecke je Zelle
STAPEL = 4096  # so viele Paare (Strecke, Dreieck) rechnet `kapseln` höchstens auf einmal
STAPEL_ERSTER = 256  # der erste Stapel (die nächsten Paare) – oft entscheidet er schon
# Mehr Paare als das: zu teuer, die Abfrage gibt auf (die Kollision fragt dann OpenCascade).
PAARE_HOECHSTENS = 60000
# Ab so vielen Dreiecken fragt abstand() den Rechenkern (wie kapseln(), über den Dauerläufer mit
# abgelegtem Netz). Gemessen 2026-12-16 (12 … 5814 Dreiecke, 1 … 2000 Punkte): ab 32 Punkten ist
# der Kern schon ab 12 Dreiecken 1,3- bis 9-mal schneller als Python (Abweichung ≤ 8e-15 mm;
# test_hinterschnitt_bahn 30 s → 19 s); bei ganz wenigen Punkten (< 32) erst ab 2000 Dreiecken.
KERN_AB_DREIECKE = 12
KERN_AB_PUNKTE = 32
KERN_AB_DREIECKE_WENIGE = 2000
# kapseln() fragt ihn schon ab einem Quader: Die Schwelle 2000 stammte aus der Zeit vor dem
# Dauerläufer. Gemessen 2026-12-11 (50 … 71 442 Dreiecke, 1 … 1000 Kapseln; 24 Kerne und auf 6
# begrenzt gleich): Der Kern ist überall schneller, 2- bis 47-mal (50 Dreiecke, 3 Kapseln: 0,04
# statt 0,58 ms). In test_kollision fragten 355 von 368 Abfragen Netze mit 8 bis 31 Dreiecken.
KERN_AB_DREIECKE_KAPSELN = 12
# So viele Paare (Dreieck, Dreieck) rechnet `zu_dreiecken` je Stapel genau – am Geist gegen den
# Revolver am schnellsten (64: 18 ms, 256: 14 ms, 1024: 15 ms je Abfrage).
STAPEL_DREIECKE = 256


def dreiecke(form, toleranz=0.02):
    """Die Ecken der Dreiecke einer Form (m, 3, 3) – wie Netz sie vernetzt. Ein Körper aus einem
    STL bringt seine mit (stl_teil.netz_fuer): genau, ohne OpenCascade (P-2026-10-11-100)."""
    from . import stl_teil

    aus_stl = stl_teil.netz_fuer(form)
    if aus_stl is not None:
        return aus_stl[0][aus_stl[1]]
    # Eine Form, die schon feiner vernetzt war, bliebe so fein (OpenCascade merkt sich das Netz an
    # der Form); eine Kopie ohne Netz wird so grob wie verlangt.
    punkte, dreiecke_ = form.copy(False, False).tessellate(toleranz)
    if not dreiecke_:
        return np.zeros((0, 3, 3))
    ecken = np.array([(p.x, p.y, p.z) for p in punkte], dtype=np.float64)
    return ecken[np.array(dreiecke_, dtype=np.int64)]


class Netz:
    """Die Dreiecke einer Form in einem Gitter. `toleranz`: die Sehnenabweichung der
    Vernetzung (mm). `zelle`: die Zellenbreite (mm), ohne Angabe nach der Größe der Form.
    `ecken`: die Dreiecke schon vernetzt (dreiecke()) – dann bleibt `form` ungelesen (None)."""

    def __init__(self, form, toleranz=0.02, zelle=None, ecken=None):
        if ecken is None:
            ecken = dreiecke(form, toleranz)
        self.toleranz = float(toleranz)
        self._kasten = None  # (unten, oben) aller Dreiecke – zu_dreiecken
        self._ebenen = None  # je Dreieck (Normale, Abstand, gültig) – zu_dreiecken
        if not len(ecken):
            self.ecken = np.zeros((0, 3, 3))
            self.zelle = ZELLE_MINDESTENS
            self.ursprung = np.zeros(3)
            self.anzahl = np.ones(3, dtype=np.int64)
            self.start = np.zeros(2, dtype=np.int64)
            self.index = np.zeros(0, dtype=np.int64)
            return
        self.ecken = np.asarray(ecken, dtype=np.float64).reshape(-1, 3, 3)  # (m, 3, 3)
        unten = self.ecken.min(axis=(0, 1))
        oben = self.ecken.max(axis=(0, 1))
        if zelle is None:
            # etwa 24 Zellen längs der größten Kante, in Grenzen
            zelle = min(ZELLE_HOECHSTENS, max(ZELLE_MINDESTENS, float(np.max(oben - unten)) / 24))
        self.zelle = float(zelle)
        self.ursprung = unten - self.zelle  # eine Zelle Rand: Punkte knapp daneben fallen hinein
        self.anzahl = np.maximum(
            np.ceil((oben + self.zelle - self.ursprung) / self.zelle).astype(np.int64) + 1, 1
        )
        self._gitter_bauen()

    def _gitter_bauen(self):
        """Jedes Dreieck in jede Zelle, die sein Hüllquader berührt (CSR: `start` je Zelle,
        `index` die Dreiecke)."""
        d_unten = self.ecken.min(axis=1)
        d_oben = self.ecken.max(axis=1)
        i0 = self._zelle_von(d_unten)
        i1 = self._zelle_von(d_oben)
        spannen = i1 - i0 + 1  # (m, 3) Zellen je Achse
        eintraege = []
        for ox in range(int(spannen[:, 0].max())):
            for oy in range(int(spannen[:, 1].max())):
                for oz in range(int(spannen[:, 2].max())):
                    welche = (spannen[:, 0] > ox) & (spannen[:, 1] > oy) & (spannen[:, 2] > oz)
                    if not welche.any():
                        continue
                    ix = i0[welche, 0] + ox
                    iy = i0[welche, 1] + oy
                    iz = i0[welche, 2] + oz
                    eintraege.append((self._zellennummer(ix, iy, iz), np.flatnonzero(welche)))
        zellen = np.concatenate([e[0] for e in eintraege])
        dreiecke = np.concatenate([e[1] for e in eintraege])
        reihenfolge = np.argsort(zellen, kind="stable")
        zellen = zellen[reihenfolge]
        self.index = dreiecke[reihenfolge]
        self.d_unten = self.ecken.min(axis=1)  # Hüllquader je Dreieck, für die Vorauswahl
        self.d_oben = self.ecken.max(axis=1)
        gesamt = int(np.prod(self.anzahl))
        self.start = np.zeros(gesamt + 1, dtype=np.int64)
        np.add.at(self.start, zellen + 1, 1)
        np.cumsum(self.start, out=self.start)

    def _zelle_von(self, punkte):
        """Zellenindizes (…, 3) der Punkte, in das Gitter geklemmt."""
        i = np.floor((punkte - self.ursprung) / self.zelle).astype(np.int64)
        return np.clip(i, 0, self.anzahl - 1)

    def _zellennummer(self, ix, iy, iz):
        return (ix * self.anzahl[1] + iy) * self.anzahl[2] + iz

    def _dreiecke_in(self, zellen):
        """Die Dreiecke (Indizes) in den Zellen (…, 3; jede Zelle einmal), ungültige übergangen.
        Ein Dreieck, das in mehreren Zellen liegt, kommt mehrmals – das ist billiger als
        `np.unique`, und zweimal gerechnet ändert ein Minimum nicht."""
        zellen = zellen.reshape(-1, 3)
        gueltig = np.all((zellen >= 0) & (zellen < self.anzahl), axis=1)
        if not gueltig.any():
            return np.zeros(0, dtype=np.int64)
        nummern = self._zellennummer(zellen[gueltig, 0], zellen[gueltig, 1], zellen[gueltig, 2])
        anfang = self.start[nummern]
        laengen = self.start[nummern + 1] - anfang
        welche = np.flatnonzero(laengen)
        if len(welche) == 0:
            return np.zeros(0, dtype=np.int64)
        laengen = laengen[welche]
        anfang = anfang[welche]
        lauf = np.arange(int(laengen.sum())) - np.repeat(np.cumsum(laengen) - laengen, laengen)
        return self.index[np.repeat(anfang, laengen) + lauf]

    def _kapseln_im_kern(self, von, nach, reichweite, radien, flach, ab=KERN_AB_DREIECKE_KAPSELN):
        """kapseln() im Rechenkern (Rechnung 13/14 im Dauerläufer: das Netz einmal, je Abfrage nur
        die Kapseln) – ohne die Toleranz; None ohne Kern oder bei kleinem Netz. Am Schwenkteil
        kosteten die Abfragen der Kollisionsprüfung in Python 25 Rechensekunden (2026-11-29)."""
        if not len(von) or len(self.ecken) < ab:
            return None
        from . import kern

        if not kern.bereit():
            return None
        return kern.kapsel_abstaende_abgelegt(
            self._schluessel_im_kern(), self.ecken, von, nach, radien, flach, reichweite
        )

    def _schluessel_im_kern(self):
        """Der Schlüssel, unter dem dieses Netz im Dauerläufer liegt (aus seinem Inhalt, einmal)."""
        schluessel = getattr(self, "_kern_schluessel", None)
        if schluessel is None:
            import hashlib

            h = hashlib.blake2b(np.ascontiguousarray(self.ecken).tobytes(), digest_size=7)
            schluessel = self._kern_schluessel = int.from_bytes(h.digest(), "little")
        return schluessel

    def _strecken_im_kern(
        self, strecken, reichweite, ab=KERN_AB_DREIECKE_KAPSELN, stop=-np.inf, scharf=False
    ):
        """Wie _kapseln_im_kern, für Kapseln, die schon als ein Feld (k, 8) vorliegen. `stop`:
        Unter diesem Abstand darf eine Kapsel aufhören zu suchen (ja/nein-Fragen). `scharf`:
        kern.kapsel_strecken_abgelegt."""
        if not len(strecken) or len(self.ecken) < ab:
            return None
        from . import kern

        if not kern.bereit():
            return None
        return kern.kapsel_strecken_abgelegt(
            self._schluessel_im_kern(), self.ecken, strecken, reichweite, stop, scharf
        )

    def kapseln_weit(self, strecken, reichweite):
        """Wie kapseln() mit fertigen `strecken`, nur im Rechenkern – für Reichweiten, bei denen
        das Gitter hier zu viele Dreiecke läse; None ohne Kern."""
        im_kern = self._strecken_im_kern(strecken, float(reichweite), scharf=True)
        return None if im_kern is None else im_kern - self.toleranz

    def kapseln(self, von, nach, reichweite=None, radien=None, flach=None, strecken=None):
        """Je Strecke (von, nach: (k, 3)): so weit ist sie mindestens von der Oberfläche
        entfernt – wie `abstand`, für Strecken statt Punkte. Mit `radien` (k,) je Strecke der
        Abstand des Körpers mit diesem Radius um sie: einer Kapsel, oder mit `flach` (k, bool)
        eines Zylinders zwischen den Enden – ein Dreieck ganz unter seiner unteren oder über
        seiner oberen Stirnebene ist mindestens so weit weg wie von der Ebene (der Kern eines
        Schaftfräsers über dem Boden, P-2026-10-10-34). Höchstens `reichweite` (ohne Angabe eine
        Zellenbreite) minus Radius und `toleranz`: So weit sucht es um die Strecken.

        `strecken`: dieselben Kapseln schon als ein Feld (k, 8) für den Kern (von, nach, Radius,
        flach als 0/1; kern.kapsel_strecken_abgelegt) – wer viele kleine Fragen stellt (die
        Kollisionsprüfung je Stelle), spart damit das Zusammensetzen je Ruf. Ohne
        Kern rechnet es wie sonst aus von, nach, radien, flach. Mit ihm bekommt ein Zylinder neben
        dem Netz seinen wahren Abstand (Rechnung 41) statt der Schranke – nie mehr als der, aber an
        einer Schräge oft viel mehr als sie."""
        im_kern_gefragt = strecken is not None and reichweite is not None
        if im_kern_gefragt:
            im_kern = self._strecken_im_kern(strecken, float(reichweite), scharf=True)
            if im_kern is not None:
                return im_kern - self.toleranz
        von = np.asarray(von, dtype=np.float64).reshape(-1, 3)
        nach = np.asarray(nach, dtype=np.float64).reshape(-1, 3)
        k = len(von)
        reichweite = self.zelle if reichweite is None else float(reichweite)
        radien = np.zeros(k) if radien is None else np.asarray(radien, dtype=np.float64)
        radien = np.broadcast_to(radien, (k,)).astype(np.float64)
        flach = np.zeros(k, dtype=bool) if flach is None else np.asarray(flach, dtype=bool)
        im_kern = (
            None if im_kern_gefragt else self._kapseln_im_kern(von, nach, reichweite, radien, flach)
        )
        if im_kern is not None:
            return im_kern - self.toleranz
        ergebnis = np.full(k, reichweite) - radien
        if k == 0 or len(self.ecken) == 0:
            return ergebnis - self.toleranz
        # Die Dreiecke um alle Strecken auf einmal (sie liegen meist nah beieinander – die
        # Teile eines Werkzeugs auf einer Achse); dann jede Strecke gegen jedes davon.
        unten = np.minimum(von, nach).min(axis=0)
        oben = np.maximum(von, nach).max(axis=0)
        i0 = self._zelle_von(unten - reichweite)
        i1 = self._zelle_von(oben + reichweite)
        zellen = np.stack(
            np.meshgrid(
                np.arange(i0[0], i1[0] + 1),
                np.arange(i0[1], i1[1] + 1),
                np.arange(i0[2], i1[2] + 1),
                indexing="ij",
            ),
            axis=-1,
        )
        # Hier jedes Dreieck nur einmal: Ein großes Dreieck (die Mantelfläche eines Teils) liegt
        # in vielen Zellen des Quaders um die Strecken – am 4-Achs-Testteil kam jedes im Mittel
        # 20-mal und wurde 20-mal gerechnet (P-2026-10-11-10).
        dreiecke = np.unique(self._dreiecke_in(zellen))
        m = len(dreiecke)
        if m == 0:
            return ergebnis - self.toleranz
        # Nur Dreiecke, deren Hüllquader der Strecke näher als die Suchweite kommt – und die
        # nächsten zuerst: Sobald das Beste je Strecke unter der Lücke der übrigen liegt,
        # können die nichts mehr ändern (ihr Abstand ist mindestens ihre Lücke).
        d_unten, d_oben = self.d_unten[dreiecke], self.d_oben[dreiecke]  # (m, 3)
        s_unten, s_oben = np.minimum(von, nach), np.maximum(von, nach)  # (k, 3)
        luecke = np.maximum(
            np.maximum(
                s_unten[:, None, :] - d_oben[None, :, :], d_unten[None, :, :] - s_oben[:, None, :]
            ),
            0.0,
        )
        luecke = np.sqrt(np.einsum("kmj,kmj->km", luecke, luecke))  # (k, m)
        paare_k, paare_m = np.nonzero(luecke < reichweite)
        if len(paare_k) == 0:
            return ergebnis - self.toleranz
        if len(paare_k) > PAARE_HOECHSTENS * k:
            return np.zeros(k) - self.toleranz  # nichts entschieden – billiger als die Rechnung
        # Die billige Schranke je Paar: die Lücke der Hüllquader um den Radius verschoben – und
        # beim Zylinder der Abstand zur Stirnebene, wo das Dreieck ganz darunter oder darüber
        # liegt. Danach sortiert, in wachsenden Stapeln: Der Kern eines Schaftfräsers über dem
        # Boden ist nach dem ersten kleinen Stapel entschieden (P-2026-10-10-47).
        achse = nach - von
        laenge = np.linalg.norm(achse, axis=1)
        achse = achse / np.where(laenge > 1e-12, laenge, 1.0)[:, None]
        grob = luecke[paare_k, paare_m] - radien[paare_k]
        scheibe = np.full(len(paare_k), -np.inf)  # ohne Stirnebene: keine zweite Schranke
        flache = flach[paare_k]
        if flache.any():
            w = np.flatnonzero(flache)
            kw, mw = paare_k[w], paare_m[w]
            s = np.einsum("nej,nj->ne", self.ecken[dreiecke[mw]] - von[kw][:, None, :], achse[kw])
            scheibe[w] = np.maximum(-s.max(axis=1), s.min(axis=1) - laenge[kw])
            grob = np.maximum(grob, scheibe)
        reihenfolge = np.argsort(grob, kind="stable")
        anfang, stapel_groesse = 0, STAPEL_ERSTER
        while anfang < len(reihenfolge):
            stapel = reihenfolge[anfang : anfang + stapel_groesse]
            anfang += stapel_groesse
            stapel_groesse = min(STAPEL, stapel_groesse * 4)
            kk = paare_k[stapel]
            offen = grob[stapel] < ergebnis[kk]
            if not offen.any():
                if grob[stapel[0]] >= ergebnis.max():
                    break  # alle weiteren billigen Schranken sind mindestens so groß
                continue
            stapel = stapel[offen]
            kk, mm = paare_k[stapel], paare_m[stapel]
            ecken = self.ecken[dreiecke[mm]]
            d = segment_dreieck_abstand(von[kk], nach[kk], ecken) - radien[kk]
            d = np.maximum(d, scheibe[stapel])
            zylinder = flach[kk]
            if zylinder.any():
                # An den Stirnkanten schärfer als die Kapsel – nur, wo sie das Dreieck draußen
                # sieht: Ein negativer Wert sagt den Rufern, wie tief es hineinragt (die Flanke
                # zählt erst HALTER_TIEFER); dort bleibt die Kapsel (P-2026-10-30-03: sonst
                # empfahl test_empfehlung ein ER16, dessen Mutter 1700 mm³ ins Teil ragte).
                z = np.flatnonzero(zylinder)
                kz = kk[z]
                schaerfer = zylinder_schranke(von[kz], achse[kz], laenge[kz], radien[kz], ecken[z])
                d[z] = np.where(schaerfer > 0.0, np.maximum(d[z], schaerfer), d[z])
            np.minimum.at(ergebnis, kk, d)
        return ergebnis - self.toleranz

    def zu_dreiecken(self, ecken, bis, spiel=None):
        """So weit sind die Dreiecke `ecken` ((n, 3, 3), in den Koordinaten dieses Netzes)
        mindestens von diesem Netz entfernt – das Kleinste über die Paare von Dreiecken (je die
        drei Kanten des einen gegen das andere und umgekehrt; 0, wo sie sich schneiden), höchstens
        `bis`. Ohne Toleranzen abgezogen (P-2026-10-11-110: ein Maschinenteil gegen ein Teil aus
        einem STL).

        Alles zugleich (P-2026-10-12-112): je fremdes Dreieck die Zellen um seinen Hüllquader,
        daraus die Paare; je Paar eine billige Schranke (Lücke der Hüllquader, die Ebene des einen
        gegen die Ecken des anderen), genau gerechnet in Stapeln, die kleinsten Schranken zuerst –
        bis keine mehr unter dem Besten liegt. Am Geist gegen den Revolver 14 statt 55 ms.

        Mit `spiel` (mm): (Abstand, eigene Dreiecke), die Dreiecke dieses Netzes, die höchstens
        Abstand + spiel von den fremden entfernt sind, die nächsten zuerst – unter ihnen liegt der
        nächste Punkt der Form, wenn das fremde Netz höchstens spiel / 2 neben ihr liegt
        (kollision._abstand_stl_netz).
        None, wenn das mehr als PAARE_HOECHSTENS Paare genau zu rechnen wären."""
        ecken = np.asarray(ecken, dtype=np.float64).reshape(-1, 3, 3)
        bis = float(bis)
        if len(ecken) == 0 or len(self.ecken) == 0:
            return bis if spiel is None else (bis, np.zeros(0, dtype=np.int64))
        lo, hi = ecken.min(axis=1), ecken.max(axis=1)
        if self._kasten is None:
            self._kasten = (self.d_unten.min(axis=0), self.d_oben.max(axis=0))
        unten, oben = self._kasten
        nah = np.flatnonzero(np.all((hi >= unten - bis) & (lo <= oben + bis), axis=1))
        if not len(nah):
            return bis if spiel is None else (bis, np.zeros(0, dtype=np.int64))
        # Je fremdes Dreieck die Zellen um seinen Hüllquader, alle zugleich ausgerollt.
        i0 = self._zelle_von(lo[nah] - bis)
        spann = self._zelle_von(hi[nah] + bis) - i0 + 1
        je = spann.prod(axis=1)
        o = np.repeat(np.arange(len(nah)), je)
        lokal = np.arange(int(je.sum())) - np.repeat(np.cumsum(je) - je, je)
        sz, sy = spann[o, 2], spann[o, 1]
        rest = lokal // sz
        nummer = self._zellennummer(
            i0[o, 0] + rest // sy, i0[o, 1] + rest % sy, i0[o, 2] + lokal % sz
        )
        anfang = self.start[nummer]
        laenge = self.start[nummer + 1] - anfang
        voll = np.flatnonzero(laenge)
        anfang, laenge, o = anfang[voll], laenge[voll], o[voll]
        lauf = np.arange(int(laenge.sum())) - np.repeat(np.cumsum(laenge) - laenge, laenge)
        pt = self.index[np.repeat(anfang, laenge) + lauf]
        po = nah[np.repeat(o, laenge)]
        # Erst die Lücke der Hüllquader: weiter als `bis` – das Paar zählt nicht. Dann jedes Paar
        # einmal (ein Dreieck liegt in mehreren Zellen).
        drin = _luecke(lo[po], hi[po], self.d_unten[pt], self.d_oben[pt]) < bis
        if not drin.any():
            return bis if spiel is None else (bis, np.zeros(0, dtype=np.int64))
        m = len(self.ecken)
        paar = np.unique(po[drin] * m + pt[drin])
        po, pt = paar // m, paar % m
        grob = _luecke(lo[po], hi[po], self.d_unten[pt], self.d_oben[pt])
        if self._ebenen is None:
            self._ebenen = _ebenen(self.ecken)
        n_t, c_t, gut_t = self._ebenen
        grob = np.maximum(grob, _ebenen_schranke(n_t[pt], c_t[pt], gut_t[pt], ecken[po]))
        n_o, c_o, gut_o = _ebenen(ecken[nah])
        wo = np.searchsorted(nah, po)
        grob = np.maximum(grob, _ebenen_schranke(n_o[wo], c_o[wo], gut_o[wo], self.ecken[pt]))
        grob_alle = grob.copy() if spiel is not None else None
        beste = bis
        offen = np.flatnonzero(grob < beste)
        while len(offen):
            if len(offen) > STAPEL_DREIECKE:
                stapel = offen[np.argpartition(grob[offen], STAPEL_DREIECKE)[:STAPEL_DREIECKE]]
            else:
                stapel = offen
            a, b = ecken[po[stapel]], self.ecken[pt[stapel]]
            d = np.full(len(stapel), beste)
            for i, j in ((0, 1), (1, 2), (2, 0)):
                d = np.minimum(d, segment_dreieck_abstand(a[:, i], a[:, j], b))
                d = np.minimum(d, segment_dreieck_abstand(b[:, i], b[:, j], a))
            beste = min(beste, float(d.min()))
            grob[stapel] = np.inf
            offen = offen[grob[offen] < beste]
        if spiel is None:
            return beste
        if beste >= bis:
            return bis, np.zeros(0, dtype=np.int64)
        welche = np.flatnonzero(grob_alle <= beste + spiel)
        if len(welche) > PAARE_HOECHSTENS:
            return None
        je_dreieck = np.full(len(self.ecken), np.inf)
        a, b = ecken[po[welche]], self.ecken[pt[welche]]
        d = np.full(len(welche), np.inf)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            d = np.minimum(d, segment_dreieck_abstand(a[:, i], a[:, j], b))
            d = np.minimum(d, segment_dreieck_abstand(b[:, i], b[:, j], a))
        np.minimum.at(je_dreieck, pt[welche], d)
        nummern = np.flatnonzero(je_dreieck <= beste + spiel)
        return beste, nummern[np.argsort(je_dreieck[nummern], kind="stable")]

    def dreiecke_nah(self, von, nach, radien, reichweite):
        """(Dreiecke, Schranke): die Dreiecke (Indizes in `ecken`), denen eine der Kapseln (von,
        nach: (k, 3), `radien` (k,)) näher als `reichweite` kommt, und je Dreieck der Abstand zur
        nächsten Kapsel – nie mehr als der Abstand eines Körpers, den die Kapseln enthalten
        (P-2026-10-11-109, kollision._abstand_stl). Ohne `toleranz` abgezogen: für ein Netz, das
        die Form genau ist (ein Teil aus einem STL)."""
        von = np.asarray(von, dtype=np.float64).reshape(-1, 3)
        nach = np.asarray(nach, dtype=np.float64).reshape(-1, 3)
        radien = np.asarray(radien, dtype=np.float64).reshape(-1)
        leer = (np.zeros(0, dtype=np.int64), np.zeros(0))
        if len(von) == 0 or len(self.ecken) == 0:
            return leer
        weite = float(reichweite) + float(radien.max())
        unten = np.minimum(von, nach).min(axis=0)
        oben = np.maximum(von, nach).max(axis=0)
        i0 = self._zelle_von(unten - weite)
        i1 = self._zelle_von(oben + weite)
        zellen = np.stack(
            np.meshgrid(
                np.arange(i0[0], i1[0] + 1),
                np.arange(i0[1], i1[1] + 1),
                np.arange(i0[2], i1[2] + 1),
                indexing="ij",
            ),
            axis=-1,
        )
        dreiecke = np.unique(self._dreiecke_in(zellen))
        if len(dreiecke) == 0:
            return leer
        schranke = np.full(len(dreiecke), np.inf)
        ecken = self.ecken[dreiecke]
        for k in range(len(von)):
            d = segment_dreieck_abstand(
                np.repeat(von[k : k + 1], len(dreiecke), axis=0),
                np.repeat(nach[k : k + 1], len(dreiecke), axis=0),
                ecken,
            )
            np.minimum(schranke, d - radien[k], out=schranke)
        nah = schranke < reichweite
        return dreiecke[nah], schranke[nah]

    def abstand(self, punkte):
        """Je Punkt (n, 3): so weit ist er mindestens von der Oberfläche entfernt – der Abstand
        zum Netz minus `toleranz`, höchstens eine Zellenbreite minus `toleranz` (weiter sieht das
        Gitter nicht). Nie mehr als der wahre Abstand zur Oberfläche. In Teilen zu JE_TEIL Punkten:
        dazwischen zeichnet sich das Fenster neu (uhren.atmen – nur beim Anlegen im Hauptprozess;
        am 5-Achs-Teil „tief“ stand es sonst bis 3,6 s). An großen Netzen im Rechenkern
        (_kapseln_im_kern): je Punkt eine Kapsel ohne Länge und ohne Radius, Reichweite eine
        Zellenbreite."""
        from . import uhren

        punkte = np.asarray(punkte, dtype=np.float64).reshape(-1, 3)
        if not len(punkte):
            return np.full(0, self.zelle - self.toleranz)
        ab = KERN_AB_DREIECKE if len(punkte) >= KERN_AB_PUNKTE else KERN_AB_DREIECKE_WENIGE
        im_kern = self._kapseln_im_kern(
            punkte, punkte, self.zelle, np.zeros(len(punkte)), np.zeros(len(punkte), dtype=bool),
            ab,
        )  # fmt: skip
        if im_kern is not None:
            return im_kern - self.toleranz
        teile = []
        for anfang in range(0, len(punkte), JE_TEIL):
            teile.append(self._abstand(punkte[anfang : anfang + JE_TEIL]))
            uhren.atmen()
        return np.concatenate(teile)

    def _abstand(self, punkte):
        n = len(punkte)
        ergebnis = np.full(n, self.zelle)
        if n == 0 or len(self.ecken) == 0:
            return ergebnis - self.toleranz
        mitte = self._zelle_von(punkte)
        # Punkte außerhalb des Gitters (mit Rand): mindestens so weit wie bis zum Rand, höchstens
        # eine Zelle – der Rand liegt eine Zelle neben der Form.
        innen = np.all(
            (punkte >= self.ursprung) & (punkte < self.ursprung + self.anzahl * self.zelle), axis=1
        )
        if not innen.all():
            draussen = punkte[~innen]
            luecke = np.maximum(
                np.maximum(
                    self.ursprung - draussen, draussen - (self.ursprung + self.anzahl * self.zelle)
                ),
                0.0,
            )
            ergebnis[~innen] = np.minimum(self.zelle, np.linalg.norm(luecke, axis=1) + self.zelle)
        # Die 27 Zellen um jeden Punkt – alle Dreiecke, die ihm näher als eine Zelle sein können.
        versatz = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)])
        zellen = mitte[:, None, :] + versatz[None, :, :]  # (n, 27, 3)
        gueltig = np.all((zellen >= 0) & (zellen < self.anzahl), axis=2)
        nummern = self._zellennummer(zellen[..., 0], zellen[..., 1], zellen[..., 2])
        nummern = np.where(gueltig, nummern, 0)
        anfang = self.start[nummern]
        laengen = np.where(gueltig, self.start[nummern + 1] - anfang, 0)  # (n, 27)
        je_punkt = laengen.sum(axis=1)
        gesamt = int(je_punkt.sum())
        if gesamt == 0:
            return ergebnis - self.toleranz
        # Paare (Punkt, Dreieck) ausgerollt: je Zelle ein Bereich in `index`.
        flach_laengen = laengen.ravel()
        flach_anfang = anfang.ravel()
        welche = np.flatnonzero(flach_laengen)
        punkt_je_bereich = welche // 27
        wiederholt = np.repeat(np.arange(len(welche)), flach_laengen[welche])
        lauf = np.arange(gesamt) - np.repeat(
            np.cumsum(flach_laengen[welche]) - flach_laengen[welche], flach_laengen[welche]
        )
        dreieck = self.index[flach_anfang[welche][wiederholt] + lauf]
        punkt = punkt_je_bereich[wiederholt]
        d = punkt_dreieck_abstand(punkte[punkt], self.ecken[dreieck])
        np.minimum.at(ergebnis, punkt, d)
        return ergebnis - self.toleranz


def _luecke(lo_a, hi_a, lo_b, hi_b):
    """Je Paar der Abstand zweier Hüllquader ((k, 3) je Seite); 0, wo sie sich überlappen."""
    spalt = np.maximum(np.maximum(lo_a - hi_b, lo_b - hi_a), 0.0)
    return np.sqrt(np.einsum("nj,nj->n", spalt, spalt))


def _ebenen(ecken):
    """Je Dreieck (m, 3, 3): (Einheitsnormale (m, 3), Abstand der Ebene vom Ursprung (m,),
    gültig (m,) – False für ein Dreieck ohne Fläche)."""
    n = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    laenge = np.linalg.norm(n, axis=1)
    gut = laenge > 1e-12
    n = np.where(gut[:, None], n / np.where(gut, laenge, 1.0)[:, None], 0.0)
    return n, np.einsum("ij,ij->i", n, ecken[:, 0]), gut


def _ebenen_schranke(normale, abstand, gut, ecken):
    """Je Paar: Liegen die Ecken (k, 3, 3) ganz auf einer Seite der Ebene, ist ihr Dreieck
    mindestens so weit von ihr – und von jedem Dreieck in ihr – entfernt wie die nächste Ecke;
    sonst 0."""
    s = np.einsum("pj,pkj->pk", normale, ecken) - abstand[:, None]
    seite = np.maximum(np.maximum(s.min(axis=1), -s.max(axis=1)), 0.0)
    return np.where(gut, seite, 0.0)


# Winkel für zylinder_schranke: je einer eine Schranke, die größte gilt.
_ZYLINDER_WINKEL = np.radians(np.arange(0.0, 90.1, 15.0))


def zylinder_schranke(anfang, achse, laenge, radien, dreiecke):
    """Je Paar: so weit ist das Dreieck (k, 3, 3) mindestens von dem Zylinder (Achse ab `anfang`
    längs `achse` (Einheitsvektoren), `laenge` lang, Radius `radien`) entfernt – schärfer als die
    Kapsel an seinen Stirnkanten, wo das Dreieck schräg darunter liegt (der Halter von T3 an
    Manuels tiefer Tasche: die Kapsel sagte dort gut 0,4 mm zu wenig).

    Für einen Punkt q ist der Abstand √(x² + e²) mit x = max(ρ − r, 0) (ρ: Abstand zur Achse) und
    e dem Überstand längs der Achse über die Stirnebenen. Für jede Richtung n quer zur Achse ist
    ρ ≥ n·(q − anfang), für jeden Winkel φ zwischen 0 und 90° √(x² + e²) ≥ x cos φ + e sin φ –
    rechts steht eine Funktion, die auf dem Dreieck stückweise linear ist (Knicke an den
    Stirnebenen): Ihr Kleinstes liegt an einer Ecke oder einem Schnitt einer Kante mit einer
    Stirnebene. n: die Normale des Dreiecks quer zur Achse, zu ihm hin; liegt das Dreieck quer zur
    Achse (der Boden), sagt sie nichts – dort zählt die Stirnebene (kapseln)."""
    rel = dreiecke - anfang[:, None, :]
    t = np.einsum("kej,kj->ke", rel, achse)  # (k, 3) längs der Achse
    quer = rel - t[:, :, None] * achse[:, None, :]
    normale = np.cross(dreiecke[:, 1] - dreiecke[:, 0], dreiecke[:, 2] - dreiecke[:, 0])
    betrag = np.linalg.norm(normale, axis=1)
    normale = normale / np.where(betrag > 1e-15, betrag, 1.0)[:, None]
    normale = normale - np.einsum("kj,kj->k", normale, achse)[:, None] * achse
    betrag = np.linalg.norm(normale, axis=1)
    gut = betrag > 1e-6
    normale = normale / np.where(gut, betrag, 1.0)[:, None]
    h = np.einsum("kej,kj->ke", quer, normale)  # (k, 3)
    zeichen = np.where(h.mean(axis=1) < 0.0, -1.0, 1.0)  # zum Dreieck hin
    h = h * zeichen[:, None] - radien[:, None]
    # Die Stellen: die Ecken, dazu je Kante ihre Schnitte mit den Stirnebenen (t = 0, t = laenge).
    hs, ts = [h], [t]
    for i, j in ((0, 1), (1, 2), (2, 0)):
        for ebene in (np.zeros(len(t)), laenge):
            a, b = t[:, i] - ebene, t[:, j] - ebene
            schnitt = a * b < 0.0
            u = np.where(schnitt, a / np.where(schnitt, a - b, 1.0), 0.0)
            hs.append(np.where(schnitt, h[:, i] + u * (h[:, j] - h[:, i]), np.inf)[:, None])
            ts.append(np.where(schnitt, ebene, t[:, i])[:, None])
    h = np.concatenate(hs, axis=1)
    t = np.concatenate(ts, axis=1)
    e = np.maximum(np.maximum(-t, t - laenge[:, None]), 0.0)
    beste = np.full(len(t), -np.inf)
    for phi in _ZYLINDER_WINKEL:
        beste = np.maximum(beste, (h * np.cos(phi) + e * np.sin(phi)).min(axis=1))
    return np.where(gut, beste, -np.inf)


def punkt_dreieck_abstand(p, dreiecke):
    """Abstand je Paar: Punkte (k, 3) zu Dreiecken (k, 3, 3) – der nächste Punkt auf dem
    Dreieck nach Ericson, Real-Time Collision Detection 5.1.5, als Vektorrechnung."""
    a, b, c = dreiecke[:, 0], dreiecke[:, 1], dreiecke[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)
    bp = p - b
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)
    cp = p - c
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)
    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    naechster = np.empty_like(p)
    fertig = np.zeros(len(p), dtype=bool)

    def setze(maske, punkt):
        neu = maske & ~fertig
        naechster[neu] = punkt[neu]
        fertig[neu] = True

    setze((d1 <= 0) & (d2 <= 0), a)  # Ecke A
    setze((d3 >= 0) & (d4 <= d3), b)  # Ecke B
    setze((d6 >= 0) & (d5 <= d6), c)  # Ecke C
    with np.errstate(divide="ignore", invalid="ignore"):
        v = d1 / (d1 - d3)
        setze((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + v[:, None] * ab)  # Kante AB
        w = d2 / (d2 - d6)
        setze((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + w[:, None] * ac)  # Kante AC
        w2 = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        setze((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), b + w2[:, None] * (c - b))  # BC
        summe = va + vb + vc
        v3 = vb / summe
        w3 = vc / summe
        setze(~fertig, a + v3[:, None] * ab + w3[:, None] * ac)  # innen
    abstand = np.linalg.norm(p - naechster, axis=1)
    # Ein entartetes Dreieck (keine Fläche) ergibt NaN; seine Kanten gehören auch zu Nachbarn.
    return np.where(np.isnan(abstand), np.inf, abstand)


def segment_segment_abstand(p0, p1, q0, q1):
    """Abstand je Paar von Strecken (k, 3) – Ericson 5.1.9, als Vektorrechnung; eine Strecke
    der Länge 0 ist ein Punkt."""
    d1, d2, r = p1 - p0, q1 - q0, p0 - q0
    a = np.einsum("ij,ij->i", d1, d1)
    e = np.einsum("ij,ij->i", d2, d2)
    f = np.einsum("ij,ij->i", d2, r)
    c = np.einsum("ij,ij->i", d1, r)
    b = np.einsum("ij,ij->i", d1, d2)
    winzig = 1e-18
    with np.errstate(divide="ignore", invalid="ignore"):
        nenner = a * e - b * b
        s = np.where(nenner > winzig, np.clip((b * f - c * e) / nenner, 0.0, 1.0), 0.0)
        s = np.where(a <= winzig, 0.0, s)
        t = np.where(e > winzig, (b * s + f) / e, 0.0)
        # t außerhalb [0, 1]: klemmen und s dazu neu
        unter, ueber = t < 0.0, t > 1.0
        t = np.clip(t, 0.0, 1.0)
        s_unter = np.where(a > winzig, np.clip(-c / a, 0.0, 1.0), 0.0)
        s_ueber = np.where(a > winzig, np.clip((b - c) / a, 0.0, 1.0), 0.0)
        s = np.where(unter, s_unter, np.where(ueber, s_ueber, s))
    c1 = p0 + s[:, None] * d1
    c2 = q0 + t[:, None] * d2
    return np.linalg.norm(c1 - c2, axis=1)


def segment_schneidet_dreieck(p0, p1, dreiecke):
    """Je Paar: trifft die Strecke das Dreieck (Möller–Trumbore)? Parallel zur Ebene gilt
    als nein – dann entscheiden die Kanten und Endpunkte."""
    a, b, c = dreiecke[:, 0], dreiecke[:, 1], dreiecke[:, 2]
    richtung = p1 - p0
    e1, e2 = b - a, c - a
    h = np.cross(richtung, e2)
    det = np.einsum("ij,ij->i", e1, h)
    with np.errstate(divide="ignore", invalid="ignore"):
        inv = 1.0 / det
        s = p0 - a
        u = inv * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, e1)
        v = inv * np.einsum("ij,ij->i", richtung, q)
        t = inv * np.einsum("ij,ij->i", e2, q)
        return (np.abs(det) > 1e-14) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)


def segment_dreieck_abstand(p0, p1, dreiecke):
    """Abstand je Paar: Strecken (k, 3) zu Dreiecken (k, 3, 3) – das Kleinste aus den
    Endpunkten zum Dreieck und der Strecke zu den drei Kanten; 0, wo sie es durchstößt."""
    a, b, c = dreiecke[:, 0], dreiecke[:, 1], dreiecke[:, 2]
    d = np.minimum(punkt_dreieck_abstand(p0, dreiecke), punkt_dreieck_abstand(p1, dreiecke))
    for q0, q1 in ((a, b), (b, c), (c, a)):
        d = np.minimum(d, segment_segment_abstand(p0, p1, q0, q1))
    d[segment_schneidet_dreieck(p0, p1, dreiecke)] = 0.0
    return d
