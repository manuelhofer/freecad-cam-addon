# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Brücke zum Rechenkern `cam-kernel` (Rust, Ordner kernel/): schwere Zahlenarbeit in einem
eigenen Programm – ein Prozess, alle Kerne, die Daten einmal im Speicher.

Warum nicht in Python: Ein Python-Programm rechnet auf einem Kern (das Schloss des Interpreters,
GIL). Alle Kerne gab es bisher nur über viele FreeCADCmd-Prozesse (nebenrechner.py), und jeder
hat seine eigene Kopie der Daten. Der Kern rechnet dieselbe Aufgabe mit Fäden auf einem
gemeinsamen Speicher. Gründe, Protokoll und Bauanleitung: kernel/README.md.

Fehlt der Kern für dieses System oder scheitert er, gibt jede Funktion hier None zurück – der
Aufrufer rechnet dann wie bisher in Python. Der Kern ist ein Beschleuniger, keine Voraussetzung.
"""

import atexit
import contextlib
import os
import platform
import struct
import subprocess
import sys
import time

import numpy as np

_MAGIC_HIN = b"CAMKERN1"
_MAGIC_HER = b"CAMKOUT1"
_OP_HUELLFLAECHE = 1  # die Nummern der Rechnungen: kernel/src/wire.rs, OPERATIONS
_OP_ABTRAG = 2
_OP_NETZHOEHEN = 3
_OP_STELLUNGEN = 4
_OP_KAPSELN = 5
_OP_SCHNITT = 6
_OP_VOXELSTANGE = 7
_OP_ABTRAG_GEMESSEN = 8
_OP_FELD_ABLEGEN = 9
_OP_FELD_ABTRAGEN = 10
_OP_NETZ_ABLEGEN = 11
_OP_STELLUNGEN_ABGELEGT = 12
_OP_KAPSELNETZ_ABLEGEN = 13
_OP_KAPSELN_ABGELEGT = 14
_OP_DECKUNG = 15
_OP_STRECKEN_ABTRAG = 16
_OP_HOEHENLINIEN = 17
_OP_HARMONISCH = 18
_OP_ABSTANDSFELD = 19
_OP_GEODAETISCH = 20
_OP_ABTRAG_SCHRAEG = 21
_OP_BOGENFIT = 22
_OP_HOEHEN_NETZ = 23
_OP_STANGE_ABTRAG = 24
_OP_LASTFENSTER = 25
_OP_STEMPEL_ZAEHLEN = 26
_OP_LINIEN_KLEINSTES = 27
_OP_VEREINFACHEN = 28
_OP_FLAECHEN_ABLEGEN = 29
_OP_FUSSPUNKTE = 30
_OP_FLAECHEN_KANTEN_ABLEGEN = 31
_OP_STRECKENABSTAND = 32
_OP_ADAPTIV = 33
_OP_STEMPEL_SETZEN = 34
_OP_ABTRAG_GRUPPEN = 35
_OP_STANGENREST = 36
_OP_QUER_KETTE = 37
_OP_STANGENREST_TIEFSTE = 38
_OP_ENTBEHRLICH = 39
_OP_FREIE_WEGE = 40
_OP_ZYLINDER_ABGELEGT = 41
_OP_FLAECHENPUNKTE = 42
_STUECK_ART = {"eben": 0.0, "gerade": 1.0, "bogen": 2.0, "hohl": 3.0}

_pfad_gemerkt = False  # False: noch nicht gesucht; None: es gibt keinen
_abgemeldet = {}  # Programm → Grund: ließ sich in dieser Sitzung nicht starten (_abmelden)


def _ordner_des_systems():
    """Der Unterordner von camaddon/bin für dieses System („linux-x86_64“, „windows-x86_64“)."""
    system = {"linux": "linux", "win32": "windows", "darwin": "macos"}.get(sys.platform)
    maschine = platform.machine().lower()
    maschine = {"amd64": "x86_64", "arm64": "aarch64"}.get(maschine, maschine)
    return f"{system}-{maschine}" if system else None


def pfad():
    """Der Pfad zum Kern für dieses System oder None. CAMADDON_KERN nennt einen anderen (zum
    Entwickeln: kernel/target/release/cam-kernel); CAMADDON_KERN=aus schaltet ihn ab."""
    global _pfad_gemerkt
    eigener = os.environ.get("CAMADDON_KERN", "")
    if eigener == "aus":
        return None
    if eigener:
        return eigener if os.path.isfile(eigener) and eigener not in _abgemeldet else None
    if _pfad_gemerkt is False:
        ordner = _ordner_des_systems()
        name = "cam-kernel.exe" if sys.platform == "win32" else "cam-kernel"
        kandidat = (
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", ordner, name)
            if ordner
            else ""
        )
        _pfad_gemerkt = kandidat if kandidat and os.path.isfile(kandidat) else None
        if _pfad_gemerkt and not os.access(_pfad_gemerkt, os.X_OK):
            # Aus einem Zip entpackt fehlt unter Linux das Ausführ-Recht.
            try:
                os.chmod(_pfad_gemerkt, 0o755)
            except OSError:
                _pfad_gemerkt = None
    return None if _pfad_gemerkt in _abgemeldet else _pfad_gemerkt


def _abmelden(programm, grund):
    """Das Programm ließ sich nicht starten (OSError, Rückgabe ≠ 0, der Dauerläufer endet vor
    seiner ersten Antwort – etwa, weil ein Virenscanner die Datei sperrt): Für den Rest der
    Sitzung gibt es den Kern nicht mehr – pfad() und bereit() sagen es, und die Aufrufer
    verteilen wieder auf die Nebenrechner. Ohne das versuchte jeder Aufruf den Start neu, bekam
    still None, und weil bereit() weiter „da“ sagte, rechnete alles in einem Prozess in Python.
    Einmal eine Warnung ins Ausgabefenster, mit dem Pfad der Datei."""
    if programm in _abgemeldet:
        return
    _abgemeldet[programm] = str(grund)
    _dauer_beenden()
    try:
        import FreeCAD

        from .sprache import tr

        FreeCAD.Console.PrintWarning(
            tr("re.kern_abgemeldet", grund=str(grund), pfad=programm) + "\n"
        )
    except Exception:  # noqa: BLE001 – ohne FreeCAD (reines Python) gibt es kein Ausgabefenster
        pass


EINSTELLUNG = "Rechenkern"  # Parameter (Bool, vorbelegt an): aus → alles wie bisher in Python
_einstellungen = None  # die Parametergruppe des Addons, einmal geholt (an())


def an():
    """Darf der Rechenkern rechnen? Abschaltbar über den Parameter EINSTELLUNG.

    Auch in einem Nebenrechner: Der 4-Achs-Assistent rechnet seine ganze Vorschau als einen
    Auftrag in einem Nebenrechner. Mit dem Kern dort aus (bis 2026-11-29) ging die Hüllfläche je
    Stellung von dort wieder an alle 24 Nebenrechner – der Kern wurde im 4-Achs-Assistenten nie
    benutzt, und am Geist sprengten die Nebenrechner 10 und 14 GB (Manuel: „ich dachte das man
    eben das vermeidet … keine 24 nebenrechner mehr zu starten“). Rechnen mehrere Nebenrechner
    zugleich im Kern, teilen sie sich die Kerne – das kostet Zeit, keinen Speicher."""
    # Die Gruppe wird einmal geholt, der Wert bei jedem Aufruf frisch aus ihr gelesen: Der Haken
    # wirkt weiter sofort (dieselbe Gruppe, gleich über welchen Griff sie geändert wird). Die
    # Kollisionsprüfung fragt je Kapselfrage zweimal – die beiden Importe und ParamGet je Aufruf
    # waren dort 5–7 % der Prüfung (2026-12-19).
    global _einstellungen
    if _einstellungen is None:
        try:
            import FreeCAD

            from . import PARAMETER_PFAD
        except ImportError:
            return pfad() is not None
        _einstellungen = FreeCAD.ParamGet(PARAMETER_PFAD)
    return _einstellungen.GetBool(EINSTELLUNG, True)


def bereit():
    """Ist der Kern da und an? Für Aufrufer, die je nachdem anders verteilen (die Halterprüfung
    schickt ihre Stellen dann nicht an die Nebenrechner, sondern rechnet hier im Kern)."""
    return pfad() is not None and an()


def _profil(form, huelle=True):
    """Das Profil der Form als Zahlen für den Kern (8 je Stück). `huelle`: hohle Stücke durch ihre
    Sehne ersetzt (Form.aussen) – so rechnet die Hüllfläche; ohne: die wahre Form (für den
    Abtrag). None, wenn ein Stück dabei ist, das der Kern nicht kennt."""
    zahlen = []
    for stueck in (form.aussen() if huelle else form).stuecke:
        art = _STUECK_ART.get(stueck.art)
        if art is None:
            return None
        zahlen += [
            art, stueck.rho_von, stueck.rho_bis, stueck.z_von, stueck.z_bis,
            stueck.mitte[0], stueck.mitte[1], stueck.radius,
        ]  # fmt: skip
    return np.asarray(zahlen, dtype="<f8")


# So oft zeichnet das Fenster neu, während es auf den Kern wartet (s).
FENSTER_TAKT = 0.02


_qt = None  # (QtCore, QtGui), beim ersten Gebrauch geholt (_im_fenster)


def _im_fenster():
    """Läuft das hier im Hauptfaden des FreeCAD-Fensters (nicht in einem Nebenrechner, nicht in
    freecadcmd ohne Oberfläche)? Dann darf das Warten auf den Kern das Fenster nicht anhalten."""
    global _qt
    if os.environ.get("CAMADDON_ARBEITER") == "1":
        return False
    if _qt is None:
        try:
            from PySide import QtCore, QtGui
        except ImportError:
            return False
        _qt = (QtCore, QtGui)  # der Import je Aufruf kostete je Kapselfrage 4 µs
    app = _qt[1].QApplication.instance()
    return app is not None and _qt[0].QThread.currentThread() == app.thread()


_sigpipe_geprueft = False


def _leitung_darf_enden():
    """Endet der Kern, während Python ihm noch schreibt, schickt das System SIGPIPE. Python
    selbst überhört es und meldet dann einen OSError (den fangen wir ab) – FreeCAD aber startet
    sein Python ohne das: Gemessen (freecadcmd, Wochen-Build 2026-12-09) steht SIGPIPE auf
    „beenden“, und ein Schreiben an einen beendeten Kern beendete FreeCAD kommentarlos
    (Rückgabe 141). Deshalb vor dem ersten Start des Kerns: überhören, wie in jedem anderen
    Python. Nur wenn es noch auf „beenden“ steht, nur im Hauptfaden (anders geht es nicht), und
    nicht unter Windows (dort gibt es das Signal nicht)."""
    global _sigpipe_geprueft
    if _sigpipe_geprueft:
        return
    try:
        import signal

        if signal.getsignal(signal.SIGPIPE) == signal.SIG_DFL:
            signal.signal(signal.SIGPIPE, signal.SIG_IGN)
        _sigpipe_geprueft = True
    except AttributeError:  # Windows
        _sigpipe_geprueft = True
    except ValueError:  # nicht im Hauptfaden: beim nächsten Aufruf noch einmal versuchen
        pass


def _ausfuehren(programm, anfrage):
    """(Rückgabewert, Ausgabe) des Kerns für die Anfrage. Im Fenster liest ein Hilfsfaden die
    Antwort, und das Fenster zeichnet derweil neu (nebenrechner.ereignisse_ohne_eingaben: ohne
    Maus und Tastatur, wie beim Warten auf die Nebenrechner). Mit subprocess.run allein stand
    das Fenster am Geist im 4-Achs-Assistenten siebenmal je 3,2 s (2026-11-29, pausen.txt)."""
    import threading

    _leitung_darf_enden()
    prozess = subprocess.Popen(  # noqa: S603 – das eigene, mitgelieferte Programm
        [programm],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if not _im_fenster():
        ausgabe, _fehler = prozess.communicate(anfrage)
        return prozess.returncode, ausgabe
    ergebnis = {}

    def lesen():
        try:
            ergebnis["aus"] = prozess.communicate(anfrage)[0]
        except Exception as fehler:  # noqa: BLE001 – im Hauptfaden zurückgeben
            ergebnis["fehler"] = fehler

    faden = threading.Thread(target=lesen, name="cam-kernel", daemon=True)
    faden.start()
    from . import nebenrechner as nr

    while faden.is_alive():
        faden.join(FENSTER_TAKT)
        nr.ereignisse_ohne_eingaben()
    if "fehler" in ergebnis:
        raise OSError(str(ergebnis["fehler"]))
    return prozess.returncode, ergebnis.get("aus", b"")


def _mitschreiben(rechnung, groesse, dauer, anfrage=None):
    """Mit CAMADDON_KERN_MITSCHRIFT=<Datei>: je Aufruf eine Zeile – Rechnung, Bytes der Anfrage,
    Sekunden. Zum Messen, wo der Kern seine Zeit verbringt. Mit CAMADDON_KERN_ANFRAGEN=<Ordner>
    dazu jede Anfrage, die länger als 0,5 s brauchte, als Datei – zum Nachspielen allein
    (`cam-kernel < datei`)."""
    pfad = os.environ.get("CAMADDON_KERN_MITSCHRIFT")
    if pfad:
        with contextlib.suppress(OSError), open(pfad, "a", encoding="utf-8") as datei:
            datei.write(f"{os.getpid()} {rechnung} {groesse} {dauer:.4f}\n")
    ordner = os.environ.get("CAMADDON_KERN_ANFRAGEN")
    if ordner and anfrage is not None and dauer > 0.5:
        name = f"anfrage_{rechnung}_{os.getpid()}_{time.monotonic_ns()}_{dauer:.2f}s.bin"
        with contextlib.suppress(OSError), open(os.path.join(ordner, name), "wb") as datei:
            datei.write(anfrage)


def _puffer(obj):
    """Die Bytes von `obj` (bytes oder numpy-Feld) als flache Ansicht – ohne Kopie, solange das
    Feld zusammenhängend im Speicher liegt (sonst legt ascontiguousarray eine an)."""
    if isinstance(obj, (bytes, bytearray, memoryview)):
        return memoryview(obj).cast("B")
    return memoryview(np.ascontiguousarray(obj)).cast("B")


# Die Zahlen einer Antwort beginnen nach 28 Bytes Kopf. Der Dauerläufer liest sie deshalb in
# einen Puffer mit so vielen Bytes Vorlauf, dass sie auf einer 8-Byte-Grenze liegen – dann ist
# das Feld ohne Kopie brauchbar (_zahlen).
_KOPF = 28
_VORLAUF = -_KOPF % 8


def _zahlen(antwort, a, b):
    """Das Feld (a, b) der Zahlen einer Antwort. Ohne Kopie, wenn es im Puffer ausgerichtet
    und beschreibbar liegt (Antworten des Dauerläufers, _VORLAUF); sonst als Kopie: Ein
    Feld, das schief im Speicher liegt (gemessen: ohne Vorlauf immer 4 Bytes neben der
    8-Byte-Grenze), rechnet in numpy langsamer und geht in manchen C-Funktionen gar nicht."""
    feld = np.frombuffer(antwort, dtype="<f8", count=a * b, offset=_KOPF).reshape(a, b)
    return feld if feld.flags.aligned and feld.flags.writeable else feld.copy()


def _rufen(rechnung, schalter, kopf, felder, form_a, form_b, faeden=0):
    """Eine Anfrage an den Kern: die Nummer der Rechnung, ihre Schalter, ihr Kopf (schon
    gepackt) und ihre Felder (numpy, in der Reihenfolge des Protokolls – kernel/src/wire.rs).
    Zurück kommt das Feld der Antwort in der Form (form_a, form_b) – form_a None: so viele Zeilen,
    wie der Kern sagt – oder None, wenn der Kern
    fehlt, scheitert oder etwas anderes antwortet. Jede neue Rechnung des Kerns braucht hier nur
    eine kleine Funktion, die ihre Daten packt und _rufen aufruft."""
    programm = pfad()
    if programm is None:
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", rechnung, int(faeden), schalter, 0),
        kopf,
        *felder,
    )
    beginn = time.monotonic()
    antwort = None
    mit_dump = bool(os.environ.get("CAMADDON_KERN_ANFRAGEN"))
    # Eine vorgegebene Fadenzahl gilt nur in einem eigenen Lauf: Der Kern legt seine Fäden beim
    # ersten Aufruf fest und behält sie – im Dauerläufer bliebe die Vorgabe wirkungslos oder, käme
    # sie zuerst, für die ganze Sitzung stehen (gemessen: „Rechnen prüfen“ sah mit einem Faden und
    # mit allen dieselbe Zeit).
    dauer = None if mit_dump or faeden else _dauerlaeufer()
    if dauer is not None:
        antwort = dauer.rufen_teile(teile)
    if antwort is None:
        if programm in _abgemeldet:  # der Dauerläufer ließ sich eben nicht starten
            return None
        anfrage = b"".join(_puffer(t).tobytes() for t in teile)
        try:
            rueckgabe, antwort = _ausfuehren(programm, anfrage)
        except OSError as fehler:
            _abmelden(programm, fehler)
            return None
        _mitschreiben(rechnung, len(anfrage), time.monotonic() - beginn, anfrage)
        if rueckgabe != 0:
            # Eine Antwort – auch eine Fehlermeldung – kommt mit Rückgabe 0 (kernel/src/main.rs).
            _abmelden(programm, f"exit {rueckgabe}")
            return None
    else:
        gesamt = sum(len(_puffer(t)) for t in teile)
        _mitschreiben(rechnung, gesamt, time.monotonic() - beginn)
    if len(antwort) < 12 or antwort[:8] != _MAGIC_HER:
        return None
    zustand = struct.unpack_from("<I", antwort, 8)[0]
    if zustand not in (0, 2):
        return None
    a, b = struct.unpack_from("<2Q", antwort, 12)
    if form_a is None:  # die Zahl der Zeilen bestimmt der Kern (Schnitte)
        form_a = a
    ende = 28 + 8 * a * b
    if (a, b) != (int(form_a), int(form_b)) or len(antwort) < ende:
        return None
    if zustand == 0:
        return _zahlen(antwort, a, b) if len(antwort) == ende else None
    feld = _zahlen(antwort, a, b)
    # Zustand 2: dahinter Bytes (die Voxelstange nach dem Abtrag) – (Feld, Bytes).
    if len(antwort) < ende + 8:
        return None
    (laenge,) = struct.unpack_from("<Q", antwort, ende)
    if len(antwort) != ende + 8 + laenge:
        return None
    return feld, antwort[ende + 8 :]


def huellflaeche(netz, form, v_werte, u0, schritt, anzahl, laengs_x=True, faeden=0):
    """Die Hüllfläche je Zeile wie hoehenfeld.zeilen_stueck: z[k, j] – so tief darf die Spitze des
    Fräsers an der Stelle u0 + k · schritt auf der Zeile v_werte[j]; -inf, wo er nichts trifft.
    None, wenn der Kern fehlt oder scheitert (dann rechnet der Aufrufer selbst)."""
    profil = _profil(form)
    if profil is None:
        return None
    punkte = np.ascontiguousarray(netz.punkte, dtype="<f8")
    dreiecke = np.ascontiguousarray(netz.dreiecke, dtype="<u4")
    zeilen = np.ascontiguousarray(v_werte, dtype="<f8")
    kopf = struct.pack(
        "<5Q2d",
        len(punkte), len(dreiecke), len(zeilen), int(anzahl), len(profil) // 8,
        float(u0), float(schritt),
    )  # fmt: skip
    return _rufen(
        _OP_HUELLFLAECHE, 1 if laengs_x else 0, kopf, (punkte, dreiecke, zeilen, profil),
        anzahl, len(zeilen), faeden,
    )  # fmt: skip


def _abtrag_daten(x, y, schritt, hoehen, von, nach, fraeser, teilschritt):
    """(Kopf, Felder) einer Abtrag-Anfrage (Rechnung 2 und 8) – None, wenn sie nicht geht."""
    if hasattr(fraeser, "stuecke"):
        profil = _profil(fraeser, huelle=False)
        if profil is None:
            return None
    else:
        radius = float(fraeser)
        if radius <= 0:
            return None
        profil = np.asarray([0.0, 0.0, radius, 0.0, 0.0, 0.0, 0.0, 0.0], dtype="<f8")
    x = np.ascontiguousarray(x, dtype="<f8")
    y = np.ascontiguousarray(y, dtype="<f8")
    feld = np.ascontiguousarray(hoehen, dtype="<f8")
    wege = np.ascontiguousarray(
        np.concatenate(
            [np.asarray(von, float).reshape(-1, 3), np.asarray(nach, float).reshape(-1, 3)], axis=1
        ),
        dtype="<f8",
    )
    if feld.shape != (len(x), len(y)) or not np.isfinite(wege).all():
        return None
    kopf = struct.pack(
        "<4Q2d", len(x), len(y), len(wege), len(profil) // 8, float(schritt), float(teilschritt)
    )
    return kopf, (x, y, feld, wege, profil)


def abtragen_gemessen(x, y, schritt, hoehen, von, nach, gemessen, fraeser, teilschritt):
    """Wie abtragen(), aber Stück für Stück der Reihe nach und je Stück mit `gemessen` die Summe
    der gesenkten Höhen, am Rand des Felds halb gewichtet (raeumen_bahn._last_volumen; mal der
    Zellenfläche das Volumen). (neues Feld, Summen – NaN für nicht gemessene) oder None."""
    daten = _abtrag_daten(x, y, schritt, hoehen, von, nach, fraeser, teilschritt)
    if daten is None:
        return None
    kopf, felder = daten
    nx, ny = felder[2].shape
    n = len(felder[3])
    merker = np.ascontiguousarray(np.asarray(gemessen, dtype=bool).reshape(-1), dtype=np.uint8)
    if len(merker) != n:
        return None
    ergebnis = _rufen(_OP_ABTRAG_GEMESSEN, 0, kopf, (*felder, merker), nx * ny + n, 1)
    if ergebnis is None:
        return None
    werte = ergebnis[:, 0]
    return werte[: nx * ny].reshape(nx, ny), werte[nx * ny :]


def kennt_abtrag_gruppen():
    """Kennt der Kern Rechnung 35 (abtragen_gruppen)? Ein älteres beiliegendes Programm nicht –
    wer für die Frage viel aufbauen muss (pruefstand.messen), fragt das vorher."""
    programm = pfad()
    return programm is not None and _OP_ABTRAG_GRUPPEN in _rechnungen(programm)


def abtragen_gruppen(x, y, schritt, hoehen, von, nach, beginnt, fraeser, teilschritt, zaehlt_ab):
    """Wie abtragen(), aber Stück für Stück der Reihe nach und in Gruppen gemessen (Rechnung 35,
    kernel/src/stock.rs, `cut_probed`): `beginnt` je Stück – wahr, wo eine neue Gruppe anfängt
    (das erste Stück beginnt immer eine). Je Gruppe (Summe der gesenkten Höhen über alle Zellen,
    die höchste Höhe davor und die tiefste danach über die Zellen, die um mehr als `zaehlt_ab`
    sanken – beide NaN, wenn keine) – das, was pruefstand.messen je Satz aus dem Ausschnitt des
    Quaders liest. Die Höhen sind dieselben wie bei abtragen(); die Summe läuft in anderer
    Reihenfolge als numpys `sum()` und stimmt deshalb nur bis auf die Rundung der Summe überein
    (relativ ~1e-13). (neues Feld, Werte (Gruppen, 3)) oder None ohne Kern, mit einem Kern, der
    die Rechnung nicht kennt, ohne Stücke oder mit einem leeren Feld (dann rechnet Python)."""
    if not kennt_abtrag_gruppen():
        return None
    daten = _abtrag_daten(x, y, schritt, hoehen, von, nach, fraeser, teilschritt)
    if daten is None or not zaehlt_ab >= 0.0:
        return None
    kopf, felder = daten
    nx, ny = felder[2].shape
    n = len(felder[3])
    anfang = np.ascontiguousarray(np.asarray(beginnt, dtype=bool).reshape(-1), dtype=np.uint8)
    if len(anfang) != n or not n or not nx * ny:
        return None  # nichts zu fahren – und ein Feld ohne Bytes ließe sich nicht verschicken
    gruppen = 1 + int(np.count_nonzero(anfang[1:]))
    ergebnis = _rufen(
        _OP_ABTRAG_GRUPPEN, 0, kopf, (*felder, struct.pack("<d", float(zaehlt_ab)), anfang),
        nx * ny + 3 * gruppen, 1,
    )  # fmt: skip
    if ergebnis is None:
        return None
    werte = ergebnis[:, 0]
    return werte[: nx * ny].reshape(nx, ny), werte[nx * ny :].reshape(gruppen, 3)


def abtragen(x, y, schritt, hoehen, von, nach, fraeser, teilschritt, faeden=0):
    """Der Abtrag im Höhenfeld wie restmaterial.Quader.fahre_stuecke: Die Spitze fährt die Stücke
    `von` → `nach` (je (n, 3)) in Teilschritten von höchstens `teilschritt` ab und drückt die
    Stirn des Fräsers ins Feld `hoehen` (len(x), len(y)). `fraeser`: seine Form
    (fraeserform.Form) oder der Radius eines Schaftfräsers. Gibt das neue Feld zurück – None, wenn
    der Kern fehlt oder scheitert."""
    daten = _abtrag_daten(x, y, schritt, hoehen, von, nach, fraeser, teilschritt)
    if daten is None:
        return None
    kopf, felder = daten
    return _rufen(_OP_ABTRAG, 0, kopf, felder, len(felder[0]), len(felder[1]), faeden)


def netzhoehen(netz, x, y, innen=False, faeden=0):
    """Die Oberseite des Netzes im Raster wie hoehenfeld.hoehen: z[i, j] über (x[i], y[j]) – das
    höchste Dreieck, unter dem die Zellenmitte liegt; -inf, wo keins liegt. `innen`: Eine Mitte
    genau auf einer Kante zählt zu keinem Dreieck. x und y müssen aufsteigen. None, wenn der Kern
    fehlt oder scheitert."""
    punkte = np.ascontiguousarray(netz.punkte, dtype="<f8")
    dreiecke = np.ascontiguousarray(netz.dreiecke, dtype="<u4")
    x = np.ascontiguousarray(x, dtype="<f8")
    y = np.ascontiguousarray(y, dtype="<f8")
    kopf = struct.pack("<4Q", len(punkte), len(dreiecke), len(x), len(y))
    return _rufen(
        _OP_NETZHOEHEN, 1 if innen else 0, kopf, (punkte, dreiecke, x, y), len(x), len(y), faeden
    )


def huellflaeche_stellungen(punkte_auv, dreiecke, form, phi, q, a, faeden=0, schluessel=None):
    """Die Hüllfläche für freie Stellungen rund um die Rundachse wie
    vierachs_huelle.je_stellung_stueck: je Stellung k kommt der Fräser aus der Richtung phi[k]
    (rad), seine Achse um q[k] quer versetzt, an der Stelle a[k] längs – zurück die Höhe der
    Spitze längs seiner Achse, -inf, wo er nichts trifft. `punkte_auv`: die Punkte des Netzes im
    Rahmen der Stange (längs, quer u, quer v). None, wenn der Kern fehlt oder scheitert.
    `schluessel`: der Fingerabdruck dieses Netzes (netz_schluessel), wenn der Aufrufer ihn schon
    hat – wer dasselbe Netz oft fragt, rechnet ihn so nur einmal (ringgrenze.Nachrechner)."""
    profil = _profil(form)
    if profil is None:
        return None
    punkte = np.ascontiguousarray(punkte_auv, dtype="<f8")
    dreiecke = np.ascontiguousarray(dreiecke, dtype="<u4")
    stellungen = np.ascontiguousarray(
        np.column_stack([np.asarray(phi, float), np.asarray(q, float), np.asarray(a, float)]),
        dtype="<f8",
    )
    if not np.isfinite(stellungen).all():
        return None
    im_dauerlaeufer = _stellungen_im_dauerlaeufer(punkte, dreiecke, profil, stellungen, schluessel)
    if im_dauerlaeufer is not None:
        return im_dauerlaeufer
    kopf = struct.pack("<4Q", len(punkte), len(dreiecke), len(stellungen), len(profil) // 8)
    ergebnis = _rufen(
        _OP_STELLUNGEN, 0, kopf, (punkte, dreiecke, stellungen, profil), len(stellungen), 1, faeden
    )
    return None if ergebnis is None else ergebnis[:, 0]


def kapsel_abstaende(ecken, von, nach, radien, flach, reichweite, stop=-np.inf, faeden=0):
    """Je Strecke (von, nach: (k, 3)) der Abstand eines Körpers um sie zum Netz (Dreiecke
    `ecken`, (m, 3, 3)): einer Kapsel mit `radien`, mit `flach` eines Zylinders zwischen den
    Enden – wie netzabstand.Netz.kapseln ohne die Toleranz und ohne zylinder_schranke (die hebt
    nur positive Abstände an Stirnkanten). Negativ: so tief ragt das Netz in den Körper.
    Höchstens reichweite − Radius. `stop`: darunter darf eine Strecke aufhören zu suchen (ja/nein-
    Fragen). None, wenn der Kern fehlt oder scheitert."""
    ecken = np.asarray(ecken, dtype=float).reshape(-1, 3, 3)
    punkte = np.ascontiguousarray(ecken.reshape(-1, 3), dtype="<f8")
    dreiecke = np.ascontiguousarray(np.arange(len(punkte)).reshape(-1, 3), dtype="<u4")
    von = np.asarray(von, dtype=float).reshape(-1, 3)
    nach = np.asarray(nach, dtype=float).reshape(-1, 3)
    strecken = np.ascontiguousarray(
        np.column_stack(
            [von, nach, np.broadcast_to(np.asarray(radien, float), len(von)),
             np.broadcast_to(np.asarray(flach, bool), len(von)).astype(float)]
        ),
        dtype="<f8",
    )  # fmt: skip
    if not np.isfinite(strecken).all() or not reichweite > 0:
        return None
    kopf = struct.pack(
        "<3Q2d", len(punkte), len(dreiecke), len(strecken), float(reichweite), float(stop)
    )
    ergebnis = _rufen(_OP_KAPSELN, 0, kopf, (punkte, dreiecke, strecken), len(strecken), 1, faeden)
    return None if ergebnis is None else ergebnis[:, 0]


def kapsel_deckung(dreiecke, von, nach, zelle, reichweite, gedeckt, anheben, tiefe, faeden=0):
    """Je Flächenzelle (Dreiecke (m, 3, 3)), ob die Kapseln von → nach (Kugelmitten, (k, 3)) sie
    nicht decken – wie simultan_abtrag.deckung_stueck, mit demselben Gitter der Kandidaten
    (Zellen `zelle` in XY, jede Kapsel um `reichweite` aufgeweitet): Die drei um `anheben`
    gehobenen Ecken müssen in einer Kapsel vom Radius `gedeckt` liegen; liegt jede Ecke in
    irgendeiner, wird die Zelle bis `tiefe`-mal geviertelt. Zurück ein Feld bool (m,), True =
    nicht gedeckt; None, wenn der Kern fehlt oder scheitert."""
    zellen = np.ascontiguousarray(np.asarray(dreiecke, dtype=float).reshape(-1, 9), dtype="<f8")
    strecken = np.ascontiguousarray(
        np.column_stack(
            [np.asarray(von, float).reshape(-1, 3), np.asarray(nach, float).reshape(-1, 3)]
        ),
        dtype="<f8",
    )
    if not len(zellen):
        return np.zeros(0, dtype=bool)
    kopf = struct.pack(
        "<2Q4dQ", len(zellen), len(strecken), float(zelle), float(reichweite), float(gedeckt),
        float(anheben), int(tiefe),
    )  # fmt: skip
    ergebnis = _rufen(_OP_DECKUNG, 0, kopf, (zellen, strecken), len(zellen), 1, faeden)
    return None if ergebnis is None else ergebnis[:, 0] > 0.5


def strecken_abtragen(x, y, hoehen, z_von, schritt, ecken, radius, kugel, faeden=0):
    """Die Bahn `ecken` ((n, 3), Spitze) der Reihe nach durch das Höhenfeld (x, y, hoehen
    (len(x), len(y))) – genau wie simultan_abtrag._abtragen je Strecke: der tiefste Punkt der
    ganzen Strecke geschlossen gerechnet (Kugel oder ebene Stirn eines senkrechten Fräsers vom
    `radius`), nie unter z_von. Zurück (Höhen danach, Volumen je Strecke (n − 1)); None, wenn
    der Kern fehlt oder scheitert."""
    x = np.ascontiguousarray(x, dtype="<f8")
    y = np.ascontiguousarray(y, dtype="<f8")
    hoehen = np.ascontiguousarray(hoehen, dtype="<f8")
    ecken = np.ascontiguousarray(ecken, dtype="<f8").reshape(-1, 3)
    if hoehen.shape != (len(x), len(y)) or not np.isfinite(ecken).all() or not radius > 0:
        return None
    kopf = struct.pack(
        "<3Q3d", len(x), len(y), len(ecken), float(z_von), float(schritt), float(radius)
    )
    werte = _rufen(
        _OP_STRECKEN_ABTRAG, 1 if kugel else 0, kopf, (x, y, hoehen, ecken), None, 1, faeden
    )
    if werte is None or len(werte) != hoehen.size + max(len(ecken) - 1, 0):
        return None
    werte = werte[:, 0]
    return werte[: hoehen.size].reshape(hoehen.shape), werte[hoehen.size :]


def schnitte(punkte, dreiecke, ebenen, faeden=0):
    """Die Schnitte des Netzes (punkte (n, 3), dreiecke (m, 3)) mit Ebenen: `ebenen` je (Ursprung,
    Normale, Achse u, Achse v) als (k, 12). Zurück (s, 5): je Strecke die Nummer der Ebene und
    (u0, v0, u1, v1) in ihren Koordinaten – unverkettet; ein Eckpunkt genau auf der Ebene zählt
    als darüber. None, wenn der Kern fehlt oder scheitert."""
    punkte = np.ascontiguousarray(punkte, dtype="<f8")
    dreiecke = np.ascontiguousarray(dreiecke, dtype="<u4")
    ebenen = np.ascontiguousarray(ebenen, dtype="<f8").reshape(-1, 12)
    if not np.isfinite(ebenen).all():
        return None
    kopf = struct.pack("<3Q", len(punkte), len(dreiecke), len(ebenen))
    # Die Zahl der Strecken steht erst in der Antwort: _rufen mit form_a = None liest sie dort.
    return _rufen(_OP_SCHNITT, 0, kopf, (punkte, dreiecke, ebenen), None, 5, faeden)


def voxelstange(radius, a_von, h, material, saetze, r_fraeser, kugel):
    """Die Sätze (n, 4: a, x, q, ψ in Grad) der Reihe nach auf der Voxelstange wie
    voxelstange.Voxelstange._fahre_selbst: (Voxel je Satz, Stange danach) – `material` (na, ny,
    ny) bool. None, wenn der Kern fehlt oder scheitert."""
    material = np.ascontiguousarray(material, dtype=np.uint8)
    na, ny, ny2 = material.shape
    saetze = np.ascontiguousarray(saetze, dtype="<f8").reshape(-1, 4)
    if ny != ny2 or not np.isfinite(saetze).all():
        return None
    kopf = struct.pack(
        "<3Q4d", na, ny, len(saetze), float(radius), float(a_von), float(h), float(r_fraeser)
    )
    antwort = _rufen(_OP_VOXELSTANGE, 1 if kugel else 0, kopf, (material, saetze), len(saetze), 1)
    if antwort is None or not isinstance(antwort, tuple):
        return None
    zahlen, stange = antwort
    if len(stange) != na * ny * ny:
        return None
    return (
        np.rint(zahlen[:, 0]).astype(np.int64),
        np.frombuffer(stange, dtype=np.uint8).reshape(na, ny, ny).astype(bool),
    )


# --- Der Kern als Dauerläufer (cam-kernel --serve) -----------------------------------------------


class _Dauerlaeufer:
    """Ein Kern-Prozess, der offen bleibt (`cam-kernel --serve`): Anfragen mit Längenangabe über
    dieselbe Leitung, Zustand dazwischen (ein abgelegtes Höhenfeld). Für viele kleine Fragen
    hintereinander, wo ein neuer Prozess je Frage mehr kostet als die Frage selbst (Freiwege: ein
    Satz in Python 0,2–2,5 ms, ein neuer Kern-Prozess mit dem Feld hin und zurück 3,3 ms). Je
    Python-Prozess einer; geht etwas schief, ist er weg, und die Aufrufer rechnen wie bisher."""

    def __init__(self, programm):
        import threading

        self.programm = programm
        self._geantwortet = False  # hat er je geantwortet? Sonst ist er nie richtig gestartet
        self._sperre = threading.Lock()
        _leitung_darf_enden()
        self._prozess = subprocess.Popen(  # noqa: S603 – das eigene, mitgelieferte Programm
            [programm, "--serve"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def lebt(self):
        return self._prozess.poll() is None

    def rufen(self, anfrage):
        """Die Antwort (Bytes) auf `anfrage`, oder None – dann ist der Dauerläufer beendet."""
        return self.rufen_teile((anfrage,))

    def rufen_teile(self, teile):
        """Die Antwort auf eine Anfrage aus mehreren Teilen (Bytes, numpy-Felder), oder None –
        dann ist der Dauerläufer beendet. Die Teile gehen einzeln in die Leitung, ohne vorher zu
        einem Stück zusammenkopiert zu werden. Im Fenster wartet ein Hilfsfaden auf die Antwort,
        und das Fenster zeichnet derweil neu (wie _ausfuehren)."""
        if not _im_fenster():
            return self._rufen_teile(teile)
        import threading

        from . import nebenrechner as nr

        ergebnis = {}
        faden = threading.Thread(
            target=lambda: ergebnis.setdefault("a", self._rufen_teile(teile)),
            name="cam-kernel-dauer",
            daemon=True,
        )
        faden.start()
        while faden.is_alive():
            faden.join(FENSTER_TAKT)
            nr.ereignisse_ohne_eingaben()
        return ergebnis.get("a")

    def _rufen_teile(self, teile):
        ansichten = [_puffer(t) for t in teile]
        gesamt = sum(len(a) for a in ansichten)
        with self._sperre:
            try:
                self._prozess.stdin.write(struct.pack("<Q", gesamt))
                for ansicht in ansichten:
                    if len(ansicht):
                        self._prozess.stdin.write(ansicht)
                self._prozess.stdin.flush()
                laenge = self._lesen(8)
                if laenge is None:
                    raise OSError("Ende")
                antwort = self._lesen(struct.unpack("<Q", laenge)[0], _VORLAUF)
                if antwort is None:
                    raise OSError("Ende")
                self._geantwortet = True
                return antwort
            except (OSError, ValueError, struct.error, MemoryError) as fehler:
                self.beenden()
                if not self._geantwortet:
                    # Vor der ersten Antwort am Ende: Das Programm läuft hier nicht.
                    ende = self._prozess.poll()
                    # Eine Panik in einer Rechnung (Rust: 101) oder ein vom System beendeter
                    # Prozess (Speicher: negatives Signal) heißt nicht, dass das Programm hier
                    # nicht läuft – der nächste Aufruf startet ein neues, diese Rechnung fällt
                    # auf den Weg ohne Kern zurück.
                    if ende is None or not (ende == 101 or ende < 0):
                        _abmelden(self.programm, fehler if ende is None else f"exit {ende}")
                return None

    def _lesen(self, anzahl, vorlauf=0):
        """`anzahl` Bytes aus der Leitung, gleich an ihren Platz gelesen (readinto) – als Ansicht
        in einen Puffer mit `vorlauf` Bytes davor (_VORLAUF); None, wenn die Leitung endet."""
        ansicht = memoryview(bytearray(vorlauf + anzahl))[vorlauf:]
        gelesen = 0
        while gelesen < anzahl:
            n = self._prozess.stdout.readinto(ansicht[gelesen:])
            if not n:
                return None
            gelesen += n
        return ansicht

    def beenden(self):
        with contextlib.suppress(Exception):
            self._prozess.kill()


_dauer = None


def _dauer_beenden():
    """Beendet den Dauerläufer dieses Prozesses (am Ende von Python, und wenn der Kern
    abgeschaltet wird)."""
    global _dauer
    if _dauer is not None:
        _dauer.beenden()
        _dauer = None


atexit.register(_dauer_beenden)


def _dauerlaeufer():
    """Der Dauerläufer dieses Prozesses, gestartet beim ersten Gebrauch – None ohne Kern.

    Die Abschaltung (Parameter EINSTELLUNG, CAMADDON_KERN=aus) gilt bei jedem Aufruf, auch für
    einen, der schon läuft: Er wird beendet. Vorher antwortete ein laufender Dauerläufer
    weiter, nachdem der Kern abgeschaltet war. Nennt CAMADDON_KERN inzwischen ein anderes
    Programm, startet dieses."""
    global _dauer
    programm = pfad()
    if programm is None or not an():
        _dauer_beenden()
        return None
    if _dauer is not None and _dauer.lebt() and _dauer.programm == programm:
        return _dauer
    _dauer_beenden()
    try:
        _dauer = _Dauerlaeufer(programm)
    except OSError as fehler:
        _dauer = None
        _abmelden(programm, fehler)
    _netze_abgelegt.clear()  # ein neuer Dauerläufer hat noch kein Netz
    _kapselnetze_abgelegt.clear()
    _flaechen_abgelegt.clear()
    return _dauer


_rechnungen_gemerkt = {}  # Programm → die Nummern der Rechnungen, die es kennt


def _rechnungen(programm):
    """Die Nummern der Rechnungen, die dieses Programm kennt (`cam-kernel --operations`) – je
    Programm einmal gefragt. Leer, wenn es nicht antwortet."""
    kennt = _rechnungen_gemerkt.get(programm)
    if kennt is None:
        try:
            lauf = subprocess.run(  # noqa: S603 – das eigene, mitgelieferte Programm
                [programm, "--operations"],
                capture_output=True,
                timeout=10,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if lauf.returncode != 0:
                raise OSError(f"exit {lauf.returncode}")
            ausgabe = lauf.stdout
            kennt = frozenset(
                int(zeile.split()[0])
                for zeile in ausgabe.decode("ascii", "replace").splitlines()
                if zeile.split() and zeile.split()[0].isdigit()
            )
        except (OSError, subprocess.SubprocessError, ValueError) as fehler:
            kennt = frozenset()
            _abmelden(programm, fehler)
        _rechnungen_gemerkt[programm] = kennt
    return kennt


def _dauer_fuer(rechnung):
    """Der Dauerläufer für eine der neueren Rechnungen (ab 18) – None auch dann, wenn das
    Programm sie nicht kennt (ein älterer beiliegender Kern): Dann wird gar nicht erst
    gefragt und kein Dauerläufer dafür gestartet, der Aufrufer rechnet sofort in Python."""
    programm = pfad()
    if programm is not None and rechnung not in _rechnungen(programm):
        return None
    return _dauerlaeufer()


def _antwort_feld(antwort):
    """Das Zahlenfeld einer Antwort (Zustand 0) oder None (Fehler, kaputt)."""
    if antwort is None or len(antwort) < 28 or antwort[:8] != _MAGIC_HER:
        return None
    if struct.unpack_from("<I", antwort, 8)[0] != 0:
        return None
    a, b = struct.unpack_from("<2Q", antwort, 12)
    if len(antwort) != _KOPF + 8 * a * b:
        return None
    return _zahlen(antwort, a, b)


def feld_ablegen(x, y, schritt, hoehen):
    """Legt das Höhenfeld im Dauerläufer ab; gibt den Schlüssel zurück (für feld_abtragen) oder
    None ohne Kern. Das Feld im Kern ist danach eine Kopie: Wer `hoehen` anders ändert als über
    feld_abtragen, muss es neu ablegen."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    x = np.ascontiguousarray(x, dtype="<f8")
    y = np.ascontiguousarray(y, dtype="<f8")
    feld = np.ascontiguousarray(hoehen, dtype="<f8")
    if feld.shape != (len(x), len(y)):
        return None
    schluessel = (id(hoehen) ^ time.monotonic_ns()) & 0xFFFFFFFFFFFF
    werte = _antwort_feld(
        dauer.rufen_teile(
            (
                _MAGIC_HIN,
                struct.pack("<4I", _OP_FELD_ABLEGEN, 0, 0, 0),
                struct.pack("<3Qd", schluessel, len(x), len(y), float(schritt)),
                x,
                y,
                feld,
            )
        )
    )
    return schluessel if werte is not None else None


