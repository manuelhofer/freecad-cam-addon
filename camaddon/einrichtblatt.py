# SPDX-License-Identifier: LGPL-2.1-or-later
"""Das Einrichtblatt (W-019; Manuel, 2026-10-12: „eine einrichtblatt zum drucken/als pdf … wo
drinnen steht 1. fräser und deren ausspannlängen zum halter 2. der halter mit abmessungen 3. das
spannwerkzeug 4. das rohteil 5. der nullpunkt 6. die einzelnen arbeitsschritte“; „generell soll
das einrichtblatt für JEDE bearbeitung generiert werden können !!!!“).

blatt(job) sammelt aus dem Job, was an der Maschine gebraucht wird: die Werkzeuge mit Halter und
Ausspannlänge (wie „Auf der Maschine prüfen“ und der Kopf des Programms: wegkippen.einspannung),
je Aufspannung Rohteil, Spannmittel, Nullpunkt und die Schritte – die geschwenkten Ebenen (3+2)
gehören zur Aufspannung ihres Grundjobs, jede Aufspannung einer N-Kant-Stange ist eine eigene.
html(blatt) schreibt es als Seite zum Drucken oder als PDF (gui_einrichtblatt). Läuft ohne
Oberfläche.
"""

import html as _html
import math
import os
from dataclasses import dataclass, field

from .job_operationen import operationen_von


@dataclass
class Werkzeug:
    nummer: int
    name: str
    art: str
    durchmesser: float  # mm
    schneidenlaenge: float  # mm, 0: unbekannt
    ausspannlaenge: float  # mm ab Halter (Nase bis Spitze), 0: unbekannt
    laenge: float  # mm ab Spindelnase, 0: unbekannt
    halter: str  # Name des Halters, "" ohne
    halter_masse: str  # „Ø 40 · 70 lang · Spanntiefe 30“, "" ohne
    geschaetzt: bool = False  # Länge nicht eingetragen, nur geschätzt
    halter_link: str = ""  # die Katalogseite des Halters (halter.Halter.link), "" ohne
    bild: str = ""  # Pfad eines Bilds von Halter und Werkzeug (gui_einrichtblatt), "" ohne
    halter_objekt: object = field(default=None, repr=False)  # halter.Halter fürs Bild
    werkzeug_objekt: object = field(default=None, repr=False)  # werkzeuge.Werkzeug fürs Bild


@dataclass
class Schritt:
    nummer: int
    name: str
    werkzeug: str  # „T1“ – Name und Maße stehen oben in der Werkzeugliste
    werte: str  # „S 8000 · F 1200 · ap 6 · ae 1,5“
    minuten: float  # 0: unbekannt
    lage: str = ""  # die Ebene (3+2), "" ohne Schwenken
    kuehlung: str = ""  # „Flut“, „Nebel“ … (CoolantMode der Operation), "" ohne


@dataclass
class Aufspannung:
    titel: str  # „Aufspannung 1 – Job“
    rohteil: str
    spannung: str
    nullpunkt: str
    schritte: list = field(default_factory=list)  # [Schritt]
    register: str = ""  # das Nullpunkt-Register des Jobs (CAM: Fixtures), „G54“; "" ohne
    programm: str = ""  # „W.nc · O1234 · Fanuc“ (postprozessor.programm_des_jobs); "" ohne
    bild: str = ""  # Pfad eines Bilds der Aufspannung, "" ohne
    bild_achsen: bool = False  # im Bild das Koordinatensystem am Nullpunkt (gui_einrichtblatt)
    job: object = None  # der Job der Aufspannung (fürs Bild)
    ebenen: dict = field(default_factory=dict)  # Lage (Schritt.lage) → Job der Ebene (3+2)
    ebenen_bilder: dict = field(default_factory=dict)  # Lage → Pfad eines Bilds der Ebene
    # Tilted planes without a swivel cycle: where the work offset must lie from the rotary axes
    # (ebenen_lage.des_jobs), "" without
    drehachsen: str = ""
    # Wie tief jeder Fräser neben dem Rohteil fährt und wie hoch Spannmittel dort höchstens
    # stehen dürfen (neben_text), "" ohne
    neben: str = ""


@dataclass
class Blatt:
    dokument: str
    maschine: str
    datum: str
    version: str
    werkzeuge: list = field(default_factory=list)  # [Werkzeug]
    werkstoff: str = ""  # der Werkstoff, mit dem gerechnet wird (job_schnittwerte.werkstoff_fuer)
    aufspannungen: list = field(default_factory=list)  # [Aufspannung]
    hinweise: list = field(default_factory=list)  # [str]


def grundjob(job):
    """Der Job, dessen Blatt zu `job` gehört: bei einer Ebene oder einer Aufspannung der
    Stange ihr Grundjob."""
    from . import schwenken as sw

    if sw.ist_ebene(job) or sw.ist_umspannen(job):
        return job.Grundjob
    return job


