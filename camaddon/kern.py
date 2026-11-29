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
_STUECK_ART = {"eben": 0.0, "gerade": 1.0, "bogen": 2.0, "hohl": 3.0}

_pfad_gemerkt = False  # False: noch nicht gesucht; None: es gibt keinen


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
        return eigener if os.path.isfile(eigener) else None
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
    return _pfad_gemerkt


EINSTELLUNG = "Rechenkern"  # Parameter (Bool, vorbelegt an): aus → alles wie bisher in Python


def an():
    """Darf der Rechenkern rechnen? Abschaltbar über den Parameter EINSTELLUNG.

    Auch in einem Nebenrechner: Der 4-Achs-Assistent rechnet seine ganze Vorschau als einen
    Auftrag in einem Nebenrechner. Mit dem Kern dort aus (bis 2026-11-29) ging die Hüllfläche je
    Stellung von dort wieder an alle 24 Nebenrechner – der Kern wurde im 4-Achs-Assistenten nie
    benutzt, und am Geist sprengten die Nebenrechner 10 und 14 GB (Manuel: „ich dachte das man
    eben das vermeidet … keine 24 nebenrechner mehr zu starten“). Rechnen mehrere Nebenrechner
    zugleich im Kern, teilen sie sich die Kerne – das kostet Zeit, keinen Speicher."""
    try:
        import FreeCAD

        from . import PARAMETER_PFAD
    except ImportError:
        return pfad() is not None
    return FreeCAD.ParamGet(PARAMETER_PFAD).GetBool(EINSTELLUNG, True)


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


def _im_fenster():
    """Läuft das hier im Hauptfaden des FreeCAD-Fensters (nicht in einem Nebenrechner, nicht in
    freecadcmd ohne Oberfläche)? Dann darf das Warten auf den Kern das Fenster nicht anhalten."""
    if os.environ.get("CAMADDON_ARBEITER") == "1":
        return False
    try:
        from PySide import QtCore, QtGui
    except ImportError:
        return False
    app = QtGui.QApplication.instance()
    return app is not None and QtCore.QThread.currentThread() == app.thread()


def _ausfuehren(programm, anfrage):
    """(Rückgabewert, Ausgabe) des Kerns für die Anfrage. Im Fenster liest ein Hilfsfaden die
    Antwort, und das Fenster zeichnet derweil neu (nebenrechner.ereignisse_ohne_eingaben: ohne
    Maus und Tastatur, wie beim Warten auf die Nebenrechner). Mit subprocess.run allein stand
    das Fenster am Geist im 4-Achs-Assistenten siebenmal je 3,2 s (2026-11-29, pausen.txt)."""
    import threading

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
    anfrage = b"".join(
        (_MAGIC_HIN, struct.pack("<4I", rechnung, int(faeden), schalter, 0), kopf)
        + tuple(feld.tobytes() for feld in felder)
    )
    beginn = time.monotonic()
    try:
        rueckgabe, antwort = _ausfuehren(programm, anfrage)
    except OSError:
        return None
    _mitschreiben(rechnung, len(anfrage), time.monotonic() - beginn, anfrage)
    if rueckgabe != 0 or len(antwort) < 12 or antwort[:8] != _MAGIC_HER:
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
    feld = np.frombuffer(antwort, dtype="<f8", count=a * b, offset=28).reshape(a, b).copy()
    if zustand == 0:
        return feld if len(antwort) == ende else None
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


