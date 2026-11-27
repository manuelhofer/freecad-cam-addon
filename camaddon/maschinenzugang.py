# SPDX-License-Identifier: LGPL-2.1-or-later
"""Maschinenzuordnung für den geometrischen Materialentwurf, ohne Dialog oder Ersatzmaschine."""

import os

import FreeCAD

from . import maschine as mm
from . import reichweite as rw
from . import schwenken as sw
from . import werkzeuge as wz
from .kinematik import Kinematik
from .sprache import tr


def ebene_erreichbar(job, operation):
    """True/False für die Ebene mit dem realen Werkzeug, None bei rein geometrischem Entwurf.

    Ohne zugewiesene Maschine bleibt die bisherige geometrische Vorschau erhalten.
    Eine fehlende/unlesbare tatsächliche Zuordnung bedeutet dagegen keinen Abtrag.
    Bereits geöffnete Maschinen liefern ihre aktuellen, auch ungespeicherten Anschläge.
    """
    if not sw.ist_ebene(job):
        return None
    m = _maschine(job, operation)
    if m is None or m is False:
        return m
    return sw.passende_rundachsen(m, job.Ebene, sw.rundachsen_von(job)) is not None


def _maschine(job, operation):
    """Tatsächliche Zuordnung: Maschine, None ohne Zuordnung, False wenn unlesbar."""
    grund = rw.grundjob_von(job)
    datei = getattr(job, rw.EIGENSCHAFT_MASCHINE, "") or getattr(grund, rw.EIGENSCHAFT_MASCHINE, "")
    if not datei:
        return None
    if not os.path.isfile(datei):
        return False
    try:
        doc = _offene_maschine(datei)
        if doc is None:
            # Verborgen lesen; keine sichtbare Maschine oder persönliche Bibliothek ändern.
            doc = FreeCAD.openDocument(datei, True)
        paar = next(
            (
                (a, m)
                for a in doc.Objects
                if a.TypeId == "Assembly::AssemblyObject"
                and (m := mm.finde_maschine(a)) is not None
            ),
            None,
        )
        tc = getattr(operation, "ToolController", None)
        if paar is None or tc is None:
            return False
        p = rw.Pruefung(*paar)
        aufnahme = p.werkzeugaufnahme(int(tc.ToolNumber))
        if aufnahme is None:
            return False
        from . import magazin as mg

        bibliothek = wz.Bibliothek.laden()
        mg.des_jobs(grund, bibliothek)  # die Länge am Platz im Magazin der Maschine
        ein = rw.einspannung(tc, bibliothek)
        return sw.Maschine(p, aufnahme, ein, rw.nullpunkt(grund, p))
    except Exception as fehler:
        FreeCAD.Console.PrintLog(f"CAM-Addon: Ebenenzugang: {fehler}\n")
        return False


def _offene_maschine(datei):
    """Das Dokument der Maschinendatei, wenn es schon geöffnet ist – sonst None."""
    pfad = os.path.normcase(os.path.abspath(datei))
    return next(
        (
            d
            for d in FreeCAD.listDocuments().values()
            if d.FileName and os.path.normcase(os.path.abspath(d.FileName)) == pfad
        ),
        None,
    )


# Die Anschläge eines Gelenks (Assembly) – reichweite und schwenken lesen sie aus dem offenen
# Dokument, auch ungespeichert.
ANSCHLAEGE = tuple(
    schalter + art + ende
    for art in ("Angle", "Length")
    for ende in ("Min", "Max")
    for schalter in ("Enable", "")
)


def _stand_der_maschine(datei):
    """Wovon die Maschine in `datei` gerade abhängt: geöffnet die Anschläge ihrer Gelenke (wie sie
    im Fenster stehen, auch ungespeichert – ebene_erreichbar liest genau sie), sonst wann die
    Datei gespeichert wurde; None ohne Datei."""
    if not datei or not os.path.isfile(datei):
        return None
    doc = _offene_maschine(datei)
    if doc is None:
        return os.path.getmtime(datei)
    # Gemerkt, bis sich im Dokument der Maschine etwas ändert (_Maschinen): Der Materialstand fragt
    # je Operation und je Ebene davor – in der Kette der Ebenen am Geist je Prüfung über 100-mal.
    beobachter = _Maschinen.beobachten()
    if beobachter is not None and doc.Name in beobachter.staende:
        return beobachter.staende[doc.Name]
    stand = tuple(
        (o.Name, *(str(getattr(o, n, None)) for n in ANSCHLAEGE))
        for o in doc.Objects
        if hasattr(o, "JointType")
    )
    if beobachter is not None:
        beobachter.staende[doc.Name] = stand
    return stand


