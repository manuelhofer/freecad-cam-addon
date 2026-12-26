# Führt ein Oberflächen-Szenario in einer echten (unsichtbaren) FreeCAD-
# Oberfläche aus. Ein Szenario ist eine Datei tests/gui/szenario_*.py mit einer
# Generator-Funktion schritte(h): Jedes `yield ms` wartet so lange und lässt
# FreeCAD dabei weiterlaufen – so erscheinen Dialoge, und modale Dialoge
# blockieren das Szenario nicht.
import contextlib
import importlib.util
import os
import sys
import threading
import time
import traceback

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui

AUSGABE = os.environ["CAMADDON_AUSGABE"]

# Erst loslegen, wenn das Hauptfenster steht.
START_NACH_MS = 3000
# Die Lag-Sonde: Steht die Ereignisschleife länger als so viele Sekunden, hält ein Wachhund fest,
# was im Hauptthread gerade rechnet (pausen.txt; Manuel: „das Fenster darf nie laggen“).
PAUSE_AB = 0.3


def _teilfenster(wurzel):
    """Die Teilfenster unter `wurzel`, die es noch gibt. PySide merkt sich seine Hülle je Adresse:
    Liegt ein neues Element dort, wo eben noch die Knopfleiste einer Meldung lag, gibt
    findChildren() manchmal deren tote Hülle zurück, und jeder Zugriff darauf wirft (26.12.2026,
    szenario_vierachs_neu)."""
    import shiboken6

    return [w for w in wurzel.findChildren(QtGui.QWidget) if shiboken6.isValid(w)]


def _im_layout(layout, widget):
    """Hängt `widget` in `layout` oder einem seiner inneren Layouts?"""
    if layout is None:
        return False
    if layout.indexOf(widget) >= 0:
        return True
    return any(
        layout.itemAt(i).layout() is not None and _im_layout(layout.itemAt(i).layout(), widget)
        for i in range(layout.count())
    )


def lesemenge(wurzel):
    """(Wörter, längster Text in Wörtern) der sichtbaren Sätze unter `wurzel` – Texte ab vier
    Wörtern in Beschriftungen und Haken, ohne Tabellen und Listen. Das Maß dafür, wie viel jemand
    lesen muss, ehe er klicken kann (Manuel, 2026-11-11: „ohh man muss ich das jetzt alles
    wirklich lesen“); steht je Bild in `woerter.txt`."""
    import re

    anzahl, laengster = 0, 0
    for element in _teilfenster(wurzel):
        if not isinstance(element, (QtGui.QLabel, QtGui.QCheckBox, QtGui.QRadioButton)):
            continue
        if not element.isVisible():
            continue
        text = re.sub(r"<[^>]+>", " ", element.text() or "")
        woerter = len(re.findall(r"\w+", text))
        if woerter >= 4:
            anzahl += woerter
            laengster = max(laengster, woerter)
    return anzahl, laengster


def lose_elemente(wurzel):
    """Sichtbare Elemente unter `wurzel`, die in keinem Layout ihres Fensters hängen, obwohl es
    eines hat, und dabei ein Geschwister überdecken – so lag in den Schritten die Frage „In welcher
    Reihenfolge?“ quer über der Flächenliste (gefunden 2026-11-11 am Bild, nicht von einer
    Prüfung). Gibt je Fund einen Satz zurück. Ohne die Innereien von Qt (Rollflächen, Karten)."""
    import shiboken6

    funde = []
    for eltern in [wurzel, *_teilfenster(wurzel)]:
        layout = eltern.layout()
        if layout is None or not eltern.isVisible():
            continue
        if isinstance(eltern, (QtGui.QAbstractScrollArea, QtGui.QTabWidget, QtGui.QSplitter)):
            continue
        if type(eltern).__module__.startswith("Path"):
            continue  # FreeCADs eigene Fenster (die Zelle der Werkzeugtabelle legt Texte übereinander)
        kinder = [
            k
            for k in eltern.children()
            if isinstance(k, QtGui.QWidget)
            and shiboken6.isValid(k)
            and k.isVisible()
            and not k.isWindow()
        ]
        for kind in kinder:
            if _im_layout(layout, kind) or kind.width() < 8 or kind.height() < 8:
                continue
            flaeche = kind.geometry()
            for anderes in kinder:
                schnitt = flaeche.intersected(anderes.geometry())
                if anderes is not kind and schnitt.width() > 6 and schnitt.height() > 6:
                    text = getattr(kind, "text", lambda: "")() if hasattr(kind, "text") else ""
                    funde.append(
                        f"{type(kind).__name__} {kind.objectName()!r} {str(text)[:40]!r} ohne "
                        f"Layout überdeckt {type(anderes).__name__} in {type(eltern).__name__}"
                    )
                    break
    return funde


