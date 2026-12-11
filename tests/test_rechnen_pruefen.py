# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Rechnen prüfen“ (camaddon/rechnen_pruefen.py): Die Messung läuft als Ganzes durch – System,
Nebenrechner (Start, Durchsatz mit warten() und mit Rückruf), Rechenkern – und sagt in Klartext,
was nicht stimmt: FreeCADCmd fehlt, die Nebenrechner starten nicht, der Rechenkern fehlt, ist
abgeschaltet oder startet nicht. Auf einem gesunden Rechner gibt es kein Urteil. Mit dem Schalter
CAMADDON_WIE_WINDOWS=1 nimmt der Pool dabei den Weg von Windows (den Wecker)."""

import os
import pathlib
import shutil
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import FreeCAD
from PySide import QtCore

from camaddon import PARAMETER_PFAD, kern, rechnen_pruefen, sprache
from camaddon import nebenrechner as nr

app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
sprache.setze_sprache("de")
FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(kern.EINSTELLUNG, True)  # der Kern ist an (vorbelegt)


def drehen(bis):
    schleife = QtCore.QEventLoop()
    uhr = QtCore.QTimer()
    uhr.setInterval(2)
    ende = time.monotonic() + 60
    uhr.timeout.connect(lambda: (bis() or time.monotonic() > ende) and schleife.quit())
    uhr.start()
    schleife.exec() if hasattr(schleife, "exec") else schleife.exec_()
    uhr.stop()


def zeile(zeilen, anfang):
    treffer = [z for z in zeilen if z.text.startswith(anfang)]
    assert len(treffer) == 1, f"„{anfang}“: {[z.text for z in zeilen]}"
    return treffer[0]


# --- Ein gesunder Rechner: alles gemessen, kein Urteil ------------------------------------------
pool = nr.Nebenrechner(anzahl=4)
gemeldet = []
zeilen = rechnen_pruefen.pruefen(melden=gemeldet.append, drehen=drehen, pool=pool)
text = rechnen_pruefen.bericht(zeilen)
print(text)
assert gemeldet == zeilen and text.startswith("=== CAM-Addon: Rechnen prüfen ===")
assert zeile(zeilen, "System:").text.count(";") == 4
assert nr.freecadcmd_pfad() in zeile(zeilen, "FreeCADCmd:").text
start = zeile(zeilen, "Start:")
assert "4 von 4 Nebenrechnern laufen; der erste nach" in start.text, start.text
gewartet = zeile(zeilen, "Durchsatz, gewartet:")
rueckruf = zeile(zeilen, "Durchsatz, mit Rückruf")
assert "80 kleine Aufträge" in gewartet.text and "80 kleine Aufträge" in rueckruf.text
erwartet = "Wecker" if nr.takt_art() == "wecker" else "Melder"
assert rueckruf.text.endswith(f"geweckt durch: {erwartet}"), rueckruf.text
assert kern.pfad() in zeile(zeilen, "Rechenkern: ").text
assert "capsule-distance" in zeile(zeilen, "Rechenkern antwortet").text
assert "(20 von 20 gelungen)" in zeile(zeilen, "Rechenkern, kleiner Aufruf").text
assert "mal so schnell" in zeile(zeilen, "Rechenkern, große Rechnung").text
urteile = [z for z in zeilen if z.urteil and not z.text.startswith("Nebenrechner:")]
assert not urteile, [
    (z.text, z.urteil) for z in urteile
]  # (die Einstellung des Prüfrechners zählt nicht)
assert len(zeilen) == 10, len(zeilen)

# --- Ohne Oberfläche (kein drehen): ohne die Zeile mit Rückruf, sonst gleich ----------------------
ohne = rechnen_pruefen.pruefen(pool=pool)
assert len(ohne) == 9 and not any(z.text.startswith("Durchsatz, mit Rückruf") for z in ohne)
assert "liefen" not in zeile(ohne, "Start:").text  # der Pool startet für die Messung frisch

# --- Abbruch: Das Fenster wird geschlossen ----------------------------------------------------
try:
    rechnen_pruefen.pruefen(zwischendurch=lambda: False, pool=pool)
    raise AssertionError("kein Abbruch")
except rechnen_pruefen.Abbruch:
    pass
pool.beenden()

# --- Die Nebenrechner starten nicht -------------------------------------------------------------
falsch = shutil.which("false")
if falsch:
    kaputt = nr.Nebenrechner(anzahl=2)
    kaputt._freecadcmd = falsch
    zeilen = list(rechnen_pruefen._nebenrechner(kaputt, None, drehen))
    start = zeile(zeilen, "Start:")
    assert start.text == "Start: keiner von 2 Nebenrechnern hat sich gemeldet", start.text
    assert "Virenscanner" in start.urteil and "beendet mit" in start.urteil, start.urteil
    assert zeilen[-1] is start, "nach dem gescheiterten Start wird nicht weiter gemessen"
    assert kaputt.warum_nicht() == "start"
    kaputt.beenden()

# --- FreeCADCmd fehlt ---------------------------------------------------------------------------
echt = nr.freecadcmd_pfad
nr.freecadcmd_pfad = lambda: None
try:
    zeilen = list(rechnen_pruefen._nebenrechner(None, None, None))
    assert len(zeilen) == 1 and zeilen[0].text == "FreeCADCmd: nicht gefunden"
    assert "auf einem Kern" in zeilen[0].urteil and "gesucht in:" in zeilen[0].urteil
    assert nr.Nebenrechner(anzahl=2).warum_nicht() == "freecadcmd"
finally:
    nr.freecadcmd_pfad = echt

# --- Der Rechenkern: abgeschaltet, fehlt, startet nicht -----------------------------------------
FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(kern.EINSTELLUNG, False)
zeilen = list(rechnen_pruefen._kern(None, None, None))
assert "eingeschaltet: nein" in zeilen[0].text and "abgeschaltet" in zeilen[0].urteil
FreeCAD.ParamGet(PARAMETER_PFAD).SetBool(kern.EINSTELLUNG, True)
vorher = os.environ.get("CAMADDON_KERN")
try:
    os.environ["CAMADDON_KERN"] = "aus"
    zeilen = list(rechnen_pruefen._kern(None, None, None))
    assert len(zeilen) == 1 and "nicht dabei" in zeilen[0].text and zeilen[0].urteil
    if falsch:  # ein „Kern“, der startet und gleich mit Fehler endet – wie eine blockierte exe
        os.environ["CAMADDON_KERN"] = falsch
        zeilen = list(rechnen_pruefen._kern(None, None, None))
        assert zeilen[-1].text == "Rechenkern: antwortet nicht", zeilen[-1].text
        assert "Virenscanner" in zeilen[-1].urteil and falsch in zeilen[-1].urteil
    # Eine Datei, die sich nicht ausführen lässt (OSError beim Start).
    os.environ["CAMADDON_KERN"] = str(pathlib.Path(__file__).resolve())
    zeilen = list(rechnen_pruefen._kern(None, None, None))
    assert zeilen[-1].text == "Rechenkern: antwortet nicht" and zeilen[-1].urteil, zeilen[-1]
finally:
    if vorher is None:
        os.environ.pop("CAMADDON_KERN", None)
    else:
        os.environ["CAMADDON_KERN"] = vorher

print("OK", os.path.basename(__file__))