class _Maschinen:
    """Ein Beobachter der Dokumente (FreeCAD.addDocumentObserver): je offenem Dokument einer
    Maschine der Stand ihrer Anschläge (_stand_der_maschine), bis sich darin etwas ändert."""

    _einer = None

    @classmethod
    def beobachten(cls):
        """Der eine Beobachter (beim ersten Bedarf angemeldet); None, wenn FreeCAD keinen nimmt."""
        if cls._einer is None:
            try:
                einer = cls()
                FreeCAD.addDocumentObserver(einer)
            except Exception:  # noqa: BLE001 – ohne Beobachter wird jedes Mal gelesen
                return None
            cls._einer = einer
        return cls._einer

    def __init__(self):
        self.staende = {}  # Name des Dokuments -> Stand der Anschläge

    def _objekt(self, obj, *_):
        try:
            self.staende.pop(obj.Document.Name, None)
        except Exception:  # noqa: BLE001 – lässt sich nicht zuordnen: alle neu
            self.staende.clear()

    slotCreatedObject = slotDeletedObject = slotChangedObject = _objekt  # noqa: N815

    def _dokument(self, dokument, *_):
        try:
            self.staende.pop(dokument.Name, None)
        except Exception:  # noqa: BLE001
            self.staende.clear()

    slotCreatedDocument = slotDeletedDocument = slotUndoDocument = _dokument  # noqa: N815
    slotRedoDocument = _dokument  # noqa: N815


def werkzeug_text(operation):
    """„T3“ – das Werkzeug der Operation für die Sätze von bahn_grund; leer ohne Werkzeug."""
    nummer = getattr(getattr(operation, "ToolController", None), "ToolNumber", 0)
    return f"T{nummer}" if nummer else ""


def bahn_grund(maschine, befehle, name="", grenzen=True, schritte=None, versatz=None, werkzeug=""):
    """Grund bei fehlender Achse, unlesbarer Bewegung oder überschrittener Grenze, sonst leer.

    Der bestehende Reichweitenkern prüft auch innere Kreisextrema. Hier werden
    keine Bewegungen begrenzt oder ersetzt; eine ungültige Operation bleibt aus.
    Ohne `grenzen` (der Abspieler) zählt eine überschrittene Grenze nicht als Grund:
    Das Prüffenster zeigt sie rot, jede Überschreitung ist eine Station, und der
    Abspieler hält an der Grenze (Spezifikation Simulation 4a/4b) – nur, was die
    Maschine gar nicht fahren kann (fremde Rundachse, unlesbare Sätze), bleibt aus.
    `schritte`: (Schritte, unbekannte Befehle) von `reichweite._bahn(befehle, …,
    rueckzug=True)`, wenn der Aufrufer sie schon hat (abfahren.abfahrt). `versatz`: In
    geschwenkter Lage zählen die Sätze vom Nullpunkt nach dem Schwenken
    (reichweite.Pruefung.versatz). `werkzeug` („T1“): für den Satz „An der Grenze stünde die Spitze
    von T1 …“ – ohne stand dort „die Spitze von  bei …“ (Alltagsteile, 2026-11-27).
    """
    p = maschine.pruefung
    kin = Kinematik(p, maschine.aufnahme, maschine.laenge, maschine.nullpunkt, versatz)
    linear, dreh = p.achsen_fuer(maschine.aufnahme)
    result = rw.Ergebnis()
    sammler = rw._Sammler(p, result)
    sammler.beginne(name, linear, dreh, kin, werkzeug)
    vorhanden = {a.buchstabe for a in maschine.rundachsen}
    fremd = {b for c in befehle for b in c.Parameters if b in rw.RUNDACHSEN} - vorhanden
    if fremd:
        return tr("mz.fehler.achse", achsen=", ".join(sorted(fremd)))
    absolut, rund = True, dict.fromkeys(vorhanden, 0.0)
    for c in befehle:
        if c.Name.upper() in ("G90", "G91"):
            absolut = c.Name.upper() == "G90"
        for a in maschine.rundachsen:
            b = a.buchstabe
            if b in c.Parameters:
                wert = float(c.Parameters[b])
                rund[b] = wert if absolut else rund[b] + wert
                if grenzen and not a.erlaubt(rund[b]):
                    return tr("mz.fehler.rundgrenze", achse=b, wert=f"{rund[b]:g}")
    if schritte is None:
        unbekannt = []
        schritte = rw._bahn(befehle, unbekannt.append, rueckzug=True)
    else:
        schritte, unbekannt = schritte
    for s in schritte:
        if not grenzen and s.art == "punkt":
            # Der Abspieler fragt nur, was die Maschine gar nicht fahren kann – Punkte sammelt
            # er selbst (am 4-Achs-Testteil 330 000 Punkte umsonst, P-2026-10-11-01).
            continue
        loesung, stellungen = kin._loesung(s.rund)
        if s.art == "punkt":
            sammler.punkt(s.ort, s.rund, loesung, stellungen)
        elif loesung is None:
            return tr("si.fehler.linear")
        elif grenzen:
            for ort in s.ort.punkte(loesung.s):
                sammler.punkt(ort, s.rund, loesung, stellungen)
    sammler.ende_operation()
    sammler.fertig()
    if grenzen and result.ueberschreitungen:
        return result.ueberschreitungen[0].text()
    if unbekannt:
        return tr("mz.fehler.befehle", befehle=", ".join(unbekannt))
    return "; ".join(result.hinweise) if grenzen else ""


