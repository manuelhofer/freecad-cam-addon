# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cutting data of a tool catalogue that cannot be true (werkzeugkiste_datei calls this for every
size it reads): a speed read as fz, a lost decimal point, inch values taken for millimetres.

What is dropped here is replaced by the guide value (werkzeugkiste.richtwert) and the tool says so.
A rule that throws away correct values is worse than none, so every limit was counted over all
320,000 sizes of the supplied catalogues (2026-12-26). Three limits that look obvious are missing on
purpose:

- no lower limit for fz of milling cutters except 0: below 0.06 % of the diameter there are about
  800 correct sizes (Harvey in nickel alloys, 0.0001 in per tooth; long-necked Mitsubishi balls),
- vc below 5 m/min only for milling cutters from 1 mm: HSS drills, reamers and taps really run at 2
  to 4 m/min in hardened steel and titanium,
- classes are compared upwards only and only for milling cutters: drills in titanium get a sixth of
  the feed they have in aluminium.

Runs without the GUI and without FreeCAD.
"""

from statistics import median

from . import werkzeuge as wz

MIKRO_D = 1.0  # mm: below this diameter only the widest limits apply
FZ_MAX = 0.16  # x D: largest fz of a milling cutter (largest correct one: 14.5 %, OSG 2081)
FZ_MAX_WEIT = 0.6  # x D: the same for high-feed cutters (LMT HFC01: 50 %) and micro tools
F_BOHRER_MAX = 0.2  # x D: largest feed per revolution of a drill (largest correct one: 13 %)
F_BOHRER_MIN = 0.001  # mm: smallest one from MIKRO_D on (Moldino lost the digits: 0.0001); not
# as a share of D, or indexable drills of 60 mm and more with 0.1 mm would go
VC_MIN = 5.0  # m/min, milling cutters from MIKRO_D on
KLASSEN_FAKTOR = 5.0  # fz of one class against the median of the others (OSG 8206 in class S: 12)
# Hardened steel and heat-resistant alloys never take a multiple of the feed of steel (YG-1 SEME70:
# 3.3 to 12 times in a full slot, once the same - misread).
KLASSEN_FAKTOR_HART = 3.0
HARTE_KLASSEN = ("S", "H")

# Series whose cutting data is wrong as a whole although no single value breaks a rule: only guide
# values. All of them are Seco with fz 0.02 to 0.06 % of the diameter (the other Seco series 0.3 to
# 1.2 %) and about three times the usual vc - presumably read in inch and ft/min. Not converted,
# because nobody has compared them with the printed catalogue yet.
NUR_RICHTWERTE = frozenset(
    "seco-" + reihe
    for reihe in (
        "c4931", "hp4931-r", "s4521", "s4521-r", "s4531", "s4531-r", "s4651-r", "s4931-r",
        "smb413-414-416-kugel", "st4321-kugel", "st4521", "st4521-r", "st4531", "st4531-r",
        "st5541", "st5541-r", "st5551", "st5551-r",
    )
)  # fmt: skip


def schnittwerte(kennung, art, d, schneiden, hochvorschub, werte):
    """(`werte` without what cannot be true, [(class, use, field, value)] of what was dropped).

    `werte`: {class: {use: {"vc", "fz", "f", "ap_d" …: number}}} of one size, as the file has them;
    it stays as it is. `kennung`: the series, `d` and `schneiden` of the size (0: unknown)."""
    if kennung in NUR_RICHTWERTE:
        weg = [(k, e, "vc", w.get("vc", 0.0)) for k, v in werte.items() for e, w in v.items()]
        return {}, weg
    weg = [
        (klasse, einsatz, feld, w[feld])
        for klasse, einsaetze in werte.items()
        for einsatz, w in einsaetze.items()
        for feld in ("vc", "fz", "f")
        if feld in w and _unmoeglich(art, d, schneiden, hochvorschub, feld, w[feld])
    ]
    if weg:
        werte = _ohne(werte, weg)
    if d >= MIKRO_D and _fraeser(art):
        ausreisser = _ausreisser(werte)
        if ausreisser:
            werte = _ohne(werte, ausreisser)
            weg += ausreisser
    return werte, weg


def _fraeser(art):
    return wz.ARTDATEN[art].gruppe == wz.GRUPPE_FRAESEN and art != wz.STOSSWERKZEUG


def _unmoeglich(art, d, schneiden, hochvorschub, feld, wert):
    if feld == "vc":
        return wert <= 0 or (_fraeser(art) and d >= MIKRO_D and wert < VC_MIN)
    if d <= 0 or wz.gewindebohrer(art):
        return False  # a tap: the feed is the pitch
    if wert <= 0:
        return True
    if art == wz.BOHRER:
        f = wert if feld == "f" else wert * max(schneiden, 1)
        return f > F_BOHRER_MAX * d or (d >= MIKRO_D and f < F_BOHRER_MIN)
    if not _fraeser(art):
        return False
    fz = wert if feld == "fz" else wert / max(schneiden, 1)
    return fz > (FZ_MAX_WEIT if hochvorschub or d < MIKRO_D else FZ_MAX) * d


def _ausreisser(werte):
    """[(class, use, "fz", value)] far above the other classes in the same use."""
    ergebnis = []
    for einsatz in {e for einsaetze in werte.values() for e in einsaetze}:
        fz = {k: v[einsatz]["fz"] for k, v in werte.items() if "fz" in v.get(einsatz, ())}
        for klasse, wert in fz.items():
            andere = [x for k, x in fz.items() if k != klasse]
            if len(andere) < 2:
                continue
            faktor = KLASSEN_FAKTOR_HART if klasse in HARTE_KLASSEN else KLASSEN_FAKTOR
            if wert > faktor * median(andere):
                ergebnis.append((klasse, einsatz, "fz", wert))
    return ergebnis


def _ohne(werte, weg):
    """A copy of `werte` without the dropped fields; a use without any value left disappears."""
    raus = {(klasse, einsatz, feld) for klasse, einsatz, feld, _wert in weg}
    ergebnis = {}
    for klasse, einsaetze in werte.items():
        for einsatz, w in einsaetze.items():
            rest = {f: x for f, x in w.items() if (klasse, einsatz, f) not in raus}
            if rest:
                ergebnis.setdefault(klasse, {})[einsatz] = rest
    return ergebnis