def feld_abtragen(schluessel, von, nach, fraeser, teilschritt):
    """Trägt am abgelegten Feld ab wie abtragen(): (i0, i1, j0, j1, Höhen im Fenster) – das
    Fenster, das sich geändert haben kann; None, wenn es nicht ging (dann ist das Feld im Kern
    nicht mehr verlässlich: neu ablegen oder in Python weiterrechnen)."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    if hasattr(fraeser, "stuecke"):
        profil = _profil(fraeser, huelle=False)
        if profil is None:
            return None
    else:
        radius = float(fraeser)
        if radius <= 0:
            return None
        profil = np.asarray([0.0, 0.0, radius, 0.0, 0.0, 0.0, 0.0, 0.0], dtype="<f8")
    wege = np.ascontiguousarray(
        np.concatenate(
            [np.asarray(von, float).reshape(-1, 3), np.asarray(nach, float).reshape(-1, 3)], axis=1
        ),
        dtype="<f8",
    )
    if not np.isfinite(wege).all():
        return None
    werte = _antwort_feld(
        dauer.rufen_teile(
            (
                _MAGIC_HIN,
                struct.pack("<4I", _OP_FELD_ABTRAGEN, 0, 0, 0),
                struct.pack("<3Qd", schluessel, len(wege), len(profil) // 8, float(teilschritt)),
                wege,
                profil,
            )
        )
    )
    if werte is None:
        return None
    werte = werte[:, 0]
    i0, i1, j0, j1 = (int(v) for v in werte[:4])
    hoehen = werte[4:]
    if len(hoehen) != (i1 - i0) * (j1 - j0):
        return None
    return i0, i1, j0, j1, hoehen.reshape(i1 - i0, j1 - j0)


def kennt_freie_wege():
    """Kennt der Kern Rechnung 40 (freie_wege)? Ein älterer beiliegender nicht."""
    return bereit() and _OP_FREIE_WEGE in _rechnungen(pfad())


def freie_wege(schluessel, teil, sehnen, enden, fraeser, teilschritt, gleich, rand):
    """Welche Sehnen einer Bahn laufen im Freien? Satz für Satz gegen das Material, das die Sätze
    davor ließen, am abgelegten Feld `schluessel` (feld_ablegen) – danach trägt der Satz ab, wie
    feld_abtragen(). `teil`: der Schlüssel des Fertigteils im selben Raster oder None. `sehnen`
    (n, 9): von (x, y, z), nach (x, y, z), die beiden Höhen, gegen die gefragt wird, und wie weit
    es um die Sehne frei sein muss (negativ: nicht gefragt). `enden`: je Satz, wie viele Sehnen
    es mit ihm sind. `gleich`, `rand`: freiwege.GLEICH, RAND.

    (Sätze erledigt, frei je Sehne dieser Sätze, i0, i1, j0, j1, Höhen im Fenster) – weniger Sätze,
    wenn die Antwort beim nächsten an der letzten Stelle von numpys hypot hängt (den beurteilt
    der Aufrufer selbst); None, wenn es nicht ging (dann ist das Feld im Kern nicht verlässlich)."""
    dauer = _dauer_fuer(_OP_FREIE_WEGE)
    if dauer is None:
        return None
    if hasattr(fraeser, "stuecke"):
        profil = _profil(fraeser, huelle=False)
        if profil is None:
            return None
    else:
        profil = np.asarray([0.0, 0.0, float(fraeser), 0.0, 0.0, 0.0, 0.0, 0.0], dtype="<f8")
    sehnen = np.ascontiguousarray(sehnen, dtype="<f8").reshape(-1, 9)
    enden = np.ascontiguousarray(enden, dtype="<u8")
    werte = _antwort_feld(
        dauer.rufen_teile(
            (
                _MAGIC_HIN,
                struct.pack("<4I", _OP_FREIE_WEGE, 0, 0, 0),
                struct.pack(
                    "<5Q3d",
                    schluessel, teil or 0, len(sehnen), len(enden), len(profil) // 8,
                    float(gleich), float(rand), float(teilschritt),
                ),  # fmt: skip
                sehnen,
                enden,
                profil,
            )
        )
    )
    if werte is None or len(werte) < 5:
        return None
    werte = werte[:, 0]
    saetze, i0, i1, j0, j1 = (int(v) for v in werte[:5])
    n = int(enden[saetze - 1]) if saetze else 0
    hoehen = werte[5 + n :]
    if len(hoehen) != (i1 - i0) * (j1 - j0):
        return None
    return saetze, werte[5 : 5 + n] > 0.5, i0, i1, j0, j1, hoehen.reshape(i1 - i0, j1 - j0)


# Netze, die der Dauerläufer dieses Prozesses schon hat (Schlüssel), der zuletzt gebrauchte hinten.
_netze_abgelegt = []


def _netz_schluessel(punkte, dreiecke):
    """Ein Schlüssel aus dem Inhalt des Netzes (8 Bytes blake2b) – derselbe für dasselbe Netz,
    gleich welches Python-Objekt es trägt."""
    import hashlib

    h = hashlib.blake2b(digest_size=8)
    h.update(_puffer(punkte))
    h.update(_puffer(dreiecke))
    return int.from_bytes(h.digest(), "little") & 0xFFFFFFFFFFFFFF


def netz_fuer_stellungen(punkte_auv, dreiecke):
    """(Punkte, Dreiecke, Fingerabdruck) eines Netzes so, wie huellflaeche_stellungen sie braucht
    – für Aufrufer, die dasselbe Netz oft fragen: Sie geben die drei Stücke unverändert wieder
    hinein (`schluessel`), und je Frage entfällt das Umpacken und der Fingerabdruck über alle
    Punkte. Die Felder danach nicht mehr ändern."""
    punkte = np.ascontiguousarray(punkte_auv, dtype="<f8")
    dreiecke = np.ascontiguousarray(dreiecke, dtype="<u4")
    return punkte, dreiecke, _netz_schluessel(punkte, dreiecke)


def _stellungen_im_dauerlaeufer(punkte, dreiecke, profil, stellungen, schluessel=None):
    """Rechnung 4 am Netz im Dauerläufer (Rechnung 11 und 12): Das Netz geht nur beim ersten Mal
    hin, danach nur die Stellungen. None, wenn es nicht ging."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    if schluessel is None:
        schluessel = _netz_schluessel(punkte, dreiecke)
    frage_teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STELLUNGEN_ABGELEGT, 0, 0, 0),
        struct.pack("<3Q", schluessel, len(stellungen), len(profil) // 8),
        stellungen,
        profil,
    )
    for _versuch in range(2):
        if schluessel not in _netze_abgelegt:
            ablegen_teile = (
                _MAGIC_HIN,
                struct.pack("<4I", _OP_NETZ_ABLEGEN, 0, 0, 0),
                struct.pack("<3Q", schluessel, len(punkte), len(dreiecke)),
                punkte,
                dreiecke,
            )
            if _antwort_feld(dauer.rufen_teile(ablegen_teile)) is None:
                return None
            _netze_abgelegt.append(schluessel)
            del _netze_abgelegt[:-2]  # der Kern behält höchstens zwei (MESHES_KEPT)
        werte = _antwort_feld(dauer.rufen_teile(frage_teile))
        if werte is not None and werte.shape == (len(stellungen), 1):
            return werte[:, 0]
        # „unknown mesh“: der Kern hat es nicht mehr (oder ist neu) – noch einmal ablegen.
        if schluessel in _netze_abgelegt:
            _netze_abgelegt.remove(schluessel)
        dauer = _dauerlaeufer()
        if dauer is None:
            return None
    return None