def blatt(job, datum, version, bibliothek=None):
    """Das Einrichtblatt zu `job` (zu einer Ebene oder Aufspannung: das ihres Grundjobs)."""
    from . import magazin
    from . import maschinenspeicher as msp
    from . import postprozessor as pp
    from . import reichweite as rw
    from . import schwenken as sw
    from . import werkzeuge as wz
    from .sprache import tr

    if bibliothek is None:
        try:
            bibliothek = wz.Bibliothek.laden()
        except Exception:  # noqa: BLE001 – ohne Werkzeugverwaltung: was CAM weiß
            bibliothek = None
    magazin_ = None
    if bibliothek is not None:
        from . import magazin as mg

        # die Halter aus dem Magazin der Maschine (W-024), die Kühlart je Werkzeug (H5)
        magazin_ = mg.des_jobs(job, bibliothek)
    grund = grundjob(job)
    pfad = magazin.maschine_von(grund)
    eintrag = msp.finde(msp.laden(), pfad) if pfad else None
    if eintrag is not None:
        maschine = eintrag.name
    else:
        maschine = os.path.splitext(os.path.basename(pfad))[0] if pfad else "–"
    ergebnis = Blatt(dokument=grund.Document.Label, maschine=maschine, datum=datum, version=version)
    ergebnis.werkstoff = _werkstoff_text(grund, bibliothek, tr)
    dynamik = msp.dynamik_des_jobs(grund)
    gesehen = {}
    nummer = 0
    for k, aufjob in enumerate([grund, *sw.aufspannungen_von(grund)], 1):
        aufspannung = Aufspannung(
            titel=tr("eb.aufspannung", nummer=k, name=aufjob.Label),
            rohteil=rohteil_text(grund, tr),
            spannung=spannung_text(aufjob, tr),
            nullpunkt=nullpunkt_text(aufjob, tr),
            job=aufjob,
            register=", ".join(str(r) for r in (getattr(aufjob, "Fixtures", None) or [])),
            programm=pp.programm_des_jobs(aufjob),
        )
        paare = rw.operationen_mit_ebene(aufjob)
        mit_ebenen = any(ebene is not None for _op, ebene in paare)
        for op, ebene in paare:
            tc = getattr(op, "ToolController", None)
            w = None
            if tc is not None:
                if tc.Name not in gesehen:
                    gesehen[tc.Name] = _werkzeug(tc, bibliothek)
                w = gesehen[tc.Name]
            nummer += 1
            lage = ""
            if mit_ebenen:
                lage = tr("eb.ohne_ebene")
                if ebene is not None:
                    rund = getattr(ebene, "Rundachsen", "") or "–"
                    lage = tr("eb.ebene", name=ebene.Label, rundachsen=rund)
                    aufspannung.ebenen.setdefault(lage, ebene)
            aufspannung.schritte.append(
                Schritt(
                    nummer=nummer,
                    name=op.Label,
                    # nur „T1“: Der Fräser steht oben schon mit allen Maßen – hier zählen die
                    # Werte (Manuel, 2026-10-18: „sehr oft welches Werkzeug … sehr wenig Werte“)
                    werkzeug=f"T{w.nummer}" if w is not None else "–",
                    werte=_messen_text(op, tr) or _werte(op, tc),
                    minuten=minuten(op, tc, dynamik),
                    lage=lage,
                    kuehlung=_kuehlung_text(op, tr, tc, bibliothek, magazin_),
                )
            )
            knapp = _knapp(aufjob, op, tc, bibliothek, ebene is not None)
            if knapp and knapp not in ergebnis.hinweise:
                ergebnis.hinweise.append(knapp)
        aufspannung.drehachsen = drehachsen_text(aufjob) if mit_ebenen else ""
        aufspannung.neben, zu_hoch = neben_text(aufjob, gesehen, tr)
        if zu_hoch and zu_hoch not in ergebnis.hinweise:
            ergebnis.hinweise.append(zu_hoch)
        ergebnis.aufspannungen.append(aufspannung)
    # Je Werkzeug eine Zeile: Schruppen und Schlichten mit demselben Fräser sind zwei Controller,
    # an der Maschine aber ein Werkzeug (am C-Ring stand T3 zweimal da).
    einmal = {}
    for w in sorted(gesehen.values(), key=lambda w: w.nummer):
        einmal.setdefault((w.nummer, w.name, round(w.durchmesser, 6)), w)
    ergebnis.werkzeuge = list(einmal.values())
    for w in ergebnis.werkzeuge:
        if w.geschaetzt:
            ergebnis.hinweise.insert(0, tr("eb.hinweis.geschaetzt", nummer=w.nummer))
    return ergebnis


def drehachsen_text(job):
    """Where the work offset must lie from the rotary axes – the sentences in the head of the program
    (ebenen_lage), for tilted planes the control does not swivel itself; "" otherwise."""
    from . import ebenen_lage as el

    try:
        saetze = el.des_jobs(job, steuerung_des_jobs(grundjob(job)))
        return " ".join(s.strip() + ("" if s.endswith(":") else ".") for s in saetze)
    except Exception:  # noqa: BLE001 – one line less, the sheet still comes
        return ""


def neben_text(job, werkzeuge, tr):
    """(Satz, Hinweis): je Fräser, wie tief er neben dem Rohteil fährt (spannung.neben_dem_rohteil
    – Z und unter der Oberkante), und bis wohin Spannmittel dort höchstens stehen dürfen; der
    Hinweis, wenn „gespannt“ höher eingetragen ist. ("", "") ohne. `werkzeuge`: {Name des
    Controllers: Werkzeug} wie in blatt()."""
    from . import spannung

    try:
        neben = spannung.neben_dem_rohteil(job)
    except Exception:  # noqa: BLE001 – ein Satz weniger, das Blatt geht trotzdem
        return "", ""
    if not neben:
        return "", ""
    from . import reichweite as rw

    # Im Rohteil des Jobs selbst, wie spannung.neben_dem_rohteil: Eine umgespannte Aufspannung
    # hängt am ersten Job (grundjob), liegt aber in ihrem eigenen Rohteil – mit dem des ersten
    # stand an der umgespannten Platte „T1 bis Z 0 (26 mm unter der Oberkante) – bis an die
    # Unterkante“, obwohl T1 dort nur 1 mm unter der Oberkante plant (Alltagsteile Runde 2,
    # 2026-11-28).
    box = rw.grundjob_von(job).Stock.Shape.BoundBox
    je_werkzeug = {}
    for op, z in neben:
        tc = getattr(op, "ToolController", None)
        w = werkzeuge.get(tc.Name) if tc is not None else None
        nummer = w.nummer if w is not None else int(getattr(tc, "ToolNumber", 0) or 0)
        je_werkzeug[nummer] = min(je_werkzeug.get(nummer, z), z)
    liste = ", ".join(
        tr("eb.neben.werkzeug", nummer=n, z=_zahl(z), unter=_zahl(box.ZMax - z), mm=_mm())
        for n, z in sorted(je_werkzeug.items())
    )
    grenze = min(je_werkzeug.values()) - spannung.NEBEN_LUFT
    hoehe = grenze - box.ZMin
    if hoehe > 0:
        satz = tr("eb.neben.grenze", liste=liste, z=_zahl(grenze), hoehe=_zahl(hoehe), mm=_mm())
    else:
        satz = tr("eb.neben.ganz", liste=liste)
    hinweis = ""
    gespannt = spannung.gespannt(job)
    if gespannt > 0 and gespannt > max(hoehe, 0.0) + 1e-6:
        hinweis = tr(
            "eb.neben.zu_hoch", gespannt=_zahl(gespannt), hoehe=_zahl(max(hoehe, 0.0)), mm=_mm()
        )
    return satz, hinweis


def _werkstoff_text(job, bibliothek, tr):
    """Der Werkstoff, mit dem die Schnittwerte gerechnet sind (job_schnittwerte.werkstoff_fuer:
    der des Rohteils, sonst der zuletzt benutzte) – „nicht eingetragen“ ohne."""
    from . import job_schnittwerte as js
    from . import werkstoffe as ws

    werkstoff = None
    if bibliothek is not None:
        try:
            werkstoff, _gemerkt = js.werkstoff_fuer(job, bibliothek.alle_werkstoffe())
        except Exception:  # noqa: BLE001 – ohne ihn steht „nicht eingetragen“
            werkstoff = None
    return ws.anzeige(werkstoff) if werkstoff is not None else tr("eb.werkstoff.keiner")


