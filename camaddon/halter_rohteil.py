# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fährt der Halter, der Schaft oder der Hals eines Werkzeugs in Rohteil, das dort noch steht?
(Spezifikation Simulation, 4c und Abschnitt 9 Nr. 7; Manuel, 2026-12-26: „ja kollisions prüfung ist
schon sehr wichtig !! also muss dabei sein ja“.)

Was noch steht, weiß der Abtrag, den es schon gibt (restmaterial.QuaderAbtrag und Abtrag,
schraeg_abtrag.SchraegAbtrag); hier fährt eine eigene Kopie davon die Bahn der Reihe nach mit. Je
Zelle steht das Material auf einem Strahl: im Kasten senkrecht vom Boden bis zur Höhe h, in der
Stange aus der Drehmitte bis zum Radius r. Das Werkzeug über der Schneide ist eine Reihe Zylinder
(kollision.werkzeugkapseln), dazu die runde Nase der Spindel (kollision.spindelnase); steckt ein
Stück Strahl in einem, ist das eine Berührung, und wie weit der Zylinder längs der Werkzeugachse
zurück müsste, um frei zu sein, ist ihre Tiefe. Beim Halter ist das die Ausspannung, die fehlt.

Keine Fehlalarme:
- Gezählt wird gegen den Stand, *nachdem* der Fräser an der Stelle war: Seine eigene Nut ist weg,
  über die ganze Höhe. Was nicht dicker ist als die Schneide, steckt deshalb nie im Rohteil und
  wird gar nicht erst gerechnet (Schaft wie Schneide, Bohrer, Hals eines Scheibenfräsers).
- SPIEL: Jeder Zylinder zählt 0,25 mm dünner, eine halbe Zelle des Rasters. Die Bahn wird in
  Schritten von 0,5 mm gefahren und aus geraden Stücken gerechnet; am Rand der eigenen Nut kann
  deshalb eine Zelle stehen bleiben, die der Fräser in Wirklichkeit wegnimmt. Einen Schaft, der nur
  so wenig dicker ist als die Schneide (9,7 mit Schaft 10), sieht das Raster darum nicht: Senkrecht am
  Kasten rechnet ihn _in_eigener_nut ohne Raster.
- TOLERANZ: 0,1 mm Tiefe, wie bei den Eilgängen (restmaterial.EILGANG_SCHWELLE).
- Das Höhenfeld nimmt alles weg, was über dem Fräser liegt, auch unter einem Überhang: Es steht nie
  mehr da als in Wirklichkeit. Dort kann etwas übersehen werden, aber nichts zu viel gemeldet.

Schnell: Was über der höchsten Stelle des Rohteils bleibt, fällt sofort weg; das übrige fragt ein
grobes Raster nach der höchsten Stelle im Bereich (_Stand.hoechstes), und nur wo die im Zylinder
liegen könnte, rechnet es genau. Weil Material nur weniger wird, reicht dafür der Stand vor einem
ganzen Block von Sätzen: Ist er damit frei, war er es immer. Nur sonst wird der Block gefahren und
halbiert, bis feststeht, wann der Fräser dort was schon weggenommen hatte.