_kapselnetze_abgelegt = []


def kapsel_abstaende_abgelegt(schluessel, ecken, von, nach, radien, flach, reichweite):
    """Wie kapsel_abstaende(), aber am Netz im Dauerläufer (Rechnung 13 und 14): Das Netz
    (`ecken`, (m, 3, 3)) geht nur beim ersten Mal unter `schluessel` hin, danach je Abfrage nur die
    Kapseln – für die Kollisionsprüfung, die je Stellung wenige Kapseln fragt. None, wenn es nicht
    ging."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    von = np.asarray(von, dtype=float).reshape(-1, 3)
    nach = np.asarray(nach, dtype=float).reshape(-1, 3)
    strecken = np.ascontiguousarray(
        np.column_stack(
            [von, nach, np.broadcast_to(np.asarray(radien, float), len(von)),
             np.broadcast_to(np.asarray(flach, bool), len(von)).astype(float)]
        ),
        dtype="<f8",
    )  # fmt: skip
    return _kapseln_fragen(dauer, schluessel, ecken, strecken, reichweite)


def kapsel_strecken_abgelegt(schluessel, ecken, strecken, reichweite, stop=-np.inf, scharf=False):
    """Wie kapsel_abstaende_abgelegt(), aber mit den Kapseln schon so, wie sie zum Kern gehen:
    `strecken` (k, 8) Fließkomma, zusammenhängend – je Kapsel (von, nach, Radius, flach als 0/1).
    Für die Kollisionsprüfung, die je Stelle dieselben wenigen Kapseln an neuer Lage fragt: Das
    Zusammensetzen je Ruf war dort so teuer wie die Antwort des Kerns (2026-12-19). Dieselben
    Bytes zum Kern, dieselbe Antwort. `stop`: wie in kapsel_abstaende(). `scharf`: flache Zylinder
    neben dem Netz mit ihrem wahren Abstand statt einer Schranke (Rechnung 41; ein älterer Kern
    gibt die Schranke)."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    rechnung = _OP_KAPSELN_ABGELEGT
    if scharf and _OP_ZYLINDER_ABGELEGT in _rechnungen(dauer.programm):
        rechnung = _OP_ZYLINDER_ABGELEGT
    return _kapseln_fragen(dauer, schluessel, ecken, strecken, reichweite, stop, rechnung)