def _kuehlung_text(op, tr, tc=None, bibliothek=None, magazin=None):
    """Die Kühlung der Bearbeitung in Worten – wie im Programm (kuehlung.kuehlart); "" ohne."""
    from . import kuehlung as kl

    art = kl.kuehlart(op, tc, bibliothek, magazin)
    texte = {
        "aussen": tr("eb.kuehlung.aussen"),
        "innen": tr("eb.kuehlung.innen"),
        "nebel": tr("eb.kuehlung.nebel"),
        "luft": tr("eb.kuehlung.luft"),
    }
    return texte.get(art, "")


def _werkzeug(tc, bibliothek):
    """Ein Werkzeug des Blatts: Maße aus der Werkzeugverwaltung (sonst vom CAM-Werkzeug), Halter
    und Ausspannlänge wie „Auf der Maschine prüfen“ (wegkippen.einspannung: ohne gewählten Halter
    der vorgeschlagene, dann „vorgeschlagen“ am Namen)."""
    from . import halter as hl
    from . import job_schnittwerte as js
    from . import reichweite as rw
    from . import wegkippen as wk
    from . import werkzeuge as wz
    from .sprache import tr

    laenge, quelle = rw.werkzeuglaenge(tc, bibliothek)
    masse = rw.werkzeugmasse(tc, bibliothek, laenge)
    werkzeug = js.werkzeug_von(tc, bibliothek) if bibliothek is not None else None
    if werkzeug is not None:
        name = wz.anzeigename(werkzeug)
    else:  # das CAM-Werkzeug, ohne das „T1 “ vorn, das die Spalte T schon zeigt
        name = getattr(getattr(tc, "Tool", None), "Label", "") or tc.Label
        vorn = f"T{int(getattr(tc, 'ToolNumber', 0) or 0)} "
        name = name[len(vorn) :] if name.startswith(vorn) else name
    art = wz.art_text(werkzeug.art) if werkzeug is not None else ""
    halter = None
    ausspannung = 0.0
    if werkzeug is not None:
        try:
            halter, _schaft, ausspannung = wk.einspannung(tc, bibliothek)
        except ValueError:  # gewinkelter Halter: keine Länge längs der Spindel
            halter = rw.werkzeughalter(tc, bibliothek)
    halter_name = masse_text = ""
    if halter is not None:
        halter_name = halter.name or halter.bezeichnung
        if hl.ist_vorschlag(halter):
            halter_name = tr("pp.kopf.halter_vorschlag", halter=halter_name)
        masse_text = tr(
            "eb.halter_masse",
            d=_ohne_nullen(halter.groesster_durchmesser, 2),
            laenge=_ohne_nullen(halter.laenge, 2),
            tiefe=_ohne_nullen(halter.spanntiefe, 2),
        )
    eingetragen = (rw.LAENGE_SPINDELNASE, rw.LAENGE_AUSSPANN)
    return Werkzeug(
        nummer=int(getattr(tc, "ToolNumber", 0) or 0),
        name=name,
        art=art,
        durchmesser=masse.durchmesser,
        schneidenlaenge=masse.schneide,
        ausspannlaenge=max(float(ausspannung), 0.0),
        laenge=float(laenge) if halter is not None and not halter.gewinkelt else 0.0,
        halter=halter_name,
        halter_masse=masse_text,
        halter_link=getattr(halter, "link", "") if halter is not None else "",
        geschaetzt=werkzeug is not None and quelle not in eingetragen,
        halter_objekt=halter,
        werkzeug_objekt=werkzeug,
    )


def _knapp(job, op, tc, bibliothek, geschwenkt):
    """Der Satz aus dem Kopf des Programms, wenn der Fräser zu kurz heraussteht – sonst ""."""
    from . import postprozessor as pp

    nummer = int(getattr(tc, "ToolNumber", 0) or 0) if tc is not None else 0
    try:
        return pp._einspannung_und_knapp(job, op, tc, nummer, bibliothek, geschwenkt)[1]
    except Exception:  # noqa: BLE001 – ein Hinweis weniger, das Blatt geht trotzdem
        return ""


def _werte(op, tc):
    """„S 8000 · F 1200 · vc 150 · fz 0,05 · ap 6 · ae 1,5 · Eintauchwinkel 3°“ – Drehzahl und
    Vorschub des Controllers, daraus Schnittgeschwindigkeit und Vorschub je Zahn (mit Ø und
    Schneidenzahl des Werkzeugs), dazu, was die Operation an Zustellung, Zeilenabstand und
    Eintauchwinkel trägt – alles, was man an der Maschine einträgt (Manuel, 2026-10-18: „ich hätte
    gern alle auch fz und vc ... auch eintauchwinkel wenn er vorhanden ist“)."""
    teile = []
    if tc is not None:
        drehzahl = float(getattr(tc, "SpindleSpeed", 0) or 0)
        if drehzahl > 0:
            teile.append(f"S {drehzahl:.0f}")
        try:
            vorschub = float(tc.HorizFeed.getValueAs("mm/min"))
        except AttributeError:
            vorschub = 0.0
        if vorschub > 0:
            teile.append(f"F {vorschub:.0f}")
        teile.extend(_vc_fz(tc, drehzahl, vorschub))
    for name, kurz in (("Zustellung", "ap"), ("StepDown", "ap"), ("Zeilenabstand", "ae")):
        wert = getattr(op, name, None)
        if wert is None or any(t.startswith(kurz) for t in teile):
            continue
        try:
            zahl = float(wert.getValueAs("mm"))
        except AttributeError:
            zahl = float(wert or 0.0)
        if zahl > 0:
            teile.append(f"{kurz} {_zahl(zahl)}")
    winkel = _grad(getattr(op, "Eintauchwinkel", None))
    if winkel > 0:
        from .sprache import tr

        teile.append(f"{tr('eb.eintauchwinkel')} {_ohne_nullen(winkel, 1)}°")
    return " · ".join(teile) or "–"


def _messen_text(op, tr):
    """Beim Messstopp mit Messmerkmal (messstopp.merkmal_zeile, Plan C3b): „messen: Tasche 59,4 ×
    39,4 mm ±0,02“ – das Sollmaß nach dem Gang davor, für den Bediener (auch zum Messen von Hand);
    sonst ""."""
    from . import messen
    from . import messstopp as ms

    if not ms.ist_messstopp(op):
        return ""
    gemessen = ms.merkmal_von(list(getattr(op, "Gcode", []) or []))
    if gemessen is None:
        return ""
    return tr("eb.messen", was=messen.text(*gemessen))