Läuft ohne Oberfläche.
"""

import copy
import math
from dataclasses import dataclass

import numpy as np

from . import restmaterial as rm
from . import uhren
from . import vierachs_huelle as vh

TOLERANZ = rm.EILGANG_SCHWELLE  # mm Tiefe
SPIEL = rm.SCHRITT_XY / 2  # mm am Radius
# mm quer: So ungenau kennt das Raster den Rand des Materials. Für die nötige Ausspannung zählt der
# Halter entsprechend tiefer (_vorsichtig) – sonst hieße ein Kegel 2 mm zu früh frei, ein schräger
# Halter 0,3 mm. Dicker zählt er nicht: Neben einer Wand mit 0,3 mm Luft verlangte er sonst deren Höhe.
WEITER = rm.SCHRITT_XY
AUSSPANNEN_MAL = 12  # so oft rückt _ausspannung höchstens nach, bis der Halter frei ist
KNAPP = 0.05  # mm am Radius: so viel dicker als die Schneide darf der Schaft sein (_in_eigener_nut)
KNAPP_STELLEN = 200  # so viele Stellen rechnet _in_eigener_nut höchstens
GLEICH = 0.01  # mm: So viel tiefer muss eine Stelle sein, um die schlimmste zu werden
GROB = 4  # Zellen je Seite einer groben Zelle
FEIN_AB = 300  # so viele Stellen, die das grobe Raster offen lässt: erst noch das feine (hoechstes)
BLOCK = 20000  # so viele Stellen (je rm.TEILSCHRITT Weg eine) auf einmal
KNOTEN_HOECHSTENS = 1500  # halbierte Blöcke je Operation; danach gilt sie als nicht geprüft
GENAU_HOECHSTENS = 20000  # genau gerechnete Stellen je Operation; ebenso
QUER_ZAEHLT = 5  # der Kopf eines gewinkelten Halters (_tiefe_quer) kostet etwa so viel mehr
STREIFEN = 8  # so viele Rechtecke statt des einen um einen Zylinder (_Kasten.enger, enger_schraeg)
LEER = 1e-6  # mm: So wenig Material ist keins
HEBEL = 1.0  # mm: so weit springt der Halter je Schritt höchstens, wenn das Werkzeug schwenkt
HOECHSTENS = 300.0  # mm: weiter heraus schlägt es nicht vor (kollision.AUSSPANNUNG_HOECHSTENS)
DREHUNG = 2.0  # Grad: ein größerer Schwenk in einem Stück ist keine Gerade (schraeg_abtrag)
FLACH = 0.2  # flacher (Richtung z) sagt ein Höhenfeld nichts mehr (schraeg_abtrag.FLACHSTE_ACHSE)

LAGEN_HOECHSTENS = (
    1000  # so viele Stellungen eines gewinkelten Halters (kollision._aufnahme_im_teil)
)

# Warum nicht (ganz) geprüft:
ZU_VIEL, SEITE, GEWINKELT, FEHLER = "zu_viel", "seite", "gewinkelt", "fehler"
# Was zusammen gemeldet wird: der Hals beim Schaft, die Nase der Spindel beim Halter – beide rücken
# mit, wenn das Werkzeug weiter ausgespannt wird.
HALTER, SCHAFT = "halter", "schaft"


@dataclass
class Zylinder:
    """Ein Stück des Werkzeugs über der Schneide, gezählt ab der Spitze. `laengs`: Es liegt auf der
    Werkzeugachse, von `von` bis `bis`; sonst (der Kopf eines gewinkelten Halters) gelten `p0` und
    `p1`, in den Richtungen der Aufnahme."""

    gruppe: str
    art: str  # kollision.HALS, SCHAFT oder HALTER; bei der Spindel ihr Name
    radius: float
    laengs: bool
    von: float = 0.0
    bis: float = 0.0
    p0: tuple = ()
    p1: tuple = ()
    achse: tuple = (0.0, 0.0, 1.0)  # die Werkzeugachse, in den Richtungen der Aufnahme


@dataclass
class Fund:
    """Die schlimmste Stelle einer Operation: so tief (mm, längs der Werkzeugachse) steckt das Stück
    `art` auf dem Weg zur Station `station` im Rohteil, beim Anteil `t` dieses Wegs."""

    tiefe: float
    art: str
    station: int
    t: float
    stelle: tuple  # im Job
    auch: str = ""  # auch dieses Stück (kollision.SCHAFT … HALTER) steckt in der Operation darin
    # Halter: um so viel (mm) weiter ausgespannt ist er überall frei (_ausspannung) …
    mehr: float = 0.0
    mehr_hilft: bool | None = None  # … und der Schaft dann auch; None: unbekannt


def zylinder(masse, laenge, halter, schneidradius, spiel=SPIEL, nase=(), dicker=SPIEL):
    """[Zylinder] – Hals, Schaft und Halter, soweit sie dicker sind als die Schneide (um mehr als
    `dicker`; `laenge`: von der Aufnahme bis zur Spitze), je um `spiel` dünner. Ein Kegel des Halters
    in Stufen, die höchstens SPIEL zu dick sind: Mit SPIEL dünner gerechnet liegt jede im Halter.
    `nase`: ((Name, von, bis, Radius), …) – die Spindel, ab der Ebene der Aufnahme."""
    from . import halter as hl
    from . import kollision as kb

    lage = hl.lage(halter).toMatrix() if halter is not None and halter.gewinkelt else None

    def punkt(p):
        if lage is None:
            return np.array(p, dtype=float)
        import FreeCAD

        return np.array(tuple(lage.multiply(FreeCAD.Vector(*p))), dtype=float)

    spitze = punkt((0.0, 0.0, -laenge))
    achse = punkt((0.0, 0.0, 1.0)) - punkt((0.0, 0.0, 0.0))
    ergebnis = []
    for art, teile in kb.werkzeugkapseln(masse, laenge, halter, SPIEL).items():
        if art not in (kb.HALS, kb.SCHAFT, kb.HALTER):
            continue
        gruppe = HALTER if art == kb.HALTER else SCHAFT
        for p0, p1, r, _flach in teile:
            if r <= schneidradius + dicker:
                continue
            v0, v1 = np.array(p0, dtype=float) - spitze, np.array(p1, dtype=float) - spitze
            quer = max(np.linalg.norm(np.cross(v0, achse)), np.linalg.norm(np.cross(v1, achse)))
            von, bis = sorted((float(v0 @ achse), float(v1 @ achse)))
            ergebnis.append(
                Zylinder(
                    gruppe, art, r - spiel, bool(quer < 1e-6), von, bis, tuple(v0), tuple(v1),
                    tuple(achse),
                )
            )  # fmt: skip
    for name, von, bis, r in nase if lage is None else ():
        if r > schneidradius + dicker:
            ergebnis.append(Zylinder(HALTER, name, r - spiel, True, laenge + von, laenge + bis))
    return _bis_oben(ergebnis)


def _bis_oben(teile):
    """Dieselben Körper, aber jedes Stück reicht hinauf, soweit alles darüber mindestens so dick ist.
    Zusammen sind sie gleich groß. Für sich allein aber sagte eine Stufe zu wenig: Was schräg gesehen
    erst die Stufe über ihr berührt, trifft sie selbst, sobald der Halter zurückgeht."""
    for z in teile:
        weiter = z.laengs
        while weiter:
            oben = max(
                (
                    o.bis
                    for o in teile
                    if o.laengs
                    and o.gruppe == z.gruppe
                    and o.von <= z.bis + 1e-6
                    and o.radius >= z.radius - 1e-9
                ),
                default=z.bis,
            )
            weiter = oben > z.bis + 1e-9
            z.bis = max(z.bis, oben)
    return teile


def _vorsichtig(teile, stand, block):
    """Die Stücke des Halters für die nötige Ausspannung: so weit die Achse hinab verlängert, wie der
    Rand des Materials ungenau ist (WEITER und SPIEL, quer). Ein Kegel ist unten so dick wie sonst
    erst weiter oben; schräg reicht die Unterkante tiefer. Dicker als der Halter wird keins."""
    laengs = sorted((z for z in teile if z.laengs), key=lambda z: z.von)
    ergebnis, schraege = [], stand.schraege(block)
    for z in teile:
        neu, tan = copy.copy(z), schraege(z.radius)
        tiefer = SPIEL * tan + WEITER * tan / math.hypot(1.0, tan)
        if z.laengs:
            for o in reversed([o for o in laengs if o.von < z.von]):
                if o.radius < z.radius - WEITER - SPIEL or o.bis < neu.von - 1e-6:
                    break
                neu.von = o.von
            neu.von -= tiefer
        else:
            p0, p1, achse = (np.array(p) for p in (z.p0, z.p1, z.achse))
            cos = abs(float((p1 - p0) @ achse)) / max(float(np.linalg.norm(p1 - p0)), 1e-9)
            sin = max(math.sqrt(max(1.0 - cos * cos, 0.0)), FLACH)
            tiefer += (SPIEL + WEITER * cos) / sin
            neu.p0, neu.p1 = tuple(p0 - tiefer * achse), tuple(p1 - tiefer * achse)
        ergebnis.append(neu)
    return ergebnis


class _Stand:
    """Eine Kopie des Rohteils eines Abtrags, die mitfährt. `bahn`: je Station eine Zeile, wie der
    Abtrag sie fährt; dazwischen gerade."""

    def __init__(self, abtrag):
        self.abtrag = abtrag
        self.operation = np.asarray(abtrag.operation)
        self.hebel = 0.0  # so weit über der Spitze liegt das Ende der Zylinder, die gerade zählen
        self._tafeln = {}

    def kopie(self):
        neu = copy.copy(self)
        neu.koerper = copy.copy(self.koerper)
        setattr(neu.koerper, self.FELD, self.feld().copy())
        neu._tafeln = {}
        return neu

    def unterkante(self, z, spitze, achse):
        """Wie hoch der tiefste Punkt des Zylinders `z` (längs der Werkzeugachse) liegt, gemessen wie
        das Feld: im Kasten längs z, an der Stange längs des Werkzeugs."""
        steil = self.steigung(achse)
        hoehe = spitze[:, 2] if self.FELD == "h" else np.einsum("ij,ij->i", spitze, achse)
        rand = z.radius * np.sqrt(np.maximum(1.0 - steil * steil, 0.0))
        return hoehe + np.minimum(z.von * steil, z.bis * steil) - rand

    def feld(self):
        return getattr(self.koerper, self.FELD)

    def fahre(self, von, nach, nummern):
        for nummer in np.unique(nummern):
            k = nummern == nummer
            self._fahre(von[k], nach[k], int(nummer))
        self._tafeln = {}

    def hoechstes(self, i0, i1, j0, j1, grob=GROB):
        """Je Rechteck i0 … i1, j0 … j1 (Felder von Zellen, einschließlich) mindestens so hoch wie
        die höchste Zelle darin – aus Zellen von `grob` × `grob`, −inf neben dem Feld. Je Seite zwei
        überlappende Fenster, deren Breite eine Zweierpotenz ist (_tafel)."""
        n_i, n_j = self.feld().shape
        leer = (i1 < i0) | (j1 < j0) | (i1 < 0) | (i0 >= n_i) | (j1 < 0) | (j0 >= n_j)
        i0, i1 = np.clip(i0, 0, n_i - 1) // grob, np.clip(i1, 0, n_i - 1) // grob
        j0, j1 = np.clip(j0, 0, n_j - 1) // grob, np.clip(j1, 0, n_j - 1) // grob
        stufe_i = np.frexp(np.maximum(i1 - i0, 0) + 1)[1] - 1
        stufe_j = np.frexp(np.maximum(j1 - j0, 0) + 1)[1] - 1
        ergebnis = np.full(len(i0), -np.inf)
        for schluessel in np.unique(stufe_i * 64 + stufe_j):
            si, sj = divmod(int(schluessel), 64)
            k = np.flatnonzero((stufe_i == si) & (stufe_j == sj) & ~leer)
            if not len(k):
                continue
            tafel = self._tafel(si, sj, grob)
            a, b, c, d = i0[k], i1[k] - 2**si + 1, j0[k], j1[k] - 2**sj + 1
            ergebnis[k] = np.maximum(
                np.maximum(tafel[a, c], tafel[b, c]), np.maximum(tafel[a, d], tafel[b, d])
            )
        return ergebnis

    def _tafel(self, si, sj, grob):
        """Das höchste in 2^si × 2^sj groben Zellen ab (i, j)."""
        tafel = self._tafeln.get((si, sj, grob))
        if tafel is not None:
            return tafel
        if si == 0 and sj == 0:
            feld = self.feld()
            n_i, n_j = (-(-n // grob) for n in feld.shape)
            voll = np.full((n_i * grob, n_j * grob), -np.inf)
            voll[: feld.shape[0], : feld.shape[1]] = feld
            tafel = voll.reshape(n_i, grob, n_j, grob).max(axis=(1, 3))
        else:
            quer = si == 0
            davor = self._tafel(si, sj - 1, grob) if quer else self._tafel(si - 1, sj, grob)
            weit = 2 ** (sj - 1) if quer else 2 ** (si - 1)
            tafel = davor.copy()
            if quer and weit < tafel.shape[1]:
                np.maximum(tafel[:, :-weit], davor[:, weit:], out=tafel[:, :-weit])
            elif not quer and weit < tafel.shape[0]:
                np.maximum(tafel[:-weit], davor[weit:], out=tafel[:-weit])
        self._tafeln[(si, sj, grob)] = tafel
        return tafel


class _Kasten(_Stand):
    """Das Höhenfeld (QuaderAbtrag, SchraegAbtrag): Strahlen senkrecht."""

    FELD = "h"

    def __init__(self, abtrag):
        super().__init__(abtrag)
        q = abtrag.quader
        self.koerper = rm.Quader(*q.gitter())
        self.koerper.anfang = q.anfang
        if hasattr(q, "anfang_umgespannt"):
            # Was die Aufspannungen davor übrig ließen, ist etwas zu hoch gerechnet.
            self.koerper.anfang = np.where(
                q.anfang < q.z_bis, np.maximum(q.anfang - rm.ANFANG_VORBEHALT, q.z_von), q.z_bis
            )
        self.koerper.zuruecksetzen()
        achsen = getattr(abtrag, "achsen", None)
        self.schraeg = achsen is not None
        self.bahn = np.hstack([abtrag.punkte, achsen]) if self.schraeg else abtrag.punkte
        if self.schraeg:
            # Wie bei den Eilgängen: Der Vorschub nimmt über die ganze Länge des Werkzeugs weg.
            lang = math.dist((q.x[0], q.y[0], q.z_von), (q.x[-1], q.y[-1], q.z_bis))
            self._lang = {n: (r, tief + lang, k) for n, (r, tief, k) in abtrag.koerper.items()}

    def _fahre(self, von, nach, nummer):
        if not self.schraeg:
            self.koerper.fahre_stuecke(von, nach, self.abtrag.fraeser[nummer])
            return
        from . import schraeg_abtrag as sa

        # _abtragen fährt von Station k − 1 nach k: hier je Stück ein Paar.
        paare = np.stack([von, nach], axis=1).reshape(-1, 6)
        achsen = paare[:, 3:] / np.linalg.norm(paare[:, 3:], axis=1)[:, None]
        n = len(paare)
        sa._abtragen(
            self.koerper, paare[:, :3], achsen, np.full(n, nummer), np.ones(n, dtype=bool),
            {nummer: self.abtrag.fraeser[nummer]}, {nummer: self._lang[nummer]},
            np.arange(1, n, 2),
        )  # fmt: skip

    def lage(self, zeilen):
        """(Spitze, Werkzeugachse zur Aufnahme) je Zeile der Bahn, im Job."""
        if not self.schraeg:
            achse = np.zeros((len(zeilen), 3))
            achse[:, 2] = 1.0
            return zeilen, achse
        return zeilen[:, :3], zeilen[:, 3:] / np.linalg.norm(zeilen[:, 3:], axis=1)[:, None]

    def steigung(self, achse):
        """Wie viel der Werkzeugachse aus dem Material heraus zeigt."""
        return achse[:, 2]

    def schraege(self, block):
        """Je Radius eines Zylinders (hier gleich): der Tangens der größten Neigung des Werkzeugs im
        Block, soweit das Feld sie kennt."""
        if not self.schraeg:
            return lambda _radius: 0.0
        steil = self.lage(np.vstack([block.von, block.nach]))[1][:, 2]
        steil = steil[steil >= FLACH]
        flachste = float(steil.min()) if len(steil) else 1.0
        tan = math.sqrt(max(1.0 - flachste * flachste, 0.0)) / flachste
        return lambda _radius: tan

    def enger(self, c0, radius, grob):
        """Mindestens so hoch wie das höchste Material unter der Kreisscheibe eines senkrechten
        Zylinders: Neben der Wand einer Tasche liegt im Rechteck um ihn noch Rohteil, das er nicht
        erreicht. STREIFEN Rechtecke, zusammen kaum mehr als der Kreis."""
        q = self.koerper
        oben = np.full(len(c0), -np.inf)
        grenzen = np.linspace(-radius, radius, STREIFEN + 1)
        for y0, y1 in zip(grenzen, grenzen[1:], strict=False):
            nah = 0.0 if y0 < 0.0 < y1 else min(abs(y0), abs(y1))
            halb = math.sqrt(max(radius * radius - nah * nah, 0.0))
            i0 = np.ceil((c0[:, 0] - halb - q.x[0]) / q._schritt - 1e-9).astype(np.int64)
            i1 = np.floor((c0[:, 0] + halb - q.x[0]) / q._schritt + 1e-9).astype(np.int64)
            j0 = np.ceil((c0[:, 1] + y0 - q.y[0]) / q._schritt - 1e-9).astype(np.int64)
            j1 = np.floor((c0[:, 1] + y1 - q.y[0]) / q._schritt + 1e-9).astype(np.int64)
            oben = np.maximum(oben, self.hoechstes(i0, i1, j0, j1, grob))
        return oben

    def enger_schraeg(self, c0, achse, radius, grob):
        """Wie tief ein schräger Zylinder ab c0 längs `achse` höchstens steckt, −inf: gar nicht. Auf
        der Seite, nach der er sich neigt, ist er am tiefsten – STREIFEN quer dazu, je mit dem
        höchsten Material darin. In einem Streifen bis w (waagrecht ab c0, dorthin) liegt ein
        Punkt der Höhe z um w · sin + (z − c0z) · cos über der Stirn des Zylinders."""
        q = self.koerper
        cos = np.maximum(achse[:, 2], 0.05)
        sin = np.hypot(achse[:, 0], achse[:, 1])
        hin = achse[:, :2] / np.maximum(sin, 1e-9)[:, None]
        quer = np.abs(hin[:, ::-1]) * radius
        unten = c0[:, 2] - radius * sin
        rand = radius * cos  # bis dorthin die Stirn, danach steigt der Mantel wieder an
        weit = np.maximum(float(self.feld().max()) - unten, 0.0) * sin / cos
        grenzen = [rand * w for w in np.linspace(-1.0, 1.0, STREIFEN + 1)]
        grenzen += [rand + weit * w for w in np.linspace(0.0, 1.0, STREIFEN // 2 + 1)[1:]]
        kann = np.full(len(c0), -np.inf)
        for n, (w0, w1) in enumerate(zip(grenzen, grenzen[1:], strict=False)):
            ecken = np.stack([hin * w0[:, None], hin * w1[:, None]])
            von = (c0[:, :2] + ecken.min(axis=0) - quer - (q.x[0], q.y[0])) / q._schritt
            bis = (c0[:, :2] + ecken.max(axis=0) + quer - (q.x[0], q.y[0])) / q._schritt
            von, bis = np.ceil(von - 1e-9).astype(np.int64), np.floor(bis + 1e-9).astype(np.int64)
            oben = self.hoechstes(von[:, 0], bis[:, 0], von[:, 1], bis[:, 1], grob)
            tief = w1 * sin + (oben - c0[:, 2]) * cos
            if n >= STREIFEN:  # unter dem Mantel
                tief = np.where(
                    oben > unten + (w0 - rand) * cos / np.maximum(sin, 1e-9), tief, -np.inf
                )
            kann = np.maximum(kann, tief)
        return kann

    def kasten(self, c0, c1, radius, achse):
        """Je Zylinder von c0 nach c1: die Zellen, über denen er liegt, und sein tiefster Punkt –
        gekürzt, wo er längst über allem ist. `achse`: die des Werkzeugs, für die Stange."""
        d = c1 - c0
        lang = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        d = d / lang[:, None]
        rand = radius * np.sqrt(np.maximum(1.0 - d * d, 0.0))
        hoch = float(self.feld().max())
        with np.errstate(divide="ignore", invalid="ignore"):
            bis = np.where(d[:, 2] > 1e-9, (hoch + rand[:, 2] - c0[:, 2]) / d[:, 2], np.inf)
        ende = c0 + np.clip(bis, 0.0, lang)[:, None] * d
        unten, oben = np.minimum(c0, ende) - rand, np.maximum(c0, ende) + rand
        q = self.koerper
        i0 = np.ceil((unten[:, 0] - q.x[0]) / q._schritt - 1e-9).astype(np.int64)
        i1 = np.floor((oben[:, 0] - q.x[0]) / q._schritt + 1e-9).astype(np.int64)
        j0 = np.ceil((unten[:, 1] - q.y[0]) / q._schritt - 1e-9).astype(np.int64)
        j1 = np.floor((oben[:, 1] - q.y[0]) / q._schritt + 1e-9).astype(np.int64)
        return i0, i1, j0, j1, unten[:, 2]

    def strahlen(self, i0, i1, j0, j1, ueber):
        """(Anfang (n, 3), Richtung (n, 3), bis wohin Material steht) – die Zellen im Rechteck, die
        höher stehen als `ueber`."""
        q = self.koerper
        i0, j0 = max(i0, 0), max(j0, 0)
        ueber = max(ueber, q.z_von + LEER)  # wo nichts mehr steht, ist auch am Boden nichts
        i, j = np.nonzero(q.h[i0 : i1 + 1, j0 : j1 + 1] > ueber)
        i, j = i + i0, j + j0
        anfang = np.stack([q.x[i], q.y[j], np.full(len(i), q.z_von)], axis=1)
        richtung = np.broadcast_to(np.array([0.0, 0.0, 1.0]), anfang.shape)
        return anfang, richtung, q.h[i, j] - q.z_von


class _Rund(_Stand):
    """Die Stange (Abtrag): Strahlen aus der Drehmitte."""

    FELD = "r"

    def __init__(self, abtrag):
        super().__init__(abtrag)
        self.koerper = rm.Stange(*abtrag.stange.gitter())
        self.bahn = abtrag._punkte
        self.rahmen = np.array(vh.rahmen(abtrag.laengs, abtrag.radial), dtype=float)

    def _fahre(self, von, nach, nummer):
        self.koerper.fahre_stuecke(von, nach, self.abtrag.fraeser[nummer])

    def lage(self, zeilen):
        laengs, u, v = self.rahmen
        a, r, q = zeilen[:, 0:1], zeilen[:, 1:2], zeilen[:, 3:4]
        phi = np.radians(zeilen[:, 2:3])
        u_phi = u * np.cos(phi) + v * np.sin(phi)
        v_phi = v * np.cos(phi) - u * np.sin(phi)
        return a * laengs + r * u_phi + q * v_phi, u_phi

    def steigung(self, achse):
        return np.ones(len(achse))

    def schraege(self, block):
        """Je Radius eines Zylinders: der Tangens, unter dem die Stange neben ihm abfällt – steht er
        quer versetzt (Y), berührt sie ihn an seiner Seite."""
        quer = float(np.abs(np.concatenate([block.von[:, 3], block.nach[:, 3]])).max())

        def tan(radius):
            neben = min(max(quer - radius, 0.0) / max(self.koerper.radius, 1e-9), 0.95)
            return neben / math.sqrt(1.0 - neben * neben)

        return tan

    def kasten(self, c0, c1, radius, achse):
        """Wie im Kasten, gemessen längs der Werkzeugachse `achse`, die von der Drehmitte weg zeigt:
        Tiefer als `unten` reicht kein Punkt des Zylinders."""
        laengs, u, v = self.rahmen
        phi = np.arctan2(achse @ v, achse @ u)
        d = c1 - c0
        d = d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        a0, a1 = c0 @ laengs, c1 @ laengs
        rand_a = radius * np.sqrt(np.maximum(1.0 - (d @ laengs) ** 2, 0.0))
        h0, h1 = np.einsum("ij,ij->i", c0, achse), np.einsum("ij,ij->i", c1, achse)
        neigung = np.einsum("ij,ij->i", d, achse)
        unten = np.minimum(h0, h1) - radius * np.sqrt(np.maximum(1.0 - neigung**2, 0.0))
        # Ein Strahl neben der Werkzeugrichtung ist höchstens r · cos Δ hoch.
        r_max = max(float(self.feld().max()), 1e-9)
        delta = np.arccos(np.clip(unten / r_max, -1.0, 1.0))
        s = self.koerper
        i0 = np.ceil((np.minimum(a0, a1) - rand_a - s.a[0]) / s._schritt_a - 1e-9)
        i1 = np.floor((np.maximum(a0, a1) + rand_a - s.a[0]) / s._schritt_a + 1e-9)
        n = len(s.phi)
        j0 = np.floor(np.mod(phi, 2 * math.pi) / s._schritt_phi - delta / s._schritt_phi)
        j1 = j0 + np.ceil(2 * delta / s._schritt_phi) + 1
        # Eine volle Umdrehung reicht; das Feld steht dreimal nebeneinander (_tafel).
        j1 = np.minimum(j1, j0 + n - 1)
        return (*(w.astype(np.int64) for w in (i0, i1, j0 + n, j1 + n)), unten)

    def hoechstes(self, i0, i1, j0, j1):
        koerper = self.koerper
        breit = copy.copy(koerper)
        if not self._tafeln:
            breit.r = np.hstack([koerper.r] * 3)
            self._breit = breit
        self.koerper = self._breit
        try:
            return super().hoechstes(i0, i1, j0, j1)
        finally:
            self.koerper = koerper

    def strahlen(self, i0, i1, j0, j1, ueber):
        s = self.koerper
        i0, i1 = max(i0, 0), min(i1, len(s.a) - 1)
        spalten = np.arange(j0, j1 + 1) % len(s.phi)
        ueber = max(ueber, LEER)
        i, j = np.nonzero(s.r[i0 : i1 + 1][:, spalten] > ueber)
        i, j = i + i0, spalten[j]
        laengs, u, v = self.rahmen
        phi = s.phi[j][:, None]
        return s.a[i][:, None] * laengs, u * np.cos(phi) + v * np.sin(phi), s.r[i, j]


@dataclass
class _Block:
    """Stücke der Bahn, der Reihe nach: von … nach (Zeilen wie _Stand.bahn), die Station, zu der
    jedes gehört, und seinen Anteil t0 … t1 des Wegs dorthin."""

    von: np.ndarray
    nach: np.ndarray
    station: np.ndarray
    t0: np.ndarray
    t1: np.ndarray

    def __len__(self):
        return len(self.von)

    def teil(self, a, b):
        felder = (self.von, self.nach, self.station, self.t0, self.t1)
        return _Block(*(f[a:b] for f in felder))

    def halbiert(self):
        """Das einzige Stück in zwei Hälften."""
        mitte, t = (self.von + self.nach) / 2, (self.t0 + self.t1) / 2
        return (
            _Block(self.von, mitte, self.station, self.t0, t),
            _Block(mitte, self.nach, self.station, t, self.t1),
        )

    def schritte(self, stand):
        """Je Stück so viele Schritte, dass die Spitze höchstens rm.TEILSCHRITT weit springt und
        beim Schwenken der Halter höchstens HEBEL."""
        (p0, a0), (p1, a1) = stand.lage(self.von), stand.lage(self.nach)
        weg = np.linalg.norm(p1 - p0, axis=1) / rm.TEILSCHRITT
        weg = np.maximum(weg, stand.hebel * np.linalg.norm(a1 - a0, axis=1) / HEBEL)
        return np.maximum(1, np.ceil(weg - 1e-9)).astype(np.int64)


class _Operation:
    """Eine Operation: ihre Zylinder, die Stellen auf der Bahn und das Schlimmste je Gruppe."""

    def __init__(self, stand, teile, richtungen):
        self.stand = stand
        self.teile = teile
        self.richtungen = richtungen  # Stationen -> 3 × 3 der Aufnahme im Job; None: alles längs
        self.zu_viel = False
        self.seite = False  # irgendwo steht das Werkzeug zu flach für das Höhenfeld im Material
        self.tiefste = {}  # Gruppe -> Fund
        self.offen = []  # Blöcke davor, die der Stand noch nicht gefahren ist
        self.knoten = self.genau = 0

    def grenze(self, gruppe):
        fund = self.tiefste.get(gruppe)
        return TOLERANZ if fund is None else fund.tiefe + GLEICH

    def stellen(self, block):
        """(Spitze, Achse, Stück, Anteil im Stück) – am Ende jedes Schritts."""
        n = block.schritte(self.stand)
        stueck = np.repeat(np.arange(len(block)), n)
        davor = np.repeat(np.cumsum(n) - n, n)
        t = (np.arange(len(stueck)) - davor + 1) / n[stueck]
        zeilen = block.von[stueck] + t[:, None] * (block.nach[stueck] - block.von[stueck])
        spitze, achse = self.stand.lage(zeilen)
        return spitze, achse, stueck, t

    def _enden(self, z, spitze, achse, station, anteil):
        """Wo der Zylinder an diesen Stellen liegt: (c0, c1)."""
        if z.laengs:
            return spitze + z.von * achse, spitze + z.bis * achse
        vor, hier = self.richtungen(np.maximum(station - 1, 0)), self.richtungen(station)
        ergebnis = []
        for p in (z.p0, z.p1):
            a, b = vor @ np.array(p), hier @ np.array(p)
            ergebnis.append(spitze + a + anteil[:, None] * (b - a))
        return tuple(ergebnis)

    def suche(self, block, stand, merken):
        """Steckt im Block etwas tiefer im Material `stand` als das Schlimmste bisher? Ohne `merken`
        hört es bei der ersten Stelle auf; mit wird das Tiefste das neue Schlimmste."""
        spitze, achse, stueck, t = self.stellen(block)
        station = block.station[stueck]
        anteil = block.t0[stueck] + t * (block.t1[stueck] - block.t0[stueck])
        steil = stand.steigung(achse)
        flach = steil < FLACH
        senkrecht = stand.FELD == "h" and bool((steil > 1.0 - 1e-9).all())
        hoch = float(stand.feld().max())
        gefunden = False
        for z in self.teile:
            grenze = self.grenze(z.gruppe)
            wahl = slice(None)
            if z.laengs:  # das meiste fällt hier schon weg
                wahl = np.flatnonzero(stand.unterkante(z, spitze, achse) < hoch)
                if not len(wahl):
                    continue
            p, a = spitze[wahl], achse[wahl]
            c0, c1 = self._enden(z, p, a, station[wahl], anteil[wahl])
            i0, i1, j0, j1, unten = stand.kasten(c0, c1, z.radius, a)
            nah = np.flatnonzero(hoch > unten + grenze * np.minimum(steil[wahl], 1.0))
            if not len(nah):
                continue
            oben = stand.hoechstes(i0[nah], i1[nah], j0[nah], j1[nah])
            zu, liegt = steil[wahl][nah], flach[wahl][nah]
            with np.errstate(divide="ignore", invalid="ignore"):
                # So tief höchstens: Um so viel zurück, und der tiefste Punkt ist über dem höchsten.
                kann = np.where(zu > 0.05, (oben - unten[nah]) / zu, np.inf)
            kann = np.where(oben > unten[nah], kann, -np.inf)
            if liegt.any():
                # Was ein Werkzeug von der Seite wegnimmt, zeigt kein Höhenfeld: nicht zu sagen.
                self.seite |= bool((liegt & (kann > grenze)).any())
                kann[liegt] = -np.inf
            if senkrecht and z.laengs:
                for grob, ab in ((GROB, 0), (1, FEIN_AB)):
                    mehr = np.flatnonzero(kann > grenze)
                    if len(mehr) > ab:
                        k = nah[mehr]
                        kann[mehr] = stand.enger(c0[k], z.radius, grob) - unten[k]
            elif stand.FELD == "h" and z.laengs:
                for grob, ab in ((GROB, 0), (1, FEIN_AB)):
                    mehr = np.flatnonzero(kann > grenze)
                    if len(mehr) > ab:
                        k = nah[mehr]
                        genauer = stand.enger_schraeg(c0[k], a[k], z.radius, grob)
                        kann[mehr] = np.minimum(kann[mehr], genauer)
            reihe = np.argsort(-kann, kind="stable")
            for gerechnet, m in enumerate(reihe):
                if kann[m] <= grenze:
                    break
                k = nah[m]
                self.genau += 1 if z.laengs else QUER_ZAEHLT
                if self.genau > GENAU_HOECHSTENS:
                    raise ZuViel
                if gerechnet % 200 == 199:
                    uhren.atmen()  # nur in uhren.atmend(): das Fenster zeichnet neu
                strahlen = stand.strahlen(
                    int(i0[k]), int(i1[k]), int(j0[k]), int(j1[k]), float(unten[k])
                )
                treffer = _tiefe(z, strahlen, p[k], a[k], c0[k], c1[k], grenze)
                if treffer is None or treffer[0] <= grenze:
                    continue
                gefunden = True
                if not merken:
                    return True
                self.tiefste[z.gruppe] = Fund(
                    treffer[0], z.art, int(station[wahl][k]), float(anteil[wahl][k]), treffer[1]
                )
                grenze = self.grenze(z.gruppe)
        return gefunden

    def fahre_offene(self):
        if self.offen:
            for nummer, block in self.offen:
                self.stand.fahre(block.von, block.nach, np.full(len(block), nummer))
            self.offen.clear()

    def pruefe(self, block, nummer):
        """Prüft den Block; danach ist er gefahren oder steht in `offen`."""
        uhren.atmen()
        self.knoten += 1
        if self.knoten > KNOTEN_HOECHSTENS:
            raise ZuViel
        if not self.suche(block, self.stand, False):
            self.offen.append((nummer, block))
            return
        if self.offen:
            self.fahre_offene()
            if not self.suche(block, self.stand, False):
                self.offen.append((nummer, block))
                return
        # Vorher steht dort noch etwas. Was nach dem ganzen Block noch steht, stand auch dabei.
        danach = self.stand.kopie()
        danach.fahre(block.von, block.nach, np.full(len(block), nummer))
        self.suche(block, danach, True)
        fertig = len(block) == 1 and block.schritte(self.stand)[0] == 1
        if fertig or not self.suche(block, self.stand, False):
            self.stand = danach
            return
        if len(block) == 1:
            haelften = block.halbiert()
        else:
            mitte = len(block) // 2
            haelften = block.teil(0, mitte), block.teil(mitte, len(block))
        for haelfte in haelften:
            self.pruefe(haelfte, nummer)


class ZuViel(Exception):
    """Zu viele Blöcke oder Stellen – die Operation gilt als nicht geprüft."""


def _tiefe(z, strahlen, spitze, achse, c0, c1, grenze):
    """(Tiefe längs der Werkzeugachse in mm, die Stelle) – wie tief der Zylinder an dieser Stelle im
    Material auf den `strahlen` steckt; None, wo er frei ist."""
    anfang, richtung, bis = strahlen
    if not len(bis):
        return None
    if not z.laengs:
        return _tiefe_quer(z, anfang, richtung, bis, achse, c0, c1, grenze)
    von_t, bis_t = _im_mantel(anfang, richtung, bis, c0, achse, z.radius)
    s = (anfang - spitze) @ achse
    ds = richtung @ achse
    s0, s1 = s + von_t * ds, s + bis_t * ds
    drin = (bis_t >= von_t) & (np.minimum(s0, s1) < z.bis)
    tiefe = np.where(drin, np.maximum(s0, s1) - z.von, -np.inf)
    k = int(np.argmax(tiefe))
    if tiefe[k] <= 0:
        return None
    wo = bis_t[k] if s1[k] >= s0[k] else von_t[k]
    return float(tiefe[k]), tuple(float(w) for w in anfang[k] + wo * richtung[k])


def _im_mantel(anfang, richtung, bis, c, d, radius):
    """Je Strahl das Stück (von, bis) seines Materials, das näher als `radius` an der Geraden durch
    `c` in Richtung `d` liegt – leer: bis < von."""
    w = anfang - c
    w = w - np.outer(w @ d, d)
    quer = richtung - np.outer(richtung @ d, d)
    a = np.einsum("ij,ij->i", quer, quer)
    b = np.einsum("ij,ij->i", w, quer)
    c2 = np.einsum("ij,ij->i", w, w) - radius * radius
    gerade = a < 1e-12  # der Strahl läuft längs: ganz darin oder gar nicht
    wurzel = np.sqrt(np.maximum(b * b - a * c2, 0.0))
    a = np.where(gerade, 1.0, a)
    von_t = np.where(gerade, 0.0, np.maximum((-b - wurzel) / a, 0.0))
    bis_t = np.where(gerade, bis, np.minimum((-b + wurzel) / a, bis))
    trifft = np.where(gerade, c2 <= 0.0, b * b >= a * c2)
    return von_t, np.where(trifft, bis_t, von_t - 1.0)


def _tiefe_quer(z, anfang, richtung, bis, achse, c0, c1, grenze):
    """_tiefe() für den Kopf eines gewinkelten Halters: Er liegt nicht längs der Werkzeugachse. Wie
    weit er zurück müsste, sucht es durch Halbieren."""
    lang = float(np.linalg.norm(c1 - c0))
    d = (c1 - c0) / lang

    def steckt(zurueck):
        c = c0 + zurueck * achse
        von_t, bis_t = _im_mantel(anfang, richtung, bis, c, d, z.radius)
        s, ds = (anfang - c) @ d, richtung @ d
        with np.errstate(divide="ignore", invalid="ignore"):
            t0, t1 = -s / ds, (lang - s) / ds
        steht = np.abs(ds) < 1e-12
        innen = (s >= 0.0) & (s <= lang)
        t0 = np.where(steht, np.where(innen, -np.inf, np.inf), t0)
        t1 = np.where(steht, np.where(innen, np.inf, -np.inf), t1)
        von_t = np.maximum(von_t, np.minimum(t0, t1))
        bis_t = np.minimum(bis_t, np.maximum(t0, t1))
        k = int(np.argmax(bis_t - von_t))
        return bool(bis_t[k] - von_t[k] > TOLERANZ), anfang[k] + bis_t[k] * richtung[k]

    if not steckt(0.0)[0] or not steckt(grenze)[0]:
        return None
    stelle = steckt(0.0)[1]
    unten, oben = grenze, HOECHSTENS + 1.0
    if steckt(oben)[0]:
        return oben, tuple(float(w) for w in stelle)
    while oben - unten > GLEICH / 2:
        mitte = (unten + oben) / 2
        if steckt(mitte)[0]:
            unten = mitte
        else:
            oben = mitte
    return oben, tuple(float(w) for w in stelle)


def stand_von(abtrag):
    """Die Kopie des Rohteils zum Mitfahren: die Stange oder der Kasten."""
    return _Rund(abtrag) if hasattr(abtrag, "stange") else _Kasten(abtrag)


def pruefen(abtrag, werkzeuge, richtungen=None, auslassen=()):
    """({Nummer: Fund}, {Nummer: Grund}) – je Operation die Stelle, an der Halter, Schaft oder Hals
    am tiefsten im Rohteil stecken, das dort noch steht; dazu die Operationen, die es nicht (ganz)
    prüfen konnte: ZU_VIEL, SEITE, GEWINKELT oder FEHLER.

    `werkzeuge`: {Nummer der Operation: (Maße, Länge, Halter)}, dazu als Viertes die Nase der Spindel
    (zylinder); `richtungen(nummer)` für gewinkelte Halter: eine Funktion Stationen → Drehung der
    Aufnahme im Job (n, 3, 3), oder None, wenn das nicht geht; `auslassen`: Operationen, die nur
    abtragen."""
    lauf = _Lauf(abtrag, werkzeuge, richtungen, auslassen)
    operation, gueltig = lauf.stand.operation, np.asarray(abtrag.gueltig)
    for nummer in dict.fromkeys(operation.tolist()):
        k = np.flatnonzero((operation == nummer) & gueltig)
        if nummer not in abtrag.fraeser or not len(k):
            continue
        block = _bahn(lauf.stand, k)
        lauf.bloecke.append((nummer, block))
        try:
            lauf.operation(nummer, block)
        except Exception as fehler:  # noqa: BLE001 – die anderen Operationen zählen trotzdem
            import FreeCAD

            FreeCAD.Console.PrintWarning(
                f"CAM-Addon: Halter im Rohteil, Operation {nummer}: {type(fehler).__name__}: {fehler}\n"
            )
            lauf.funde.pop(nummer, None)
            lauf.ungeprueft[nummer] = FEHLER
            lauf.offen.append((nummer, block))  # zweimal gefahren ändert nichts
    return lauf.funde, lauf.ungeprueft


class _Lauf:
    """pruefen(): das Rohteil, das von Operation zu Operation mitfährt, und was es fand."""

    def __init__(self, abtrag, werkzeuge, richtungen, auslassen):
        self.abtrag, self.werkzeuge = abtrag, werkzeuge
        self.richtungen, self.auslassen = richtungen, auslassen
        self.stand = stand_von(abtrag)
        self.offen = []  # (Nummer, Block), die der Stand noch nicht gefahren ist
        self.bloecke = []  # (Nummer, Block) aller Operationen bis hierher
        self.funde, self.ungeprueft = {}, {}

    def nachfahren(self):
        for n, stueck in self.offen:
            self.stand.fahre(stueck.von, stueck.nach, np.full(len(stueck), n))
        self.offen = []

    def operation(self, nummer, block):
        """Prüft eine Operation; danach ist ihr Block gefahren oder steht in `offen`."""
        werkzeug = self.werkzeuge.get(nummer) if nummer not in self.auslassen else None
        if werkzeug is None:
            self.offen.append((nummer, block))
            return
        teile, drehung, davor = _teile(self.abtrag, nummer, werkzeug), None, None
        if any(not z.laengs for z in teile):
            drehung = self.richtungen(nummer) if self.richtungen is not None else None
            if drehung is None:
                self.ungeprueft[nummer] = GEWINKELT
                self.offen.append((nummer, block))
                return
        if teile and _reicht_hinein(self.stand, block, teile):
            self.nachfahren()
            if _reicht_hinein(self.stand, block, teile):
                davor = self.stand.kopie()
        tiefste = {}
        if davor is None:
            self.offen.append((nummer, block))
        else:
            op = _laufen(self.stand, block, nummer, teile, drehung)
            if op.seite:
                self.ungeprueft[nummer] = SEITE
            if op.zu_viel:
                self.ungeprueft[nummer] = ZU_VIEL
            tiefste = op.tiefste
            self.stand, self.offen = op.stand, op.offen
        self.schmaler_schaft(nummer, block, werkzeug, tiefste)
        fund = _schlimmste(tiefste)
        if fund is None:
            return
        fund.mehr_hilft = False
        if SCHAFT not in tiefste:
            self.ausspannung(fund, davor, block, nummer, werkzeug, drehung)
        self.funde[nummer] = fund

    def schmaler_schaft(self, nummer, block, werkzeug, tiefste):
        """Ein Schaft, kaum dicker als die Schneide, in der eigenen Nut (_in_eigener_nut) – trägt ihn
        in `tiefste` ein, wenn er tiefer steckt als das, was dort schon steht."""
        stand = self.stand
        if stand.FELD != "h" or stand.schraeg:
            return
        radius = _schneidradius(self.abtrag, nummer, werkzeug)
        teile = [
            z
            for z in zylinder(*werkzeug[:3], radius, 0.0, dicker=KNAPP)
            if z.gruppe == SCHAFT and z.laengs and z.radius <= radius + SPIEL + WEITER
        ]
        if not teile or not _reicht_hinein(stand, block, teile):
            return
        self.nachfahren()
        for z in teile:
            grenze = tiefste[SCHAFT].tiefe + GLEICH if SCHAFT in tiefste else TOLERANZ
            fund = _in_eigener_nut(stand, self.abtrag, self.bloecke, block, z, radius, grenze)
            if fund is not None:
                tiefste[SCHAFT] = fund

    def ausspannung(self, fund, davor, block, nummer, werkzeug, drehung):
        """Trägt in den Fund am Halter ein, wie viel weiter das Werkzeug für die ganze Operation
        heraus müsste (`davor`: das Rohteil vor ihr) – und ob dann auch der Schaft frei ist, der dort
        steht, wo jetzt der Halter steckt. Es rückt nach, bis die Prüfung mit der neuen Länge frei ist:
        Hat der Halter oben eine dünnere Stelle, kann nach der ersten eine zweite Stufe anstoßen."""
        masse, laenge, halter, *nase = werkzeug
        fund.mehr_hilft, fund.mehr, bekannt = None, 0.0, {HALTER: fund}
        for _ in range(AUSSPANNEN_MAL):
            weiter = _teile(self.abtrag, nummer, (masse, laenge + fund.mehr, halter, *nase))
            teile = _vorsichtig([z for z in weiter if z.gruppe == HALTER], davor, block)
            op = _laufen(davor.kopie(), block, nummer, teile, drehung, bekannt)
            if op.zu_viel:
                return
            if HALTER not in op.tiefste:
                break
            fund.mehr += op.tiefste[HALTER].tiefe
            bekannt = None
            if fund.mehr > HOECHSTENS:
                fund.mehr_hilft = False
                return
        else:
            return
        schaft = [z for z in weiter if z.gruppe == SCHAFT]
        tiefste = {}
        if schaft:
            op = _laufen(davor, block, nummer, schaft, drehung)
            if op.zu_viel:
                return
            tiefste = op.tiefste
        self.schmaler_schaft(nummer, block, (masse, laenge + fund.mehr, halter), tiefste)
        fund.mehr_hilft = SCHAFT not in tiefste


def _in_eigener_nut(stand, abtrag, bloecke, block, z, schneidradius, grenze):
    """Der Fund, wenn der Schaft `z` (kaum dicker als die Schneide) tiefer als `grenze` in Material
    steckt, das nach der Operation noch steht – sonst None. Nur senkrecht am Kasten. Das Raster ist
    dafür zu grob: Es nennt nur die Stellen, an denen neben der Schneide noch etwas höher steht. Dort
    rechnet es auf einem Kreis knapp innerhalb des Schafts (KNAPP) aus den Bahnen selbst, wie hoch das
    Material ist; mit einer Wand, die um das Aufmaß weiter weg steht, ist er frei."""
    ring = z.radius - min(KNAPP, (z.radius - schneidradius) / 2)
    reicht = z.radius + WEITER
    orte = []
    for stueck in _bloecke(block, stand):
        uhren.atmen()
        spitze, _achse, nr, t = _Operation(stand, [z], None).stellen(stueck)
        c0 = spitze + (0.0, 0.0, z.von)
        kann = np.full(len(c0), np.inf)
        for grob in (GROB, 1):
            k = np.flatnonzero(kann > grenze)
            kann[k] = stand.enger(c0[k], reicht, grob) - c0[k, 2]
        k = np.flatnonzero(kann > grenze)
        anteil = stueck.t0[nr] + t * (stueck.t1[nr] - stueck.t0[nr])
        orte.append(np.column_stack([kann[k], c0[k], stueck.station[nr[k]], anteil[k]]))
        # Die tiefsten zuerst, je Millimeter eine: Nebeneinander sehen sie dieselbe Wand.
        alle = np.vstack(orte)
        alle = alle[np.argsort(-alle[:, 0], kind="stable")]
        erste = np.unique(np.rint(alle[:, 1:4]).astype(np.int64), axis=0, return_index=True)[1]
        orte = [alle[np.sort(erste)[:KNAPP_STELLEN]]]
    fund = None
    winkel = np.linspace(0.0, 2 * math.pi, max(24, math.ceil(4 * math.pi * ring)), endpoint=False)
    kreis = ring * np.stack([np.cos(winkel), np.sin(winkel)], axis=1)
    for kann, x, y, unten, station, t in orte[0] if orte else ():
        if kann <= grenze:
            break
        uhren.atmen()
        punkte = kreis + (x, y)
        hoehen = _hoehen(stand.koerper, abtrag, bloecke, punkte, unten + grenze)
        n = int(np.argmax(hoehen))
        if hoehen[n] - unten > grenze:
            tiefe = float(hoehen[n] - unten)
            stelle = (float(punkte[n, 0]), float(punkte[n, 1]), float(hoehen[n]))
            fund = Fund(tiefe, z.art, int(station), float(t), stelle)
            grenze = tiefe + GLEICH
    return fund


def _hoehen(quader, abtrag, bloecke, punkte, ueber):
    """Wie hoch das Material an den `punkte` (n, 2) nach allen `bloecke` noch steht, ohne Raster: Je
    Stück der Bahn zählt der Abstand zu ihm, nicht der einer Zelle. Vom Anfang (umgespannt, ein
    rundes Rohteil) kennt es nur die Zellen: die niedrigste der vier um den Punkt. Was nicht höher
    als `ueber` steht, rechnet es nicht zu Ende."""
    hoehen = np.full(len(punkte), quader.z_bis)
    x = (punkte[:, 0] - quader.x[0]) / quader._schritt
    y = (punkte[:, 1] - quader.y[0]) / quader._schritt
    n_x, n_y = quader.h.shape
    if quader.anfang is not None:
        i = np.clip(np.floor(x).astype(np.int64), 0, n_x - 2)
        j = np.clip(np.floor(y).astype(np.int64), 0, n_y - 2)
        ecken = [quader.anfang[i + a, j + b] for a in (0, 1) for b in (0, 1)]
        hoehen = np.minimum(hoehen, np.min(ecken, axis=0))
    # In der letzten Zelle endet das Rohteil irgendwo: Dort zählt es nicht.
    hoehen[(x < 0) | (y < 0) | (x > n_x - 2) | (y > n_y - 2)] = -np.inf
    links, rechts = punkte.min(axis=0), punkte.max(axis=0)
    for nummer, block in bloecke:
        fraeser = abtrag.fraeser[nummer]
        form = fraeser if hasattr(fraeser, "radius") else None
        radius = float(fraeser.radius if form is not None else fraeser)
        von, nach = block.von[:, :3], block.nach[:, :3]
        nah = np.minimum(von[:, 2], nach[:, 2]) < hoehen.max()
        for a in (0, 1):
            nah &= np.minimum(von[:, a], nach[:, a]) <= rechts[a] + radius
            nah &= np.maximum(von[:, a], nach[:, a]) >= links[a] - radius
        von, nach = von[nah], nach[nah]
        if not len(von):
            continue
        teile = np.maximum(1, np.ceil(np.linalg.norm(nach - von, axis=1) / rm.TEILSCHRITT))
        teile = teile.astype(np.int64)
        stueck = np.repeat(np.arange(len(von)), teile)
        t = np.arange(len(stueck)) - np.repeat(np.cumsum(teile) - teile, teile)
        weg = (nach - von)[stueck] / teile[stueck][:, None]
        anfang = von[stueck] + t[:, None] * weg
        lang2 = np.maximum(np.einsum("ij,ij->i", weg[:, :2], weg[:, :2]), 1e-18)
        tiefst = np.minimum(anfang[:, 2], anfang[:, 2] + weg[:, 2])
        je = max(1, rm.ZELLEN_JE_BLOCK // len(punkte))
        for a in range(0, len(stueck), je):
            s = slice(a, a + je)
            zu = punkte[:, None, :] - anfang[None, s, :2]
            anteil = np.clip(np.einsum("ijk,jk->ij", zu, weg[s, :2]) / lang2[s], 0.0, 1.0)
            quer = np.linalg.norm(zu - anteil[:, :, None] * weg[None, s, :2], axis=2)
            if form is None or form.eben:
                stirn = np.where(quer <= radius + 1e-9, 0.0, np.inf)
            else:
                stirn = rm._hoehe(form, quer)[0]
            hoehen = np.minimum(hoehen, (tiefst[None, s] + stirn).min(axis=1))
            if hoehen.max() <= ueber:
                return hoehen
    return hoehen


def um_die_stange(abtrag, station, drehung):
    """Stationen → Drehung der Aufnahme an der Stange (n, 3, 3): Bei `station` steht sie wie
    `drehung`, sonst um den Winkel der Station weiter."""
    laengs, u, v = np.array(vh.rahmen(abtrag.laengs, abtrag.radial), dtype=float)

    def alle(k):
        phi = np.radians(abtrag.phi[k] - abtrag.phi[station])
        cos, sin = np.cos(phi)[:, None, None], np.sin(phi)[:, None, None]
        dreht = np.outer(laengs, laengs)[None]
        dreht = dreht + cos * (np.outer(u, u) + np.outer(v, v))
        dreht = dreht + sin * (np.outer(v, u) - np.outer(u, v))
        return dreht @ drehung

    return alle


def _laufen(stand, block, nummer, teile, drehung, bekannt=None):
    """Eine Operation der Reihe nach (_Operation); `bekannt`: {Gruppe: Fund} – nur was schlimmer
    ist, zählt."""
    stand.hebel = max((z.bis for z in teile), default=0.0)
    op = _Operation(stand, teile, drehung)
    op.tiefste.update(bekannt or {})
    try:
        for stueck in _bloecke(block, stand):
            op.pruefe(stueck, nummer)
    except ZuViel:
        op.zu_viel = True
        op.offen.append((nummer, block))  # noch einmal ganz: Zweimal gefahren ändert nichts
    return op


def _bahn(stand, k):
    """Der _Block der Stationen `k` einer Operation: je Station das Stück dorthin – die erste und
    nach einer Lücke nur die Stelle selbst, ebenso nach einem Schwenk in einem großen Stück.

    An der Stange trägt die erste Station oft noch den Winkel, in dem die Operation davor aufhörte,
    obwohl die Rundachse schon weitergedreht ist: Dort zeigte das Werkzeug aus der falschen Richtung.
    Folgt ein solcher Sprung, zählt sie nicht – das Werkzeug steht noch am Wechselpunkt."""
    bahn = stand.bahn
    if stand.FELD == "r" and len(k) > 1 and k[1] == k[0] + 1:
        k = k[1:] if abs(bahn[k[1], 2] - bahn[k[0], 2]) > DREHUNG else k
    weiter = np.zeros(len(k), dtype=bool)
    weiter[1:] = np.diff(k) == 1
    davor = np.maximum(k - 1, 0)
    achse0, achse1 = stand.lage(bahn[davor])[1], stand.lage(bahn[k])[1]
    weiter &= np.einsum("ij,ij->i", achse0, achse1) >= math.cos(math.radians(DREHUNG)) - 1e-9
    von = np.where(weiter[:, None], bahn[davor], bahn[k])
    t0 = np.where(weiter, 0.0, 1.0)
    anfang = getattr(stand.abtrag, "anfaenge", {}).get(int(k[0]))
    if anfang is not None:  # der Weg von der Operation davor, schon mit diesem Werkzeug
        von[0, : len(anfang)], t0[0] = anfang, 0.0
    return _Block(von, bahn[k], k, t0, np.ones(len(k)))


def _schneidradius(abtrag, nummer, werkzeug):
    fraeser = abtrag.fraeser[nummer]
    return max(float(getattr(fraeser, "radius", fraeser)), werkzeug[0].durchmesser / 2)


def _teile(abtrag, nummer, werkzeug):
    masse, laenge, halter, *nase = werkzeug
    radius = _schneidradius(abtrag, nummer, werkzeug)
    return zylinder(masse, laenge, halter, radius, nase=nase[0] if nase else ())


def _reicht_hinein(stand, block, teile):
    """Kommt überhaupt ein Zylinder unter die höchste Stelle des Rohteils? Die Punkte der Bahn
    genügen: Dazwischen ist sie gerade. Der Kopf eines gewinkelten Halters geht gleich an die
    genaue Suche."""
    if any(not z.laengs for z in teile):
        return True
    zeilen = np.vstack([block.von, block.nach])
    spitze, achse = stand.lage(zeilen)
    hoch = float(stand.feld().max())
    return any(np.any(stand.unterkante(z, spitze, achse) < hoch - TOLERANZ / 2) for z in teile)


def _bloecke(block, stand):
    """Der Block in Stücken von höchstens BLOCK Stellen."""
    summe = np.cumsum(block.schritte(stand))
    a = 0
    while a < len(block):
        davor = summe[a - 1] if a else 0
        b = max(int(np.searchsorted(summe, davor + BLOCK, "right")), a + 1)
        yield block.teil(a, b)
        a = b


def _schlimmste(tiefste):
    """Der eine Fund der Operation: Halter oder Schaft, was tiefer steckt."""
    halter, schaft = tiefste.get(HALTER), tiefste.get(SCHAFT)
    if halter is None or schaft is None:
        return halter or schaft
    fund, auch = (halter, schaft) if halter.tiefe >= schaft.tiefe else (schaft, halter)
    fund.auch = auch.art
    return fund