def _kapseln_fragen(
    dauer, schluessel, ecken, strecken, reichweite, stop=-np.inf, rechnung=_OP_KAPSELN_ABGELEGT
):
    """Rechnung 14 oder 41 (und 13, wenn das Netz noch nicht liegt) für fertige `strecken` (k, 8)."""
    if not np.isfinite(strecken).all() or not reichweite > 0:
        return None
    frage_teile = (
        _MAGIC_HIN,
        struct.pack("<4I", rechnung, 0, 0, 0),
        struct.pack("<2Q2d", schluessel, len(strecken), float(reichweite), float(stop)),
        strecken,
    )
    for _versuch in range(2):
        if schluessel not in _kapselnetze_abgelegt:
            punkte = np.ascontiguousarray(np.asarray(ecken, float).reshape(-1, 3), dtype="<f8")
            dreiecke = np.ascontiguousarray(np.arange(len(punkte)).reshape(-1, 3), dtype="<u4")
            ablegen_teile = (
                _MAGIC_HIN,
                struct.pack("<4I", _OP_KAPSELNETZ_ABLEGEN, 0, 0, 0),
                struct.pack("<3Q", schluessel, len(punkte), len(dreiecke)),
                punkte,
                dreiecke,
            )
            if _antwort_feld(dauer.rufen_teile(ablegen_teile)) is None:
                return None
            _kapselnetze_abgelegt.append(schluessel)
            del _kapselnetze_abgelegt[:-2]  # der Kern behält höchstens zwei (MESHES_KEPT)
        werte = _antwort_feld(dauer.rufen_teile(frage_teile))
        if werte is not None and werte.shape == (len(strecken), 1):
            return werte[:, 0]
        if schluessel in _kapselnetze_abgelegt:
            _kapselnetze_abgelegt.remove(schluessel)
        dauer = _dauerlaeufer()
        if dauer is None:
            return None
    return None


