# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Kühlart einer Bearbeitung – für Programm und Einrichtblatt an einer Stelle bestimmt.

Manuel, 2026-12-09 (nach GitHub-Issue 12): „Wenn ich das Werkzeug belade auf der Maschine, muss
ich ja entscheiden, ob ich Innenkühlung, Außenkühlung, Luftkühlung usw. habe“; auf die Frage, ob
die Vorgabe ohne Magazin „außen“ sein soll: „Ja, Vorgabe außen, bau das so“. Ein Magazin gibt es
nicht immer, ein Werkzeug im Job aber schon – seinen Werkzeug-Controller.

Die Reihenfolge (kuehlart):
1. am Werkzeug im Job gewählt (Eigenschaft EIGENSCHAFT am Controller; Bestückung, Assistent),
2. sonst wie das Werkzeug im Magazin der Maschine beladen ist (MagazinEintrag.kuehlung),
3. sonst die Vorgabe: außen, innen bei einem Werkzeug mit Innenkühlung (werkzeuge.kuehlart_vorschlag).
Ein Controller von vor 0.443 – ohne die Eigenschaft – nimmt statt der Vorgabe FreeCADs
CoolantMode der Operation: Alte Jobs schreiben ihr Programm wie bisher.

Läuft ohne Oberfläche.
"""

from . import werkzeuge as wz
from .sprache import tr

# Am Werkzeug-Controller: die gewählte Kühlart (werkzeuge.KUEHLARTEN), leer: die Vorgabe.
EIGENSCHAFT = "CamAddonKuehlung"
# FreeCADs CoolantMode als Kühlart.
AUS_CAM = {"None": "keine", "Flood": "aussen", "Mist": "nebel", "Air": "luft"}


def aus_wert(wert):
    """Die Kühlart zu einer Kühlart oder einem CoolantMode-Wert (None, Flood, Mist); keine
    sonst."""
    wert = str(wert or "None")
    return AUS_CAM.get(wert, wert if wert in wz.KUEHLARTEN else "keine")


def vorgabe_setzen(tc):
    """Gibt einem neuen Werkzeug-Controller die Eigenschaft – leer, also die Vorgabe."""
    if EIGENSCHAFT not in tc.PropertiesList:
        tc.addProperty("App::PropertyString", EIGENSCHAFT, "CAM-Addon", tr("kuehl.eigenschaft"))
        tc.setEditorMode(EIGENSCHAFT, 2)  # ausgeblendet – gewählt wird in Bestückung, Assistent


def gewaehlt(tc):
    """Die am Werkzeug im Job gewählte Kühlart; "" für die Vorgabe, None ohne die Eigenschaft
    (ein Controller von vor 0.443)."""
    if tc is None or EIGENSCHAFT not in getattr(tc, "PropertiesList", ()):
        return None
    wert = str(getattr(tc, EIGENSCHAFT, "") or "")
    return wert if wert in wz.KUEHLARTEN else ""


def setze(controller, art):
    """Wählt `art` (KUEHLARTEN, "" die Vorgabe) für alle `controller` – in der Transaktion des
    Aufrufers."""
    for tc in controller:
        vorgabe_setzen(tc)
        if getattr(tc, EIGENSCHAFT) != art:
            setattr(tc, EIGENSCHAFT, art)


def vorgabe(tc, bibliothek=None, magazin=None, werkzeug=None):
    """Die Kühlart, die gilt, solange am Werkzeug im Job keine gewählt ist: die aus dem Magazin,
    sonst außen (innen bei Innenkühlung)."""
    from . import job_schnittwerte as js

    if werkzeug is None and tc is not None and bibliothek is not None:
        werkzeug = js.werkzeug_von(tc, bibliothek)
    eintrag = magazin.eintrag_von(werkzeug) if magazin is not None and werkzeug else None
    if eintrag is not None and eintrag.kuehlung:
        return eintrag.kuehlung
    return wz.kuehlart_vorschlag(werkzeug)


def kuehlart(op, tc=None, bibliothek=None, magazin=None):
    """Die Kühlart der Bearbeitung `op` (KUEHLARTEN) – siehe oben."""
    from . import job_schnittwerte as js

    tc = tc if tc is not None else getattr(op, "ToolController", None)
    wahl = gewaehlt(tc)
    if wahl:
        return wahl
    werkzeug = js.werkzeug_von(tc, bibliothek) if tc is not None and bibliothek else None
    eintrag = magazin.eintrag_von(werkzeug) if magazin is not None and werkzeug else None
    if eintrag is not None and eintrag.kuehlung:
        return eintrag.kuehlung
    if wahl is None:  # ein Controller von vor 0.443: wie bisher
        return aus_wert(getattr(op, "CoolantMode", "None"))
    return wz.kuehlart_vorschlag(werkzeug)
