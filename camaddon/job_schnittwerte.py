# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schnittwerte aus der Werkzeugverwaltung in die Werkzeug-Controller eines CAM-Jobs (W-002, Stufe 2).

Ein Werkzeug-Controller (TC) hält in FreeCAD Drehzahl und Vorschübe für ein
Werkzeug. Dieses Modul findet zu jedem TC das Werkzeug der
Werkzeugverwaltung – über die ToolBit-ID „camaddon_…“ der übergebenen
Bibliothek, sonst über T-Nummer und Durchmesser –, schlägt einen Einsatz
vor und rechnet n und vf aus dessen vc und fz. Passt der Einsatz zu einer
Operation, die den TC benutzt, bekommt sie auch ae und ap als Schrittweite
und Zustelltiefe. Gesetzt wird in einer Transaktion (ein Strg+Z). Am TC merkt
es sich Einsatz und Werkstoff – beim nächsten Mal schlägt es dieselben vor,
und „Auf der Maschine prüfen“ vergleicht mit ihnen (vergleiche()).

Das ist der Weg für FreeCAD 1.1.3, das Schnittwerte am Werkzeug nicht kennt;
im Wochen-Build geht es zusätzlich über FreeCADs eigenen Vorschlag.

Läuft ohne Oberfläche.
"""

import json
import math
from dataclasses import dataclass, field

import FreeCAD

from . import einheiten
from . import schnittdaten as sd
from . import werkstoffe as ws
from . import werkzeuge as wz
from .sprache import tr
from .uebergabe_werkzeuge import PRAEFIX, drehrichtung, freecad_werkstoffe, parameter_fuer_cam

# Anteil des Vorschubs beim Eintauchen und Rampen – wie FreeCADs Vorgabe für
# neue Presets. Beim Bohren ist der senkrechte Vorschub der Vorschub selbst.
VERHAELTNIS_EINTAUCHEN = 0.33
DURCHMESSER_TOLERANZ = 0.01  # mm, für die Suche über T-Nummer und Durchmesser
MASS_TOLERANZ = 1e-5  # mm bzw. Grad: so genau übergibt das Addon die Maße an CAM

# Operation (Modul der CAM-Operation) → Einsätze, die zu ihr passen, der
# passendste zuerst. Ein Werkzeug mit nur einer Art Einsatz bekommt ohnehin
# dessen erste Zeile.
EINSATZ_NACH_OPERATION = {
    "Adaptive": (wz.DYNAMISCH,),
    "Pocket": (wz.SCHRUPPEN,),
    "PocketShape": (wz.SCHRUPPEN,),
    "MillFace": (wz.PLANEN, wz.SCHRUPPEN),
    "MillFacing": (wz.PLANEN, wz.SCHRUPPEN),  # Planfräsen im Wochen-Build
    "Profile": (wz.SCHLICHTEN, wz.VERRUNDEN, wz.FASEN),
    "Slot": (wz.VOLLNUT,),
    "Deburr": (wz.FASEN, wz.VERRUNDEN),  # Entgraten: an der Kante entlang
    "Engrave": (wz.FASEN,),
    "Vcarve": (wz.FASEN,),
    "ThreadMilling": (wz.GEWINDEFRAESEN,),
    "Tapping": (wz.GEWINDEBOHREN,),
    "vierachs_operation": (wz.SCHRUPPEN,),  # „Rundum schruppen“ (W-003)
    "vierachs_schlichten": (wz.SCHLICHTEN,),  # „Rundum schlichten“ (W-003 V5)
    "vierachs_plan": (wz.PLANEN, wz.SCHRUPPEN, wz.SCHLICHTEN),  # „Plan indexiert“ (W-003 V4c)
    "vierachs_entgraten": (wz.FASEN, wz.SCHLICHTEN, wz.SCHRUPPEN),  # „Rundum entgraten“ (V4d)
    # „Rundgewinde“ (W-043): Kugel – Schlichten, Radienfräser – Verrunden
    "rundgewinde_operation": (wz.SCHLICHTEN, wz.VERRUNDEN, wz.SCHRUPPEN),
    "bohrung": (wz.SCHRUPPEN, wz.SCHLICHTEN, wz.PLANEN),  # „Bohrung fräsen“ (W-006 S3g)
    "ringnut": (wz.VOLLNUT,),  # „Ringnut fräsen“: Scheiben-/T-Nutenfräser (Spezifikation 13.7)
    # „Schräge Bohrung“: vorarbeiten mit dem Schaftfräser, fertig mit Scheibe/Lollipop
    "schraege_bohrung": (wz.SCHRUPPEN, wz.SCHLICHTEN, wz.VOLLNUT),
    "hobeln": (wz.HOBELN,),  # „Dichtnut hobeln“: Stoßwerkzeug, Hub (Spezifikation 13.10)
    "gewindefraesen": (wz.GEWINDEFRAESEN,),  # „Gewinde fräsen“ (W-006 S3g)
    "planfraesen": (wz.PLANEN, wz.SCHRUPPEN, wz.SCHLICHTEN),  # „Planfräsen“ (W-006 S3)
    "raeumen": (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN),  # „Räumen“ (W-006 S3f)
    "nut": (wz.DYNAMISCH, wz.SCHRUPPEN, wz.VOLLNUT),  # „Nut“ (W-006 4.1 Punkt 6)
    "tauchfraesen": (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN, wz.BOHREN),  # „Tauchfräsen“ (Plan C2)
    "schlichten3d": (wz.SCHLICHTEN, wz.SCHRUPPEN),  # „3D-Schlichten“ (W-006 4.2 Punkt 3)
    "flanke": (wz.SCHLICHTEN, wz.SCHRUPPEN),  # „Flanke“ (5 Achsen simultan, W-015 S3)
    "schruppen3d": (wz.SCHRUPPEN, wz.PLANEN, wz.SCHLICHTEN),  # „3D-Schruppen“ (4.2 Punkt 1)
    "bleistift": (wz.SCHLICHTEN, wz.SCHRUPPEN),  # „Bleistift“ (W-006 4.2 Punkt 6)
    "kontur": (wz.SCHRUPPEN, wz.SCHLICHTEN),  # „Kontur“ (W-006 S3e)
    "entgraten": (wz.FASEN, wz.VERRUNDEN),  # „Entgraten“ im Quader (W-006 4.1 Punkt 8)
    "fase": (wz.SCHLICHTEN, wz.FASEN, wz.SCHRUPPEN),  # „Fase“: Schaftfräser in Stufen (W-037)
    "entgraten3d": (wz.FASEN, wz.SCHLICHTEN),  # „Entgraten 3D“ (W-015 S5)
    # Die Bohrung des Wochen-Builds kann auch Gewinde schneiden.
    "Drilling": (
        wz.BOHREN,
        wz.ZENTRIEREN,
        wz.SENKEN,
        wz.REIBEN,
        wz.AUSDREHEN,
        wz.GEWINDEBOHREN,
    ),
}


# Operation → Einsätze, deren ae und ap als Schrittweite und Zustelltiefe
# in sie passen. Dynamisch nur ins Adaptive: Nur dort hält FreeCAD den
# Eingriff klein – eine Tasche fährt zuerst eine volle Nut, mit ap über die
# ganze Schneide bräche der Fräser. Das Profil bekommt nichts: Mit ihm wird
# auch ausgeschnitten, also in voller Nut.
ZUSTELLUNG_NACH_OPERATION = {
    "Adaptive": (wz.DYNAMISCH, wz.SCHRUPPEN),
    "Pocket": (wz.SCHRUPPEN,),
    "PocketShape": (wz.SCHRUPPEN,),
    "MillFace": (wz.PLANEN, wz.SCHRUPPEN),
    "MillFacing": (wz.PLANEN, wz.SCHRUPPEN),
    "Slot": (wz.VOLLNUT,),
}


# Der Eintauchwinkel der Helix im Adaptiv: im Wochen-Build HelixMaxRampAngle,
# in 1.1.3 HelixAngle – beide in Grad.
HELIX_WINKEL = ("HelixMaxRampAngle", "HelixAngle")

# Dünner als dieser Anteil von ap ist die letzte Ebene nur ein Rest: ein
# eigener Umlauf (im Adaptiv mit eigener Helix) für wenig Material.
DUENNE_EBENE = 0.25

# Womit das Addon Drehzahl und Vorschübe eines TC zuletzt gesetzt hat – als JSON
# {"werkstoff": …, "art": …, "name": …} in einer ausgeblendeten Eigenschaft des TC.
EIGENSCHAFT_EINSATZ = "CamAddonEinsatz"

# Weicht Drehzahl (U/min) oder Vorschub (mm/min) im Job um nicht mehr als das von dem ab,
# was die Werkzeugverwaltung rechnet, ist es Rundung, kein veralteter Wert (vergleiche()).
RUNDUNG = 1


@dataclass
class Gesetzt:
    """Was setze() geändert hat."""

    controller: int = 0  # Anzahl
    operationen: list = field(default_factory=list)  # Beschriftungen


@dataclass(frozen=True)
class Gemerkt:
    """Womit das Addon einen TC zuletzt gesetzt hat (gemerkter_einsatz())."""

    werkstoff: str  # Kennung, wz.ALLE oder "" (unbekannt)
    art: str  # die Art des Einsatzes
    name: str  # sein eigener Name; leer = der Name der Art


@dataclass
class Vergleich:
    """Drehzahl und Vorschub eines TC: im Job und laut Werkzeugverwaltung (vergleiche())."""

    tc: object
    werkzeug: object  # wz.Werkzeug
    einsatz: object  # wz.Einsatz, aus dem die Werkzeugverwaltung rechnet
    werkstoff: str  # Kennung der Tabelle des Einsatzes oder wz.ALLE
    n_jetzt: float  # U/min, im Job
    vf_jetzt: float  # mm/min, im Job
    n: int  # U/min, laut Werkzeugverwaltung – gerundet, wie „Übernehmen“ es setzt
    vf: int  # mm/min, ebenso

    @property
    def n_anders(self):
        return abs(self.n - self.n_jetzt) > RUNDUNG

    @property
    def vf_anders(self):
        return abs(self.vf - self.vf_jetzt) > RUNDUNG

    @property
    def veraltet(self):
        return self.n_anders or self.vf_anders


def jobs(dokument):
    """Die CAM-Jobs im Dokument."""
    if dokument is None:
        return []
    return [o for o in dokument.Objects if type(getattr(o, "Proxy", None)).__name__ == "ObjectJob"]


def dokumente_mit_jobs(aktiv=None):
    """Die offenen Dokumente mit CAM-Jobs – `aktiv` (das aktive Dokument) zuerst."""
    alle = [d for d in FreeCAD.listDocuments().values() if jobs(d)]
    return sorted(alle, key=lambda d: d is not aktiv)


def werkzeug_controller(job):
    """Die Werkzeug-Controller des Jobs, in ihrer Reihenfolge."""
    werkzeuge = getattr(job, "Tools", None)
    return list(werkzeuge.Group) if werkzeuge is not None else []


def werkstoff_des_jobs(job, werkstoffe):
    """Der Werkstoff der Werkzeugverwaltung, der zum Werkstoff des Rohteils passt, oder None.

    Verglichen wird die Werkstoffnummer der FreeCAD-Werkstoffkarte
    (MaterialNumber). Gibt es mehrere Einträge mit der Nummer (geglüht und
    gehärtet), gilt der erste – der Dialog lässt ihn ändern.
    """
    nummer = nummer_am_rohteil(job)
    if not nummer:
        return None
    return next((w for w in werkstoffe if w.nummer == nummer), None)


def werkstoff_fuer(job, werkstoffe, tc=None):
    """(Werkstoff oder None, gemerkt?): der Werkstoff, mit dem gerechnet wird.

    Der des Rohteils (werkstoff_des_jobs). Hat das Addon zuletzt mit einem
    Werkstoff derselben Nummer gerechnet – gehärtet statt geglüht –, der; hat
    das Rohteil keinen, der zuletzt benutzte. None: alle Werkstoffe. Gemerkt
    ist, womit das Addon `tc` gesetzt hat; ist an ihm keiner gemerkt (oder
    ohne `tc`), gilt der erste TC des Jobs mit einem – wie im Dialog, der
    einen Werkstoff für alle hat. „gemerkt?“ sagt, ob das die Wahl geändert
    hat.
    """
    am_rohteil = werkstoff_des_jobs(job, werkstoffe)
    for kandidat in ([tc] if tc is not None else []) + werkzeug_controller(job):
        gemerkt = gemerkter_einsatz(kandidat)
        if gemerkt is None or not gemerkt.werkstoff:
            continue
        frueher = ws.finde(werkstoffe, gemerkt.werkstoff)
        if frueher is not None and (am_rohteil is None or frueher.nummer == am_rohteil.nummer):
            return frueher, frueher is not am_rohteil
        break
    return am_rohteil, False


def nummer_am_rohteil(job):
    """Die Werkstoffnummer der Werkstoffkarte am Rohteil, oder „“."""
    material = getattr(getattr(job, "Stock", None), "ShapeMaterial", None)
    if material is None:
        return ""
    return str(
        (getattr(material, "PhysicalProperties", {}) or {}).get("MaterialNumber", "")
    ).strip()


def karte_fuer(werkstoff):
    """(UUID, Name) der FreeCAD-Werkstoffkarte mit der Nummer des Werkstoffs, oder None."""
    if werkstoff is None or not werkstoff.nummer:
        return None
    return freecad_werkstoffe().get(werkstoff.nummer)


def setze_werkstoff_am_rohteil(dokument, job, werkstoff):
    """Trägt am Rohteil die FreeCAD-Werkstoffkarte mit der Nummer des Werkstoffs ein.

    Dann schlägt „Schnittwerte in den Job“ den Werkstoff beim nächsten Mal
    selbst vor, und im Wochen-Build findet FreeCADs eigener Vorschlag die
    Schnittwerte. Gibt den Namen der Karte zurück, oder None, wenn FreeCAD
    keine Karte mit dieser Nummer hat. Eine Transaktion (ein Strg+Z).
    """
    import Materials

    karte = karte_fuer(werkstoff)
    rohteil = getattr(job, "Stock", None)
    if karte is None or rohteil is None or not hasattr(rohteil, "ShapeMaterial"):
        return None
    uuid, name = karte
    dokument.openTransaction("Werkstoff am Rohteil")
    try:
        rohteil.ShapeMaterial = Materials.MaterialManager().getMaterial(uuid)
    except Exception:
        dokument.abortTransaction()
        raise
    dokument.commitTransaction()
    dokument.recompute()
    return name


def werkzeug_von(tc, bibliothek):
    """Das Werkzeug der Werkzeugverwaltung zu diesem TC, oder None. Steht es mehrmals im Magazin
    der Maschine (Bibliothek.magazin_fuer_pruefung – derselbe Fräser im radialen und im axialen
    Halter), die Kopie für den Platz mit der T-Nummer des Controllers (magazin.je_platz): Halter,
    Länge und Bestückung gelten dann für diesen Platz."""
    werkzeug = getattr(tc, "Tool", None)
    kennung = str(getattr(werkzeug, "ToolBitID", "") or "")
    if kennung.startswith(PRAEFIX):
        gefunden = next(
            (w for w in bibliothek.werkzeuge if w.kennung == kennung[len(PRAEFIX) :]), None
        )
        if gefunden is not None:
            return _platz_des_controllers(gefunden, tc, bibliothek)
    durchmesser = _mm(getattr(werkzeug, "Diameter", None))
    for w in bibliothek.werkzeuge:
        if w.nummer == getattr(tc, "ToolNumber", -1) and abs(w.durchmesser - durchmesser) < (
            DURCHMESSER_TOLERANZ
        ):
            return w
    return None


def _platz_des_controllers(werkzeug, tc, bibliothek):
    """`werkzeug`, oder – steht es mehrmals im Magazin der Prüfung – die Kopie für den Eintrag
    mit der T-Nummer des Controllers (dort die Nummer, am Revolver der Platz)."""
    from . import magazin as mg

    magazin = getattr(bibliothek, "magazin_fuer_pruefung", None)
    if magazin is None or len(magazin.eintraege_von(werkzeug)) < 2:
        return werkzeug
    nummer = int(getattr(tc, "ToolNumber", 0) or 0)
    kopien = mg.je_platz([werkzeug], magazin, bibliothek)
    i = mg.index_von(kopien, kennung=werkzeug.kennung, nummer=nummer)
    genau = kopien[i] if i is not None else None
    if genau is None or nummer not in (genau.magazin_nummer, genau.magazin_platz):
        return werkzeug
    return genau


def _mm(wert):
    try:
        return float(wert.getValueAs("mm"))
    except AttributeError:
        return 0.0


def _mm_min(wert):
    try:
        return float(wert.getValueAs("mm/min"))
    except AttributeError:
        return 0.0


def vorgeschlagener_einsatz(tc, einsaetze, job):
    """Welche Zeile der Tabelle am ehesten passt; Index oder -1, wenn es keine gibt.

    Erst die, mit der das Addon den TC zuletzt gesetzt hat (gemerkter_einsatz),
    dann der Name des TC („T3 Schruppen dynamisch“ enthält den Namen einer
    Zeile), dann die Operationen, die den TC benutzen, sonst die erste Zeile.
    Passen mehrere Namen, gewinnt der längste: „T3 Schruppen dynamisch“
    enthält auch „Schruppen“.
    """
    if not einsaetze:
        return -1
    gemerkt = gemerkter_einsatz(tc)
    if gemerkt is not None:
        for i, einsatz in enumerate(einsaetze):
            if (einsatz.art, einsatz.name) == (gemerkt.art, gemerkt.name):
                return i
    beschriftung = tc.Label.lower()
    passend = [
        i for i, einsatz in enumerate(einsaetze) if wz.einsatz_name(einsatz).lower() in beschriftung
    ]
    if passend:
        return max(passend, key=lambda i: len(wz.einsatz_name(einsaetze[i])))
    for operation in operationen_mit(tc, job):
        for art in EINSATZ_NACH_OPERATION.get(operationsart(operation), ()):
            for i, einsatz in enumerate(einsaetze):
                if einsatz.art == art:
                    return i
    return 0


def gemerkter_einsatz(tc):
    """Womit das Addon Drehzahl und Vorschübe des TC zuletzt gesetzt hat (Gemerkt), oder None."""
    try:
        daten = json.loads(getattr(tc, EIGENSCHAFT_EINSATZ, "") or "{}")
    except ValueError:
        return None
    if not isinstance(daten, dict) or not daten.get("art"):
        return None
    return Gemerkt(
        str(daten.get("werkstoff") or ""), str(daten["art"]), str(daten.get("name") or "")
    )


def _merke_einsatz(tc, einsatz, werkstoff):
    """Merkt am TC Einsatz und Werkstoff (Kennung, wz.ALLE oder "") – ausgeblendet."""
    text = json.dumps(
        {"werkstoff": werkstoff, "art": einsatz.art, "name": einsatz.name}, ensure_ascii=False
    )
    if EIGENSCHAFT_EINSATZ not in tc.PropertiesList:
        tc.addProperty(
            "App::PropertyString", EIGENSCHAFT_EINSATZ, "CAM-Addon", tr("sj.eigenschaft.einsatz")
        )
        tc.setEditorMode(EIGENSCHAFT_EINSATZ, 2)  # ausgeblendet – das Addon nutzt sie
    if getattr(tc, EIGENSCHAFT_EINSATZ) != text:
        setattr(tc, EIGENSCHAFT_EINSATZ, text)


def operationen(job):
    """Die Operationen des Jobs."""
    try:
        return job.Proxy.allOperations()
    except AttributeError:
        return []


def operationen_mit(tc, job):
    """Die Operationen des Jobs, die diesen Werkzeug-Controller benutzen."""
    return [o for o in operationen(job) if getattr(o, "ToolController", None) is tc]


def unbenutzte_fremde_controller(job, bibliothek):
    """Werkzeug-Controller, die keine Operation benutzt und deren Werkzeug nicht in der
    Werkzeugverwaltung steht – etwa FreeCADs „TC: 5mm Endmill“, den jeder neue Job
    bekommt (Durchsicht W-004, D-30)."""
    return [
        tc
        for tc in werkzeug_controller(job)
        if werkzeug_von(tc, bibliothek) is None and not operationen_mit(tc, job)
    ]


def entferne_controller(dokument, controller, schritt):
    """Entfernt die Werkzeug-Controller wie Löschen im Baum: mit ihrem Werkzeug samt dessen
    Körper, wenn kein anderer Controller es benutzt (FreeCADs eigenes onDelete). Ein Schritt
    Rückgängig."""
    dokument.openTransaction(schritt)
    controller_weg(dokument, controller)
    dokument.commitTransaction()
    dokument.recompute()


def controller_weg(dokument, controller):
    """Wie entferne_controller, aber in der Transaktion des Aufrufers (Assistent
    „4-Achs-Bearbeitung“)."""
    for tc in controller:
        proxy = getattr(tc, "Proxy", None)
        if hasattr(proxy, "onDelete"):
            proxy.onDelete(tc)
        if dokument.getObject(tc.Name) is not None:
            dokument.removeObject(tc.Name)


def operationsart(operation):
    """Die Art einer CAM-Operation – der Name ihres Moduls: „Adaptive“, „Pocket“ …"""
    return type(getattr(operation, "Proxy", None)).__module__.rsplit(".", 1)[-1]


def zustellung(operation, werkzeug, einsatz):
    """{Eigenschaft: Wert} – Schrittweite und Zustelltiefe aus dem Einsatz, {} wenn er nicht passt.

    Die Schrittweite steht in FreeCAD in Prozent von D: in 1.1.3 als ganze
    Zahl (StepOver), im Adaptive des Wochen-Builds als Kommazahl
    (StepOverPercent). Abgerundet – aufgerundet läge sie über dem ae, das
    der Einsatz erlaubt.
    """
    if einsatz.art not in ZUSTELLUNG_NACH_OPERATION.get(operationsart(operation), ()):
        return {}
    werte = {}
    d = werkzeug.durchmesser
    if einsatz.ae > 0 and d > 0:
        prozent = min(einsatz.ae / d * 100.0, 100.0)
        if hasattr(operation, "StepOverPercent"):
            werte["StepOverPercent"] = max(math.floor(prozent * 10 + 1e-9) / 10, 0.1)
        elif hasattr(operation, "StepOver"):
            werte["StepOver"] = max(math.floor(prozent + 1e-9), 1)
    if einsatz.ap > 0 and hasattr(operation, "StepDown"):
        werte["StepDown"] = round(einsatz.ap, 3)
    # Der Eintauchwinkel gehört zum Werkzeug; das Adaptiv taucht helikal ein.
    if werkzeug.eintauchwinkel > 0:
        for eigenschaft in HELIX_WINKEL:
            if hasattr(operation, eigenschaft):
                werte[eigenschaft] = round(werkzeug.eintauchwinkel, 2)
                break
    return werte


def ebenen(operation, zustelltiefe):
    """Die Dicke der Ebenen in mm, die `operation` mit dieser Zustelltiefe fährt; [] wenn unbekannt.

    Gezählt wird von ihrer Starttiefe – FreeCAD setzt dafür die Oberkante des
    Rohteils – bis zur Endtiefe, mit FreeCADs eigener Rechnung
    (PathUtils.depth_params). Ein 25 mm tiefes Loch unter 1 mm Rohteil mit
    Zustelltiefe 25: [25, 1].
    """
    try:
        from PathScripts import PathUtils

        oben = float(operation.StartDepth.getValueAs("mm"))
        tiefen = PathUtils.depth_params(
            clearance_height=float(operation.ClearanceHeight.getValueAs("mm")),
            safe_height=float(operation.SafeHeight.getValueAs("mm")),
            start_depth=oben,
            step_down=zustelltiefe,
            z_finish_step=0.0,
            final_depth=float(operation.FinalDepth.getValueAs("mm")),
            user_depths=None,
        ).data
    except Exception:  # nur eine Anzeige – dann eben ohne Ebenen
        return []
    dicken = []
    for tiefe in tiefen:
        dicken.append(round(oben - float(tiefe), 3))
        oben = float(tiefe)
    return dicken


def ohne_bahn(operation):
    """True, wenn die Operation keine Basisgeometrie und deshalb keine Bahn hat.

    Adaptiv, Tasche, Planfräsen und Nut rechnen ohne Basisgeometrie nichts
    (ausprobiert in 1.1.3 und im Wochen-Build) – dann helfen auch
    Schrittweite und Zustelltiefe nicht.
    """
    if not hasattr(operation, "Base") or operation.Base:
        return False
    befehle = getattr(getattr(operation, "Path", None), "Commands", [])
    return not any(b.Name in ("G1", "G2", "G3") for b in befehle)


def duenne_letzte_ebene(dicken, zustelltiefe):
    """(Rest, ap ohne ihn), wenn die letzte Ebene nur ein Rest ist – sonst None.

    „ap ohne ihn“ ist die Zustelltiefe, mit der dieselbe Tiefe eine Ebene
    weniger braucht, auf 0,01 mm aufgerundet.
    """
    if len(dicken) < 2 or dicken[-1] >= DUENNE_EBENE * zustelltiefe:
        return None
    ohne = math.ceil(sum(dicken) / (len(dicken) - 1) * 100 - 1e-6) / 100
    return dicken[-1], ohne


def werte(werkzeug, einsatz):
    """(n in U/min, vf in mm/min, senkrechter Vorschub in mm/min) für diesen Einsatz."""
    n, vf, _q = sd.rechne(werkzeug, einsatz)
    # Bohrende Arten (Bohrer, Senker, Reibahle …) tauchen mit vollem Vorschub ein.
    senkrecht = vf if wz.bohrend(werkzeug.art) else vf * VERHAELTNIS_EINTAUCHEN
    return n, vf, senkrecht


def werte_im_job(werkzeug, einsatz, job):
    """Wie werte() – aber höchstens mit der Höchstdrehzahl der Maschine des Jobs
    (drehzahl_grenze), die Vorschübe im selben Maß kleiner: fz bleibt. Sonst begrenzte die
    Steuerung nur S, und der Span je Zahn wüchse um das Verhältnis (ein Fräser Ø 2 mit vc 350
    käme auf 55 700 U/min – an einer Spindel mit 8000 das Siebenfache an fz). Gerundet wie im
    Controller (_setze_werte): So rechnet die Vorschau im Assistenten mit denselben Werten wie die
    Operation danach, und „Anlegen“ übernimmt ihre Bahn (flanke_bahn, hinterschnitt_bahn).

    The feed is limited too, to what the slowest linear axis can do (vorschub_grenze): the control
    would do that anyway, so the program and the times now show it. The speed stays, the chip gets
    thinner – except for a tap, whose feed and speed belong together. The tool table keeps its
    values."""
    n, vf, senkrecht = werte(werkzeug, einsatz)
    if job is None:
        return float(round(n)), float(round(vf)), float(round(senkrecht))
    grenze = drehzahl_grenze(job)
    if grenze > 0 and n > grenze:
        faktor = grenze / n
        n, vf, senkrecht = grenze, vf * faktor, senkrecht * faktor
    grenze = vorschub_grenze(job)
    if grenze > 0 and vf > grenze:
        faktor = grenze / vf
        n = n * faktor if wz.gewindebohrer(werkzeug.art) else n
        vf, senkrecht = grenze, senkrecht * faktor
    return float(round(n)), float(round(vf)), float(round(senkrecht))


def vorschub_begrenzt(werkzeug, einsatz, job):
    """The sentence that the feed in the job is only the maximum feed of the machine – "" if the
    machine can do what the tool table says, or nobody entered what it can do."""
    grenze = vorschub_grenze(job) if job is not None else 0.0
    if grenze <= 0:
        return ""
    n, vf, _senkrecht = werte(werkzeug, einsatz)
    hoechste = drehzahl_grenze(job)
    if hoechste > 0 and n > hoechste:
        vf *= hoechste / n
    if vf <= grenze:
        return ""
    return tr(
        "sj.vorschub_begrenzt",
        grenze=einheiten.text(grenze, einheiten.VORSCHUB, 0),
        vf=einheiten.text(vf, einheiten.VORSCHUB, 0),
    )


def drehzahl_grenze(job):
    """Die Höchstdrehzahl (U/min) der Spindel, die das Werkzeug antreibt, an der Maschine, die
    sich der Job gemerkt hat (maschinenspeicher kennt sie, ohne die Datei zu öffnen) – 0:
    unbekannt."""
    return float(getattr(_maschine_des_jobs(job), "werkzeugdrehzahl", 0.0) or 0.0)


def vorschub_grenze(job):
    """The maximum feed (mm/min) of the slowest linear axis of that machine – 0: not entered."""
    return float(getattr(_maschine_des_jobs(job), "vorschub", 0.0) or 0.0)


def _maschine_des_jobs(job):
    """The entry of the machine the job remembers (maschinenspeicher.Eintrag) – or None."""
    from . import maschinenspeicher as msp
    from . import reichweite as rw

    try:
        pfad = rw.gemerkte_maschine(job)
        return msp.finde(msp.laden(), pfad) if pfad else None
    except Exception:
        return None


def _job_von(tc):
    """Der Job, in dessen Werkzeugen der Controller steht – None ohne."""
    for gruppe in getattr(tc, "InList", []) or []:
        for job in [gruppe, *getattr(gruppe, "InList", [])]:
            if getattr(job, "Tools", None) is gruppe:
                return job
    return None


def freie_nummer(job, bibliothek=None):
    """Die kleinste T-Nummer für ein Werkzeug ohne Nummer (W-002 F2) in diesem Job: keine,
    die ein Controller des Jobs oder ein Werkzeug der Werkzeugverwaltung schon trägt – sonst
    stünden später zwei Werkzeuge auf derselben Nummer."""
    belegt = set()
    for tc in getattr(getattr(job, "Tools", None), "Group", None) or []:
        belegt.add(int(getattr(tc, "ToolNumber", 0) or 0))
    if bibliothek is None:
        try:
            bibliothek = wz.Bibliothek.laden()
        except Exception:
            bibliothek = None
    if bibliothek is not None:
        belegt |= {w.nummer for w in bibliothek.werkzeuge}
        from . import magazin as mg

        magazin = mg.des_jobs(job, bibliothek)  # mit Magazin: auch keine, die dort vergeben ist
        if magazin is not None:
            belegt |= {e.nummer for e in magazin.eintraege}
    nummer = 1
    while nummer in belegt:
        nummer += 1
    return nummer


def _aus_magazin(job, werkzeug):
    """Die T-Nummer aus dem Magazin der Maschine des Jobs (W-002 Stufe H2, magazin.nummer) –
    None ohne Magazin und am Revolver (dort gibt der Assistent den Platz vor,
    bestueckung.platz_fuer)."""
    from . import magazin as mg

    magazin = mg.des_jobs(job)
    if magazin is None or mg.mit_revolver(mg.maschine_des_jobs(job)):
        return None
    return mg.nummer(magazin, job, werkzeug)


def _platz_im_magazin(job, werkzeug):
    """Steht das Werkzeug mehrmals im Magazin und ist es die Kopie für einen Platz
    (magazin.je_platz): am Revolver dieser Platz, sonst seine Nummer dort – None sonst."""
    from . import magazin as mg

    nummer = getattr(werkzeug, "magazin_nummer", None)
    if nummer is None or not getattr(werkzeug, "magazin_mehrfach", False):
        return None
    platz = getattr(werkzeug, "magazin_platz", None)
    if platz and mg.mit_revolver(mg.maschine_des_jobs(job)):
        return platz
    return nummer


def controller_name(werkzeug, einsatz, nummer=None):
    """„T3 Schruppen dynamisch“, mit eingetragenem Namen „T3 Fräser VHM 12 – Schruppen dynamisch“.

    Am Einsatz im Namen erkennt vorgeschlagener_einsatz() ihn wieder. `nummer`: so ruft das
    Programm das Werkzeug auf – am Revolver der Platz im Job (W-002 Stufe G); ohne Angabe die
    Nummer aus der Werkzeugverwaltung.
    """
    nummer = nummer or werkzeug.nummer
    if werkzeug.name:
        return f"T{nummer} {werkzeug.name} – {wz.einsatz_name(einsatz)}"
    return f"T{nummer} {wz.einsatz_name(einsatz)}"


def lege_controller_an(dokument, job, werkzeug, einsatz, werkstoff=""):
    """Legt im Job einen Werkzeug-Controller für `werkzeug` an und setzt n und vf aus `einsatz`.

    Das Werkzeug kommt aus der Bibliothek „CAM-Addon“ – es muss vorher
    übergeben sein (uebergabe_werkzeuge.uebergeben). Hat ein Controller des
    Jobs es schon, mit denselben Maßen, benutzt der neue dasselbe
    (werkzeug_im_job). Der Name nennt den Einsatz (controller_name); Einsatz
    und `werkstoff` (Kennung der Tabelle) merkt er sich. Eine Transaktion:
    Strg+Z nimmt Controller und Werkzeug zurück. Gibt den neuen Controller
    zurück.
    """
    dokument.openTransaction("Werkzeug-Controller anlegen")
    try:
        tc = controller_ohne_transaktion(dokument, job, werkzeug, einsatz, werkstoff)
    except Exception:
        dokument.abortTransaction()
        raise
    dokument.commitTransaction()
    dokument.recompute()
    return tc


def controller_ohne_transaktion(dokument, job, werkzeug, einsatz, werkstoff="", nummer=None):
    """Wie lege_controller_an, aber in der Transaktion des Aufrufers – etwa des
    Assistenten „4-Achs-Bearbeitung“, der alles als einen Schritt Rückgängig anlegt.
    `nummer`: die T-Nummer im Programm, siehe controller_name()."""
    from Path.Tool import Controller
    from Path.Tool.camassets import cam_assets

    nummer = nummer or _platz_im_magazin(job, werkzeug)
    nummer = nummer or _aus_magazin(job, werkzeug) or werkzeug.nummer or freie_nummer(job)
    # Controller.Create legt im aktiven Dokument an.
    FreeCAD.setActiveDocument(dokument.Name)
    bit = werkzeug_im_job(job, werkzeug)
    if bit is None:
        uri = f"toolbit://{PRAEFIX}{werkzeug.kennung}"
        bit = cam_assets.get(uri).attach_to_doc(doc=dokument)
        _ohne_zaehler(bit, wz.anzeigename(werkzeug))
        if getattr(bit, "ViewObject", None) is not None:
            # Wie FreeCADs Controller.Create: Sonst stünde der Fräser als Körper am Nullpunkt.
            bit.ViewObject.Visibility = False
    tc = Controller.Create(
        controller_name(werkzeug, einsatz, nummer),
        tool=bit,
        toolNumber=nummer or werkzeug.nummer,
    )
    job.Proxy.addToolController(tc)
    _setze_werte(tc, werkzeug, einsatz, werkstoff)
    _setze_drehrichtung(tc, werkzeug)
    from . import kuehlung as kl

    kl.vorgabe_setzen(tc)  # die Kühlart: Vorgabe – aus dem Magazin, sonst außen (Issue 12)
    return tc


def controller_fuer(dokument, job, werkzeug, einsatz, werkstoff, operation, nummer=None):
    """Der Werkzeug-Controller, den `operation` mit `werkzeug` und `einsatz` bekommt – in der
    Transaktion des Aufrufers (Assistent „4-Achs-Bearbeitung“ beim Ändern).

    Ihr bisheriger, wenn er dieses Werkzeug mit denselben Maßen hat und keine
    andere Operation ihn benutzt – Drehzahl, Vorschub und Name kommen dann aus
    dem Einsatz. Sonst ein neuer (controller_ohne_transaktion); den bisherigen
    nimmt der Aufrufer heraus, wenn ihn danach keine Operation mehr benutzt
    (controller_weg). `nummer`: die T-Nummer im Programm, siehe controller_name().
    """
    nummer = nummer or _aus_magazin(job, werkzeug) or werkzeug.nummer
    bisher = getattr(operation, "ToolController", None)
    if not nummer:  # ohne Nummer (W-002 F2): die des bisherigen Controllers, sonst eine freie
        nummer = int(getattr(bisher, "ToolNumber", 0) or 0) or freie_nummer(job)
    bit = getattr(bisher, "Tool", None)
    if (
        bit is not None
        and str(getattr(bit, "ToolBitID", "") or "") == f"{PRAEFIX}{werkzeug.kennung}"
        and _masse_passen(bit, parameter_fuer_cam(werkzeug))
        and all(o is operation for o in operationen_mit(bisher, job))
    ):
        _setze_werte(bisher, werkzeug, einsatz, werkstoff)
        _setze_drehrichtung(bisher, werkzeug)
        name = controller_name(werkzeug, einsatz, nummer)
        if bisher.Label != name:
            bisher.Label = name
        if bisher.ToolNumber != nummer:
            bisher.ToolNumber = nummer
        return bisher
    return controller_ohne_transaktion(dokument, job, werkzeug, einsatz, werkstoff, nummer)


def werkzeug_im_job(job, werkzeug):
    """Das Werkzeug (ToolBit), das ein Controller des Jobs schon für `werkzeug` hat, mit
    den Maßen, die die Werkzeugverwaltung jetzt übergäbe – oder None.

    Ein zweiter Controller benutzt es mit (Durchsicht W-004, D-09): Ein zweites
    im Dokument nennte FreeCAD „… L001“ – es macht den Namen eindeutig, indem es
    die Zahl am Ende ersetzt. Gelöscht wird es erst mit dem letzten Controller
    (FreeCADs onDelete).
    """
    kennung = f"{PRAEFIX}{werkzeug.kennung}"
    soll = parameter_fuer_cam(werkzeug)
    for tc in werkzeug_controller(job):
        bit = getattr(tc, "Tool", None)
        if str(getattr(bit, "ToolBitID", "") or "") == kennung and _masse_passen(bit, soll):
            return bit
    return None


def _masse_passen(bit, soll):
    """Hat das Werkzeug im Dokument die Maße `soll` (parameter_fuer_cam)?"""
    for name, wert in soll.items():
        ist = getattr(bit, name, None)
        if ist is None:
            return False
        ist = float(getattr(ist, "Value", ist))  # Länge in mm, Winkel in Grad
        if abs(ist - float(wert)) > MASS_TOLERANZ:
            return False
    return True


def _ohne_zaehler(bit, name):
    """Hat FreeCAD den Namen des neuen Werkzeugs eindeutig gemacht, weil ein anderes
    Objekt schon so heißt – aus „… L26“ wird „… L001“ –, heißt es „… L26 (2)“."""
    andere = {o.Label for o in bit.Document.Objects if o is not bit}
    if bit.Label == name or name not in andere:
        return
    zaehler = 2
    while f"{name} ({zaehler})" in andere:
        zaehler += 1
    bit.Label = f"{name} ({zaehler})"


def _setze_drehrichtung(tc, werkzeug):
    """Die Drehrichtung des Controllers aus dem Werkzeug (M3/M4, P-2026-10-02-40) – FreeCAD
    übernimmt sie beim Anlegen vom ToolBit, ein wiederverwendetes kann noch die alte tragen."""
    richtung = drehrichtung(werkzeug)
    if hasattr(tc, "SpindleDir") and str(tc.SpindleDir) != richtung:
        tc.SpindleDir = richtung


def _setze_werte(tc, werkzeug, einsatz, werkstoff):
    """Drehzahl und Vorschübe eines TC aus dem Einsatz – höchstens mit der Höchstdrehzahl der
    Maschine seines Jobs (werte_im_job); False, wenn vc oder fz fehlen."""
    job = _job_von(tc)
    n, vf, senkrecht = werte_im_job(werkzeug, einsatz, job)
    steht = werkzeug.art == wz.STOSSWERKZEUG  # Dichtnut hobeln: 0 U/min, vf ist der Hub
    if (n <= 0 and not steht) or vf <= 0:
        return False  # ohne vc und fz lieber nichts als 0 U/min
    tc.SpindleSpeed = float(round(n))
    tc.HorizFeed = FreeCAD.Units.Quantity(f"{round(vf)} mm/min")
    tc.VertFeed = FreeCAD.Units.Quantity(f"{round(senkrecht)} mm/min")
    _merke_einsatz(tc, einsatz, werkstoff)
    begrenzt = vorschub_begrenzt(werkzeug, einsatz, job)
    if begrenzt:
        FreeCAD.Console.PrintWarning(f"CAM-Addon: {tc.Label}: {begrenzt}\n")
    return True


def setze(dokument, zuordnung, job=None, werkstoff=""):
    """Setzt Drehzahl und Vorschübe; `zuordnung` = [(tc, werkzeug, einsatz), …].

    Mit `job` bekommen auch dessen Operationen, die einen der TC benutzen,
    Schrittweite und Zustelltiefe aus dem Einsatz, wenn er zu ihnen passt
    (zustellung()). Jeder TC merkt sich Einsatz und `werkstoff` (Kennung der
    Tabelle, aus der die Einsätze sind). Alles in einer Transaktion: ein
    Strg+Z nimmt es zurück. Gibt zurück, wie viele TC und Operationen gesetzt
    wurden (Gesetzt).
    """
    gesetzt = Gesetzt()
    dokument.openTransaction("Schnittwerte übernehmen")
    try:
        for tc, werkzeug, einsatz in zuordnung:
            if not _setze_werte(tc, werkzeug, einsatz, werkstoff):
                continue
            gesetzt.controller += 1
            for operation in operationen_mit(tc, job) if job is not None else []:
                neu = zustellung(operation, werkzeug, einsatz)
                for eigenschaft, wert in neu.items():
                    # Die Zustelltiefe hängt in FreeCAD an einer Formel aus dem
                    # SetupSheet (Vorgabe: Werkzeugdurchmesser) – mit ihr stünde
                    # nach dem Neuberechnen wieder D da.
                    operation.setExpression(eigenschaft, None)
                    if eigenschaft == "StepDown":
                        wert = FreeCAD.Units.Quantity(f"{wert} mm")
                    setattr(operation, eigenschaft, wert)
                if neu:
                    gesetzt.operationen.append(operation.Label)
    except Exception:
        dokument.abortTransaction()
        raise
    dokument.commitTransaction()
    dokument.recompute()
    return gesetzt


def vergleiche(job, bibliothek):
    """Drehzahl und Vorschub der TC im Job neben dem, was die Werkzeugverwaltung rechnet
    (Durchsicht W-004, D-28) – [Vergleich, …]; `veraltet` sagt, wo es nicht mehr passt.

    Gerechnet wird, was „Übernehmen“ im Dialog setzen würde: mit dem Einsatz und
    Werkstoff vom letzten Setzen (gemerkter_einsatz, werkstoff_fuer), sonst dem
    Vorschlag. Verglichen werden nur TC, die eine Operation benutzt und deren
    Werkzeug in der Werkzeugverwaltung steht, mit einem Einsatz, der vc und fz hat.
    """
    werkstoffe = bibliothek.alle_werkstoffe()
    ergebnis = []
    for tc in werkzeug_controller(job):
        werkzeug = werkzeug_von(tc, bibliothek)
        if werkzeug is None or not operationen_mit(tc, job):
            continue
        werkstoff, _gemerkt = werkstoff_fuer(job, werkstoffe, tc)
        kennung = werkstoff.kennung if werkstoff is not None else wz.ALLE
        einsaetze = werkzeug.einsaetze(kennung)
        index = vorgeschlagener_einsatz(tc, einsaetze, job)
        if index < 0:
            continue
        n, vf, _senkrecht = werte_im_job(werkzeug, einsaetze[index], job)
        if n <= 0 or vf <= 0:
            continue
        jetzt = float(getattr(tc, "SpindleSpeed", 0.0)), _mm_min(getattr(tc, "HorizFeed", None))
        ergebnis.append(
            Vergleich(tc, werkzeug, einsaetze[index], kennung, *jetzt, round(n), round(vf))
        )
    return ergebnis


def uebernimm(dokument, vergleiche_, schritt):
    """Setzt Drehzahl und Vorschübe der TC wie in der Werkzeugverwaltung (Vergleich aus
    vergleiche()) – ohne die Operationen. Ein Schritt Rückgängig namens `schritt`."""
    dokument.openTransaction(schritt)
    try:
        for v in vergleiche_:
            _setze_werte(v.tc, v.werkzeug, v.einsatz, v.werkstoff)
    except Exception:
        dokument.abortTransaction()
        raise
    dokument.commitTransaction()
    dokument.recompute()