def _vc_fz(tc, drehzahl, vorschub):
    """[„vc 150“, „fz 0,05“] aus Drehzahl, Vorschub, Ø und Schneidenzahl des Werkzeugs – leer,
    wo eins fehlt. vc in m/min (im Zollsystem ft/min), fz in der Längeneinheit je Zahn."""
    from . import einheiten

    werkzeug = getattr(tc, "Tool", None)
    try:
        durchmesser = float(werkzeug.Diameter.getValueAs("mm"))
    except AttributeError:
        durchmesser = float(getattr(werkzeug, "Diameter", 0) or 0)
    schneiden = int(float(getattr(werkzeug, "Flutes", 0) or 0))
    teile = []
    if drehzahl > 0 and durchmesser > 0:
        vc = math.pi * durchmesser * drehzahl / 1000.0  # m/min
        if einheiten.in_zoll():
            teile.append(f"vc {vc / 0.3048:.0f} ft/min")
        else:
            teile.append(f"vc {vc:.0f}")
    if drehzahl > 0 and vorschub > 0 and schneiden > 0:
        teile.append(f"fz {einheiten.text(vorschub / (drehzahl * schneiden), einheiten.LAENGE, 3)}")
    return teile


def _grad(wert):
    """Ein Winkel (Quantity oder Zahl) in Grad – 0 ohne."""
    if wert is None:
        return 0.0
    try:
        return float(wert.getValueAs("deg"))
    except AttributeError:
        try:
            return float(wert)
        except (TypeError, ValueError):
            return 0.0


def _ohne_nullen(wert, stellen):
    """„3“, „2,5“ – mit dem gewählten Dezimalzeichen, ohne Nullen hinten."""
    from . import einheiten
    from .werkstoffe import mit_dezimalzeichen

    text = f"{wert:.{stellen}f}".rstrip("0").rstrip(".")
    return mit_dezimalzeichen(text, einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT)


def _tr(schluessel):
    from .sprache import tr

    return tr(schluessel)


def minuten(op, tc, dynamik=(0.0, 0.0)):
    """Die Zeit der Operation in Minuten aus ihren Sätzen – mit dem F jedes Satzes (ohne F der
    Vorschub des Controllers), Eilgang und Beschleunigung der Maschine (`dynamik`:
    maschinenspeicher.dynamik_des_jobs; 0: die Vorgabe) wie fahrzeit. Dreht eine Rundachse,
    zählen ihre Grad wie mm (wie flanke_bahn), G93 wie „Auf der Maschine prüfen“ (der Satz dauert
    1 ÷ F s) – genauer rechnet dort abfahren mit den Achsen der Maschine. 0, wenn sie sich nicht
    rechnen lässt (unbekannte Sätze, kein Vorschub)."""
    try:
        befehle = op.Path.Commands
    except Exception:  # noqa: BLE001
        return 0.0
    return _minuten(befehle, vorschub_von(tc), dynamik)


def vorschub_von(tc):
    """Der Vorschub des Controllers (mm/s) – für Sätze ohne F; 0 ohne."""
    try:
        return float(tc.HorizFeed.getValueAs("mm/s"))
    except AttributeError:
        return 0.0


def minuten_gcode(gcode, vorgabe, dynamik=(0.0, 0.0)):
    """minuten() für eine große Operation in einem Nebenrechner (FertigFenster in
    gui_bearbeitung_beta): `gcode` ihr op.Path.toGCode(), `vorgabe` vorschub_von(Controller). Der
    G-Code hat 6 Nachkommastellen – die Zeit weicht um Milliardstel ab (am Deckel 6,749539373
    gegen 6,749539369 min), gezeigt wird sie auf Zehntel."""
    import Path

    return _minuten(Path.Path(gcode).Commands, vorgabe, dynamik)


def _minuten(befehle, vorgabe, dynamik):
    """minuten() aus den Befehlen der Operation; `vorgabe`: der Vorschub ohne F (mm/s)."""
    from . import fahrzeit as fz
    from . import reichweite as rw

    eilgang = (dynamik[0] or fz.EILGANG) / 60.0
    a = dynamik[1] or fz.BESCHLEUNIGUNG
    unbekannt = []
    saetze = []
    letzter = letzte_rund = None
    try:
        schritte = list(rw._bahn(befehle, unbekannt.append))
    except Exception:  # noqa: BLE001
        return 0.0
    for s, danach in zip(schritte, [*schritte[1:], None], strict=False):
        if (
            s.eilgang
            and s.anteil < 1.0
            and letzter is not None
            and danach is not None
            and danach.satz == s.satz
        ):
            continue  # a rapid with rotation comes in 1° steps – the machine does not stop there
        dreht = tuple(w - (letzte_rund or s.rund).get(b, 0.0) for b, w in sorted(s.rund.items()))
        drehung = tuple(abs(w) for w in dreht)
        if s.art == "bogen":
            bogen = s.ort
            ende = bogen.bei(1.0)
            weg = math.hypot(abs(bogen.winkel) * bogen.radius, bogen.steigung)
            d = _richtung(bogen.bei(0.0), ende)
            von = (*_richtung(bogen.bei(0.0), bogen.bei(0.01)), *dreht)
            bis = (*_richtung(bogen.bei(0.99), ende), *dreht)
        else:
            ende = s.ort
            if letzter is None:
                letzter, letzte_rund = ende, s.rund
                continue
            d = _richtung(letzter, ende)
            weg = math.sqrt(sum(x * x for x in d))
            von = bis = (*d, *dreht)
        if s.eilgang:
            wege = (*d, *drehung)
            fest = fz.eilgangzeit(wege, (eilgang,) * len(wege), (a,) * len(wege))
            saetze.append(fz.Satz(0.0, eilgang, a, fest=fest))
        elif s.invers and s.vorschub > 0:
            saetze.append(fz.Satz(0.0, 0.0, 0.0, fest=s.anteil / s.vorschub))
        else:
            tempo = s.vorschub if s.vorschub > 0 else vorgabe
            if tempo <= 0:
                return 0.0
            saetze.append(fz.Satz(max(weg, sum(drehung)), tempo, a, von, bis))
        letzter, letzte_rund = ende, s.rund
    if unbekannt or not saetze:
        return 0.0
    return sum(fz.zeiten(saetze)) / 60.0


def _richtung(p, q):
    return tuple(b - a for a, b in zip(p, q, strict=True))


def _zahl(wert):
    """Eine Länge für einen Satz: im gezeigten Maßsystem, mit dem gewählten Dezimalzeichen."""
    from . import einheiten

    return einheiten.text(wert, einheiten.LAENGE, 2)


def _mm():
    from . import einheiten

    return einheiten.einheit(einheiten.LAENGE)