def _haeufigste(farben_):
    """Die häufigste Farbe der Liste (QRgb) als QColor; None, wenn sie leer ist."""
    if not farben_:
        return None
    return QtGui.QColor(max(set(farben_), key=farben_.count))


def teilbild(widget):
    """Das Bild eines Teilfensters, auf dem Grund, den es im echten FreeCAD hat. grab() allein
    malt den Grund aus der Palette des Teilfensters – die bleibt im dunklen Theme hell (das Theme
    färbt über sein Stylesheet nur Hauptfenster, Dialoge und Aufgabenbereich), und die helle
    Schrift stand auf hellem Grund: nicht zu beurteilen. Malt grab() im dunklen Theme hell, kommt
    der Grund deshalb vom Fenster, in dem das Teilfenster sitzt (dort gemessen, wo es liegt); sitzt
    es in keinem (eine Seite, die im Szenario allein steht, im echten FreeCAD aber in einem
    Dialog), vom Dialoggrund des Themes (farben.GRUND). Im hellen Theme und überall, wo grab()
    schon dunkel malt, bleibt es bei grab() – dieselben Bilder wie zuvor."""
    bild = widget.grab()
    try:
        from camaddon import farben

        if not farben.dunkel():
            return bild
    except Exception:  # noqa: BLE001 – ohne Addon kein Theme zu messen
        return bild
    # Am sichtbaren Teil gemessen: Ist das Teilfenster nach oben weggerollt, läge seine Ecke
    # unter etwas anderem – der Grund käme von dort. Am Rand entlang, zwei Punkte innen: Dort
    # liegt der Abstand des Layouts, kein Kind; die häufigste Farbe gilt (ein Rahmen ist seltener).
    sichtbar = widget.visibleRegion().boundingRect()
    if sichtbar.width() < 6 or sichtbar.height() < 6:
        sichtbar = widget.rect()
    links, oben = sichtbar.left() + 2, sichtbar.top() + 2
    rechts, unten = sichtbar.right() - 2, sichtbar.bottom() - 2
    stellen = [QtCore.QPoint(links, oben + (unten - oben) * i // 8) for i in range(9)]
    stellen += [QtCore.QPoint(links + (rechts - links) * i // 4, oben) for i in range(1, 5)]
    gemalt = bild.toImage()
    stellen = [p for p in stellen if gemalt.rect().contains(p)]
    hell = _haeufigste([gemalt.pixel(p) for p in stellen])
    if hell is None or hell.lightness() < 128:
        return bild  # schon auf dunklem Grund (ein Dialog, ein Feld mit eigenem Grund)
    grund = None
    fenster = widget.window()
    if fenster is not widget and widget.isVisible():
        ganz = fenster.grab().toImage()
        orte = [widget.mapTo(fenster, p) for p in stellen]
        grund = _haeufigste([ganz.pixel(o) for o in orte if ganz.rect().contains(o)])
    if grund is None or grund.lightness() >= 128:  # kein Fenster darum, oder selbst nicht gefärbt
        grund = QtGui.QColor(*farben.GRUND)
    flaeche = QtGui.QPixmap(widget.size())
    flaeche.fill(grund)
    widget.render(flaeche, QtCore.QPoint(), QtGui.QRegion(), QtGui.QWidget.DrawChildren)
    return flaeche


class Helfer:
    def __init__(self):
        self.fehler = []

    def teilbild(self, widget):
        """Das Bild eines Teilfensters auf dem Grund des Themes (teilbild) – für ein Szenario,
        das selbst speichert."""
        return teilbild(widget)

    def bild(self, name, widget=None):
        """Screenshot von `widget` (Standard: Hauptfenster) nach AUSGABE/name.png."""
        QtGui.QApplication.processEvents()
        haupt = widget is None
        widget = widget or FreeCADGui.getMainWindow()
        (widget.grab() if haupt else teilbild(widget)).save(os.path.join(AUSGABE, name + ".png"))
        if not haupt:  # die Fenster des Addons – nicht FreeCADs Hauptfenster mit seinen Leisten
            for zeile in lose_elemente(widget):
                self.fehler.append(f"Bild {name}: {zeile}")
            anzahl, laengster = lesemenge(widget)
            with open(os.path.join(AUSGABE, "woerter.txt"), "a", encoding="utf-8") as datei:
                datei.write(f"{anzahl}\t{laengster}\t{name}\n")

    def warte_auf(self, bedingung, hoechstens_ms=20000, schritt_ms=250):
        """Wartet (mit `yield from`), bis `bedingung()` wahr ist – höchstens so lange.

        Statt fester Wartezeiten: Lädt FreeCAD etwas Großes, dauert es auf
        einem langsamen Rechner länger. Prüft das Szenario zu früh, endet es,
        und der Lauf schließt die Dokumente, während FreeCAD noch lädt – so
        gesehen bei der Beispielmaschine (P-2026-09-26-57).
        """
        gewartet = 0
        while not bedingung() and gewartet < hoechstens_ms:
            yield schritt_ms
            gewartet += schritt_ms

    def modal(self):
        return QtGui.QApplication.activeModalWidget()

    def pause_marke(self):
        """Ab hier misst pause_seit_marke() die längste Pause des Fensters (wie pausen.txt) – für
        ein Szenario, das eine Strecke prüft (Öffnen, ein Klick)."""
        sonde = getattr(starten, "sonde", None)
        if sonde is not None:
            sonde.seit_marke = 0.0

    def pause_seit_marke(self):
        """Die längste Pause des Fensters (s) seit pause_marke()."""
        sonde = getattr(starten, "sonde", None)
        return sonde.seit_marke if sonde is not None else 0.0

    def pruefe(self, bedingung, text):
        if not bedingung:
            self.fehler.append(text)


def _verschachtelt():
    """Läuft der Aufrufer (weiter) mitten in Python-Code statt aus Qts Ereignisschleife – und
    ohne modales Fenster, das seine eigene Schleife hat? Wie camaddon.uhren.verschachtelt."""
    try:
        sys._getframe(2)
    except ValueError:  # nichts darunter: aus der Ereignisschleife
        return False
    return QtGui.QApplication.activeModalWidget() is None


# CAMADDON_ALLE_RAHMEN=1: im Weg auch FreeCADs Rahmen – wer eine Pause auslöst, wenn der erste
# Rahmen aus dem Addon schon mitten in der Rechnung liegt.
ALLE_RAHMEN = os.environ.get("CAMADDON_ALLE_RAHMEN") == "1"


class _Sonde:
    """Eine Uhr im Hauptthread (alle 20 ms) und ein Wachhund daneben: Tickt die Uhr länger als
    PAUSE_AB nicht, sieht er alle 50 ms in den Python-Stapel des Hauptthreads – je Pause der
    Auslöser (die äußersten Rahmen aus Addon oder Szenario) und wo es darin am meisten rechnete; je
    Auslöser die längste Pause. Rechnet der Hauptthread in C++ (OpenCascade) ohne die GIL
    freizugeben, sieht der Wachhund die Stelle erst danach – meist noch dieselbe Funktion."""

    def __init__(self):
        self.zuletzt = time.perf_counter()
        self.laengste = 0.0
        self.seit_marke = 0.0  # die längste seit Helfer.pause_marke()
        self.stellen = {}  # Auslöser -> [längste Pause, wie viele Pausen, wo es darin rechnete]
        self.uhr = QtCore.QTimer()
        self.uhr.setInterval(20)
        self.uhr.timeout.connect(self._tick)
        self.uhr.start()
        self._haupt = threading.main_thread().ident
        self._aus = False
        self._ruht = False
        threading.Thread(target=self._wachen, daemon=True).start()

    def _tick(self):
        jetzt = time.perf_counter()
        self.laengste = max(self.laengste, jetzt - self.zuletzt)
        self.seit_marke = max(self.seit_marke, jetzt - self.zuletzt)
        self.zuletzt = jetzt

    def ruhe(self):
        """Die Prüfungen des Laufs selbst (slotDeletedDocument) sind keine Pause des Addons: Die
        Uhr steht für sie, danach zählt sie von vorn."""
        sonde = self

        class _Ruhe:
            def __enter__(self):
                sonde._ruht = True

            def __exit__(self, *_a):
                sonde.zuletzt = time.perf_counter()
                sonde._ruht = False

        return _Ruhe()

    def _wachen(self):
        pause = None  # [Beginn, Auslöser → Proben, innen → Proben, Weg → Proben, Dauer …]
        while not self._aus:
            time.sleep(0.05)
            if self._ruht:
                pause = None
                continue
            stehen = time.perf_counter() - self.zuletzt
            if stehen < PAUSE_AB:
                if pause is not None:
                    self._pause_fertig(pause)
                    pause = None
                continue
            rahmen = sys._current_frames().get(self._haupt)
            if rahmen is None:
                continue
            zeilen = [
                f"{os.path.basename(f.filename)}:{f.lineno} {f.name}"
                for f in traceback.extract_stack(rahmen)
                if ALLE_RAHMEN or "camaddon" in f.filename or "szenario_" in f.filename
            ]
            # Den Rahmen nicht bis zur nächsten Pause behalten: Er hält die Variablen der
            # abgetasteten Funktionen am Leben, auch wenn sie längst zurück sind – so blieben die
            # Reihen der Kataloge (0,4 GB, beim Laden abgetastet) trotz Freigabe im Speicher, und
            # die Messung der Freigabe stimmte nicht (2026-12-19).
            rahmen = None
            if pause is None or pause[0] != self.zuletzt:
                if pause is not None:
                    self._pause_fertig(pause)
                pause = [self.zuletzt, {}, {}, {}]
            # Auslöser: die äußersten zwei Rahmen aus Addon oder Szenario; innen: der innerste.
            ausloeser = " → ".join(zeilen[:2]) or "(außerhalb des Addons)"
            innen = zeilen[-1] if zeilen else "(außerhalb des Addons)"
            pause[1][ausloeser] = pause[1].get(ausloeser, 0) + 1
            pause[2][innen] = pause[2].get(innen, 0) + 1
            # Der ganze Weg durch das Addon (ohne Szenario-Rahmen) – wer die Pause auslöst.
            weg = " → ".join(z for z in zeilen if "szenario_" not in z) or innen
            pause[3][weg] = pause[3].get(weg, 0) + 1
            pause.append(stehen)

    def _pause_fertig(self, pause):
        dauer = max(pause[4:], default=0.0) + 0.05
        self.seit_marke = max(self.seit_marke, dauer)
        ausloeser = max(pause[1], key=pause[1].get)
        innen = sorted(pause[2].items(), key=lambda e: -e[1])[:4]
        weg = max(pause[3], key=pause[3].get)
        eintrag = self.stellen.setdefault(ausloeser, [0.0, 0, [], ""])
        if dauer > eintrag[0]:
            eintrag[0] = dauer
            eintrag[2] = innen
            eintrag[3] = weg
        eintrag[1] += 1

    def schreiben(self):
        self._aus = True
        self.uhr.stop()
        zeilen = [f"längste Pause: {self.laengste:.2f} s"]
        for ausloeser, (dauer, wie_oft, innen, weg) in sorted(
            self.stellen.items(), key=lambda e: -e[1][0]
        ):
            zeilen.append(f"{dauer:6.2f} s ({wie_oft:2d}×)  {ausloeser}")
            for stelle, proben in innen:
                zeilen.append(f"            {proben:4d} Proben  {stelle}")
            if weg:
                zeilen.append(f"            Weg: {weg}")
        with open(os.path.join(AUSGABE, "pausen.txt"), "w", encoding="utf-8") as datei:
            datei.write("\n".join(zeilen) + "\n")


class _Bahnen:
    """Merkt sich die Bahn jeder CAM-Operation, die neu rechnet (eine Kopie, billig) – am Ende
    zählt _kehren_schreiben darin die Rampen hin und her (Manuel, 2026-10-16: „schau dir alle
    szenarien und bahngeneratoren nochmal genauer an das auch wirklich alle zickzack fahrten weg
    sind“). Gezählt wird erst am Ende: Die Lag-Sonde soll davon nichts merken."""

    def __init__(self):
        self.je_operation = {}  # „Dokument/Label“ → Path.Path
        # „Dokument/Label“ → (längs, radial, Rundachse, Drehsinn) der 4-Achs-Operationen – so
        # zählt _kehren_schreiben auch ihre Kehren (vierachs_bahn.kehren).
        self.vierachs = {}
        # „Dokument/Job“ → (Zellen, mm²) im Teil nach allen Operationen (fertigteil.im_teil) –
        # gezählt, wenn das Dokument geschlossen wird; _im_teil_schreiben. Zwei Fehlschnitte kamen
        # am 2026-10-23 nur durch Zufall ans Licht (C-Ring, Ring von vorn).
        self.im_teil = {}

    def slotDeletedDocument(self, doc):
        if os.environ.get("CAMADDON_IM_TEIL_AUS"):
            return  # Testjobs fremder Prüfungen (szenario_cam_eigene_pruefungen) – nicht zählen
        try:
            jobs = [o for o in doc.Objects if hasattr(o, "Operations") and hasattr(o, "Stock")]
        except Exception:  # noqa: BLE001
            return
        sonde = getattr(starten, "sonde", None)
        with sonde.ruhe() if sonde is not None else contextlib.nullcontext():
            self._im_teil_merken(jobs, doc)

    def _im_teil_merken(self, jobs, doc):
        for job in jobs:
            name = f"{doc.Name}/{job.Label}"
            try:
                if not list(job.Operations.Group):
                    continue
                from camaddon import fertigteil as ft
                from camaddon import materialstand as mst
                from camaddon import vierachs_rohteil as vr

                stand = mst.fuer(job)
                if stand is None:
                    continue
                q = stand.quader
                zellen = ft.im_teil(
                    q.x, q.y, ft.hoehen(job, stand), vr.modell(job).Shape, ft.anfang_des_jobs(job)
                )
                self.im_teil[name] = (zellen, zellen * stand.schritt**2, _darf_ins_teil(job))
            except Exception as fehler:  # noqa: BLE001 – nur ein Bericht
                self.im_teil[name] = (-1, str(fehler)[:120], "")

    def slotRecomputedObject(self, obj):
        try:
            if "Path" not in obj.PropertiesList or "ToolController" not in obj.PropertiesList:
                return
            name = f"{obj.Document.Name}/{obj.Label}"
            self.je_operation[name] = obj.Path.copy()
            if "Stangenachse" in obj.PropertiesList and "Rundachse" in obj.PropertiesList:
                self.vierachs[name] = (
                    tuple(obj.Stangenachse),
                    tuple(obj.Werkzeugrichtung),
                    str(obj.Rundachse),
                    int(getattr(obj, "Drehsinn", 1) or 1),
                )
        except Exception:  # noqa: BLE001 – ein Objekt im Abbau
            return


def _vierachs_kehren(bahn, laengs, radial, buchstabe, drehsinn):
    """(Kehren, Rampen) einer 4-Achs-Operation: die Sätze zurück in Bahnpunkte (a längs, r radial,
    q quer, φ = −Rundachse ÷ Drehsinn – wie vierachs_bahn.befehle sie schreibt), gezählt mit
    vierachs_bahn.kehren."""
    from camaddon import vierachs_bahn as vb
    from camaddon import vierachs_huelle as vh

    l_, u_, v_ = vh.rahmen(laengs, radial)
    stand = {"X": 0.0, "Y": 0.0, "Z": 0.0, buchstabe: 0.0}
    punkte = []
    for befehl in bahn.Commands:
        if befehl.Name not in ("G0", "G1", "G00", "G01"):
            continue
        stand.update({k: float(v) for k, v in befehl.Parameters.items() if k in stand})
        spitze = (stand["X"], stand["Y"], stand["Z"])
        a = sum(s * e for s, e in zip(spitze, l_, strict=True))
        r = sum(s * e for s, e in zip(spitze, u_, strict=True))
        q = sum(s * e for s, e in zip(spitze, v_, strict=True))
        phi = -stand[buchstabe] / (drehsinn or 1)
        punkte.append(vb.Punkt(befehl.Name in ("G0", "G00"), a, r, phi, q=q))
    return vb.kehren(punkte)


def _kehren_schreiben():
    """kehren.txt: je Operation Kehren und Rampen, die mit Kehren zuerst."""
    bahnen = getattr(starten, "bahnen", None)
    if bahnen is None:
        return
    try:
        from camaddon import pruefstand as ps
    except Exception:  # noqa: BLE001
        return
    zeilen = []
    for name, bahn in sorted(bahnen.je_operation.items()):
        orte = []
        try:
            ergebnis = ps.kehren_im_programm(bahn.Commands, orte)
        except Exception as fehler:  # noqa: BLE001
            zeilen.append((-1, f"{name}: nicht gezählt ({fehler})"))
            continue
        if ergebnis is None and name in bahnen.vierachs:
            try:
                ergebnis = _vierachs_kehren(bahn, *bahnen.vierachs[name])
            except Exception as fehler:  # noqa: BLE001
                zeilen.append((-1, f"{name}: 4 Achsen nicht gezählt ({fehler})"))
                continue
        if ergebnis is None:
            zeilen.append((-1, f"{name}: Rundachse – nicht gezählt"))
            continue
        kehren, rampen = ergebnis
        # Zum Nachsehen das Programm jeder Operation (Kehren, Luft im Vorschub).
        datei_name = "".join(c if c.isalnum() else "_" for c in name) + ".nc"
        with open(os.path.join(AUSGABE, datei_name), "w", encoding="utf-8") as programm:
            programm.write(bahn.toGCode())
        wo = "; ".join(f"X{x:.2f} Y{y:.2f} Z{z:.2f}" for x, y, z in orte[:3])
        zeilen.append(
            (
                kehren,
                f"Kehren {kehren:3d}  Rampen {rampen:3d}  {name}" + (f"  bei {wo}" if wo else ""),
            )
        )
    zeilen.sort(key=lambda z: -z[0])
    with open(os.path.join(AUSGABE, "kehren.txt"), "w", encoding="utf-8") as datei:
        datei.write("\n".join(z[1] for z in zeilen) + ("\n" if zeilen else ""))


# Operationen, die ins Teil schneiden dürfen: Gewinde (bis zum Außendurchmesser über die
# Kernbohrung hinaus), Entgraten (die Fase an der scharfen Kante des Modells) – und eigener G-Code
# der Szenarien (Path.Op.Custom, ein Path::Feature ohne Proxy), der nur Bilder oder Fahrten zeigt.
DARF_INS_TEIL = ("gewinde", "gewindefraesen", "entgraten", "entgraten3d", "Path.Op.Custom")


def _darf_ins_teil(job):
    """Die Operationen des Jobs, die ins Teil schneiden dürfen (DARF_INS_TEIL) – als Text."""
    namen = []
    for op in job.Operations.Group:
        proxy = getattr(op, "Proxy", None)
        modul = type(proxy).__module__ if proxy is not None else "Path.Op.Custom"
        if modul.rsplit(".", 1)[-1] in DARF_INS_TEIL or modul in DARF_INS_TEIL:
            namen.append(op.Label)
    return ", ".join(namen)


def _im_teil_schreiben():
    """im_teil.txt: je 3-Achs-Job, wie viele Zellen nach allen Operationen unter der Oberkante des
    Teils liegen (fertigteil.im_teil) – unerwartete zuerst; „erwartet“, wo eine Operation das
    darf (DARF_INS_TEIL). Nur ein Bericht. Stand 2026-10-23: 96 Jobs aus 79 Szenarien, kein
    unerwarteter."""
    bahnen = getattr(starten, "bahnen", None)
    if bahnen is None or not bahnen.im_teil:
        return
    zeilen = sorted(bahnen.im_teil.items(), key=lambda e: (bool(e[1][2]), -e[1][0]))
    with open(os.path.join(AUSGABE, "im_teil.txt"), "w", encoding="utf-8") as datei:
        for name, (zellen, mm2, erwartet) in zeilen:
            if zellen < 0:
                datei.write(f"nicht gezählt  {name}: {mm2}\n")
            else:
                dazu = f"  – erwartet: {erwartet}" if zellen and erwartet else ""
                datei.write(f"Im Teil {zellen:5d} Zellen ({mm2:7.1f} mm²)  {name}{dazu}\n")


def _ende(helfer, fehler=None):
    if fehler:
        helfer.fehler.append(fehler)
    sonde = getattr(starten, "sonde", None)
    if sonde is not None:
        sonde.schreiben()
    _kehren_schreiben()
    with open(os.path.join(AUSGABE, "ergebnis.txt"), "w", encoding="utf-8") as datei:
        datei.write("\n".join(helfer.fehler) if helfer.fehler else "OK")
    # Offene modale Dialoge zuerst schließen, sonst beendet quit() nicht.
    while QtGui.QApplication.activeModalWidget():
        QtGui.QApplication.activeModalWidget().done(0)
    # Offenes Aufgabenfenster und geänderte Dokumente schließen – sonst fragt
    # FreeCAD beim Beenden „Änderungen speichern?“ und wartet, bis das
    # Zeitlimit des Skripts greift.
    FreeCADGui.Control.closeDialog()
    for name in list(FreeCAD.listDocuments()):
        FreeCAD.closeDocument(name)
    _im_teil_schreiben()
    QtGui.QApplication.quit()


def starten():
    # Bei einem Absturz von FreeCAD selbst (Segfault) wenigstens den Python-
    # Stack festhalten, sonst sieht man nur „Segmentation fault“.
    import faulthandler

    # Bleibt bis zum Ende offen – faulthandler schreibt erst beim Absturz hinein.
    starten.absturz = open(os.path.join(AUSGABE, "absturz.txt"), "w")  # noqa: SIM115
    faulthandler.enable(starten.absturz)
    pfad = os.environ["CAMADDON_SZENARIO"]
    spec = importlib.util.spec_from_file_location("szenario", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    # „Bearbeitung“ öffnet seit 0.350.0 die Schritte; die Szenarien des alten Fensters (die meisten)
    # prüfen weiter das alte, wer die Schritte will, setzt NEUES_FENSTER = True.
    from camaddon import PARAMETER_PFAD

    FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(
        "AltesFensterBearbeitung",
        not (getattr(modul, "NEUES_FENSTER", False) or os.environ.get("CAMADDON_NEUES_FENSTER")),
    )
    # Ebenso der 4-Achs-Assistent: Seine Felder sind seit 0.361.0 je Strategie eingeklappt; die
    # Szenarien davor prüfen die offene Form.
    FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(
        "VierachsWerteOffen",
        not (getattr(modul, "NEUES_FENSTER", False) or os.environ.get("CAMADDON_NEUES_FENSTER")),
    )
    helfer = Helfer()
    ablauf = modul.schritte(helfer)
    # Eine Ausnahme in einem Qt-Slot (etwa beim Umschalten eines Hakens) läuft an keinem
    # Schritt vorbei – FreeCAD druckt sie nur in den Bericht, das Szenario ginge durch.
    # Hier zählt sie als Fehler (P-2026-09-30-17).
    vorher = sys.excepthook

    def ausnahme(art, wert, verlauf):
        text = "".join(traceback.format_exception(art, wert, verlauf))
        helfer.fehler.append("Ausnahme in der Oberfläche:\n" + text)
        vorher(art, wert, verlauf)

    sys.excepthook = ausnahme
    starten.sonde = _Sonde()
    starten.bahnen = _Bahnen()
    FreeCAD.addDocumentObserver(starten.bahnen)

    def weiter():
        # Mitten in einer Rechnung des Addons (FreeCAD 26.3 arbeitet in booleschen Operationen
        # Ereignisse ab) noch nicht – ein Mensch kann dann auch nicht klicken (P-2026-10-10-45).
        if _verschachtelt():
            QtCore.QTimer.singleShot(50, weiter)
            return
        try:
            warten = next(ablauf)
        except StopIteration:
            _ende(helfer)
            return
        except Exception:
            _ende(helfer, traceback.format_exc())
            return
        QtCore.QTimer.singleShot(int(warten), weiter)

    QtCore.QTimer.singleShot(START_NACH_MS, weiter)
    FreeCAD.Console.PrintLog("Szenario geladen: " + pfad + "\n")
