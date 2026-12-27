# SPDX-License-Identifier: LGPL-2.1-or-later
"""Reads a written program back like a machine drives it (test_uebergang, test_uebergang_pruefung)."""

import re

TOP = 1000.0  # Z of a point in machine coordinates: above everything
_ACHSE = re.compile(r"(?<![A-Z])([XYZABC])(?:\d*=)?(?:(?:AC[PN]?|DC)\()?([-+]?\d+\.?\d*)")


def fahrten(text):
    """(kind, X, Y, Z, {rotary}, block) for every block with an axis word: kind "eil", "vorschub"
    or "zyklus". X/Y in machine coordinates are the text „M…“, Z there is TOP."""
    ort, rund, eil = {"X": "?", "Y": "?", "Z": TOP}, {}, True
    for zeile in text.splitlines():
        satz = re.sub(r"(?<![CP])\([^)]*\)|;.*", "", zeile).strip().upper()  # not DC(…), ACP(…)
        satz = re.sub(r"^N?\d+\s+", "", satz)
        if re.match(r"TOOL|BLK|CYCL DEF|WORKPIECE|G4\b|G04\b|G10\b|MSG|T\d", satz) or ":" in satz:
            continue
        code = re.findall(r"\bG0?([0123])\b", satz)
        if code:
            eil = code[-1] == "0"
        if satz.startswith(("L ", "C ")):
            eil = "FMAX" in satz
        zyklus = re.search(r"G8[1-9]\b|G7[34]\b|CYCLE8|CYCL CALL|M99", satz)
        if "CYCLE" in satz:
            yield "zyklus", *ort.values(), dict(rund), satz
            continue
        werte = {a: float(w) for a, w in _ACHSE.findall(satz)}
        in_mks = re.search(r"\bG53\b|SUPA|M91", satz)
        for a in ort:
            if a in werte and not (zyklus and a == "Z"):
                ort[a] = werte[a] if not in_mks else TOP if a == "Z" else f"M{werte[a]:g}"
        rund.update({a: w for a, w in werte.items() if a in "ABC"})
        if werte or zyklus:
            art = "zyklus" if zyklus else "eil" if eil else "vorschub"
            yield art, *ort.values(), dict(rund), satz
