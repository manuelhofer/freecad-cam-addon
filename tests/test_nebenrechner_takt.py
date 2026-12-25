# SPDX-License-Identifier: LGPL-2.1-or-later
"""Der Takt des Pools im Fenster – der Weg von Windows, unter Linux geprüft – und der Start.

Unter Windows kann Qt die Verbindungen der Arbeiter (Named Pipes) nicht beobachten; bis 0.443
fragte der Pool sie im Fenster deshalb nur alle 30 ms ab, und bei kleinen Aufträgen mit Rückruf
(`bei_fertig`) und bei Unteraufträgen standen die Arbeiter die meiste Zeit (Manuels Windows-Rechner,
2026-12-11: CPU bei 25 %). Jetzt weckt dort ein Faden (nebenrechner._Wecker). Der Schalter
CAMADDON_WIE_WINDOWS nimmt denselben Weg unter Linux:

- viele kleine Aufträge mit Rückruf und Unteraufträge kommen vollständig und richtig an;
- der Wecker ist nicht nennenswert langsamer als der Melder von Linux (höchstens Faktor 1,5);
- Gegenprobe: Nur mit der Uhr (der alte Stand) dauert dasselbe mindestens 2,5-mal so lang;
- fällt der Wecker aus, fragt die schnelle Uhr – auch dann kommt alles an;
- Start: erst START_ZUERST Arbeiter, dann die übrigen; startet keiner, gibt der Pool nicht für die
  ganze Sitzung auf, sondern versucht es nach einer Pause wieder (höchstens START_VERSUCHE-mal).

Die Aufträge schlafen nur (_probe) – gemessen wird das Verteilen. Sekunden, nicht Minuten."""

import os
import pathlib
import shutil
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from PySide import QtCore

from camaddon import nebenrechner as nr

app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
assert nr.freecadcmd_pfad(), "FreeCADCmd nicht gefunden – neben FreeCAD muss es liegen"

N = 6
ANZAHL = 240  # Aufträge je Messung
DAUER = 0.005  # s je Auftrag
HAUPTFADEN = threading.main_thread()


def drehen(bis, hoechstens=60.0):
    """Lässt die Ereignisschleife laufen, bis `bis()` wahr ist – wie ein Fenster, das offen ist."""
    schleife = QtCore.QEventLoop()
    uhr = QtCore.QTimer()
    uhr.setInterval(1)
    ende = time.monotonic() + hoechstens
    uhr.timeout.connect(lambda: (bis() or time.monotonic() > ende) and schleife.quit())
    uhr.start()
    schleife.exec() if hasattr(schleife, "exec") else schleife.exec_()
    uhr.stop()
    assert bis(), "nicht fertig geworden"


# --- Start: gestaffelt ---------------------------------------------------------------------
pool = nr.Nebenrechner(anzahl=N)
erste = [pool.auftrag("nebenrechner", "_probe", k, dauer=0.3) for k in range(N * 2)]
# Noch hat sich keiner gemeldet: nur START_ZUERST starten, nicht alle sechs.
assert pool.arbeiter == nr.START_ZUERST, pool.arbeiter
assert pool.warten(erste) == [k * k for k in range(N * 2)]
assert pool.arbeiter == N, f"die übrigen sind nicht nachgekommen: {pool.arbeiter}"
# The last job is done: soon the window and its workers give free memory back (give_memory_back).
assert pool._memory_timer.isActive() and pool._memory_timer.interval() == nr.MEMORY_BACK_MS
pool._memory_timer.stop()
pool.give_memory_back()
pool.abfragen()
assert not pool._memory_timer.isActive(), "gives memory back again and again without a new job"

# --- Takt ------------------------------------------------------------------------------------
faeden = set()
original = nr.Nebenrechner.abfragen


def abfragen_mit_faden(self):
    faeden.add(threading.current_thread())
    return original(self)


nr.Nebenrechner.abfragen = abfragen_mit_faden