def rohteil_text(job, tr):
    """Das Rohteil des Jobs in Worten: N-Kant-Stange, Rundstange (4-Achs), stehender Zylinder,
    Quader mit Aufmaß, ein Körper aus dem Dokument oder ein Quader."""
    from . import n_eck, spannung
    from . import vierachs_achsen as va
    from . import vierachs_rohteil as vr

    rohteil = getattr(job, "Stock", None)
    form = getattr(rohteil, "Shape", None)
    if form is None or form.isNull():
        return "–"
    bb = form.BoundBox
    if n_eck.ist_n_eck(job):
        return tr(
            "eb.rohteil.n_eck",
            mm=_mm(),
            n=int(getattr(job, n_eck.EIGENSCHAFT_N)),
            sw=_zahl(bb.YLength),
            l=_zahl(bb.XLength),
        )
    if vr.ist_stange(job, rohteil):
        import FreeCAD

        laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
        return tr(
            "eb.rohteil.stange",
            mm=_mm(),
            d=_zahl(2 * float(rohteil.Radius)),
            l=_zahl(float(rohteil.Height)),
            achse=va.achsbuchstabe(laengs) or "–",
        )
    kreis = spannung.rund(rohteil)
    if kreis is not None:
        return tr("eb.rohteil.zylinder", mm=_mm(), d=_zahl(2 * kreis[2]), h=_zahl(bb.ZLength))
    quader = tr(
        "eb.rohteil.quader", mm=_mm(), x=_zahl(bb.XLength), y=_zahl(bb.YLength), z=_zahl(bb.ZLength)
    )
    masse = (getattr(job, "CamAddonRohteilMasse", "") or "").split(";")
    if hasattr(rohteil, "ExtZpos") and len(masse) >= 5:
        # Ein Quader mit eingegebenen Maßen (W-028): wo das Teil darin liegt.
        werte = {"rohteil": quader, "wert": _zahl(float(masse[4])), "mm": _mm()}
        if masse[3] == "unten":
            return tr("eb.rohteil.masse.unten", **werte)
        return tr("eb.rohteil.masse.oben", **werte)
    if hasattr(rohteil, "ExtZpos"):
        werte = {n: float(getattr(rohteil, n).getValueAs("mm")) for n in
                 ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos")}  # fmt: skip
        seiten = [werte[n] for n in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos")]
        seite = (
            _zahl(seiten[0]) if max(seiten) - min(seiten) < 1e-6 else "/".join(map(_zahl, seiten))
        )
        return tr(
            "eb.rohteil.aufmass",
            mm=_mm(),
            rohteil=quader,
            oben=_zahl(werte["ExtZpos"]),
            seite=seite,
            unten=_zahl(werte["ExtZneg"]),
        )
    original = (getattr(rohteil, "Objects", None) or [None])[0]
    if original is not None:
        return tr("eb.rohteil.koerper", name=original.Label)
    return quader


def spannung_text(job, tr):
    """Das Spannmittel des Jobs: Schraubstock am Ende der N-Kant-Stange, Futter der Rundachse,
    Dreibackenfutter oder Schraubstock – mit der Spanntiefe; „nicht eingetragen“ ohne."""
    from . import n_eck

    if n_eck.ist_n_eck(job):
        return tr("eb.spannung.n_eck", mm=_mm(), tiefe=_zahl(n_eck.spannlaenge(job)))
    from . import schwenken as sw

    if sw.ist_umspannen(job):
        # Gekippt gespannt an der 3-Achs-Fräse (gui_bearbeitung._gekippt_anlegen).
        import FreeCAD

        unten = getattr(job, "CamAddonUmgespanntUnten", None)
        if unten is not None:
            # Von Hand umgespannt („Anlegen und Teil umspannen …“): welche Fläche jetzt unten liegt
            # – nicht „gekippt … nach oben (Winkelstück …)“ wie bei einer schrägen Fläche.
            # Das Spannmittel dieser Aufspannung (ihre Spanntiefe), nicht das der ersten.
            return tr(
                "eb.spannung.umgespannt", text=spannmittel_text(job, job, tr), flaeche=unten or "–"
            )
        neigung, achse = sw.kippung(sw.normale_der(FreeCAD.Placement(job.Ebene)))
        return tr(
            "eb.spannung.gekippt",
            text=spannung_text(job.Grundjob, tr),
            winkel=f"{neigung:.0f}",
            achse=tr("ba.gekippt.um", achse=achse) if achse else "",
            flaeche=getattr(job, "Flaeche", "") or "–",
        )
    return spannmittel_text(job, grundjob(job), tr)


def spannmittel_text(job, grund, tr):
    """Das Spannmittel des Jobs mit der Spanntiefe, aus dem Rohteil und den Einträgen von `grund`
    (dem Grundjob, für eine von Hand umgespannte Aufspannung: dem Job selbst) – „nicht
    eingetragen“ ohne."""
    from . import spannung
    from . import vierachs_rohteil as vr

    rohteil = getattr(grund, "Stock", None)
    kreis = spannung.rund(rohteil)
    if kreis is not None and vr.im_tischfutter(grund):
        # Geschwenkt („C, A auf 90°“): Das Rohr steht im Dreibackenfutter mitten auf dem Rundtisch.
        d, hoehe = spannung.futter_masse(kreis[2])
        return tr(
            "eb.spannung.tischfutter",
            mm=_mm(),
            d=_zahl(d),
            hoehe=_zahl(hoehe),
            tiefe=_zahl(vr.spannlaenge(grund)),
        )
    if vr.ist_stange(job, rohteil) and vr.mit_reitstock(grund):
        # Vorn stützt der Reitstock: Die Stange braucht dort eine Zentrierbohrung.
        # Der Zapfen, wie die Stange ihn hat (Stange.vorn): mit Planaufmaß 15 15 mm, nicht 10.
        return tr(
            "eb.spannung.reitstock",
            mm=_mm(),
            tiefe=_zahl(vr.spannlaenge(job)),
            zapfen=_zahl(vr.vorn_laenge(grund)),
        )
    if vr.ist_stange(job, rohteil):
        return tr("eb.spannung.stange", mm=_mm(), tiefe=_zahl(vr.spannlaenge(job)))
    from . import spannmittel as sm

    auf = sm.aufspannung(job)
    if auf is not None:  # aus der Sammlung, auf dem Tisch eingerichtet (W-042)
        return sm.beschreibung(auf, tr)
    tiefe = spannung.gespannt(grund)
    if tiefe <= 0:
        return tr("eb.spannung.keine")
    kreis = spannung.rund(rohteil)
    if kreis is not None:
        d, hoehe = spannung.futter_masse(kreis[2])
        return tr(
            "eb.spannung.futter", mm=_mm(), d=_zahl(d), hoehe=_zahl(hoehe), tiefe=_zahl(tiefe)
        )
    return tr("eb.spannung.schraubstock", mm=_mm(), tiefe=_zahl(tiefe))


# Am Job gemerkt, welchen Punkt des Rohteils der Assistent „Bearbeitung“ als Nullpunkt gesetzt hat
# („sx,sy,sz“ wie gui_bearbeitung.nullpunkte, „modell“: wie im Modell) und um wie viel verschoben.
EIGENSCHAFT_NULLPUNKT = "CamAddonNullpunkt"
EIGENSCHAFT_NULLPUNKT_VERSATZ = "CamAddonNullpunktVersatz"
# mm: so nah muss der gewählte Punkt des Rohteils am Ursprung liegen, damit das Blatt ihn so nennt –
# die Hüllbox gekrümmter Flächen ist nicht genauer (am C-Ring 0,02 mm daneben: aus „Mitte oben“
# wurde „X 30,46 mm von links · Y 30,96 mm von vorne“).
NULLPUNKT_GENAU = 0.05


def nullpunkt_merken(job, lage, versatz=(0.0, 0.0, 0.0)):
    """Merkt am Job den gewählten Punkt `lage` ((sx, sy, sz), None: wie im Modell) und den
    Versatz (mm) – für nullpunkt_text. Ausgeblendete Eigenschaften, ohne eigene Transaktion."""
    for name, art, wert in (
        (EIGENSCHAFT_NULLPUNKT, "App::PropertyString",
         "modell" if lage is None else ",".join(str(int(s)) for s in lage)),
        (EIGENSCHAFT_NULLPUNKT_VERSATZ, "App::PropertyVector", tuple(float(v) for v in versatz)),
    ):  # fmt: skip
        if name not in job.PropertiesList:
            job.addProperty(art, name, "CAM-Addon", "")
            job.setEditorMode(name, 2)
        if art == "App::PropertyVector":
            import FreeCAD

            wert = FreeCAD.Vector(*wert)
            if (getattr(job, name) - wert).Length > 1e-9:
                setattr(job, name, wert)
        elif getattr(job, name) != wert:
            setattr(job, name, wert)


def gemerkter_nullpunkt(job):
    """((sx, sy, sz) oder None für „wie im Modell“, Versatz (x, y, z)) – oder ("", …) ohne."""
    text = str(getattr(job, EIGENSCHAFT_NULLPUNKT, "") or "")
    versatz = getattr(job, EIGENSCHAFT_NULLPUNKT_VERSATZ, None)
    versatz = (versatz.x, versatz.y, versatz.z) if versatz is not None else (0.0, 0.0, 0.0)
    if text == "modell":
        return None, versatz
    try:
        lage = tuple(int(s) for s in text.split(","))
    except ValueError:
        return "", versatz
    return (lage if len(lage) == 3 else ""), versatz


def nullpunkt_text(job, tr, info=None, steuerung=None):
    """Wo X 0, Y 0, Z 0 am Rohteil liegt – mit den Worten der Nullpunkt-Wahl im Assistenten
    („Mitte oben“, „Ecke links vorne oben“, „Kante vorne oben, Mitte“); liegt er an keinem dieser
    Punkte, je Achse: links/Mitte/rechts … oder sein Abstand von links, vorne, unten. Stange und
    N-Kant-Stange: wie ihr Assistent ihn setzt – an einer Fräse mit 4. Achse Z 0 oben auf dem
    Mantel, wie das Programm zählt (`info`: die Maschineninfo, für die es schreibt; ohne die der
    Maschine des Jobs); das Rohr im Futter auf dem Rundtisch, wie die Steuerung es schreibt
    (`steuerung`: postprozessor.Steuerung; ohne die des Jobs, steuerung_des_jobs)."""
    from . import n_eck
    from . import vierachs_rohteil as vr

    if n_eck.ist_n_eck(job):
        return n_eck.einrichten_text(job)
    from . import schwenken as sw

    # Gekippt gespannt: Das Rohteil liegt in dieser Aufspannung anders – ihr eigenes (gedreht).
    rohteil = getattr(job if sw.ist_umspannen(job) else grundjob(job), "Stock", None)
    if vr.ist_stange(job, rohteil) and vr.im_tischfutter(grundjob(job)):
        return _nullpunkt_geschwenkt(grundjob(job), tr, steuerung)
    # An der 4. Achse zählt Z vom Mantel oben (postprozessor.vierte_achse): dort tastet man an.
    mantel = vr.mantel_oben(grundjob(job)) if vr.ist_stange(job, rohteil) else None
    if mantel is not None:
        from . import postprozessor as pp

        if not pp.vierte_achse(info if info is not None else pp.maschineninfo(grundjob(job))):
            mantel = None
    if vr.ist_stange(job, rohteil) and vr.mit_reitstock(grundjob(job)):
        # Die Stirn des Teils liegt im Zapfen, man sieht sie nicht (Zweifler 2026-11-14): Wer an
        # der Stirn der Stange antastet, braucht die Zahl – und wie weit die Stange herausragt.
        laenge = float(rohteil.Height)
        werte = {
            "mm": _mm(),
            "vorn": _zahl(vr.vorn_laenge(grundjob(job))),
            "raus": _zahl(laenge - vr.spannlaenge(grundjob(job))),
        }
        if mantel is not None:
            return tr(
                "eb.nullpunkt.mantel_reitstock", d=_zahl(2.0 * mantel), r=_zahl(mantel), **werte
            )
        return tr("eb.nullpunkt.stange_reitstock", **werte)
    if mantel is not None:
        return tr("eb.nullpunkt.mantel", mm=_mm(), d=_zahl(2.0 * mantel), r=_zahl(mantel))
    if vr.ist_stange(job, rohteil):
        return tr("eb.nullpunkt.stange")
    form = getattr(rohteil, "Shape", None)
    if form is None or form.isNull():
        return "–"
    bb = form.BoundBox
    gewaehlt = _gewaehlter_text(job, bb, tr)
    if gewaehlt:
        return gewaehlt
    lage = []
    for kleiner, mitte, groesser in (
        (bb.XMin, bb.Center.x, bb.XMax),
        (bb.YMin, bb.Center.y, bb.YMax),
        (bb.ZMin, bb.Center.z, bb.ZMax),
    ):
        treffer = [
            s
            for s, wert in ((-1, kleiner), (0, mitte), (1, groesser))
            if abs(wert) < NULLPUNKT_GENAU
        ]
        lage.append(treffer[0] if treffer else None)
    punkt = _punktname(tuple(lage), tr) if None not in lage else ""
    if punkt:
        return tr("eb.nullpunkt.punkt", punkt=punkt)
    achsen = []
    for treffer, abstand, namen, kleiner in zip(
        lage,
        (-bb.XMin, -bb.YMin, -bb.ZMin),
        (
            {-1: tr("np.links"), 0: tr("eb.nullpunkt.mitte"), 1: tr("np.rechts")},
            {-1: tr("np.vorne"), 0: tr("eb.nullpunkt.mitte"), 1: tr("np.hinten")},
            {-1: tr("np.unten"), 0: tr("eb.nullpunkt.mitte"), 1: tr("np.oben")},
        ),
        (tr("np.links"), tr("np.vorne"), tr("np.unten")),
        strict=True,
    ):
        if treffer is not None:
            achsen.append(namen[treffer])
        else:
            achsen.append(tr("eb.nullpunkt.von", wert=_zahl(abstand), mm=_mm(), seite=kleiner))
    return tr("eb.nullpunkt.achsen", x=achsen[0], y=achsen[1], z=achsen[2])


def _nullpunkt_geschwenkt(job, tr, steuerung=None):
    """Der Nullpunkt in geschwenkter Lage („C, A auf 90°“). Unter der 5-Achs-Transformation der
    Steuerung (postprozessor.rohr_unter_transformation_im_job – dieselbe Entscheidung wie das
    Programm, auch mit einer Ebene im selben Programm) ungeschwenkt, wie Manuel einrichtet: X, Y 0
    mittig im Rohr (angetastet – es muss nicht genau auf C sitzen), Z 0 oben an der Stirn der
    Stange – für alle Bearbeitungen des Jobs, wie das Programm. Ohne sie eingerichtet
    nach dem Schwenken, an der Stirn auf der Achse von C – so hängt das Programm nicht an der Höhe
    des Futters (schwenken.schwenkung_der_operation); fährt der Job auch ohne Schwenken, hat diese
    Lage den nächsten Nullpunkt (postprozessor._nullpunkt_geschwenkt)."""
    from . import postprozessor as pp
    from . import vierachs_operation as vo
    from . import vierachs_rohteil as vr

    s = steuerung if steuerung is not None else steuerung_des_jobs(job)
    if pp.rohr_unter_transformation_im_job(job, s):
        vorn = vr.stirn_oben(job) or 0.0
        befehl = pp.transformation_name(s)
        if vorn > 1e-6:
            return tr("eb.nullpunkt.trafo_aufmass", mm=_mm(), vorn=_zahl(vorn), befehl=befehl)
        return tr("eb.nullpunkt.trafo", befehl=befehl)
    schwenk = vr.schwenk_anzeige(job).rstrip("°")
    ops = [o for o in operationen_von(job) if o.Active]
    ohne = [o for o in ops if not (vo.ist_rundum(o) and vo.schwenk(o)) and not pp.ohne_arbeit(o)]
    if not ohne:
        return tr("eb.nullpunkt.geschwenkt", schwenk=schwenk)
    register = ([str(f) for f in (getattr(job, "Fixtures", None) or [])] or ["G54"])[0]
    return tr(
        "eb.nullpunkt.geschwenkt_zwei",
        schwenk=schwenk,
        register=register,
        weiter=pp.naechster_nullpunkt(register) or "–",
    )


def steuerung_des_jobs(job):
    """Die Steuerung, für die „Programm schreiben“ den Job schreibt, mit den Änderungen des
    Benutzers (Haken „Schwenkzyklus“ …): wie gui_programm.steuerung_des_jobs und
    gespeicherte_aenderungen – am Job gemerkt, sonst die für seine Maschine zuletzt gewählte, sonst
    die zuletzt gewählte –, nur ohne Fenster."""
    import json

    import FreeCAD

    from . import PARAMETER_PFAD
    from . import postprozessor as pp
    from . import reichweite as rw

    parameter = FreeCAD.ParamGet(PARAMETER_PFAD)
    kennung = str(getattr(job, pp.EIGENSCHAFT_STEUERUNG, "") or "")
    if kennung not in pp.STEUERUNGEN:
        try:
            je_maschine = json.loads(parameter.GetString("SteuerungJeMaschine", "") or "{}")
        except ValueError:
            je_maschine = {}
        pfad = rw.gemerkte_maschine(job)
        kennung = je_maschine.get(os.path.normcase(pfad)) if pfad else None
    if kennung not in pp.STEUERUNGEN:
        kennung = parameter.GetString("SteuerungZuletzt", pp.VORGABE)
    try:
        aenderungen = json.loads(parameter.GetString(f"Steuerung_{kennung}", "") or "{}")
    except ValueError:
        aenderungen = {}
    return pp.steuerung(kennung, aenderungen if isinstance(aenderungen, dict) else None)


def _gewaehlter_text(job, bb, tr):
    """Der im Assistenten gewählte Nullpunkt („Mitte oben des Rohteils“, mit Versatz „…, um X 0 ·
    Y 0 · Z −1 mm verschoben“) – "" ohne gemerkten, oder wenn das Rohteil inzwischen anders liegt
    (dann rechnet nullpunkt_text ihn aus dem Rohteil)."""
    for quelle in (job, grundjob(job)):
        lage, versatz = gemerkter_nullpunkt(quelle)
        if lage != "":
            break
    else:
        return ""
    if lage is None:
        return tr("eb.nullpunkt.modell")
    # Der Assistent legt den gewählten Punkt des Rohteils plus Versatz in den Ursprung.
    am_rohteil = [
        ((u + o) / 2 if s == 0 else (o if s > 0 else u))
        for s, u, o in zip(lage, (bb.XMin, bb.YMin, bb.ZMin), (bb.XMax, bb.YMax, bb.ZMax),
                           strict=True)
    ]  # fmt: skip
    if max(abs(p + v) for p, v in zip(am_rohteil, versatz, strict=True)) > NULLPUNKT_GENAU:
        return ""
    name = _punktname(lage, tr)
    if not name:
        return ""
    text = tr("eb.nullpunkt.punkt", punkt=name)
    if any(abs(v) > 1e-9 for v in versatz):
        text = tr(
            "eb.nullpunkt.versatz",
            text=text,
            x=_zahl(versatz[0]),
            y=_zahl(versatz[1]),
            z=_zahl(versatz[2]),
            mm=_mm(),
        )
    return text


def _punktname(lage, tr):
    """Der Name von (sx, sy, sz) wie in der Nullpunkt-Wahl (gui_bearbeitung.nullpunkte) – ""
    für einen Punkt, den sie nicht anbietet."""
    sx, sy, sz = lage
    x = {-1: tr("np.links"), 1: tr("np.rechts")}
    y = {-1: tr("np.vorne"), 1: tr("np.hinten")}
    z = {-1: tr("np.unten"), 1: tr("np.oben")}
    if sx and sy and sz:
        return tr("np.ecke", x=x[sx], y=y[sy], z=z[sz])
    if (sx, sy) == (0, 0) and sz:
        return tr("np.mitte", a=z[sz])
    nicht_null = [n[s] for n, s in ((x, sx), (y, sy), (z, sz)) if s]
    if len(nicht_null) == 2:
        return tr("np.kante", a=nicht_null[0], b=nicht_null[1])
    return ""


def _e(text):
    return _html.escape(str(text))


def html(blatt, tr, laenge, minuten_text):
    """Die Seite zum Drucken: `tr` übersetzt (sprache.tr), `laenge(mm)` zeigt eine Länge mit dem
    Dezimalzeichen des Benutzers („12“, „40,5“), `minuten_text(min)` eine Zeit („3,2 min“)."""
    teile = [
        "<html><head><meta charset='utf-8'><style>",
        "body{font-family:sans-serif;font-size:10pt;background:#ffffff;color:#111827;margin:10px}",
        "h1{font-size:16pt;color:#0f172a;margin:0 0 3pt 0}",
        "h2{font-size:12pt;color:#1e3a8a;margin-top:14pt;margin-bottom:6pt;"
        "padding-bottom:3pt;border-bottom:2px solid #2563eb}",
        "table{border-collapse:collapse;width:100%;margin-bottom:6pt}",
        "td,th{border:1px solid #cbd5e1;padding:5px 7px;vertical-align:top}",
        "th{background:#f1f5f9;color:#1e293b;text-align:left;font-weight:bold}",
        "a{color:#2563eb} .klein{color:#64748b;font-size:8.5pt}",
        "td.lage{background:#eff6ff;color:#1e3a8a;font-weight:bold}",
        "td.zahl{text-align:right;white-space:nowrap}",
        "</style></head><body>",
        f"<h1>{_e(tr('eb.titel', dokument=blatt.dokument))}</h1>",
        "<p class='klein'>"
        + _e(
            tr(
                "eb.kopf",
                maschine=blatt.maschine,
                werkstoff=blatt.werkstoff or "–",
                datum=blatt.datum,
                version=blatt.version,
            )
        )
        + "</p>",
        f"<h2>{_e(tr('eb.werkzeuge'))}</h2><table><tr>",
    ]
    spalten = [tr("eb.sp.t"), tr("eb.sp.werkzeug"), tr("eb.sp.d"), tr("eb.sp.schneide"),
               tr("eb.sp.ausspannung"), tr("eb.sp.laenge"), tr("eb.sp.halter")]  # fmt: skip
    teile.extend(f"<th>{_e(spalte)}</th>" for spalte in spalten)
    teile.append("</tr>")
    for w in blatt.werkzeuge:
        ausspannung = laenge(w.ausspannlaenge) if w.ausspannlaenge > 0 else "–"
        gesamt = laenge(w.laenge) if w.laenge > 0 else "–"
        if w.geschaetzt and w.laenge > 0:
            ausspannung += " " + tr("eb.geschaetzt")
            gesamt += " " + tr("eb.geschaetzt")
        halter = _e(w.halter or "–")
        if w.halter_masse:
            halter += f"<br><span class='klein'>{_e(w.halter_masse)}</span>"
        if w.halter_link:  # zum Halter im Katalog – im PDF anklickbar
            halter += (
                f"<br><span class='klein'><a href='{_e(w.halter_link)}'>"
                f"{_e(tr('eb.halter_katalog'))}</a></span>"
            )
        if w.bild:
            halter += f"<br><img src='{_e(w.bild)}' width='100'>"
        schneide = laenge(w.schneidenlaenge) if w.schneidenlaenge > 0 else "–"
        teile.append(
            f"<tr><td><b>T{w.nummer}</b></td><td>{_e(w.name)}<br><span class='klein'>{_e(w.art)}"
            f"</span></td><td class='zahl'>{_e(laenge(w.durchmesser))}</td>"
            f"<td class='zahl'>{_e(schneide)}</td>"
            f"<td><b>{_e(ausspannung)}</b></td><td>{_e(gesamt)}</td><td>{halter}</td></tr>"
        )
    teile.append("</table>")
    for a in blatt.aufspannungen:
        teile.append(f"<h2>{_e(a.titel)}</h2><table>")
        zeilen = [(tr("eb.rohteil"), a.rohteil), (tr("eb.spannung"), a.spannung),
                  (tr("eb.nullpunkt"), a.nullpunkt)]  # fmt: skip
        if a.neben:
            zeilen.insert(2, (tr("eb.neben"), a.neben))
        if a.drehachsen:
            zeilen.append((tr("eb.drehachsen"), a.drehachsen))
        if a.register:
            zeilen.append((tr("eb.register"), a.register))
        if a.programm:
            zeilen.append((tr("eb.programm"), a.programm))
        for titel, wert in zeilen:
            teile.append(f"<tr><th style='width:22%'>{_e(titel)}</th><td>{_e(wert)}</td></tr>")
        teile.append("</table>")
        if a.bild:
            teile.append(f"<p><img src='{_e(a.bild)}' width='420'>")
            if a.bild_achsen:
                teile.append(f"<br><span class='klein'>{_e(tr('eb.nullpunkt.bild'))}</span>")
            teile.append("</p>")
        teile.append(f"<p><b>{_e(tr('eb.schritte'))}</b></p><table><tr>")
        spalten = [tr("eb.sp.nr"), tr("eb.sp.schritt"), tr("eb.sp.werkzeug"), tr("eb.sp.werte"),
                   tr("eb.sp.kuehlung"), tr("eb.sp.zeit")]  # fmt: skip
        teile.extend(f"<th>{_e(spalte)}</th>" for spalte in spalten)
        teile.append("</tr>")
        lage = None
        for s in a.schritte:
            if s.lage and s.lage != lage:
                teile.append(f"<tr><td class='lage' colspan='6'>{_e(s.lage)}</td></tr>")
                if a.ebenen_bilder.get(s.lage):
                    teile.append(
                        f"<tr><td colspan='6'><img src='{_e(a.ebenen_bilder[s.lage])}' "
                        "width='300'></td></tr>"
                    )
            lage = s.lage
            zeit = minuten_text(s.minuten) if s.minuten > 0 else "–"
            teile.append(
                f"<tr><td class='zahl'>{s.nummer}</td><td>{_e(s.name)}</td><td>{_e(s.werkzeug)}</td>"
                f"<td>{_e(s.werte)}</td><td>{_e(s.kuehlung or '–')}</td>"
                f"<td class='zahl'>{_e(zeit)}</td></tr>"
            )
        gesamt = sum(s.minuten for s in a.schritte)
        if gesamt > 0:
            teile.append(
                f"<tr><td colspan='5' style='text-align:right;background:#f8fafc'>"
                f"{_e(tr('eb.summe'))}</td>"
                f"<td class='zahl' style='background:#f8fafc'><b>{_e(minuten_text(gesamt))}</b></td></tr>"
            )
        teile.append("</table>")
    if blatt.hinweise:
        teile.append(f"<h2>{_e(tr('eb.hinweise'))}</h2><ul>")
        teile.extend(f"<li>{_e(h)}</li>" for h in blatt.hinweise)
        teile.append("</ul>")
    teile.append("</body></html>")
    return "\n".join(teile)