def huellflaeche_stellungen(punkte_auv, dreiecke, form, phi, q, a, faeden=0):
    """Die Hüllfläche für freie Stellungen rund um die Rundachse wie
    vierachs_huelle.je_stellung_stueck: je Stellung k kommt der Fräser aus der Richtung phi[k]
    (rad), seine Achse um q[k] quer versetzt, an der Stelle a[k] längs – zurück die Höhe der
    Spitze längs seiner Achse, -inf, wo er nichts trifft. `punkte_auv`: die Punkte des Netzes im
    Rahmen der Stange (längs, quer u, quer v). None, wenn der Kern fehlt oder scheitert."""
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
    im_dauerlaeufer = _stellungen_im_dauerlaeufer(punkte, dreiecke, profil, stellungen)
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
        np.column_stack([np.asarray(von, float).reshape(-1, 3), np.asarray(nach, float).reshape(-1, 3)]),
        dtype="<f8",
    )  # fmt: skip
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

        self._sperre = threading.Lock()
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
        """Die Antwort (Bytes) auf `anfrage`, oder None – dann ist der Dauerläufer beendet. Im
        Fenster wartet ein Hilfsfaden auf die Antwort, und das Fenster zeichnet derweil neu (wie
        _ausfuehren)."""
        if not _im_fenster():
            return self._rufen(anfrage)
        import threading

        from . import nebenrechner as nr

        ergebnis = {}
        faden = threading.Thread(
            target=lambda: ergebnis.setdefault("a", self._rufen(anfrage)),
            name="cam-kernel-dauer",
            daemon=True,
        )
        faden.start()
        while faden.is_alive():
            faden.join(FENSTER_TAKT)
            nr.ereignisse_ohne_eingaben()
        return ergebnis.get("a")

    def _rufen(self, anfrage):
        with self._sperre:
            try:
                self._prozess.stdin.write(struct.pack("<Q", len(anfrage)) + anfrage)
                self._prozess.stdin.flush()
                laenge = self._lesen(8)
                if laenge is None:
                    raise OSError("Ende")
                return self._lesen(struct.unpack("<Q", laenge)[0])
            except (OSError, ValueError, struct.error):
                self.beenden()
                return None

    def _lesen(self, anzahl):
        teile, rest = [], anzahl
        while rest:
            teil = self._prozess.stdout.read(rest)
            if not teil:
                return None
            teile.append(teil)
            rest -= len(teil)
        return b"".join(teile)

    def beenden(self):
        with contextlib.suppress(Exception):
            self._prozess.kill()


_dauer = None


def _dauerlaeufer():
    """Der Dauerläufer dieses Prozesses, gestartet beim ersten Gebrauch – None ohne Kern."""
    global _dauer
    if _dauer is not None and _dauer.lebt():
        return _dauer
    programm = pfad()
    if programm is None or not an():
        return None
    try:
        _dauer = _Dauerlaeufer(programm)
    except OSError:
        _dauer = None
    _netze_abgelegt.clear()  # ein neuer Dauerläufer hat noch kein Netz
    _kapselnetze_abgelegt.clear()
    return _dauer