_ERREICHBAR = {}  # _schluessel() -> True/False/None
_ERREICHBAR_HOECHSTENS = 256


def operation_erreichbar(job, operation):
    """Erreichbarkeit der vollständigen tatsächlichen Bahn für den Materialentwurf – gemerkt je
    Job, Ebene, Maschine (Datei und Stand – geöffnet ihre Anschläge, _stand_der_maschine),
    Bahn, Werkzeug und Nullpunkt (P-2026-10-11-104): Der
    Materialstand baut daraus seine Schlüssel, bei jeder Vorschau und für jede Ebene einer Kette
    neu – am Geist aus einem STL je Ebene 3,5 min im Fenster für dieselben 69.000 Sätze."""
    schluessel = _schluessel(job, operation)
    if schluessel is not None and schluessel in _ERREICHBAR:
        return _ERREICHBAR[schluessel]
    ergebnis = _operation_erreichbar(job, operation)
    if schluessel is not None:
        if len(_ERREICHBAR) >= _ERREICHBAR_HOECHSTENS:
            _ERREICHBAR.clear()
        _ERREICHBAR[schluessel] = ergebnis
    return ergebnis


def _schluessel(job, operation):
    """Wovon operation_erreichbar() abhängt – None, wenn sich das nicht sagen lässt (dann
    rechnen)."""
    from . import materialstand as ms

    try:
        grund = rw.grundjob_von(job)
        datei = getattr(job, rw.EIGENSCHAFT_MASCHINE, "") or getattr(
            grund, rw.EIGENSCHAFT_MASCHINE, ""
        )
        stand = _stand_der_maschine(datei)
        bibliothek = wz.datei_pfad()
        werkzeuge = os.path.getmtime(bibliothek) if os.path.isfile(bibliothek) else None
        lage = sw.ebene_von(job)
        tc = operation.ToolController
        return (
            job.Document.Name,
            job.Name,
            tuple(lage.toMatrix().A) if lage is not None else None,
            datei,
            stand,
            werkzeuge,
            ms._kennung_op(operation),
            int(getattr(tc, "ToolNumber", 0)),
            tuple(rw.nullpunkt(grund)),
        )
    except Exception:  # noqa: BLE001 – ohne Schlüssel wird gerechnet
        return None


def _operation_erreichbar(job, operation):
    """operation_erreichbar() ohne Merken."""
    m = _maschine(job, operation)
    if m is None or m is False:
        return m
    try:
        befehle = m.pruefung.befehle(
            operation,
            job if sw.ist_ebene(job) else None,
            m.aufnahme,
            m.laenge,
            m.nullpunkt,
        )
        versatz = m.pruefung.versatz(operation, m.aufnahme, m.laenge, m.nullpunkt)
        return not bahn_grund(
            m, befehle, operation.Label, versatz=versatz, werkzeug=werkzeug_text(operation)
        )
    except (ValueError, RuntimeError) as fehler:
        FreeCAD.Console.PrintLog(f"CAM-Addon: Bahnzugang: {fehler}\n")
        return False