_flaechen_abgelegt = []  # Schlüssel, die der Dauerläufer gerade hat
_flaechen_teile = {}  # Schlüssel -> die Anfrage zum Ablegen (zum Wiederholen, höchstens zwei)

FUSS_SICHER, FUSS_UNENTSCHIEDEN, FUSS_ZU_WEIT, FUSS_KANTE = 0, 1, 2, 3


def flaechen_ablegen(nurbs_liste, punkte, dreiecke, flaeche_je_dreieck, toleranz, kurven=None):
    """Merkt die Flächen eines Teils (`flaechen_nurbs.flaechen(form)`: je Fläche Nurbs oder None)
    samt seinem Netz für fusspunkte() vor (Rechnung 29) und gibt den Schlüssel zurück – None
    ohne Kern, ohne eine einzige lesbare Fläche oder bei einem kaputten Netz. `toleranz`: so weit
    (mm) weicht das Netz höchstens von den Flächen ab; lieber zu groß als zu klein angeben.
    Hingeschickt wird erst bei der ersten Frage, und wieder, wenn der Kern das Teil nicht mehr
    hat. `kurven` (`flaechen_nurbs.kanten(form)`): die Kanten des Teils – mit ihnen (Rechnung
    31, wenn der Kern sie kennt) beantwortet er auch Punkte, deren nächster Punkt auf einer Kante
    oder dicht am Rand einer Fläche liegt (FUSS_KANTE)."""
    if _dauer_fuer(_OP_FUSSPUNKTE) is None:
        return None
    punkte = np.ascontiguousarray(np.asarray(punkte, float).reshape(-1, 3), dtype="<f8")
    dreiecke = np.ascontiguousarray(np.asarray(dreiecke).reshape(-1, 3), dtype="<u4")
    nummern = np.asarray(flaeche_je_dreieck, dtype=np.int64).reshape(-1)
    if (
        len(nummern) != len(dreiecke)
        or not len(dreiecke)
        or not np.isfinite(punkte).all()
        or not toleranz > 0
    ):
        return None
    # Nur die lesbaren Flächen reisen; die Dreiecke der anderen zeigen auf „keine“.
    neue_nummer = np.full(len(nurbs_liste) + 1, 0xFFFFFFFF, dtype=np.int64)
    formen, zahlen = [], []
    for i, n in enumerate(nurbs_liste):
        if n is None:
            continue
        neue_nummer[i] = len(formen)
        formen.append((n.grad_u, n.grad_v, n.pole.shape[0], n.pole.shape[1]))
        zahlen.extend(
            (
                np.asarray(n.bereich, float),
                np.asarray(n.knoten_u, float),
                np.asarray(n.knoten_v, float),
                np.asarray(n.pole, float).reshape(-1),
                np.asarray(n.gewichte, float).reshape(-1),
            )
        )
    if not formen:
        return None
    nummern = np.where((nummern >= 0) & (nummern < len(nurbs_liste)), nummern, len(nurbs_liste))
    flaeche = np.ascontiguousarray(neue_nummer[nummern], dtype="<u4")
    formen = np.ascontiguousarray(formen, dtype="<u8")
    zahlen = np.ascontiguousarray(np.concatenate(zahlen), dtype="<f8")
    mit_kanten = bool(kurven) and _dauer_fuer(_OP_FLAECHEN_KANTEN_ABLEGEN) is not None
    if mit_kanten:
        kurvenformen = np.ascontiguousarray([(k.grad, len(k.pole)) for k in kurven], dtype="<u8")
        kurvenzahlen = np.ascontiguousarray(
            np.concatenate(
                [
                    np.concatenate(
                        (
                            np.asarray(k.bereich, float),
                            np.asarray(k.knoten, float),
                            np.asarray(k.pole, float).reshape(-1),
                            np.asarray(k.gewichte, float),
                        )
                    )
                    for k in kurven
                ]
            ),
            dtype="<f8",
        )
    else:
        kurvenformen = np.zeros((0, 2), dtype="<u8")
        kurvenzahlen = np.zeros(0, dtype="<f8")
    import hashlib

    h = hashlib.blake2b(digest_size=8)
    for teil in (
        formen, zahlen, kurvenformen, kurvenzahlen, punkte, dreiecke, flaeche,
        struct.pack("<d", float(toleranz)),
    ):  # fmt: skip
        if len(teil):  # ohne Kanten sind die Kurvenfelder leer – dann derselbe Schlüssel wie früher
            h.update(_puffer(teil))
    schluessel = int.from_bytes(h.digest(), "little") & 0xFFFFFFFFFFFFFF
    _flaechen_teile.pop(schluessel, None)
    if mit_kanten:
        kopf = (
            struct.pack("<4I", _OP_FLAECHEN_KANTEN_ABLEGEN, 0, 0, 0),
            struct.pack(
                "<7Qd", schluessel, len(formen), len(punkte), len(dreiecke), len(zahlen),
                len(kurvenformen), len(kurvenzahlen), float(toleranz),
            ),
            formen,
            zahlen,
            kurvenformen,
            kurvenzahlen,
        )  # fmt: skip
    else:
        kopf = (
            struct.pack("<4I", _OP_FLAECHEN_ABLEGEN, 0, 0, 0),
            struct.pack(
                "<5Qd", schluessel, len(formen), len(punkte), len(dreiecke), len(zahlen),
                float(toleranz),
            ),
            formen,
            zahlen,
        )  # fmt: skip
    _flaechen_teile[schluessel] = (_MAGIC_HIN, *kopf, punkte, dreiecke, flaeche)
    while len(_flaechen_teile) > 2:  # der Kern behält höchstens zwei (SURFACE_SETS_KEPT)
        del _flaechen_teile[next(iter(_flaechen_teile))]
    return schluessel


def fusspunkte(schluessel, punkte, reichweite=np.inf):
    """Je Punkt der nächste Punkt des Teils auf seinen genauen Flächen (Rechnung 30), am Teil
    aus flaechen_ablegen(): Feld (k, 11) – Zustand (FUSS_SICHER, FUSS_UNENTSCHIEDEN,
    FUSS_ZU_WEIT, FUSS_KANTE), Abstand, Fußpunkt (3), Fläche (Nummer unter den lesbaren), u, v,
    Normale (3). „Sicher“ und „Kante“ sind genau (bei „Kante“ liegt der Fußpunkt auf einer Kante:
    keine Fläche, keine Normale); „unentschieden“ fragt der Aufrufer bei OpenCascade nach, „zu
    weit“ heißt weiter weg als `reichweite`. None, wenn es nicht ging – dann rechnet der Aufrufer
    alles wie bisher."""
    teile = _flaechen_teile.get(schluessel)
    dauer = _dauer_fuer(_OP_FUSSPUNKTE)
    if teile is None or dauer is None:
        return None
    punkte = np.ascontiguousarray(np.asarray(punkte, float).reshape(-1, 3), dtype="<f8")
    if not np.isfinite(punkte).all() or not reichweite >= 0:
        return None
    if not len(punkte):
        return np.zeros((0, 11))
    frage_teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_FUSSPUNKTE, 0, 0, 0),
        struct.pack("<2Qd", schluessel, len(punkte), float(reichweite)),
        punkte,
    )
    return _am_abgelegten_teil(schluessel, teile, frage_teile, _OP_FUSSPUNKTE, (len(punkte), 11))


