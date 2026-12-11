# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Rechnen prüfen“: misst, ob und wie schnell dieser Rechner für das Addon rechnet – ohne Qt.

Anlass (Manuel, 2026-12-11, am Windows-Rechner in der Firma): „CPU-Auslastung 25 %, dauert alles
ewig“ – und nirgends stand, wie viele Nebenrechner wirklich laufen und ob der Rechenkern
antwortet. `pruefen()` geht die Kette durch – System, FreeCADCmd, Nebenrechner (Start, Durchsatz
mit warten() und mit Rückruf), Rechenkern (Start, kleiner Aufruf, alle Fäden gegen einen) – und
gibt je Schritt eine `Zeile`: was gemessen wurde und, wenn etwas nicht stimmt, ein Urteil in
Klartext mit dem, was meist dahintersteckt. `bericht()` macht daraus den Text zum Kopieren.

Das Fenster dazu ist gui_rechnen_pruefen.py; gemessen wird mit den Funktionen, mit denen das
Addon auch sonst rechnet (nebenrechner.py, kern.py) – was hier langsam ist, ist es dort auch.
"""

import os
import platform
import subprocess
import sys
import time
import types
from dataclasses import dataclass

from . import VERSION, kern
from . import nebenrechner as nr
from .sprache import tr

PROBE_S = (
    0.005  # s: so lange „rechnet“ ein kleiner Auftrag (er schläft – gemessen wird das Verteilen)
)
PROBEN_JE_ARBEITER = 20
KERN_KLEIN = 20  # so viele kleine Aufrufe des Kerns
KERN_KLEIN_LANGSAM_MS = 100.0  # darüber bremst etwas jeden Start (unter Linux: 1 bis 2 ms)
START_LANGSAM_S = 20.0  # darüber ist der Start der Nebenrechner auffällig
KERN_ZEITLIMIT = 30.0  # s für „--operations“


@dataclass
class Zeile:
    """Eine Zeile des Berichts: was gemessen wurde – und `urteil`, wenn etwas nicht stimmt."""

    text: str
    urteil: str = ""


def bericht(zeilen):
    """Der Bericht als Text zum Kopieren: je Zeile der Befund, darunter eingerückt das Urteil."""
    teile = [tr("rp.kopf")]
    for zeile in zeilen:
        teile.append(zeile.text)
        if zeile.urteil:
            teile.append("   → " + zeile.urteil)
    return "\n".join(teile)


class Abbruch(Exception):
    """Das Fenster wurde geschlossen, während gemessen wurde."""


def pruefen(melden=None, zwischendurch=None, drehen=None, pool=None):
    """Misst alles und gibt die Zeilen zurück; `melden(zeile)` bekommt jede, sobald sie feststeht.

    `zwischendurch()` wird beim Warten immer wieder gerufen (das Fenster verarbeitet damit seine
    Ereignisse); gibt es False zurück, endet die Messung (Abbruch). `drehen(bis)` lässt die
    Ereignisschleife laufen, bis `bis()` wahr ist – nur damit lässt sich der Durchsatz mit Rückruf
    messen, so wie ihn eine Vorschau erlebt; ohne (keine Oberfläche) fehlt diese Zeile. `pool`:
    der Pool, sonst der des Addons."""
    zeilen = []

    def dazu(zeile):
        zeilen.append(zeile)
        if melden is not None:
            melden(zeile)
        if zwischendurch is not None and zwischendurch() is False:
            raise Abbruch

    for teil in (_system, _nebenrechner, _kern):
        for zeile in teil(pool, zwischendurch, drehen):
            dazu(zeile)
    return zeilen


# --- System ----------------------------------------------------------------------------------


def _system(_pool, _zwischendurch, _drehen):
    import FreeCAD

    version = FreeCAD.Version()
    yield Zeile(
        tr(
            "rp.system",
            system=f"{platform.system()} {platform.release()} {platform.machine()}",
            threads=nr.anzahl_kerne(),
            kerne=nr.physische_kerne(),
            python=sys.version.split()[0],
            freecad=".".join(version[:3]) + " " + str(version[3]),
            addon=VERSION,
        )
    )


# --- Nebenrechner ----------------------------------------------------------------------------


def _nebenrechner(pool, zwischendurch, drehen):
    import FreeCAD

    pfad = nr.freecadcmd_pfad()
    if pfad is None:
        ordner = [FreeCAD.ConfigGet("BinPath"), os.path.join(FreeCAD.getHomePath(), "bin")]
        yield Zeile(
            tr("rp.freecadcmd.fehlt"),
            tr("rp.urteil.freecadcmd", ordner=", ".join(o for o in ordner if o)),
        )
        return
    yield Zeile(tr("rp.freecadcmd", pfad=pfad))
    threads, eingestellt, erlaubt = (
        nr.anzahl_kerne(),
        nr.eingestellte_anzahl(),
        nr.gewuenschte_anzahl(),
    )
    frei = nr.speicher_frei()
    urteil = ""
    if erlaubt < eingestellt:
        urteil = tr("rp.urteil.speicher", erlaubt=erlaubt, eingestellt=eingestellt)
    elif eingestellt < threads:
        urteil = tr("rp.urteil.weniger", eingestellt=eingestellt, threads=threads)
    yield Zeile(
        tr(
            "rp.anzahl",
            eingestellt=eingestellt,
            threads=threads,
            erlaubt=erlaubt,
            frei="?" if frei is None else f"{frei / 2**30:.1f}",
        ),
        urteil,
    )
    pool = pool if pool is not None else nr.pool()
    if not pool.offen():
        pool.beenden()  # ein frischer Start – sonst ließe sich nicht messen, wie lange er dauert
    start = _start(pool, zwischendurch)
    yield start
    if not pool.verbunden:
        return
    arbeiter = pool.verbunden
    anzahl = arbeiter * PROBEN_JE_ARBEITER
    ideal = anzahl * PROBE_S / arbeiter
    try:
        beginn = time.perf_counter()
        pool.warten(
            [pool.auftrag("nebenrechner", "_probe", k, dauer=PROBE_S) for k in range(anzahl)],
            zwischendurch=zwischendurch,
        )
        gewartet = time.perf_counter() - beginn
    except nr.Abgebrochen:
        raise Abbruch from None
    except nr.Fehler as fehler:
        yield Zeile(tr("rp.durchsatz.fehler"), _kurz(fehler))
        return
    last_warten = 100.0 * ideal / gewartet
    yield Zeile(
        tr(
            "rp.durchsatz.warten",
            anzahl=anzahl,
            ms=f"{PROBE_S * 1e3:.0f}",
            rate=f"{anzahl / gewartet:.0f}",
            prozent=f"{last_warten:.0f}",
        )
    )
    if drehen is None:
        return
    fertig = []
    beginn = time.perf_counter()
    try:
        for k in range(anzahl):
            pool.auftrag("nebenrechner", "_probe", k, dauer=PROBE_S).bei_fertig = fertig.append
    except nr.Fehler as fehler:
        yield Zeile(tr("rp.durchsatz.fehler"), _kurz(fehler))
        return
    drehen(lambda: len(fertig) >= anzahl)
    rueckruf = time.perf_counter() - beginn
    if len(fertig) < anzahl:
        raise Abbruch
    last = 100.0 * ideal / rueckruf
    yield Zeile(
        tr(
            "rp.durchsatz.rueckruf",
            anzahl=anzahl,
            ms=f"{PROBE_S * 1e3:.0f}",
            rate=f"{anzahl / rueckruf:.0f}",
            prozent=f"{last:.0f}",
            takt=_takt_name(pool.takt),
        ),
        tr("rp.urteil.rueckruf") if last < 0.6 * last_warten else "",
    )


def _takt_name(takt):
    if takt == "melder":
        return tr("rp.takt.melder")
    if takt == "wecker":
        return tr("rp.takt.wecker")
    if takt == "uhr_schnell":
        return tr("rp.takt.uhr_schnell")
    return tr("rp.takt.uhr")


def _start(pool, zwischendurch):
    """Startet alle Nebenrechner, die der Pool haben darf, und misst, wie lange das dauert."""
    liefen = pool.verbunden
    zeiten = {}
    beginn = time.perf_counter()

    def dabei():
        if pool.verbunden and "erster" not in zeiten:
            zeiten["erster"] = time.perf_counter() - beginn
        if pool.verbunden >= pool.anzahl and "alle" not in zeiten:
            zeiten["alle"] = time.perf_counter() - beginn
        return zwischendurch() if zwischendurch is not None else True

    try:
        # Zwei Aufträge je Arbeiter, die etwas dauern: So bekommt jeder einen, auch der letzte.
        pool.warten(
            [pool.auftrag("nebenrechner", "_probe", k, dauer=0.2) for k in range(pool.anzahl * 2)],
            zwischendurch=dabei,
        )
    except nr.Abgebrochen:
        raise Abbruch from None
    except nr.Fehler as fehler:
        return Zeile(
            tr("rp.start.keiner", erlaubt=pool.anzahl),
            tr("rp.urteil.start", grund=pool.startfehler or _kurz(fehler)),
        )
    dauer = time.perf_counter() - beginn
    gestartet = pool.verbunden
    if liefen:
        return Zeile(tr("rp.start.liefen", gestartet=gestartet, erlaubt=pool.anzahl))
    erster, alle = zeiten.get("erster", dauer), zeiten.get("alle", dauer)
    urteil = ""
    if gestartet < pool.anzahl:
        urteil = tr("rp.urteil.start_weniger", gestartet=gestartet, erlaubt=pool.anzahl)
    elif alle > START_LANGSAM_S:
        urteil = tr("rp.urteil.start_langsam", alle=f"{alle:.0f}")
    return Zeile(
        tr(
            "rp.start",
            gestartet=gestartet,
            erlaubt=pool.anzahl,
            erster=f"{erster:.1f}",
            alle=f"{alle:.1f}",
        ),
        urteil,
    )


def _kurz(fehler):
    """Die letzte Zeile eines Fehlers (der Text aus dem Arbeiter ist ein ganzer Traceback)."""
    zeilen = [z.strip() for z in str(fehler).splitlines() if z.strip()]
    return f"{type(fehler).__name__}: {zeilen[-1][-300:] if zeilen else ''}"


# --- Rechenkern ------------------------------------------------------------------------------


def _kern(_pool, zwischendurch, _drehen):
    import numpy as np

    pfad = kern.pfad()
    if pfad is None:
        yield Zeile(tr("rp.kern.fehlt"), tr("rp.urteil.kern_fehlt"))
        return
    an = kern.an()
    yield Zeile(
        tr("rp.kern", pfad=pfad, an=tr("rp.ja") if an else tr("rp.nein")),
        "" if an else tr("rp.urteil.kern_aus"),
    )
    beginn = time.perf_counter()
    try:
        rueckgabe, ausgabe = _programm([pfad, "--operations"], zwischendurch)
    except (OSError, subprocess.SubprocessError) as fehler:
        yield Zeile(
            tr("rp.kern.startet_nicht"), tr("rp.urteil.kern_start", pfad=pfad, grund=fehler)
        )
        return
    dauer = time.perf_counter() - beginn
    namen = [z.split()[-1] for z in ausgabe.decode("utf-8", "replace").splitlines() if z.split()]
    if rueckgabe != 0 or not namen:
        yield Zeile(
            tr("rp.kern.startet_nicht"),
            tr("rp.urteil.kern_start", pfad=pfad, grund=tr("rp.rueckgabe", wert=rueckgabe)),
        )
        return
    yield Zeile(
        tr(
            "rp.kern.antwortet",
            anzahl=len(namen),
            namen=", ".join(namen),
            ms=f"{max(dauer * 1e3, 1.0):.0f}",
        )
    )
    # Ein kleiner Aufruf: fast nur der Start des Programms – den bremst ein Virenscanner.
    netz = types.SimpleNamespace(
        punkte=np.array([[0, 0, 1.0], [100, 0, 2.0], [0, 100, 3.0], [100, 100, 4.0]]),
        dreiecke=np.array([[0, 1, 2], [1, 3, 2]]),
    )
    x = np.linspace(0.5, 99.5, 60)
    beginn = time.perf_counter()
    gelungen = 0
    for _ in range(KERN_KLEIN):
        gelungen += kern.netzhoehen(netz, x, x) is not None
        if time.perf_counter() - beginn > KERN_ZEITLIMIT:
            break
    je = (time.perf_counter() - beginn) / KERN_KLEIN * 1e3
    urteil = ""
    if gelungen < KERN_KLEIN:
        urteil = tr("rp.urteil.kern_scheitert", pfad=pfad)
    elif je > KERN_KLEIN_LANGSAM_MS:
        urteil = tr("rp.urteil.kern_langsam", ms=f"{je:.0f}")
    yield Zeile(tr("rp.kern.klein", ms=f"{je:.1f}", gelungen=gelungen, anzahl=KERN_KLEIN), urteil)
    if not gelungen:
        return
    # Eine große Rechnung mit einem Faden und mit allen: so viele Kerne nutzt der Kern wirklich.
    zufall = np.random.default_rng(5)
    ecken = zufall.uniform(-50, 50, (20000, 1, 3)) + zufall.uniform(-1, 1, (20000, 3, 3))
    # 40 000 Strecken gegen 20 000 Dreiecke: mit einem Faden wenige Sekunden.
    von = zufall.uniform(-50, 50, (40000, 3))
    nach = von + zufall.uniform(-3, 3, (40000, 3))
    zeiten = []
    for faeden in (1, 0):
        beginn = time.perf_counter()
        if kern.kapsel_abstaende(ecken, von, nach, 2.0, False, 30.0, faeden=faeden) is None:
            yield Zeile(tr("rp.kern.gross_fehler"), tr("rp.urteil.kern_scheitert", pfad=pfad))
            return
        zeiten.append(time.perf_counter() - beginn)
    faktor = zeiten[0] / max(zeiten[1], 1e-6)
    threads = nr.anzahl_kerne()
    yield Zeile(
        tr(
            "rp.kern.gross",
            eins=f"{zeiten[0]:.2f}",
            alle=f"{zeiten[1]:.2f}",
            faktor=f"{faktor:.1f}",
            threads=threads,
        ),
        tr("rp.urteil.kern_faeden") if threads >= 4 and faktor < 1.5 else "",
    )


def _programm(befehl, zwischendurch):
    """(Rückgabewert, Ausgabe) eines kurzen Programms – beim Warten läuft `zwischendurch()`,
    damit ein Start, den ein Virenscanner aufhält, das Fenster nicht anhält."""
    prozess = subprocess.Popen(  # noqa: S603 – das eigene, mitgelieferte Programm
        befehl,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    ende = time.monotonic() + KERN_ZEITLIMIT
    while True:
        try:
            ausgabe, _fehler = prozess.communicate(timeout=0.02)
            return prozess.returncode, ausgabe
        except subprocess.TimeoutExpired:
            if time.monotonic() > ende or (zwischendurch is not None and zwischendurch() is False):
                prozess.kill()
                prozess.communicate()
                if time.monotonic() > ende:
                    raise
                raise Abbruch from None
