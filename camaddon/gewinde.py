# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Gewinde bohren“ aus dem Assistenten (W-006 S3g): FreeCADs Gewinde-Operation (Path.Op.Tapping)
mit einem Gewindebohrer aus der Werkzeugverwaltung – in Bohrungen mit seinem Kernloch: bei
metrischen Gewinden der ganze erlaubte Bereich des Kerndurchmessers D1 (6H, dieselbe Tabelle wie
„Gewinde fräsen“: M8 → Ø 6,65 bis 6,91, also auch der übliche Bohrer Ø 6,8), bei allen anderen
(Zoll, Rohr) Gewinde-Ø − Steigung. Ein Gewindeformer (Werkzeug.formt) drückt den Werkstoff in den
Kern hinein und braucht ein größeres Loch (M8 → Ø 7,38 bis 7,5). Das Kernloch macht vorher „Bohren“
oder „Bohrung fräsen“; das Gewinde kommt danach, es tritt gegen keine Strategie an.

Tiefe: Durch eine durchgehende Bohrung geht der Gewindebohrer um seinen Anschnitt (2 ×
Steigung) hinaus; in einer Sackbohrung bleibt er eine Steigung über dem Grund. Rechts- oder
Linksgewinde sagt das Werkzeug (G84 oder G74 bei FreeCAD). Hier: welche Bohrungen ein
Gewindebohrer kann (passende()), die Bewegungen zum Schätzen der Zeit (planen(): hinein und
heraus mit Steigung · Drehzahl) und das Anlegen der Operation (lege_an()). Läuft ohne
Oberfläche.
"""

import math
from dataclasses import dataclass

from . import bahn as bn
from . import bohren as bh
from . import bohrung_bahn as bb
from . import einheiten, namen
from . import gewinde_bahn as gfb
from . import modellstand as mds
from .sprache import tr

GLEICH_D = 0.02  # mm – so weit darf das Kernloch neben seinem Bereich liegen
# Das metrische Regelgewinde (ISO 261): Nenn-Ø → Steigung.
REGELGEWINDE = {
    1.6: 0.35, 2: 0.4, 2.5: 0.45, 3: 0.5, 3.5: 0.6, 4: 0.7, 5: 0.8, 6: 1, 7: 1, 8: 1.25, 10: 1.5,
    12: 1.75, 14: 2, 16: 2, 18: 2.5, 20: 2.5, 22: 2.5, 24: 3, 27: 3, 30: 3.5, 33: 3.5, 36: 4,
    39: 4, 42: 4.5, 45: 4.5, 48: 5, 52: 5, 56: 5.5, 60: 5.5, 64: 6,
}  # fmt: skip
# Gewindeformer: Gewinde-Ø − so viel × Steigung, von … bis. Darin liegen die üblichen Tabellen (M6
# 5,55, M8 7,4, M10 9,3, M12 11,2); genau nennt es nur der Hersteller des Formers.
FORMEN = (0.5, 0.4)
ANSCHNITT = 2.0  # × Steigung: so weit geht er durch eine durchgehende Bohrung hinaus
ABSTAND_GRUND = 1.0  # × Steigung: so weit bleibt er über dem Grund einer Sackbohrung
UEBER_R = 3.0  # mm über dem Rohteil: die Ebene R (wie beim Bohren)


@dataclass
class Gewindebahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt] – die Bewegungen des Zyklus, für die Zeit
    gewinde: int
    z_min: float
    zeit: float  # Minuten
    name: str = ""  # „M10 × 1.5“


def kernloch(durchmesser, steigung, formt=False):
    """Der Durchmesser des Kernlochs (mm), nach der Faustregel: Gewinde-Ø − Steigung, für einen
    Gewindeformer die Mitte seines Bereichs (FORMEN)."""
    return durchmesser - (sum(FORMEN) / 2 if formt else 1.0) * steigung


_bereiche = {}  # (Ø, Steigung) → (D1 min, D1 max) der Tabelle 6H


def kernbereich(durchmesser, steigung, formt=False):
    """(von, bis) – so groß darf das Kernloch sein (mm): der Kerndurchmesser D1 aus der Tabelle 6H
    (gewinde_bahn.tabelle); steht das Gewinde nicht darin (Zoll, Rohr), zweimal Gewinde-Ø −
    Steigung. Für einen Gewindeformer der Bereich nach FORMEN."""
    if formt:
        von, bis = (durchmesser - anteil * steigung for anteil in FORMEN)
        return von, bis
    if not _bereiche:
        for g in gfb.tabelle():
            _bereiche[(round(g.nenn, 2), round(g.steigung, 3))] = (g.kern_min, g.kern_max)
    kern = kernloch(durchmesser, steigung)
    return _bereiche.get((round(durchmesser, 2), round(steigung, 3)), (kern, kern))


def kernloch_passt(werkzeug, bohrung_d):
    """Ist eine Bohrung Ø `bohrung_d` das Kernloch des Gewindebohrers `werkzeug`? Die eine Stelle,
    die das entscheidet – für die Vorschau, die Wahl im Assistenten und den Katalog. Bis 0.464.2
    galt überall nur Gewinde-Ø − Steigung auf 0,02 mm: M8 in Ø 6,8 und M12 in Ø 10,2 – so bohrt
    man sie – gingen nicht."""
    von, bis = kernbereich(float(werkzeug.durchmesser), float(werkzeug.steigung), werkzeug.formt)
    return von - GLEICH_D <= bohrung_d <= bis + GLEICH_D


def rang(werkzeug, bohrung_d):
    """Zum Sortieren, wenn mehrere Gewinde in eine Bohrung Ø `bohrung_d` passen: das metrische
    Regelgewinde zum Schneiden zuerst (Ø 14: M16 × 2 vor M15 × 1), dann das nächste an kernloch(),
    dann schneiden vor formen, dann das gröbere. Ein Gewindeformer hat keinen Vorrang als
    Regelgewinde: Ø 13 bohrt man für M14 × 1, nicht um M14 × 2 zu formen (dafür Ø 13,1); Ø 9,3 aber
    für den Former M10 × 1,5, nicht für M10 × 0,75."""
    d, p = float(werkzeug.durchmesser), float(werkzeug.steigung)
    formt = werkzeug.formt
    regel = not formt and abs(REGELGEWINDE.get(round(d, 2), 0.0) - p) <= 1e-3
    return (not regel, round(abs(kernloch(d, p, formt) - bohrung_d), 2), formt, -p)


def passende(form, namen, werkzeug):
    """[Bohrung] – die Bohrungen `namen` von `form` mit dem Kernloch des Gewindebohrers
    `werkzeug`. ValueError mit einem Satz, wenn eine nicht passt."""
    liste = bb.bohrungen(form, list(namen) or None)
    if not liste:
        raise ValueError(tr("gw.fehler.keine"))
    for b in liste:
        if not kernloch_passt(werkzeug, 2 * b.radius):
            raise ValueError(_kernloch_satz(werkzeug, 2 * b.radius))
    return liste


def _kernloch_satz(werkzeug, bohrung_d):
    """„Für M8x1.25 braucht es ein Kernloch Ø 6,65 bis 6,91 – die Bohrung hat Ø 7.“"""
    d, p = float(werkzeug.durchmesser), float(werkzeug.steigung)
    von, bis = (einheiten.text(k, einheiten.LAENGE) for k in kernbereich(d, p, werkzeug.formt))
    durchmesser = einheiten.text(bohrung_d, einheiten.LAENGE)
    name = gewinde_name(d, p)
    if werkzeug.formt:
        return tr("gw.fehler.formen", gewinde=name, von=von, bis=bis, durchmesser=durchmesser)
    if von == bis:
        return tr("gw.fehler.kernloch", gewinde=name, kern=von, durchmesser=durchmesser)
    return tr("gw.fehler.kernbereich", gewinde=name, von=von, bis=bis, durchmesser=durchmesser)


def gewinde_name(durchmesser, steigung):
    """„M10x1.5“ – nur ASCII: FreeCAD schreibt den Namen der Operation als Kommentar ins
    Programm, und nicht jede Steuerung liest „ד."""
    return f"M{durchmesser:g}x{steigung:g}"


def tiefe_fuer(b, steigung):
    """Wie tief der Gewindebohrer in die Bohrung `b` geht (z der Spitze)."""
    if b.durch:
        return b.z_unten - ANSCHNITT * steigung
    return b.z_unten + ABSTAND_GRUND * steigung


def planen(liste, steigung, drehzahl, oben, sicher):
    """Die Bewegungen des Gewindezyklus über die Bohrungen `liste` (Reihenfolge des kürzesten
    Wegs): Eilgang über die Bohrung, auf R, mit Steigung · Drehzahl hinein und wieder heraus,
    zurück auf die sichere Höhe – für die Zeit; FreeCAD schreibt sie als G84 bzw. G74."""
    r_ebene = oben + UEBER_R
    offen = list(liste)
    folge = []
    ort = offen[0].mitte if offen else (0.0, 0.0)
    while offen:
        naechste = min(offen, key=lambda b: math.hypot(b.mitte[0] - ort[0], b.mitte[1] - ort[1]))
        offen.remove(naechste)
        folge.append(naechste)
        ort = naechste.mitte
    punkte = []
    z_min = math.inf
    for b in folge:
        x, y = b.mitte
        unten = tiefe_fuer(b, steigung)
        punkte.append(bn.Punkt(True, x, y, sicher))
        punkte.append(bn.Punkt(True, x, y, r_ebene))
        punkte.append(bn.Punkt(False, x, y, unten, True))
        punkte.append(bn.Punkt(False, x, y, r_ebene, True))  # heraus mit demselben Vorschub
        punkte.append(bn.Punkt(True, x, y, sicher))
        z_min = min(z_min, unten)
    vorschub = steigung * drehzahl
    zeit = bn.zeit(punkte, vorschub, vorschub) if vorschub > 0 else 0.0
    return Gewindebahn(punkte, len(folge), z_min, zeit)


def vorschau(job, werkzeug, flaechen, drehzahl):
    """Die Bahn für den Assistenten: die Bohrungen `flaechen` im Job mit dem Gewindebohrer
    `werkzeug` (werkzeuge.Werkzeug). ValueError mit einem Satz, wenn es nicht geht."""
    from . import planfraesen as pf
    from . import vierachs_schlichten as vs

    steigung = float(werkzeug.steigung)
    if steigung <= 0:
        raise ValueError(tr("gw.fehler.steigung"))
    form_teil = vs._teil(job.Model.Group)
    liste = passende(form_teil, flaechen, werkzeug)
    *_rohteil, oben = pf.rohteil_von_oben(job)
    bahn = planen(liste, steigung, drehzahl, oben, oben + 5.0)
    bahn.name = gewinde_name(float(werkzeug.durchmesser), steigung)
    return bahn


def je_tiefe(liste, tiefe):
    """[[Bohrung]] – die Bohrungen nach der Tiefe `tiefe(b)` gruppiert, die flachste zuerst:
    FreeCADs Bohr- und Gewinde-Operationen fahren alle Löcher bis zu ihrer einen Endtiefe."""
    gruppen = {}
    for b in liste:
        gruppen.setdefault(round(tiefe(b), 6), []).append(b)
    return [gruppen[z] for z in sorted(gruppen, reverse=True)]


def lege_an(job, tc, flaechen, name=None):
    """Legt FreeCADs „Gewinde“ (Path.Op.Tapping) im Job an – je Tiefe eine Operation (FreeCAD
    fährt alle Löcher einer Operation bis zu ihrer einen Endtiefe: ein durchgehendes Kernloch
    und eine Sackbohrung zusammen schnitten die Sackbohrung zu tief); ohne eigene Transaktion,
    die hält der Aufrufer. Die Bohrungen als Basis, die Tiefe nach tiefe_fuer(), R 3 mm über
    dem Rohteil, ohne Verweilen. Gibt die erste Operation zurück."""
    from . import vierachs_schlichten as vs

    steigung = float(getattr(tc.Tool, "Pitch", 0.0) or 0.0)
    liste = bb.bohrungen(vs._teil(job.Model.Group), list(flaechen) or None)
    gruppen = je_tiefe(liste, lambda b: tiefe_fuer(b, steigung)) or [[]]
    ops = [_lege_eine_an(job, tc, gruppe, steigung, name) for gruppe in gruppen]
    return ops[0]


def _lege_eine_an(job, tc, gruppe, steigung, name):
    import FreeCAD
    import Path.Op.Tapping as PathTapping

    from . import planfraesen as pf
    from . import vierachs_rohteil as vr

    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "Tapping")
    # Ohne FreeCADs Vorgaben: Die suchen einen Controller und fragen bei mehreren nach.
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = PathTapping.ObjectTapping(obj, "Tapping", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    pf._hoehen(obj, proxy, job)
    obj.Base = [(vr.modell(job), tuple(b.name for b in gruppe))]
    obj.setExpression("FinalDepth", None)
    obj.FinalDepth = min((tiefe_fuer(b, steigung) for b in gruppe), default=0.0)
    bh.setze_r(obj)
    bh.setze_extra(obj, "None")
    obj.DwellEnabled = False
    obj.DwellTime = 0.0
    durchmesser = float(tc.Tool.Diameter)
    titel = name or tr(
        "gw.name", werkzeug=f"T{tc.ToolNumber}", gewinde=gewinde_name(durchmesser, steigung)
    )
    obj.Label = namen.eindeutig(dokument, titel, obj)
    mds.remember(obj, job)  # FreeCAD rechnet sie selbst: der Modellstand schon beim Anlegen
    if FreeCAD.GuiUp:
        import Path.Op.Gui.Base as PathOpGui
        import Path.Op.Gui.Tapping as TappingGui

        obj.ViewObject.Proxy = PathOpGui.ViewProvider(obj.ViewObject, TappingGui.Command.res)
        obj.ViewObject.Visibility = True
    return obj


def ist_gewinde(op):
    """Ist `op` FreeCADs Gewinde-Operation?"""
    proxy = getattr(op, "Proxy", None)
    return type(proxy).__name__ == "ObjectTapping"