def _am_abgelegten_teil(schluessel, teile, frage_teile, rechnung, gestalt):
    """Stellt `frage_teile` am abgelegten Teil `schluessel` und gibt das Antwortfeld zurück, wenn
    es die `gestalt` hat. Hat der Kern das Teil nicht (mehr), wird es mit `teile` abgelegt und
    einmal neu gefragt. None, wenn es nicht ging."""
    dauer = _dauer_fuer(rechnung)
    for _versuch in range(2):
        if dauer is None:
            return None
        if schluessel not in _flaechen_abgelegt:
            if _antwort_feld(dauer.rufen_teile(teile)) is None:
                return None
            _flaechen_abgelegt.append(schluessel)
            del _flaechen_abgelegt[:-2]
        werte = _antwort_feld(dauer.rufen_teile(frage_teile))
        if werte is not None and werte.shape == gestalt:
            return werte
        # „unknown surfaces“: der Kern hat sie nicht mehr (oder ist neu) – noch einmal ablegen.
        if schluessel in _flaechen_abgelegt:
            _flaechen_abgelegt.remove(schluessel)
        dauer = _dauer_fuer(rechnung)
    return None


STRECKE_SICHER, STRECKE_UNENTSCHIEDEN, STRECKE_ZU_WEIT, STRECKE_IM_TEIL = 0, 1, 2, 4


def streckenabstaende(schluessel, strecken, reichweite=np.inf):
    """Je Strecke (a, b) ihr kleinster Abstand zum Teil auf seinen genauen Flächen und Kanten
    (Rechnung 32), am Teil aus flaechen_ablegen(): Feld (k, 6) – Zustand, Abstand, Stelle t auf
    der Strecke (0 … 1), Fußpunkt (3). Genau sind STRECKE_SICHER und STRECKE_IM_TEIL (die Strecke
    liegt im Vollkörper: Abstand 0, wie OpenCascades `distToShape`); STRECKE_UNENTSCHIEDEN fragt
    der Aufrufer bei OpenCascade nach, STRECKE_ZU_WEIT heißt weiter weg als `reichweite`. None,
    wenn es nicht ging (kein Kern, einer ohne Rechnung 32) – dann rechnet der Aufrufer wie
    bisher."""
    teile = _flaechen_teile.get(schluessel)
    if teile is None or _dauer_fuer(_OP_STRECKENABSTAND) is None:
        return None
    strecken = np.ascontiguousarray(np.asarray(strecken, float).reshape(-1, 6), dtype="<f8")
    if not np.isfinite(strecken).all() or not reichweite >= 0:
        return None
    if not len(strecken):
        return np.zeros((0, 6))
    frage_teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STRECKENABSTAND, 0, 0, 0),
        struct.pack("<2Qd", schluessel, len(strecken), float(reichweite)),
        strecken,
    )
    return _am_abgelegten_teil(
        schluessel, teile, frage_teile, _OP_STRECKENABSTAND, (len(strecken), 6)
    )