def flach():
    """ANZAHL kleine Aufträge mit Rückruf; die Zeit, bis alle da sind."""
    ergebnisse = {}
    beginn = time.perf_counter()
    for k in range(ANZAHL):
        auftrag = pool.auftrag("nebenrechner", "_probe", k, dauer=DAUER)
        auftrag.bei_fertig = lambda a, k=k: ergebnisse.__setitem__(k, (a.ergebnis, a.fehler))
    drehen(lambda: len(ergebnisse) >= ANZAHL)
    dauer = time.perf_counter() - beginn
    assert ergebnisse == {k: (k * k, None) for k in range(ANZAHL)}, "Ergebnisse falsch"
    return dauer


def verschachtelt():
    """Ein Auftrag, der ANZAHL Unteraufträge bestellt – jede Bestellung und jedes Ergebnis geht
    durch den Pool im Fenster."""
    fertig = []
    beginn = time.perf_counter()
    auftrag = pool.auftrag("nebenrechner", "_probe_verschachtelt", list(range(ANZAHL)), dauer=DAUER)
    auftrag.bei_fertig = fertig.append
    drehen(lambda: bool(fertig))
    dauer = time.perf_counter() - beginn
    assert auftrag.fehler is None, auftrag.fehler
    assert auftrag.ergebnis == sum(k * k for k in range(ANZAHL)), auftrag.ergebnis
    return dauer


def messen(wie):
    os.environ["CAMADDON_WIE_WINDOWS"] = wie
    pool._uhren()
    # Das bessere von zwei Malen: Auf einem belasteten Rechner streut ein einzelnes.
    return min(flach(), flach()), min(verschachtelt(), verschachtelt())


melder = messen("")
assert nr.takt_art() == ("melder" if os.name == "posix" else "wecker")
wecker = messen("1")
assert nr.takt_art() == "wecker"
assert pool._wecker is not None and not pool._wecker.kaputt, "der Wecker lief nicht"
assert not pool._melder, "im Windows-Weg dürfen keine Melder hängen"
uhr = messen("uhr")
ideal = ANZAHL * DAUER / N
print(
    f"{ANZAHL} Aufträge je {DAUER * 1e3:.0f} ms auf {N} (ideal {ideal:.2f} s) – flach/verschachtelt: "
    f"Melder {melder[0]:.2f}/{melder[1]:.2f} s, Wecker {wecker[0]:.2f}/{wecker[1]:.2f} s, "
    f"nur Uhr {uhr[0]:.2f}/{uhr[1]:.2f} s"
)
for name, m, w, u in zip(("flach", "verschachtelt"), melder, wecker, uhr, strict=True):
    # 0,1 s Luft: Bei 0,2 s Laufzeit wäre der Faktor allein auf einem belasteten Rechner zu eng.
    assert w <= 1.5 * m + 0.1, f"{name}: Wecker {w:.2f} s, Melder {m:.2f} s"
    # Gegenprobe – der alte Stand unter Windows: 40 Runden zu je 30 ms.
    assert u >= 2.5 * w, f"{name}: nur Uhr {u:.2f} s, Wecker {w:.2f} s – die Prüfung fängt nichts"
assert faeden == {HAUPTFADEN}, f"abfragen() lief in einem fremden Faden: {faeden}"

# Fällt der Wecker aus, fragt die schnelle Uhr: langsamer, aber vollständig.
os.environ["CAMADDON_WIE_WINDOWS"] = "1"
pool._uhren()
pool.warten([pool.auftrag("nebenrechner", "_probe", 1, dauer=0.01)])
auftrag = pool.auftrag("nebenrechner", "_probe", 2, dauer=0.2)  # der Wecker wartet jetzt
assert pool._wecker.gestellt, "der Wecker ist nicht gestellt, obwohl ein Auftrag läuft"
pool._wecker.anhalten()
pool._wecker.kaputt = True
pool._uhren()
assert pool._uhr.interval() == nr.UHR_SCHNELL_MS, pool._uhr.interval()
schnell = flach()
assert schnell <= uhr[0], f"schnelle Uhr {schnell:.2f} s, alte Uhr {uhr[0]:.2f} s"
drehen(lambda: auftrag.erledigt)
drehen(lambda: not pool.offen())
assert pool._uhr is None, "die Uhr läuft im Leerlauf weiter"
assert pool.takt == "uhr_schnell"

