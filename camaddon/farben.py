# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Textfarben der Fenster des Addons – lesbar im hellen wie im dunklen Theme von FreeCAD.

Manuel, 2026-10-10, in FreeCAD 26.3 mit dunklem Theme: „Man kann die Schrift nicht lesen im
dunkel Modus .... Sollte man standardmäßig ändern“ – die grauen Sätze unter den Feldern und die
roten Hinweise waren für weißen Grund gewählt (#6d6d6d, #c0392b) und standen auf Dunkelgrau
(P-2026-10-10-42).

Hell oder dunkel liest das Modul am Hauptfenster von FreeCAD: Das Theme färbt es per Stylesheet,
die Palette der Anwendung bleibt dabei hell (gemessen in 1.1.3 und im Wochen-Build: Hauptfenster
#191919, Anwendung #efefef). Gelesen wird einmal, wenn ein Fenster des Addons das Modul zuerst
braucht – nach einem Wechsel des Themes gelten die neuen Farben nach dem Neustart von FreeCAD.
Ohne Oberfläche (FreeCADCmd) gelten die hellen.

Der Grund der Dialoge und Aufgabenfenster ist je Version ein anderer: „FreeCAD Dark“ malt ihn
`lighten(PrimaryColor, 80)` – in 1.1 #2d2d2d, in 26.3.0RC1 #5a5a5a (dort ist PrimaryColor #323232;
P-2026-10-10-48). Darauf erreichten Grau und Rot nur 3,3 und 2,7 : 1. Darum wird der Grund an
einem Dialog gemessen und jede Farbe so wenig wie nötig von ihm weg gemischt – auf dunklem Grund
zu Weiß, auf hellem zu Schwarz –, bis sie sich mit MINDESTKONTRAST abhebt (`abheben`); wo sie das
schon tut, bleibt sie, wie sie ist.

MINDESTKONTRAST ist 5,5 : 1, nicht die 4,5 der WCAG: Knapp darüber (Grau 4,6 auf #5a5a5a, 4,5 auf
dem hellen #efefef) waren die Nebensätze im Assistenten „Bearbeitung“ mühsam zu lesen (Durchsicht
2026-12-19). Der Nebentext bleibt dabei Nebentext: Weiß erreicht auf #5a5a5a 6,9, Schwarz auf
#efefef 18. Auf dunklem Grund gilt für die bunten Farben ein eigener, kleinerer Wert (_MINDESTENS):
Zu Weiß gemischt verliert eine Farbe ihre Farbe – mit 5,5 standen Blau und Rot auf #5a5a5a fast
weiß da.

Verweise („wo?“, „T1 öffnen …“) bekommen VERWEIS, gebaut wird jeder mit `gui_teile.verweis`:
Ein QLabel nimmt die Verweisfarbe sonst aus der Palette der Anwendung, und die färbt das Theme
blass hellblau.

Alle Fenster nehmen ihre Schriftfarben von hier (Durchsicht 2026-12-19: feste Farben in zwölf
Fenstern, das Akzentblau #60a5fa stand auf #5a5a5a mit 2,7 : 1): BLAU für Hervorgehobenes, `schrift`
für eine eigene Farbe auf dem Grund der Dialoge (auch auf einer getönten Leiste), `abheben` für
Schrift auf einem eigenen Grund, `lesefeld` für die Felder mit langem Text.

Nur Text – Flächen, die das Addon selbst malt (Bilder von Werkzeug und Eingriff), nehmen ihren
Grund aus der Palette.
"""

import functools

MINDESTKONTRAST = 5.5  # WCAG verlangt für Text 4,5 – das war zu knapp, siehe oben
# Der Grund, mit dem gerechnet wird, wenn keiner zu messen ist (ohne Oberfläche, oder das Theme
# hat den Dialog noch nicht gefärbt): der jeweils ungünstigste der gemessenen.
GRUND_HELL = (239, 239, 239)
GRUND_DUNKEL = (90, 90, 90)

# Je Farbe: (auf hellem Grund, auf dunklem Grund)
_FARBEN = {
    "GRAU": ("#6d6d6d", "#b4b4b4"),  # gerechnete oder geerbte Werte, Erklärsätze
    "ROT": ("#c0392b", "#ff7b72"),  # was fehlt oder nicht passt
    "GRUEN": ("#2e7d32", "#8ae234"),  # passt
    "GELB": ("#b9770e", "#f2c94c"),  # Warnung
    # hervorgehoben: Auswahl, Geändertes. Dunkel zwei Ausgangsfarben: die erste, wo sie sich so
    # schon abhebt (#2d2d2d in 1.1: 5,4); sonst die zweite, die aufgehellt blau bleibt (Himmelblau
    # – #60a5fa wird auf #5a5a5a zu #b3d4fd, sichtbar blasser als #a3d8ff).
    "BLAU": ("#2563eb", ("#60a5fa", "#7cc7ff")),
    "VERWEIS": ("#1d4ed8", ("#60a5fa", "#7cc7ff")),  # Verweise im Text, unterstrichen
}

# Mindestkontrast je Farbe: (auf hellem Grund, auf dunklem Grund). Hell überall 5,5: Zu Schwarz
# gemischt bleibt die Farbe satt (Sättigung 0,6 … 0,9). Dunkel, am ungünstigsten Grund #5a5a5a
# (Bild mit allen Stufen angesehen, 2026-12-19):
#   GRAU 5,5 – Nebentext, klein und nicht fett; darum gibt es die 5,5.
#   ROT 4,5 – mit 5,5 #ffdfdd (Sättigung 0,13, fast weiß), mit 4,5 #ffc2be: als Rot erkennbar.
#     Heller und zugleich satter geht Rot nicht; rote Sätze stehen meist fett.
#   GRUEN, GELB 5,0 – mit 5,5 blass (#caf2a4, #f9e5a7; 0,32), mit 5,0 klar Farbe (0,47).
#   BLAU, VERWEIS 4,5 – mit 5,5 #d6e8fe (0,16, fast weiß), mit 4,5 #a3d8ff (0,36). Der Verweis
#     ist zusätzlich unterstrichen.
# 4,5 ist die Grenze der WCAG für normalen Text – darunter geht nichts.
_MINDESTENS = {
    "GRAU": (MINDESTKONTRAST, MINDESTKONTRAST),
    "ROT": (MINDESTKONTRAST, 4.5),
    "GRUEN": (MINDESTKONTRAST, 5.0),
    "GELB": (MINDESTKONTRAST, 5.0),
    "BLAU": (MINDESTKONTRAST, 4.5),
    "VERWEIS": (MINDESTKONTRAST, 4.5),
}


def dunkel():
    """Ist das Theme von FreeCAD dunkel? Am Grund des Hauptfensters gemessen; ohne Oberfläche
    nein."""
    try:
        import FreeCADGui
        from PySide import QtGui

        fenster = FreeCADGui.getMainWindow()
        if fenster is None:
            return False
        # Das Stylesheet des Themes kommt erst beim Polieren in die Palette des Fensters – beim
        # ersten Start lädt das Addon (Sprachwahl), bevor Qt das von selbst getan hat.
        fenster.ensurePolished()
        return fenster.palette().color(QtGui.QPalette.Window).lightness() < 128
    except Exception:  # FreeCADCmd: keine Oberfläche, kein Hauptfenster
        return False


def grund():
    """Der Grund der Dialoge und Aufgabenfenster, wie das Theme ihn malt – (r, g, b) an einem
    polierten QDialog (dieselbe Regel `DialogBackgroundColor` wie der Inhalt der Aufgaben-
    fenster); ohne Oberfläche None."""
    try:
        import FreeCADGui
        from PySide import QtGui

        fenster = FreeCADGui.getMainWindow()
        if fenster is None:
            return None
        probe = QtGui.QDialog(fenster)
        probe.ensurePolished()
        farbe = probe.palette().color(QtGui.QPalette.Window)
        probe.deleteLater()
        return farbe.red(), farbe.green(), farbe.blue()
    except Exception:  # FreeCADCmd: keine Oberfläche, kein Hauptfenster
        return None


def kontrast(a, b):
    """Kontrastverhältnis zweier Farben (r, g, b) nach WCAG, 1 … 21."""

    def leucht(rgb):
        def kanal(c):
            c = c / 255.0
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        r, g, b = (kanal(c) for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    hell, dunkel_ = sorted((leucht(a), leucht(b)), reverse=True)
    return (hell + 0.05) / (dunkel_ + 0.05)


def rgb(farbe):
    """„#rrggbb“ als (r, g, b)."""
    return tuple(int(farbe[i : i + 2], 16) for i in (1, 3, 5))


@functools.lru_cache(maxsize=512)  # auch beim Malen je Zelle gefragt (gui_cockpit)
def abheben(farbe, auf, mindestens=None):
    """Die Farbe (#rrggbb), so wenig wie nötig vom Grund `auf` (r, g, b) weg gemischt – auf
    dunklem Grund zu Weiß, auf hellem zu Schwarz –, dass sie sich mit `mindestens` (Vorgabe
    MINDESTKONTRAST) von ihm abhebt. Die eine Stelle, an der Textfarben lesbar gemacht werden:
    Wer eine eigene Farbe als Schrift braucht, schickt sie hier durch."""
    if mindestens is None:
        mindestens = MINDESTKONTRAST
    auf = tuple(auf)
    werte = rgb(farbe)
    ziel = 255 if sum(auf) / 3 < 128 else 0
    for schritt in range(101):
        neu = tuple(round(c + (ziel - c) * schritt / 100) for c in werte)
        if kontrast(neu, auf) >= mindestens:
            return "#" + "".join(f"{c:02x}" for c in neu)
    return "#ffffff" if ziel else "#000000"


def _grund_gewaehlt():
    """Der Grund, auf dem die Farben stehen: der gemessene – passt er nicht zum Theme (es hat den
    Dialog noch nicht gefärbt) oder gibt es keinen (FreeCADCmd), der ungünstigste bekannte."""
    ist_dunkel = dunkel()
    auf = grund()
    if auf is None or (sum(auf) / 3 < 128) != ist_dunkel:
        auf = GRUND_DUNKEL if ist_dunkel else GRUND_HELL
    return ist_dunkel, auf


def schrift(farbe, schleier=0, ton=None):
    """Eine eigene Farbe (#rrggbb) als Schrift auf dem Grund der Dialoge: wie `abheben`, mit dem
    Grund, auf dem auch GRAU, ROT, GRUEN und GELB gewählt wurden. `schleier` (0 … 255): Die
    Schrift steht auf einer Leiste, die den Grund mit so viel Deckkraft aufhellt (dunkles Theme,
    „rgba(255, 255, 255, schleier)“) oder abdunkelt (helles, „rgba(0, 0, 0, schleier)“) – oder
    mit `ton` (r, g, b) in dieser Farbe tönt („rgba(59, 130, 246, schleier)“)."""
    if ton is None:
        ton = (255, 255, 255) if _DUNKEL else (0, 0, 0)
    auf = tuple(round(g + (t - g) * schleier / 255) for g, t in zip(GRUND, ton, strict=True))
    return abheben(farbe, auf)


def lesefeld():
    """Die Felder mit langem Text (Hilfe, Bericht, Mitschrift beim Prüfen) im neuen Look:
    (Grund, Schrift, Rand) – ein eigener ruhiger Grund, die Schrift darauf mit 13 : 1."""
    if _DUNKEL:
        return "#23272e", "#e2e8f0", "rgba(255, 255, 255, 34)"
    return "#ffffff", "#1e293b", "rgba(0, 0, 0, 28)"


def mindestkontrast(name, ist_dunkel=None):
    """Der Kontrast, mit dem sich die Farbe `name` („GRAU“, „ROT“, …, „VERWEIS“) mindestens vom
    Grund abhebt – im Theme, das gerade gilt (oder `ist_dunkel`)."""
    if ist_dunkel is None:
        ist_dunkel = _DUNKEL
    return _MINDESTENS[name][1 if ist_dunkel else 0]


def gewaehlt(name, auf, ist_dunkel=None):
    """Die Farbe `name` für Schrift auf dem Grund `auf` (r, g, b): die erste Ausgangsfarbe, die
    sich schon mit ihrem Mindestkontrast abhebt, sonst die letzte, so wenig wie nötig vom Grund
    weg gemischt."""
    auf = tuple(auf)
    if ist_dunkel is None:
        ist_dunkel = sum(auf) / 3 < 128
    mindestens = _MINDESTENS[name][1 if ist_dunkel else 0]
    wahl = _FARBEN[name][1 if ist_dunkel else 0]
    wahl = (wahl,) if isinstance(wahl, str) else wahl
    for farbe in wahl:
        if kontrast(rgb(farbe), auf) >= mindestens:
            return farbe
    return abheben(wahl[-1], auf, mindestens)


def verweisfarbe(auf):
    """Die Farbe eines Verweises auf einem eigenen Grund `auf` (r, g, b) – Banner, Karte, Feld:
    gegen diesen Grund gewählt, nicht gegen den der Dialoge."""
    return gewaehlt("VERWEIS", auf)


_DUNKEL, GRUND = _grund_gewaehlt()
_GEWAEHLT = {name: gewaehlt(name, GRUND, _DUNKEL) for name in _FARBEN}
GRAU = _GEWAEHLT["GRAU"]
ROT = _GEWAEHLT["ROT"]
GRUEN = _GEWAEHLT["GRUEN"]
GELB = _GEWAEHLT["GELB"]
BLAU = _GEWAEHLT["BLAU"]
VERWEIS = _GEWAEHLT["VERWEIS"]