def _antwort_feld(antwort):
    """Das Zahlenfeld einer Antwort (Zustand 0) oder None (Fehler, kaputt)."""
    if antwort is None or len(antwort) < 28 or antwort[:8] != _MAGIC_HER:
        return None
    if struct.unpack_from("<I", antwort, 8)[0] != 0:
        return None
    a, b = struct.unpack_from("<2Q", antwort, 12)
    if len(antwort) != 28 + 8 * a * b:
        return None
    return np.frombuffer(antwort, dtype="<f8", offset=28).reshape(a, b)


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
    anfrage = b"".join(
        (
            _MAGIC_HIN,
            struct.pack("<4I", _OP_FELD_ABLEGEN, 0, 0, 0),
            struct.pack("<3Qd", schluessel, len(x), len(y), float(schritt)),
            x.tobytes(),
            y.tobytes(),
            feld.tobytes(),
        )
    )
    werte = _antwort_feld(dauer.rufen(anfrage))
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
    anfrage = b"".join(
        (
            _MAGIC_HIN,
            struct.pack("<4I", _OP_FELD_ABTRAGEN, 0, 0, 0),
            struct.pack("<3Qd", schluessel, len(wege), len(profil) // 8, float(teilschritt)),
            wege.tobytes(),
            profil.tobytes(),
        )
    )
    werte = _antwort_feld(dauer.rufen(anfrage))
    if werte is None:
        return None
    werte = werte[:, 0]
    i0, i1, j0, j1 = (int(v) for v in werte[:4])
    hoehen = werte[4:]
    if len(hoehen) != (i1 - i0) * (j1 - j0):
        return None
    return i0, i1, j0, j1, hoehen.reshape(i1 - i0, j1 - j0)


# Netze, die der Dauerläufer dieses Prozesses schon hat (Schlüssel), der zuletzt gebrauchte hinten.
_netze_abgelegt = []


def _netz_schluessel(punkte, dreiecke):
    """Ein Schlüssel aus dem Inhalt des Netzes (8 Bytes blake2b) – derselbe für dasselbe Netz,
    gleich welches Python-Objekt es trägt."""
    import hashlib

    h = hashlib.blake2b(digest_size=8)
    h.update(punkte.tobytes())
    h.update(dreiecke.tobytes())
    return int.from_bytes(h.digest(), "little") & 0xFFFFFFFFFFFFFF


def _stellungen_im_dauerlaeufer(punkte, dreiecke, profil, stellungen):
    """Rechnung 4 am Netz im Dauerläufer (Rechnung 11 und 12): Das Netz geht nur beim ersten Mal
    hin, danach nur die Stellungen. None, wenn es nicht ging."""
    dauer = _dauerlaeufer()
    if dauer is None:
        return None
    schluessel = _netz_schluessel(punkte, dreiecke)
    frage = b"".join(
        (
            _MAGIC_HIN,
            struct.pack("<4I", _OP_STELLUNGEN_ABGELEGT, 0, 0, 0),
            struct.pack("<3Q", schluessel, len(stellungen), len(profil) // 8),
            stellungen.tobytes(),
            profil.tobytes(),
        )
    )
    for _versuch in range(2):
        if schluessel not in _netze_abgelegt:
            ablegen = b"".join(
                (
                    _MAGIC_HIN,
                    struct.pack("<4I", _OP_NETZ_ABLEGEN, 0, 0, 0),
                    struct.pack("<3Q", schluessel, len(punkte), len(dreiecke)),
                    punkte.tobytes(),
                    dreiecke.tobytes(),
                )
            )
            if _antwort_feld(dauer.rufen(ablegen)) is None:
                return None
            _netze_abgelegt.append(schluessel)
            del _netze_abgelegt[:-2]  # der Kern behält höchstens zwei (MESHES_KEPT)
        werte = _antwort_feld(dauer.rufen(frage))
        if werte is not None and werte.shape == (len(stellungen), 1):
            return werte[:, 0].copy()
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
    if not np.isfinite(strecken).all() or not reichweite > 0:
        return None
    frage = b"".join(
        (
            _MAGIC_HIN,
            struct.pack("<4I", _OP_KAPSELN_ABGELEGT, 0, 0, 0),
            struct.pack("<2Q2d", schluessel, len(strecken), float(reichweite), -np.inf),
            strecken.tobytes(),
        )
    )
    for _versuch in range(2):
        if schluessel not in _kapselnetze_abgelegt:
            punkte = np.ascontiguousarray(np.asarray(ecken, float).reshape(-1, 3), dtype="<f8")
            dreiecke = np.ascontiguousarray(np.arange(len(punkte)).reshape(-1, 3), dtype="<u4")
            ablegen = b"".join(
                (
                    _MAGIC_HIN,
                    struct.pack("<4I", _OP_KAPSELNETZ_ABLEGEN, 0, 0, 0),
                    struct.pack("<3Q", schluessel, len(punkte), len(dreiecke)),
                    punkte.tobytes(),
                    dreiecke.tobytes(),
                )
            )
            if _antwort_feld(dauer.rufen(ablegen)) is None:
                return None
            _kapselnetze_abgelegt.append(schluessel)
            del _kapselnetze_abgelegt[:-2]  # der Kern behält höchstens zwei (MESHES_KEPT)
        werte = _antwort_feld(dauer.rufen(frage))
        if werte is not None and werte.shape == (len(strecken), 1):
            return werte[:, 0].copy()
        if schluessel in _kapselnetze_abgelegt:
            _kapselnetze_abgelegt.remove(schluessel)
        dauer = _dauerlaeufer()
        if dauer is None:
            return None
    return None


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
        xs.tobytes(),
        ys.tobytes(),
        feld.tobytes(),
    ]
    if sperre is not None:
        teile.append(np.ascontiguousarray(sperre, dtype=np.uint8).tobytes())
    werte = _antwort_feld(dauer.rufen(b"".join(teile)))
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