# Abbrechen, während der Wecker wartet: Der Arbeiter endet, der Wecker hält vorher an.
pool._wecker.kaputt = False
lang = [pool.auftrag("nebenrechner", "_probe", k, dauer=5.0) for k in range(3)]
for auftrag in lang:
    auftrag.bei_fertig = lambda a: None
drehen(lambda: all(a.arbeiter is not None for a in lang))
assert len(pool._wecker.gestellt) == N, len(pool._wecker.gestellt)
lang[0].abbrechen()
assert len(pool._wecker.gestellt) == N - 1, "nach dem Abbrechen nicht neu gestellt"
for auftrag in lang[1:]:
    auftrag.abbrechen()
assert not pool.offen() and not pool._wecker.gestellt
assert pool.warten([pool.auftrag("nebenrechner", "_probe", 5)]) == [25]
pool.beenden()
assert pool._wecker is None

# Lässt sich der Wecker gar nicht anlegen, scheitert daran kein Auftrag: die schnelle Uhr fragt.
echter_wecker = nr._Wecker


def kein_wecker(_wecken):
    raise OSError("kein Wecker")


nr._Wecker = kein_wecker
try:
    ohne = flach()
    assert pool._wecker is None and pool.takt == "uhr_schnell", pool.takt
    print(
        f"ohne Wecker, schnelle Uhr ({nr.UHR_SCHNELL_MS} ms): {ohne:.2f} s (mit: {wecker[0]:.2f} s)"
    )
    assert ohne <= uhr[0], f"schnelle Uhr {ohne:.2f} s, alte Uhr {uhr[0]:.2f} s"
finally:
    nr._Wecker = echter_wecker
pool.beenden()
nr.Nebenrechner.abfragen = original
os.environ.pop("CAMADDON_WIE_WINDOWS")

# --- Start: nicht für die ganze Sitzung aufgeben -----------------------------------------------
falsch = shutil.which("false")  # ein „FreeCADCmd“, das sofort endet
if falsch:
    pause_vorher = nr.NEUER_VERSUCH_NACH
    nr.NEUER_VERSUCH_NACH = 0.3
    kaputt = nr.Nebenrechner(anzahl=2)
    kaputt._freecadcmd = falsch
    for versuch in range(1, nr.START_VERSUCHE + 1):
        assert kaputt.verfuegbar(), f"Versuch {versuch}: kein neuer Versuch"
        auftrag = kaputt.auftrag("nebenrechner", "_probe", 3)
        try:
            kaputt.warten([auftrag])
            raise AssertionError("ein Auftrag an ein FreeCADCmd, das nicht startet, gelang")
        except nr.Fehler:
            pass
        assert not kaputt.verfuegbar(), "gleich danach schon wieder verfügbar"
        assert kaputt._fehlversuche == versuch, (kaputt._fehlversuche, versuch)
        assert kaputt.arbeiter == 0 and kaputt.startfehler, kaputt.startfehler
        time.sleep(0.35)
    assert not kaputt.verfuegbar(), "nach START_VERSUCHE Versuchen noch einer"
    # Mit dem richtigen FreeCADCmd und einem neuen Versuch geht es wieder – ohne Neustart.
    kaputt._freecadcmd = nr.freecadcmd_pfad()
    kaputt._fehlversuche = 1
    assert kaputt.verfuegbar()
    assert kaputt.warten([kaputt.auftrag("nebenrechner", "_probe", 4)]) == [16]
    assert kaputt._fehlversuche == 0
    kaputt.beenden()
    nr.NEUER_VERSUCH_NACH = pause_vorher

print("OK", os.path.basename(__file__))
