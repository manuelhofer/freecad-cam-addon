# SPDX-License-Identifier: LGPL-2.1-or-later
"""Durchsicht eines gespeicherten Jobs ohne Oberfläche (camaddon/durchsicht.py).

    DS_JOB=<job.FCStd> DS_AUS=<ordner> freecadcmd scripts/durchsicht.py

Schreibt <ordner>/durchsicht.txt, durchsicht.json und je Operation ein Bild (oben, vorn, Seite).
„AUFFÄLLIG“ steht in der Zeile, wo eine Schwelle aus durchsicht.SCHWELLEN überschritten ist.
"""

import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

from camaddon import durchsicht  # noqa: E402

durchsicht._haupt()
