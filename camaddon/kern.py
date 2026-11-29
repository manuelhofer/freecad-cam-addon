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

import os
import platform
import struct
import subprocess
import sys

import numpy as np

_MAGIC_HIN = b"CAMKERN1"
_MAGIC_HER = b"CAMKOUT1"
_OP_HUELLFLAECHE = 1
_STUECK_ART = {"eben": 0.0, "gerade": 1.0, "bogen": 2.0}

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


def _profil(form):
    """Das Profil der Form als Zahlen für den Kern (8 je Stück) – hohle Stücke durch ihre Sehne
    ersetzt (Form.aussen), wie es die Hüllfläche in Python rechnet. None, wenn ein Stück dabei
    ist, das der Kern nicht kennt."""
    zahlen = []
    for stueck in form.aussen().stuecke:
        art = _STUECK_ART.get(stueck.art)
        if art is None:
            return None
        zahlen += [
            art, stueck.rho_von, stueck.rho_bis, stueck.z_von, stueck.z_bis,
            stueck.mitte[0], stueck.mitte[1], stueck.radius,
        ]  # fmt: skip
    return np.asarray(zahlen, dtype="<f8")


def huellflaeche(netz, form, v_werte, u0, schritt, anzahl, laengs_x=True, faeden=0):
    """Die Hüllfläche je Zeile wie hoehenfeld.zeilen_stueck: z[k, j] – so tief darf die Spitze des
    Fräsers an der Stelle u0 + k · schritt auf der Zeile v_werte[j]; -inf, wo er nichts trifft.
    None, wenn der Kern fehlt oder scheitert (dann rechnet der Aufrufer selbst)."""
    programm = pfad()
    if programm is None:
        return None
    profil = _profil(form)
    if profil is None:
        return None
    punkte = np.ascontiguousarray(netz.punkte, dtype="<f8")
    dreiecke = np.ascontiguousarray(netz.dreiecke, dtype="<u4")
    zeilen = np.ascontiguousarray(v_werte, dtype="<f8")
    kopf = _MAGIC_HIN + struct.pack(
        "<4I5Q2d",
        _OP_HUELLFLAECHE, int(faeden), 1 if laengs_x else 0, 0,
        len(punkte), len(dreiecke), len(zeilen), int(anzahl), len(profil) // 8,
        float(u0), float(schritt),
    )  # fmt: skip
    anfrage = b"".join(
        (kopf, punkte.tobytes(), dreiecke.tobytes(), zeilen.tobytes(), profil.tobytes())
    )
    try:
        lauf = subprocess.run(  # noqa: S603 – das eigene, mitgelieferte Programm
            [programm],
            input=anfrage,
            capture_output=True,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError:
        return None
    antwort = lauf.stdout
    if lauf.returncode != 0 or len(antwort) < 12 or antwort[:8] != _MAGIC_HER:
        return None
    if struct.unpack_from("<I", antwort, 8)[0] != 0:
        return None
    k, j = struct.unpack_from("<2Q", antwort, 12)
    if (k, j) != (int(anzahl), len(zeilen)) or len(antwort) != 28 + 8 * k * j:
        return None
    return np.frombuffer(antwort, dtype="<f8", offset=28).reshape(k, j).copy()