def hoehenlinien(feld, xs, ys, niveau, sperre=None):
    """Die Höhenlinien des Felds (nx, ny) auf dem Niveau – wie raeumen_bahn._hoehenlinien, Punkt
    für Punkt und in derselben Reihenfolge (Rechnung 17, kernel/src/contour.rs): [(punkte (m, 2),
    geschlossen)]. Über den Dauerläufer – das Räumen fragt oft und auch an kleinen Feldern, ein
    Programmstart je Frage kostete mehr als die Frage. None, wenn es nicht ging."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    feld = np.ascontiguousarray(feld, dtype="<f8")
    xs = np.ascontiguousarray(xs, dtype="<f8")
    ys = np.ascontiguousarray(ys, dtype="<f8")
    if feld.shape != (len(xs), len(ys)):
        return None
    teile = [
        _MAGIC_HIN,
        struct.pack("<4I", _OP_HOEHENLINIEN, 0, 0 if sperre is None else 1, 0),
        struct.pack("<2Qd", len(xs), len(ys), float(niveau)),
        xs,
        ys,
        feld,
    ]
    if sperre is not None:
        teile.append(np.ascontiguousarray(sperre, dtype=np.uint8))
    werte = _antwort_feld(dauer.rufen_teile(teile))
    if werte is None:
        return None
    werte = werte[:, 0]
    linien, k = [], 1
    try:
        for _ in range(int(werte[0])):
            n, geschlossen = int(werte[k]), bool(werte[k + 1])
            punkte = werte[k + 2 : k + 2 + 2 * n].reshape(n, 2).copy()
            linien.append((punkte, geschlossen))
            k += 2 + 2 * n
    except (IndexError, ValueError):
        return None
    return linien if k == len(werte) else None


def harmonisch(werte, unbekannt, genau=1e-6, hoechstens=0, faeden=0):
    """Harmonisches Feld Δu = 0 auf `unbekannt`, feste Randwerte sonst – rot-schwarz-SOR im
    Rechenkern (Rechnung 18, kernel/src/harmonic.rs), parallel auf allen Kernen ohne Sperren.
    `werte` (nx, ny) trägt Startwerte auf `unbekannt` und feste Werte außerhalb. None, wenn es
    nicht ging."""
    dauer = _dauer_fuer(_OP_HARMONISCH)
    if dauer is None:
        return None
    werte = np.ascontiguousarray(werte, dtype="<f8")
    unbekannt = np.ascontiguousarray(unbekannt, dtype=np.uint8)
    if werte.ndim != 2 or unbekannt.shape != werte.shape:
        return None
    if not np.isfinite(werte).all():
        return None
    nx, ny = werte.shape
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_HARMONISCH, int(faeden), 0, 0),
        struct.pack("<3Qd", nx, ny, int(hoechstens or 0), float(genau)),
        werte,
        unbekannt,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (nx, ny):
        return None
    return ergebnis


def abstandsfeld(z, maske, sx, sy, runden=0):
    """3D-Oberflächen-Abstandsfeld auf einem Raster (16 Richtungen, Rechnung 19,
    kernel/src/distance.rs): kürzester Weg längs z(x, y) von außerhalb `maske` (dort 0) zu jeder
    Zelle in `maske`. Über den Dauerläufer. None, wenn es nicht ging."""
    dauer = _dauer_fuer(_OP_ABSTANDSFELD)
    if dauer is None:
        return None
    z = np.ascontiguousarray(z, dtype="<f8")
    maske = np.ascontiguousarray(maske, dtype=np.uint8)
    if z.ndim != 2 or maske.shape != z.shape or not (sx > 0 and sy > 0):
        return None
    nx, ny = z.shape
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_ABSTANDSFELD, 0, 0, 0),
        struct.pack("<3Q2d", nx, ny, int(runden or 0), float(sx), float(sy)),
        z,
        maske,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (nx, ny):
        return None
    return ergebnis


def geodaetisch(start, frei, schritt, umlaeufe=0):
    """2D-geodätisches Abstandsfeld (achteckig) auf einem Raster mit Hindernissen (Rechnung 20,
    kernel/src/geodesic.rs): kürzester Weg von `start` (+inf: kein Start) durch `frei`. Über den
    Dauerläufer. None, wenn es nicht ging."""
    dauer = _dauer_fuer(_OP_GEODAETISCH)
    if dauer is None:
        return None
    start = np.ascontiguousarray(start, dtype="<f8")
    frei = np.ascontiguousarray(frei, dtype=np.uint8)
    if start.ndim != 2 or frei.shape != start.shape or not (schritt > 0):
        return None
    nx, ny = start.shape
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_GEODAETISCH, 0, 0, 0),
        struct.pack("<3Qd", nx, ny, int(umlaeufe or 0), float(schritt)),
        start,
        frei,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (nx, ny):
        return None
    return ergebnis


def abtragen_schraeg(
    x, y, hoehen, z_von, teilschritt, radius, laenge, kugel, p0, p1, a0, a1, faeden=0
):
    """Schräger Werkzeugabtrag im Quader-Höhenfeld (Rechnung 21, kernel/src/tilted_stock.rs):
    trägt alle schrägen Bewegungen `(p0, a0) -> (p1, a1)` mit Zylinder oder Kugel auf allen Kernen
    ab. Über den Dauerläufer. None, wenn es nicht ging."""
    dauer = _dauer_fuer(_OP_ABTRAG_SCHRAEG)
    if dauer is None:
        return None
    x = np.ascontiguousarray(x, dtype="<f8")
    y = np.ascontiguousarray(y, dtype="<f8")
    hoehen = np.ascontiguousarray(hoehen, dtype="<f8")
    p0 = np.ascontiguousarray(p0, dtype="<f8").reshape(-1, 3)
    p1 = np.ascontiguousarray(p1, dtype="<f8").reshape(-1, 3)
    a0 = np.ascontiguousarray(a0, dtype="<f8").reshape(-1, 3)
    a1 = np.ascontiguousarray(a1, dtype="<f8").reshape(-1, 3)
    nx, ny = len(x), len(y)
    n_wege = len(p0)
    if (
        hoehen.shape != (nx, ny)
        or len(p1) != n_wege
        or len(a0) != n_wege
        or len(a1) != n_wege
        or not (teilschritt > 0)
        or not (radius > 0)
        or not (laenge >= 0)
    ):
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_ABTRAG_SCHRAEG, int(faeden or 0), 1 if kugel else 0, 0),
        struct.pack(
            "<3Q4d",
            nx,
            ny,
            n_wege,
            float(z_von),
            float(teilschritt),
            float(radius),
            float(laenge),
        ),
        x,
        y,
        hoehen,
        p0,
        p1,
        a0,
        a1,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (nx, ny):
        return None
    return ergebnis


def boegen_fassen(punkte, toleranz):
    """Geraden- und XY-Kreisbogen-Fassung einer 3D-Punktkette (Rechnung 22, kernel/src/arcfit.rs):
    wie `bogenfit.zusammenfassen`, gibt `[(Index, None | (mx, my, uhrzeiger))]` zurück oder None."""
    dauer = _dauer_fuer(_OP_BOGENFIT)
    if dauer is None:
        return None
    p = np.ascontiguousarray(punkte, dtype="<f8")
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2 or not (toleranz > 0):
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_BOGENFIT, 0, 0, 0),
        struct.pack("<Qd", len(p), float(toleranz)),
        p,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.ndim != 2 or ergebnis.shape[1] != 4:
        return None
    return [
        (int(z[0]), None if z[1] == 0.0 else (float(z[2]), float(z[3]), z[1] < 0.0))
        for z in ergebnis.tolist()
    ]


def _antwort_feld_und_bytes(antwort):
    """(Zahlenfeld (a, b), Bytes dahinter als Ansicht) einer Antwort (Zustand 2) oder None."""
    if antwort is None or len(antwort) < _KOPF + 8 or antwort[:8] != _MAGIC_HER:
        return None
    if struct.unpack_from("<I", antwort, 8)[0] != 2:
        return None
    a, b = struct.unpack_from("<2Q", antwort, 12)
    ende = _KOPF + 8 * a * b
    if len(antwort) < ende + 8:
        return None
    n_bytes = struct.unpack_from("<Q", antwort, ende)[0]
    if len(antwort) != ende + 8 + n_bytes:
        return None
    return _zahlen(antwort, a, b), memoryview(antwort)[ende + 8 :]


def netz_aus_hoehen(x, y, hoehen, unten, gleich=1e-6, kerne=0):
    """Geschlossenes Dreiecksnetz aus einem 2D-Höhenfeld (Rechnung 23, kernel/src/height_mesh.rs):
    wie `fertigteil.netz_aus_hoehen` nach `ohne_ueber_eck`, gibt `(punkte (n, 3), dreiecke (m, 3))`
    zurück oder None ohne Kern."""
    dauer = _dauer_fuer(_OP_HOEHEN_NETZ)
    if dauer is None:
        return None
    xv = np.ascontiguousarray(x, dtype="<f8")
    yv = np.ascontiguousarray(y, dtype="<f8")
    hv = np.ascontiguousarray(hoehen, dtype="<f8")
    if xv.ndim != 1 or yv.ndim != 1 or hv.shape != (len(xv), len(yv)):
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_HOEHEN_NETZ, int(kerne), 0, 0),
        struct.pack("<2Q2d", len(xv), len(yv), float(unten), float(gleich)),
        xv,
        yv,
        hv,
    )
    antwort = _antwort_feld_und_bytes(dauer.rufen_teile(teile))
    if antwort is None:
        return None
    punkte, daten = antwort
    if punkte.ndim != 2 or punkte.shape[1] != 3 or len(daten) % 24 != 0:
        return None
    # Die Dreiecke als eigenes Feld (eine Kopie): Die Ansicht hielte sonst die ganze Antwort fest.
    dreiecke = np.frombuffer(daten, dtype="<i8").reshape(-1, 3).astype(np.int64)
    if len(dreiecke) and (dreiecke.min() < 0 or dreiecke.max() >= len(punkte)):
        return None
    return punkte, dreiecke


def stange_abtragen(a, radien, stangenradius, von, nach, fraeser, teilschritt, kerne=0):
    """4-Achs-Abtrag an der runden Stange (Rechnung 24, kernel/src/bar_stock.rs): wie
    `restmaterial.Stange.fahre_stuecke`. `von` und `nach` je (n, 4) mit (a, r, phi_grad, q).
    Gibt die neuen Radien (len(a), nphi) zurück oder None ohne Kern."""
    dauer = _dauer_fuer(_OP_STANGE_ABTRAG)
    if dauer is None:
        return None
    if hasattr(fraeser, "stuecke"):
        profil = _profil(fraeser, huelle=False)
        if profil is None:
            return None
        konvex = bool(getattr(fraeser, "konvex", True))
    else:
        radius = float(fraeser)
        if radius <= 0:
            return None
        profil = np.asarray([0.0, 0.0, radius, 0.0, 0.0, 0.0, 0.0, 0.0], dtype="<f8")
        konvex = True
    av = np.ascontiguousarray(a, dtype="<f8")
    rv = np.ascontiguousarray(radien, dtype="<f8")
    if av.ndim != 1 or rv.ndim != 2 or rv.shape[0] != len(av):
        return None
    wege = np.ascontiguousarray(
        np.concatenate(
            [np.asarray(von, float).reshape(-1, 4), np.asarray(nach, float).reshape(-1, 4)], axis=1
        ),
        dtype="<f8",
    )
    if not len(wege) or not np.isfinite(wege).all() or not np.isfinite(av).all():
        return None
    na, nphi = rv.shape
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STANGE_ABTRAG, int(kerne), 1 if konvex else 0, 0),
        struct.pack(
            "<4Q2d", na, nphi, len(wege), len(profil) // 8, float(stangenradius), float(teilschritt)
        ),
        av,
        rv,
        wege,
        profil,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (na, nphi):
        return None
    return ergebnis


def summe_gleicht_aus():
    """Addiert Pythons `sum()` Kommazahlen mit Ausgleich (Neumaier, seit Python 3.12) oder schlicht
    von links? Am Ergebnis gefragt, nicht an der Versionsnummer – für Rechnung 25, die Pythons
    Summe Bit für Bit nachrechnet."""
    return sum([1e100, 1.0, -1e100]) == 1.0


def lastfenster(
    laengen, volumen, saetze, fenster, mindestens, winzig, dauernd, kurz, lang, faeden=0
):
    """Die Last einer Bahn im gleitenden Fenster (Rechnung 25, kernel/src/load_window.rs): wie
    `raeumen_bahn._last_auswerten`, Bit für Bit. `laengen`, `volumen` je Stück (NaN: das Stück
    zählt nicht); `saetze` (m, 5): je Satz erstes Stück, Ende, Tiefe der Lage (NaN: der Satz
    zählt nicht und leert das Fenster), ae, Vorschubanteil – aufsteigend, ohne Überschneidung;
    `fenster` mm lang, ausgewertet ab `mindestens`; `winzig`: so kurze Stücke haben keine eigene
    Last; über `dauernd` wächst die Strecke „zu viel“; über `kurz` oder nach mehr als `lang` mm
    zählt eine Stelle. Gibt (größte Last, längste Strecke, je Stück wahr = Stelle, je Satz seine
    größte Last in einem solchen Fenster oder NaN) zurück oder None ohne Kern."""
    dauer = _dauer_fuer(_OP_LASTFENSTER)
    if dauer is None:
        return None
    wege = np.ascontiguousarray(laengen, dtype="<f8")
    mengen = np.ascontiguousarray(volumen, dtype="<f8")
    zeilen = np.ascontiguousarray(saetze, dtype="<f8").reshape(-1, 5)
    if wege.ndim != 1 or mengen.shape != wege.shape:
        return None
    n, m = len(wege), len(zeilen)
    if not n or not m:
        return None  # nichts zu rechnen: Das ist in Python sofort fertig
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_LASTFENSTER, int(faeden), 1 if summe_gleicht_aus() else 0, 0),
        struct.pack(
            "<2Q6d", n, m, float(fenster), float(mindestens), float(winzig), float(dauernd),
            float(kurz), float(lang),
        ),  # fmt: skip
        wege,
        mengen,
        zeilen,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (2 + n + m, 1):
        return None
    werte = ergebnis[:, 0]
    return float(werte[0]), float(werte[1]), werte[2 : 2 + n] != 0.0, werte[2 + n :]


def stempel_zaehlen(maske, stempel, i, j):
    """Je Stelle, wie viele gesetzte Zellen der `maske` (nx, ny, bool) unter den gesetzten Zellen
    des `stempel` (s, s, bool, s ungerade) liegen, wenn seine Mitte auf der Zelle (i[k], j[k])
    steht (Rechnung 26, kernel/src/stencil.rs) – wie die Schleife in
    `raeumen_bahn._Feld.ungeschnitten`: Was vom Stempel über den Rand der Maske ragt, zählt
    nichts. Ganze Zahlen, also ohne jede Rundung gleich. Immer über den Dauerläufer und ohne
    vorgegebene Fadenzahl (die gälte dort für die ganze Sitzung, siehe _rufen). Gibt die Zahlen
    (len(i),) zurück oder None ohne Kern."""
    dauer = _dauer_fuer(_OP_STEMPEL_ZAEHLEN)
    if dauer is None:
        return None
    maske = np.ascontiguousarray(maske, dtype=np.uint8)
    stempel = np.ascontiguousarray(stempel, dtype=np.uint8)
    zellen = np.empty((len(i), 2), dtype="<f8")
    zellen[:, 0] = i
    zellen[:, 1] = j
    if maske.ndim != 2 or stempel.ndim != 2 or stempel.shape[0] != stempel.shape[1]:
        return None
    if not len(zellen):
        return np.zeros(0)
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STEMPEL_ZAEHLEN, 0, 0, 0),
        struct.pack("<4Q", maske.shape[0], maske.shape[1], stempel.shape[0], len(zellen)),
        zellen,
        maske,
        stempel,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (len(zellen), 1):
        return None
    return ergebnis[:, 0]


def stempel_setzen(maske, stempel, i, j):
    """Die `maske` (nx, ny, bool) mit dem `stempel` (s, s, bool, s ungerade) an jeder Stelle
    (i[k], j[k]) – seine Mitte auf dieser Zelle – gesetzt: jede Zelle unter einer gesetzten Zelle
    des Stempels ist danach wahr (Rechnung 34, kernel/src/stencil.rs, `set`) – wie die Schleife in
    `raeumen_bahn._Feld.merke`: Was vom Stempel über den Rand der Maske ragt, setzt nichts. Nur
    Wahrheitswerte, keine Rechnung: Zelle für Zelle gleich. Gibt die neue Maske (nx, ny, bool)
    zurück – die übergebene bleibt, wie sie ist – oder None ohne Kern und bei einem Stempel ohne
    Zellen. Ohne Stellen oder mit einer Maske ohne Zellen: die Maske, wie sie kam."""
    dauer = _dauer_fuer(_OP_STEMPEL_SETZEN)
    if dauer is None:
        return None
    maske = np.ascontiguousarray(maske, dtype=np.uint8)
    stempel = np.ascontiguousarray(stempel, dtype=np.uint8)
    if maske.ndim != 2 or stempel.ndim != 2 or stempel.shape[0] != stempel.shape[1]:
        return None
    if not stempel.size:
        return None  # 0 × 0 ist keine ungerade Seite
    if not len(i) or not maske.size:
        return maske != 0  # nichts zu setzen – und ein Feld ohne Bytes ließe sich nicht verschicken
    zellen = np.empty((len(i), 2), dtype="<f8")
    zellen[:, 0] = i
    zellen[:, 1] = j
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STEMPEL_SETZEN, 0, 0, 0),
        struct.pack("<4Q", maske.shape[0], maske.shape[1], stempel.shape[0], len(zellen)),
        zellen,
        maske,
        stempel,
    )
    ergebnis = _antwort_feld_und_bytes(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis[0].shape != (1, 1) or len(ergebnis[1]) != maske.size:
        return None
    return np.frombuffer(ergebnis[1], dtype=np.uint8).reshape(maske.shape) != 0


def linien_kleinstes(g, ys):
    """Je Knoten (i, j') das Kleinste über die Linien j von g[i, j] + (ys[j'] − ys[j])²
    (Rechnung 27, kernel/src/envelope.rs) – die zweite Hälfte eines Abstandsfelds, das nach
    Achsen getrennt gerechnet wird (ringgrenze._quer, raeumen_bahn._Feld.abstand_zu). `g`
    (n, m): je Knoten und Linie das Quadrat des Abstands längs der Linie, inf ohne Punkt. Bit
    für Bit dasselbe wie (g[:, None, :] + (ys[:, None] − ys[None, :])**2).min(axis=2): dieselben
    Summen, das Kleinste davon; der Kern lässt nur Linien aus, die nicht kleiner sein können.
    Immer über den Dauerläufer. None ohne Kern, mit einem Kern ohne diese Rechnung oder wenn er
    ablehnt (NaN in g)."""
    dauer = _dauer_fuer(_OP_LINIEN_KLEINSTES)
    if dauer is None:
        return None
    g = np.ascontiguousarray(g, dtype="<f8")
    ys = np.ascontiguousarray(ys, dtype="<f8")
    if g.ndim != 2 or ys.shape != (g.shape[1],) or not g.size:
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_LINIEN_KLEINSTES, 0, 0, 0),
        struct.pack("<2Q", g.shape[0], g.shape[1]),
        g,
        ys,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != g.shape:
        return None
    return ergebnis


def stangenrest(gestalt, radius, a_von, schritt_a, bogen, form, weg):
    """Was nach einer Bahn rund um die Stange noch steht: je Rasterstelle (Zeilen ab `a_von` alle
    `schritt_a`, `gestalt[1]` Spalten über die ganze Umdrehung) der kleinste Radius, bis zu dem
    die Stirn von `form` kam, sonst `radius` (Rechnung 36, kernel/src/bar_rest.rs) – wie
    `vierachs_schlichten._im_vorschub` und `_rest_stirn`. `weg` (n, 4): a, Radius der Spitze, φ
    (rad), q; eine Zeile, die mit nan beginnt, trennt (Eilgang). Kein Schritt der Rechnung ist
    länger als `schritt_a` oder `bogen` (mm am Umfang). None ohne Kern, mit einem älteren oder
    wenn er ablehnt (nicht endliche Zahlen, viel zu viel Arbeit)."""
    dauer = _dauer_fuer(_OP_STANGENREST)
    profil = None if dauer is None else _profil(form, huelle=False)
    if profil is None:
        return None
    weg = np.ascontiguousarray(weg, dtype="<f8")
    if weg.ndim != 2 or weg.shape[1] != 4 or not weg.size:
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STANGENREST, 0, 0, 0),
        struct.pack("<4Q", *gestalt, len(weg), len(profil) // 8),
        struct.pack("<4d", radius, a_von, schritt_a, bogen),
        weg,
        profil,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    return ergebnis if ergebnis is not None and ergebnis.shape == tuple(gestalt) else None


def tiefste(rest, schritt_a, schritt_phi, n_phi, form):
    """Je Stelle eines Rests rund um die Stange (Radien, Zeilen alle `schritt_a`, Spalten alle
    `schritt_phi` rad): so tief darf die Spitze von `form` dort höchstens, ohne in den Rest zu
    schneiden – `n_phi` Spalten nach jeder Seite angesehen (Rechnung 38,
    kernel/src/bar_rest.rs, `lowest`) – wie `vierachs_bahn.tiefste_stueck`. None ohne Kern, mit
    einem älteren oder wenn er ablehnt."""
    dauer = _dauer_fuer(_OP_STANGENREST_TIEFSTE)
    profil = None if dauer is None else _profil(form, huelle=False)
    if profil is None:
        return None
    rest = np.ascontiguousarray(rest, dtype="<f8")
    if rest.ndim != 2 or not rest.size:
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_STANGENREST_TIEFSTE, 0, 0, 0),
        struct.pack("<4Q", *rest.shape, int(n_phi), len(profil) // 8),
        struct.pack("<2d", schritt_a, schritt_phi),
        rest,
        profil,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    return ergebnis if ergebnis is not None and ergebnis.shape == rest.shape else None


def quer_kette(x, q, psi, normale, fest, hoechstens, radius, toleranz, innen, seitlich):
    """Die Punkte (aufsteigende Liste), die von einer Spirale mit der Querachse bleiben (Rechnung
    37, kernel/src/cross_chain.rs) – wie `vierachs_bahn.zusammen_quer_kette` über die ganze Bahn.
    Je Punkt: Radius der Spitze, Querachse, Drehachse (Grad), Richtung der Flächennormalen im
    Teil (rad). `fest`: Punkte, die bleiben, aufsteigend von 0 bis n − 1. Sinus und Kosinus
    kommen aus einer anderen Bibliothek als in numpy: Nur wo eine Abweichung ihre Grenze auf
    1e-15 mm trifft, kann ein anderer Punkt bleiben. None ohne Kern, mit einem älteren oder wenn
    er ablehnt (weniger als zwei Punkte, nicht endliche Zahlen)."""
    dauer = _dauer_fuer(_OP_QUER_KETTE)
    if dauer is None:
        return None
    reihen = [np.ascontiguousarray(r, dtype="<f8") for r in (x, q, psi, normale)]
    fest = np.ascontiguousarray(fest, dtype="<u8")
    if len(reihen[0]) < 2 or any(r.shape != reihen[0].shape for r in reihen) or hoechstens < 1:
        return None
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_QUER_KETTE, 0, 0, 0),
        struct.pack("<3Q", len(reihen[0]), len(fest), int(hoechstens)),
        struct.pack("<4d", radius, toleranz, innen, seitlich),
        *reihen,
        fest,
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    return None if ergebnis is None else ergebnis[:, 0].astype(np.int64).tolist()


def kennt_entbehrlich():
    """Kennt der Kern Rechnung 39 (entbehrliche Wegstücke)? Ein älteres Programm nicht."""
    return _dauer_fuer(_OP_ENTBEHRLICH) is not None


def entbehrlich(punkte, arten, netz, raster, zahlen):
    """The stretches of a ball path that other stretches make up for (operation 39,
    kernel/src/spare_passes.rs): (n, 6) – from: index of the point its move goes to, share of the
    move; to: the same; tip height of the link across; seconds saved. `punkte` (n, 3) the tip,
    `arten` 0 rapid, 1 feed, 2 plunge; `raster` (x0, y0, sx, sy, z) the finite envelope; `zahlen`
    the numbers after the grid as in wire.rs. None without a kernel that knows it."""
    dauer = _dauer_fuer(_OP_ENTBEHRLICH)
    if dauer is None:
        return None
    x0, y0, sx, sy, z = raster
    punkte = np.ascontiguousarray(punkte, dtype="<f8")
    ecken = np.ascontiguousarray(netz.punkte, dtype="<f8")
    dreiecke = np.ascontiguousarray(netz.dreiecke, dtype="<u4")
    teile = (
        _MAGIC_HIN,
        struct.pack("<4I", _OP_ENTBEHRLICH, 0, 0, 0),
        struct.pack("<5Q", len(punkte), len(ecken), len(dreiecke), *z.shape),
        struct.pack("<16d", x0, y0, sx, sy, *zahlen, 0.0),
        punkte,
        np.ascontiguousarray(arten, dtype=np.uint8),
        ecken,
        dreiecke,
        np.ascontiguousarray(z, dtype="<f8"),
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    return ergebnis if ergebnis is not None and ergebnis.shape[1] == 6 else None


FLAECHENPUNKTE_JE_FRAGE = 100_000  # je Stelle 48 Bytes Antwort: höchstens 5 MB auf einmal


def kennt_flaechenpunkte():
    """Kennt der Kern Rechnung 42 (flaechenpunkte)? Ein älterer beiliegender nicht."""
    return bereit() and _OP_FLAECHENPUNKTE in _rechnungen(pfad())


def flaechenpunkte(nurbs, u, v):
    """(n, 6): je Parameterpaar (u, v) der Punkt der Fläche `nurbs` (flaechen_nurbs.Nurbs) und ihre
    Normale S_u × S_v, Länge 1 (Rechnung 42, kernel/src/surface_points.rs) – nan, wo sie keine hat
    (an einem Pol). None, wenn es nicht ging."""
    dauer = _dauer_fuer(_OP_FLAECHENPUNKTE)
    if dauer is None:
        return None
    paare = np.ascontiguousarray(np.column_stack((u, v)), dtype="<f8")
    zahlen = np.concatenate(
        [np.asarray(nurbs.bereich, float), nurbs.knoten_u, nurbs.knoten_v]
        + [nurbs.pole.reshape(-1), nurbs.gewichte.reshape(-1)]
    ).astype("<f8")
    gestalt = struct.pack("<4Q", nurbs.grad_u, nurbs.grad_v, *nurbs.pole.shape[:2])
    ergebnis = np.empty((len(paare), 6))
    for ab in range(0, len(paare), FLAECHENPUNKTE_JE_FRAGE):
        stueck = paare[ab : ab + FLAECHENPUNKTE_JE_FRAGE]
        werte = _antwort_feld(
            dauer.rufen_teile(
                (
                    _MAGIC_HIN,
                    struct.pack("<4I", _OP_FLAECHENPUNKTE, 0, 0, 0),
                    struct.pack("<2Q", len(zahlen), len(stueck)),
                    gestalt,
                    zahlen,
                    stueck,
                )
            )
        )
        if werte is None or werte.shape != (len(stueck), 6):
            return None
        ergebnis[ab : ab + len(stueck)] = werte
    return ergebnis


# math.hypot liegt seit Python 3.10 höchstens eine Stelle (ulp) neben der wahren Länge; darauf baut
# Rechnung 28 in der Ebene. Davor (3.8, 3.9) ist das nicht zugesichert – dann rechnet Python.
_HYPOT_NAH = sys.version_info >= (3, 10)


def punkte_vereinfachen(punkte, toleranz, kurz, geschlossen=False):
    """Welche Punkte eines Linienzugs bleiben, wenn er auf `toleranz` vereinfacht wird
    (Douglas–Peucker; Rechnung 28, kernel/src/simplify.rs) – je Punkt wahr/falsch, genau die
    Punkte, die Python behält: `punkte` (n, 2) nach den Regeln von
    `raeumen_bahn._vereinfacht_selbst` und `schlichten3d_bahn._vereinfacht_selbst`, (n, 3) nach
    denen von `schlichten3d_bahn._vereinfacht3d_selbst`. `kurz`: Eine kürzere Sehne zählt als
    Punkt. `geschlossen`: in zwei Hälften (0 … n//2 und n//2 … n−1, 0).

    Im Raum rechnet der Kern Schritt für Schritt dasselbe wie numpy (nur + − × ÷ und Wurzel). In
    der Ebene nimmt Python die Sehnenlänge mit math.hypot, dessen letzte Stelle der Kern nicht
    kennt: Er antwortet nur, wenn die Entscheidung von ihr nicht abhängt, und sonst
    „unentschieden“ – dann gibt es hier None (unter einem Linienzug von hundert). None auch ohne
    Kern, mit einem Kern ohne diese Rechnung, für andere Zahlen als float64 und wenn er ablehnt
    (nicht endliche Zahlen)."""
    if (
        not isinstance(punkte, np.ndarray)
        or punkte.dtype != np.float64
        or punkte.ndim != 2
        or punkte.shape[1] not in (2, 3)
        or len(punkte) < 3
        or (punkte.shape[1] == 2 and not _HYPOT_NAH)
    ):
        return None
    dauer = _dauer_fuer(_OP_VEREINFACHEN)
    if dauer is None:
        return None
    n = len(punkte)
    teile = (
        struct.pack(
            "<8s4I3Q2d", _MAGIC_HIN, _OP_VEREINFACHEN, 0, 0, 0,
            n, punkte.shape[1], 1 if geschlossen else 0, float(toleranz), float(kurz),
        ),  # fmt: skip
        np.ascontiguousarray(punkte, dtype="<f8"),
    )
    ergebnis = _antwort_feld(dauer.rufen_teile(teile))
    if ergebnis is None or ergebnis.shape != (n + 1, 1) or ergebnis[0, 0] != 1.0:
        return None
    return ergebnis[1:, 0] != 0.0


def kennt_adaptiv():
    """Kennt der Kern Rechnung 33 (den Adaptiv-Kern)? Ein älteres beiliegendes Programm nicht."""
    return _dauer_fuer(_OP_ADAPTIV) is not None


def adaptiv(material, grenzen, durchmesser, schritt, genau, helix, halten=3.0):
    """Räumbahnen mit gleichbleibendem Eingriff (Rechnung 33, kernel/src/adaptive.rs) – FreeCADs
    Adaptiv-Kern (`area.Adaptive2d`), nach Rust übertragen: dieselbe Rechnung, aber dieselbe
    Eingabe gibt jedes Mal dieselbe Bahn, und getrennte Gebiete rechnen nebeneinander.

    `material`, `grenzen`: Vielecke, je eine Folge von (x, y) in mm – der Rand des Materials und
    das Gebiet, in dem die Schneide sein darf (Umrisse und Inseln). `durchmesser` des Fräsers,
    `schritt` als Anteil des Durchmessers (0 … 1], `genau` (0,01 … 1 mm), `helix`: Durchmesser
    der Bahn der Fräsermitte beim Eintauchen ins Volle (Ziel und Kleinstes zugleich), `halten`:
    Ein Verbindungsweg bleibt unten, solange er höchstens so viel Mal länger ist als der gerade.
    Gerechnet wird wie in `raeumen_bahn.adaptiv_kern`: innen räumen, mit Schlichtgang an den
    Wänden, nach außen über das Material hinaus erlaubt, ohne Aufmaß.

    Zurück kommen die Gebiete in der Form, die `raeumen_bahn.adaptiv_kern` aus dem Ergebnis von
    FreeCAD baut, vor dem Spiegeln (das macht der Aufrufer):
    `[(start (x, y), mitte (x, y), [(schneidet, durchs_freie, ecken (m, 2))])]` – `start`: wo die
    Fräsermitte beginnt, `mitte`: die Mitte der Helix; je Stück, ob es schneidet oder unten
    durchs Freie führt (beides falsch: abheben), und seine Ecken. Stücke ohne Ecken fehlen.

    None ohne Kern, mit einem Kern ohne diese Rechnung, wenn er ablehnt (Zahlen nicht endlich
    oder außerhalb seines Bereichs, mehr als 50 Millionen Schritte in einem Gebiet) oder etwas
    Unstimmiges antwortet – der Aufrufer nimmt dann FreeCADs Kern."""
    dauer = _dauer_fuer(_OP_ADAPTIV)
    if dauer is None:
        return None
    try:
        vielecke = [
            np.ascontiguousarray(np.asarray(v, dtype="<f8").reshape(-1, 2))
            for v in list(material) + list(grenzen)
        ]
        zahlen = [float(z) for z in (durchmesser, schritt, genau, helix, helix, 0.0, halten)]
        n_material = len(list(material))
    except (TypeError, ValueError):
        return None
    anzahlen = np.array([len(v) for v in vielecke], dtype="<u8")
    punkte = np.concatenate(vielecke) if vielecke else np.zeros((0, 2), dtype="<f8")
    teile = [
        # Schalter 2: mit Schlichtgang (finishingProfile), nach außen erlaubt (kein forceInsideOut)
        struct.pack("<8s4I", _MAGIC_HIN, _OP_ADAPTIV, 0, 2, 0),
        struct.pack("<5Q7d", n_material, len(vielecke) - n_material, 0, len(punkte), 0, *zahlen),
    ]
    # ein leeres Feld lässt sich nicht als Bytes ansehen – es trägt auch nichts bei
    teile += [feld for feld in (anzahlen, np.ascontiguousarray(punkte, dtype="<f8")) if feld.size]
    ergebnis = _antwort_feld(dauer.rufen_teile(tuple(teile)))
    if ergebnis is None or ergebnis.ndim != 2 or ergebnis.shape[1] != 1 or not len(ergebnis):
        return None
    return _adaptiv_gebiete(ergebnis[:, 0])


def _adaptiv_gebiete(zahlen):
    """Die Gebiete aus der Zahlenreihe von Rechnung 33 (kernel/src/adaptive.rs, `flatten`):
    Anzahl; je Gebiet Start x, y, Mitte x, y, Rückweg, geräumte Fläche, Warnungen, Stückzahl; je
    Stück Art (0 schneidet, 1 unten durchs Freie, 2 abheben), Punktzahl, die Punkte. None, wenn
    die Reihe nicht aufgeht."""
    n = len(zahlen)
    stelle = 1
    gebiete = []
    try:
        for _ in range(int(zahlen[0])):
            if stelle + 8 > n:
                return None
            kopf = zahlen[stelle : stelle + 8]
            stelle += 8
            stuecke = []
            for _ in range(int(kopf[7])):
                if stelle + 2 > n:
                    return None
                art, anzahl = int(zahlen[stelle]), int(zahlen[stelle + 1])
                stelle += 2
                if art not in (0, 1, 2) or anzahl < 0 or stelle + 2 * anzahl > n:
                    return None
                if anzahl:
                    ecken = np.array(zahlen[stelle : stelle + 2 * anzahl], dtype=float)
                    stuecke.append((art == 0, art == 1, ecken.reshape(-1, 2)))
                stelle += 2 * anzahl
            gebiete.append(
                ((float(kopf[0]), float(kopf[1])), (float(kopf[2]), float(kopf[3])), stuecke)
            )
    except (ValueError, OverflowError):  # NaN oder unendlich, wo eine Anzahl stehen soll
        return None
    return gebiete if stelle == n else None
