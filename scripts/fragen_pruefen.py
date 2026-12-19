#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Prüft docs/OFFENE_FRAGEN.md gegen ihre eigene Regel (Arbeitsregeln, Abschnitt 0): nur offene
Fragen, je Frage „Warum nur Manuel“ und „Was die Antwort ändert“, Bilder als Verweis, die es
gibt. Läuft vor jedem Commit (.githooks/pre-commit); Rückgabe 1 mit Grund, wenn etwas fehlt."""

import os
import re
import sys

ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
DATEI = os.path.join(ORDNER, "OFFENE_FRAGEN.md")


def fehler():
    with open(DATEI, encoding="utf-8") as datei:
        text = datei.read()
    _kopf, _, rest = text.partition("\n## ")
    gefunden = []
    for zeile in text.splitlines():
        if (
            re.search(r"\bbeantwortet\b", zeile)
            and not zeile.startswith("nicht selbst")
            and ("Beantwortet: Eintrag raus" not in zeile)
        ):
            gefunden.append(
                f"Beantwortetes steht noch da (Regel: raus, Antwort in den Verlauf): {zeile.strip()[:80]}"
            )
    fragen = re.split(r"\n(?=\d+\. \*\*)", "\n" + rest)[1:] if rest else []
    for frage in fragen:
        titel = frage.splitlines()[0][:70]
        if "*Warum nur Manuel:*" not in frage:
            gefunden.append(f"ohne „Warum nur Manuel“: {titel}")
        if "*Was die Antwort ändert:*" not in frage:
            gefunden.append(f"ohne „Was die Antwort ändert“: {titel}")
        if "?" not in frage.split("**")[1]:
            gefunden.append(f"die Überschrift ist keine Frage: {titel}")
        for bild in re.findall(r"`[^`]*\.png`", frage):
            gefunden.append(f"Bild nicht als Verweis [..](bilder/..): {bild} in {titel}")
        for ziel in re.findall(r"\]\(([^)]+\.png)\)", frage):
            if not os.path.isfile(os.path.join(ORDNER, ziel)):
                gefunden.append(f"Bild fehlt: {ziel} in {titel}")
    return gefunden


if __name__ == "__main__":
    funde = fehler()
    for fund in funde:
        print("OFFENE_FRAGEN.md:", fund)
    sys.exit(1 if funde else 0)
