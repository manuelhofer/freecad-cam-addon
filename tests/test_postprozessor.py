# SPDX-License-Identifier: LGPL-2.1-or-later
# Der Postprozessor des Addons (W-005, P-2026-10-03-10): Musterausgaben aus Abschnitten – eine
# Fräse mit LinuxCNC, eine Drehmaschine mit C-Achse und angetriebenem Werkzeug für Siemens,
# Haas und Fanuc – und ein echter 4-Achs-Job (Rundum schruppen) durch abschnitte(). Wie Manuels
# Drehmaschine (P-2026-10-03-25): die Hauptspindel S4/C4, die angetriebenen Werkzeuge S1/C1 –
# C4 positioniert („SPOS[4]=0“, „C4=…“), S1 dreht („M1=3 S1=…“); die Beispielmaschine mit diesen
# Nummern gibt genau das an den Postprozessor, ihre C1 ist nie die Rundachse der Bahn.
# Ausführen: freecadcmd tests/test_postprozessor.py

import dataclasses
import math
import os
import pathlib
import re
import sys
import tempfile
import types

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part
import Path
from Path.Tool.camassets import user_asset_store

from camaddon import beispielmaschine as bm
from camaddon import job_schnittwerte as js
from camaddon import kuehlung as kl
from camaddon import maschine as mm
from camaddon import postprozessor as pp
from camaddon import sprache
from camaddon import stirnseite as st
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_achsen as va
from camaddon import vierachs_operation as vo
from camaddon import vierachs_rohteil as vr
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


sprache.setze_sprache("de")
V = FreeCAD.Vector
C = Path.Command

# --- Fräse, LinuxCNC: Kopf, Werkzeug, Spindel, Kühlung, F mal 60, Ende -----------------------
tasche = pp.Abschnitt(
    "Tasche",
    3,
    2000.0,
    False,
    "Flood",
    [
        C("(Tasche)"),
        C("G0", {"X": 10.0, "Y": 5.0, "Z": 5.0}),
        C("G1", {"Z": -2.0, "F": 5.0}),  # FreeCAD: mm/s – im Programm mm/min
        C("G2", {"X": 20.0, "Y": 5.0, "I": 5.0, "J": 0.0, "F": 10.0}),
    ],
    "Fräser Ø 12",
)
prog = pp.programm([tasche], pp.steuerung("linuxcnc"), pp.Maschineninfo("Fräse"), "Platte")
z = prog.zeilen
pruefe(z[:3] == ["%", "(Platte)", "G17 G21 G40 G49 G80 G90 G94"], f"Kopf: {z[:3]}")
pruefe("T3 M6" in z and "M3 S2000" in z and "M8" in z, f"Wechsel/Spindel/Kühlung: {z[3:10]}")
pruefe("G1 Z-2.000 F300.000" in z, f"F mal 60: {[x for x in z if x.startswith('G1')]}")
pruefe("G2 X20.000 Y5.000 I5.000 J0.000 F600.000" in z, "Bogen")
# Das Ende: M9 am Ende der Bearbeitung, M5 – das feste Ende „M5 M9 M30“ wiederholt beides nicht.
pruefe(z[-4:] == ["M9", "M5", "M30", "%"], f"Ende: {z[-4:]}")
pruefe(prog.saetze == 3 and not prog.hinweise, f"Sätze {prog.saetze}, Hinweise {prog.hinweise}")
# Die Bahn, wie FreeCAD (seit 1.1) sie mit „Flood“ an der Operation rechnet: M8 vor dem ersten
# Vorschub, M9 nach dem letzten (GitHub-Issue 12, 2026-12-09: im Programm stand M8 zweimal). Das
# Programm schaltet die Kühlung selbst: dasselbe Programm wie ohne sie in der Bahn – M8 einmal nach
# der Spindel; mit dem Haken „Kühlung“ aus kein M8 (M9 bleibt im festen Ende „M5 M9 M30“).
mit_m8 = dataclasses.replace(
    tasche,
    befehle=[tasche.befehle[0], tasche.befehle[1], C("M8"), *tasche.befehle[2:], C("M9")],
)
for kennung in ("linuxcnc", "haas", "fanuc", "siemens"):
    for aenderung in (None, {"kuehlung": False}):
        s12 = pp.steuerung(kennung, aenderung)
        z12 = pp.programm([mit_m8], s12, pp.Maschineninfo("Fräse"), "I12").zeilen
        ohne_m8 = pp.programm([tasche], s12, pp.Maschineninfo("Fräse"), "I12").zeilen
        pruefe(z12 == ohne_m8, f"{kennung} {aenderung}: Kühlung aus der Bahn im Programm: {z12}")
        pruefe(z12.count("M8") == (0 if aenderung else 1), f"{kennung} {aenderung} M8: {z12}")
# Die Kühlart des Werkzeugs, wie es im Magazin beladen ist (Spezifikation Werkzeugverwaltung H5;
# Manuel, 2026-12-09: „für die jeweilige Kühlart ein M-Befehl einstellbar … und die Standard-M-Befehle
# vorbelegt“): Haas innen M88/M89, Luft M83/M84; LinuxCNC kennt dafür keinen – nichts im Programm,
# ein Satz im Fenster; ein eigener Befehl gilt, „aus“ leer heißt M9. FreeCADs CoolantMode gilt weiter.
pruefe(
    [pp.kuehlart(k) for k in ("Flood", "Mist", "None", "innen", "Wasser", "")]
    == ["aussen", "nebel", "keine", "innen", "keine", "keine"],
    "Kühlart aus CoolantMode",
)


def mit_kuehlung(art, kennung, aenderung=None):
    a = dataclasses.replace(tasche, kuehlung=art)
    return pp.programm([a], pp.steuerung(kennung, aenderung), pp.Maschineninfo("Fräse"), "K")


z_k = mit_kuehlung("innen", "haas").zeilen
pruefe("M88" in z_k and z_k.index("M88") < z_k.index("(Tasche)"), f"Haas innen an: {z_k}")
bogen = next(i for i, x in enumerate(z_k) if x.startswith("G2 "))
pruefe("M89" in z_k and z_k.index("M89") > bogen, f"Haas innen aus: {z_k}")
z_k = mit_kuehlung("luft", "haas").zeilen
pruefe("M83" in z_k and "M84" in z_k and "M8" not in z_k, f"Haas Luft: {z_k}")
p_k = mit_kuehlung("innen", "linuxcnc")
pruefe(
    not any(x in p_k.zeilen for x in ("M7", "M8", "M88"))
    and any("Kühlung innen" in h for h in p_k.hinweise),
    f"LinuxCNC innen: {p_k.zeilen} {p_k.hinweise}",
)
z_k = mit_kuehlung("innen", "linuxcnc", {"kuehlung_innen": "M50"}).zeilen
pruefe("M50" in z_k and z_k.count("M9") == 1, f"eigener Befehl innen, aus M9: {z_k}")
# „Kühlung aus“ am Programmende nur einmal (P-2026-12-12-08): Die Bearbeitung schaltet ihre Kühlung
# am Ende aus, dann kommen M5 und die Fahrt zum Wechselpunkt – das feste Ende der Steuerung
# („M5 M9 M30“) schrieb M9 danach noch einmal („M9 / M5 / G0 SUPA D0 Z485 / M9 / M30“). Je
# Steuerung: nach dem letzten Einschalten genau ein Ausschalten; ohne Kühlung (keine an der
# Bearbeitung, oder Haken „Kühlung“ aus) bleibt das Ende, wie die Steuerung es vorgibt.
info_wp = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 485.0})


def ohne_nummer(zeilen):
    """Die Zeilen ohne Satznummer davor (Heidenhain zählt jeden Satz: „12 M9“)."""
    return [re.sub(r"^N?\d+ ", "", x) for x in zeilen]


for kennung in sorted(pp.STEUERUNGEN):
    s_k = pp.steuerung(kennung)
    ende_k = [x for x in s_k.ende.split("\n") if x.strip() and x != "%"]
    ein_k, aus_k = pp.kuehlbefehle(s_k, "aussen") if s_k.kuehlung else ("", "")
    for info_k in (pp.Maschineninfo("Fräse"), info_wp):
        z_k = ohne_nummer(
            pp.programm([dataclasses.replace(tasche, kuehlung="aussen")], s_k, info_k, "K").zeilen
        )
        if ein_k:
            nach_ein = z_k[len(z_k) - z_k[::-1].index(ein_k) :]
            pruefe(nach_ein.count(aus_k) == 1, f"{kennung}: Kühlung aus einmal: {nach_ein}")
            pruefe(nach_ein.index(aus_k) < nach_ein.index("M5"), f"{kennung}: vor M5: {nach_ein}")
        else:  # woodWOP: keine Kühlung – nichts davon im Programm
            pruefe(not any(x in z_k for x in ("M7", "M8", "M9")), f"{kennung}: {z_k}")
        for aenderung, art in ((None, "keine"), ({"kuehlung": False}, "aussen")):
            z_k = ohne_nummer(
                pp.programm(
                    [dataclasses.replace(tasche, kuehlung=art)],
                    pp.steuerung(kennung, aenderung),
                    info_k,
                    "K",
                ).zeilen
            )
            hinten = [x for x in z_k if x in ende_k]
            pruefe(
                hinten[-len(ende_k) :] == ende_k if ende_k else True,
                f"{kennung} {art} {aenderung}: Ende ohne Kühlung unverändert: {z_k[-6:]}",
            )
            pruefe(ein_k not in z_k if ein_k else True, f"{kennung} {art}: kein Ein: {z_k}")
# Zwei Bearbeitungen, die zweite ohne Kühlung: die erste hat ausgeschaltet – kein M9 am Ende.
z_k = pp.programm(
    [tasche, dataclasses.replace(tasche, name="Ohne", kuehlung="keine")],
    pp.steuerung("siemens"),
    info_wp,
    "K",
).zeilen
pruefe(z_k.count("M8") == 1 and z_k.count("M9") == 1, f"zweite ohne Kühlung: {z_k}")
# Haas innen: M88/M89 – auch das allgemeine M9 des Endes entfällt (die Kühlung ist aus).
z_k = mit_kuehlung("innen", "haas").zeilen
pruefe(z_k.count("M89") == 1 and "M9" not in z_k, f"Haas innen, Ende: {z_k[-6:]}")
z_k = mit_kuehlung("keine", "haas").zeilen
pruefe(not any(x in z_k for x in ("M8", "M88", "M83")), f"keine: {z_k}")
z_k = mit_kuehlung("innen", "haas", {"kuehlung": False}).zeilen
pruefe("M88" not in z_k and "M89" not in z_k, f"ohne Haken: {z_k}")
# Nach dem Werkzeugwechsel oben erst X/Y, dann Z (GitHub-Issue 6, 2026-11-17: „Werkzeug führt eine
# Bewegung in Z aus und danach in der X-Y-Ebene … Gefahr, dass das in Z zugestellte Werkzeug mit
# Messeinrichtungen oder Aufspannungsteilen kollidiert“ – im Programm stand „G53 G0 Z380 / T1 M6 /
# G0 G43 H1 Z3 / G0 X28.204 Y-30.856“). Die Bahnen des Addons beginnen mit „G0 Z“ und dann
# „G0 X Y“ (bahn.befehle); steht die Maschine nach dem Wechselpunkt mit Z ganz oben, kommt X/Y zuerst.
wie_bahn = pp.Abschnitt(
    "Kontur",
    1,
    10504.0,
    False,
    "None",
    [
        C("(Kontur)"),
        C("G0", {"Z": 3.0}),
        C("G0", {"X": 28.204, "Y": -30.856}),
        C("G0", {"X": 28.204, "Y": -30.856, "Z": 1.0}),
        C("G1", {"X": 24.278, "Y": -28.147, "Z": -1.0, "F": 44.0}),
    ],
    "VHM 12",
    von_oben=True,
)
hoch = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 380.0})
for kennung in ("fanuc", "linuxcnc", "haas", "mach", "siemens", "mazak"):
    z6 = pp.programm([wie_bahn], pp.steuerung(kennung), hoch, "I6").zeilen
    fahrt = [x for x in z6 if x.startswith("G0 ") and "G53" not in x and "SUPA" not in x]
    pruefe(
        len(fahrt) >= 2
        and "X28.204" in fahrt[0]
        and "Y-30.856" in fahrt[0]
        and " Z" not in fahrt[0]
        and "Z3.000" in fahrt[1]
        and " X" not in fahrt[1],
        f"{kennung}: nach dem Wechsel erst X/Y, dann Z: {fahrt[:3]}",
    )
# Auch ohne Wechselpunkt an der Maschine (Issue 6, 2026-11-30: „Problem besteht weiterhin“ – im
# Bild „T1 M6 / M3 S4775 / G0 G43 H1 Z6.000 / G0 X16.957 Y-11.000“, Haas): nach dem Wechsel erst
# X/Y, dann Z mit der Werkzeuglänge.
for kennung in ("fanuc", "haas", "linuxcnc", "siemens"):
    z6 = pp.programm([wie_bahn], pp.steuerung(kennung), pp.Maschineninfo("Fräse"), "I6").zeilen
    fahrt = [x for x in z6 if x.startswith("G0 ")]
    pruefe(
        len(fahrt) >= 2
        and "X28.204" in fahrt[0]
        and " Z" not in fahrt[0]
        and "Z3.000" in fahrt[1]
        and " X" not in fahrt[1],
        f"{kennung} ohne Wechselpunkt: erst X/Y, dann Z: {fahrt[:3]}",
    )
# Aus einem echten Job (Issue 6, 2026-12-09: „der Fehler ist hier immer noch vorhanden“): Die Fälle
# oben bauen ihren Abschnitt von Hand mit von_oben=True; abschnitte() setzte es für keine
# 3-Achs-Operation (sie galt als Stirnseite). Die Platte mit Planfräsen und Kontur auf der Fräse.
platte = FreeCAD.openDocument(os.path.join(ADDON, "beispiele", "platte_zapfen_tasche.FCStd"))
teile_platte = pp.abschnitte(next(o for o in platte.Objects if hasattr(o, "Operations")))
pruefe(all(a.von_oben for a in teile_platte), f"von oben: {[a.von_oben for a in teile_platte]}")
for info_i6 in (pp.Maschineninfo("Fräse"), hoch):
    for kennung in ("fanuc", "haas", "linuxcnc", "siemens"):
        z6 = pp.programm(teile_platte, pp.steuerung(kennung), info_i6, "Platte").zeilen
        m6 = next(i for i, x in enumerate(z6) if "M6" in x.split())
        fahrt = [x for x in z6[m6:] if x.startswith("G0 ") and "G53" not in x and "SUPA" not in x]
        pruefe(
            len(fahrt) >= 2
            and " X" in fahrt[0]
            and " Z" not in fahrt[0]
            and " Z" in fahrt[1]
            and " X" not in fahrt[1],
            f"Platte {kennung}, Wechselpunkt {info_i6.wechselpunkt}: erst X/Y, dann Z: {fahrt[:3]}",
        )
FreeCAD.closeDocument(platte.Name)
ohne = pp.programm([tasche], pp.steuerung("linuxcnc"), None, "Platte")
pruefe(ohne.hinweise and "Ohne Maschine" in ohne.hinweise[0], f"ohne Maschine: {ohne.hinweise}")
# Die Werkzeuglänge (P-2026-10-04-51): Der Kopf hebt sie mit G49 auf – nach dem Wechsel schaltet
# der erste Satz mit Z sie ein, an LinuxCNC, Fanuc, Haas und Mach mit G43 H; Siemens nimmt D1
# mit dem Wechsel. Ohne sie stünde die Spitze um die Werkzeuglänge tiefer.
pruefe("G0 G43 H3 X10.000 Y5.000 Z5.000" in z, f"LinuxCNC ohne G43: {z[3:12]}")
for kennung in ("fanuc", "haas", "mach"):
    zeilen_k = pp.programm([tasche], pp.steuerung(kennung), pp.Maschineninfo("Fräse"), "P").zeilen
    mit_z = [x for x in zeilen_k if x.startswith(("G0 ", "G1 ")) and " Z" in x]
    pruefe(
        mit_z and "G43 H3" in mit_z[0] and sum("G43" in x for x in zeilen_k) == 1,
        f"{kennung}: G43 {[x for x in zeilen_k if 'G43' in x]}",
    )
siemens_t = pp.programm([tasche], pp.steuerung("siemens"), pp.Maschineninfo("Fräse"), "P").zeilen
pruefe(not any("G43" in x for x in siemens_t), "Siemens mit G43")
# Erst X und Y, dann Z: G43 kommt in den Satz mit Z; zwei Werkzeuge: je Wechsel einmal.
xy_zuerst = dataclasses.replace(
    tasche,
    befehle=[C("G0", {"X": 10.0, "Y": 5.0}), C("G0", {"Z": 5.0}), C("G1", {"Z": -2.0, "F": 5.0})],
)
zwei = pp.programm(
    [xy_zuerst, dataclasses.replace(xy_zuerst, name="Zwei", werkzeug=4)],
    pp.steuerung("linuxcnc"),
    pp.Maschineninfo("Fräse"),
    "P",
).zeilen
pruefe(
    [x for x in zwei if "G43" in x] == ["G0 G43 H3 Z5.000", "G0 G43 H4 Z5.000"]
    and "G0 X10.000 Y5.000" in zwei,
    f"zwei Werkzeuge: {[x for x in zwei if 'G43' in x or 'M6' in x]}",
)

# --- Drehmaschine mit C4 und angetriebenem T1 an S3 -------------------------------------------
dreh = pp.Maschineninfo("Drehmaschine", True, True, {"C": "C4"}, {1: "3"})
rundum = pp.Abschnitt(
    "Rundum schruppen T1",
    1,
    3000.0,
    False,
    "None",
    [
        C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0}),
        C("G93"),
        C("G1", {"X": 38.0, "Z": 0.0, "C": 90.0, "F": 0.05}),
        C("G94"),
        C("G0", {"X": 42.0}),
    ],
)
siemens = pp.programm([rundum], pp.steuerung("siemens"), dreh, "Welle").zeilen
pruefe(siemens[0] == "; Welle" and "G18" in siemens, f"Siemens Kopf: {siemens[:4]}")
pruefe("T1 D1" in siemens, f"Siemens Wechsel: {siemens}")
# Ohne bekannte Hauptspindel: Spindel 1.
pruefe("SPOS[1]=0" in siemens and "M3=3 S3=3000" in siemens, f"Siemens C/Antrieb: {siemens}")
pruefe("G1 X76.000 Z0.000 C4=90.000 F3.00000" in siemens, f"Siemens Satz: {siemens}")
pruefe(siemens.index("SPOS[1]=0") < siemens.index("G0 X84.000 Z3.000 C4=0.000"), "C vor der Bahn")
pruefe(
    "M3=5" in siemens
    and "SPCOF(1)" in siemens
    and siemens.index("M3=5") < siemens.index("SPCOF(1)"),
    f"Siemens aus: {siemens[-6:]}",
)
# Wie Manuels Maschine: Hauptspindel 4, angetrieben an S1.
manuel = pp.Maschineninfo("Drehmaschine", True, True, {"C": "C4"}, {1: "1"}, hauptspindel="4")
siemens_4 = pp.programm([rundum], pp.steuerung("siemens"), manuel, "Welle").zeilen
pruefe(
    siemens_4.index("SPOS[4]=0") < siemens_4.index("M1=3 S1=3000")
    and "G1 X76.000 Z0.000 C4=90.000 F3.00000" in siemens_4
    and siemens_4.index("M1=5") < siemens_4.index("SPCOF(4)"),
    f"Siemens S4/C4 und S1: {siemens_4}",
)
# Ein Werkzeug ohne bekannten Antrieb (T3; T5 mit einer Spindel ohne Nummer im NC-Namen): Das
# nackte M3 startete die Hauptspindel mit dem Teil, das als C-Achse stehen muss. Rundum, an der
# Stirn und beim Bohren in der Mitte bleibt die Bearbeitung aus, mit dem Grund als Kommentar und
# Hinweis; T1 steht Satz für Satz wie allein.
stirn_rahmen = st.Rahmen(-40.0, 200.0, -51.0, 51.0)
luecken = dataclasses.replace(
    manuel, stirn=stirn_rahmen, antrieb_ohne_nummer={5: "Antrieb"}, hauptspindel_name="S4"
)
stirn_bahn = [
    C("G0", {"X": 10.0, "Y": 0.0, "Z": 5.0}),
    C("G1", {"X": 10.0, "Y": 0.0, "Z": -1.0, "F": 3.0}),
    C("G1", {"X": -10.0, "Y": 0.0, "Z": -1.0, "F": 9.0}),
    C("G0", {"Z": 5.0}),
]
mitte_bohren = [
    C("G0", {"X": 0.0, "Y": 0.0, "Z": 5.0}),
    C("G81", {"X": 0.0, "Y": 0.0, "Z": -9.0, "R": 2.0, "F": 2.0}),
    C("G80"),
]


def nc_saetze(zeilen):
    return [z for z in zeilen if re.match(r"(N\d+ )?(G[0-3]|L|M\d*|SPOS|T\d)", z)]


for art_a, bahn_a, stirn_a in (
    ("rundum", rundum.befehle, ()),
    ("Stirn", stirn_bahn, (st.MIT, 5.0)),
    ("Mitte", mitte_bohren, (st.MIT, 5.0)),
):
    t1_a = pp.Abschnitt("Eins", 1, 3000.0, False, "None", bahn_a, stirn=stirn_a)
    t3_a = dataclasses.replace(t1_a, name="Drei", werkzeug=3)
    t5_a = dataclasses.replace(t1_a, name="Fuenf", werkzeug=5)
    for kennung in pp.STEUERUNGEN:
        s = pp.steuerung(kennung)
        allein = pp.programm([t1_a], s, luecken, "P")
        drei = pp.programm([t1_a, t3_a, t3_a, t5_a], s, luecken, "P")
        pruefe(
            nc_saetze(allein.zeilen) == nc_saetze(drei.zeilen) and allein.ohne_antrieb == [],
            f"{art_a} {kennung}: mit T3 ohne Antrieb {nc_saetze(drei.zeilen)}",
        )
        pruefe(
            drei.ohne_antrieb == [(3, False), (5, True)]
            and sum("T3 sitzt an Drehmaschine an keinem" in x for x in drei.hinweise) == 2
            and sum("keine Nummer im NC-Namen („Antrieb“)" in x for x in drei.hinweise) == 1,
            f"{art_a} {kennung}: {drei.ohne_antrieb} {drei.hinweise}",
        )
        if s.dialekt == "gcode":
            pruefe(
                sum("an keinem werkzeugantrieb" in z.lower() for z in drei.zeilen) == 2
                and any("keine nummer im nc-namen" in z.lower() for z in drei.zeilen),
                f"{art_a} {kennung}: kein Kommentar",
            )
# Ohne Maschine, an der Fräse und an der Drehmaschine ohne C-Achse bleibt M3; auch eine
# Bearbeitung ohne Drehzahl bleibt.
for info_a, n_a in (
    (None, 3000.0),
    (pp.Maschineninfo("Fräse", rundachsen={"C": "C"}), 3000.0),
    (luecken, 0.0),
):
    t3_a = dataclasses.replace(rundum, werkzeug=3, drehzahl=n_a)
    p_a = pp.programm([t3_a], pp.steuerung("siemens"), info_a, "P")
    pruefe(
        any(z.startswith("G1 ") for z in p_a.zeilen)
        and not p_a.ohne_antrieb
        and (("M3 S3000" in p_a.zeilen) == (n_a > 0)),
        f"{getattr(info_a, 'name', None)}, S{n_a}: {p_a.zeilen}",
    )
nur_drehen = pp.Maschineninfo("Drehmaschine", True, True)
t3_a = pp.Abschnitt("Plan", 3, 3000.0, False, "None", stirn_bahn, stirn=(st.MIT, 5.0))
p_a = pp.programm([t3_a], pp.steuerung("siemens"), nur_drehen, "P")
pruefe("M3 S3000" in p_a.zeilen and not p_a.ohne_antrieb, f"ohne C-Achse: {p_a.zeilen}")
# Eine Rundum-Bahn trägt −Drehsinn · φ – so zeigt FreeCAD sie. Nach DIN 66217 dreht +C das
# Werkstück andersherum (Manuel, 2026-10-05: Futter von vorn im Uhrzeigersinn; „das Einzige, was
# du anpassen musst, ist der Postprozessor“): Mit Drehsinn +1 schreibt das Programm C umgedreht,
# mit −1 wie die Bahn; ohne den Haken „dreht nach DIN 66217“ wie die Bahn.
mit_drehsinn = dataclasses.replace(rundum, drehsinn=("C", 1))
din = pp.programm([mit_drehsinn], pp.steuerung("siemens"), manuel, "Welle").zeilen
pruefe("G1 X76.000 Z0.000 C4=-90.000 F3.00000" in din, f"nach DIN nicht umgedreht: {din}")
gegen = dataclasses.replace(rundum, drehsinn=("C", -1))
din = pp.programm([gegen], pp.steuerung("siemens"), manuel, "Welle").zeilen
pruefe("G1 X76.000 Z0.000 C4=90.000 F3.00000" in din, f"Drehsinn −1 umgedreht: {din}")
ohne_din = dataclasses.replace(manuel, nach_din={"C": False})
wie_bahn = pp.programm([mit_drehsinn], pp.steuerung("siemens"), ohne_din, "Welle").zeilen
pruefe("G1 X76.000 Z0.000 C4=90.000 F3.00000" in wie_bahn, f"ohne DIN umgedreht: {wie_bahn}")
# Eine endlos drehende C-Achse ist an der Siemens eine Moduloachse (Manuel, 2026-10-05: „Fehler
# 16830 … falsche Position bei Achse/Spindel C4 programmiert“): die Position im Bereich 0 … unter
# 360°, die Richtung der Bahn mit ACP/ACN – nie −90 oder −450. Ohne Moduloachse und an LinuxCNC
# bleibt der Winkel fortlaufend.
spirale = pp.Abschnitt(
    "Rundum schruppen T1",
    1,
    3000.0,
    False,
    "None",
    [
        C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0}),
        C("G93"),
        C("G1", {"X": 38.0, "Z": 0.0, "C": -90.0, "F": 0.05}),
        C("G1", {"Z": -1.0, "C": -180.0, "F": 0.05}),
        C("G1", {"Z": -2.0, "C": -270.0, "F": 0.05}),
        C("G1", {"Z": -3.0, "C": -360.0, "F": 0.05}),
        C("G1", {"Z": -4.0, "C": -450.0, "F": 0.05}),
        C("G1", {"Z": -5.0, "C": -360.0, "F": 0.05}),
        C("G94"),
        C("G0", {"X": 42.0}),
    ],
)
modulo = dataclasses.replace(manuel, modulo={"C"})
negativer_anfang = dataclasses.replace(spirale, befehle=[C("G0", {"C": -90.0})])
anfang_programm = pp.programm([negativer_anfang], pp.steuerung("siemens"), modulo, "Anfang")
pruefe(
    any("C4=ACN(270.000)" in z for z in anfang_programm.zeilen),
    "Erste negative Rundstellung fährt von Null eine unnötige positive Umdrehung",
)
mit_modulo = pp.programm([spirale], pp.steuerung("siemens"), modulo, "Welle")
c_woerter = [w for z in mit_modulo.zeilen for w in z.split() if w.startswith("C4=")]
pruefe(
    c_woerter
    == [
        "C4=ACP(0.000)",
        "C4=ACN(270.000)",
        "C4=ACN(180.000)",
        "C4=ACN(90.000)",
        "C4=ACN(0.000)",
        "C4=ACN(270.000)",
        "C4=ACP(0.000)",
    ],
    f"Siemens Moduloachse: {c_woerter}",
)
befunde, _saetze = pp.nachlesen(mit_modulo, pp.steuerung("siemens"), modulo)
pruefe(not befunde, f"Moduloachse nachgelesen: {[(b.art, b.satz) for b in befunde]}")
ohne_modulo = pp.programm([spirale], pp.steuerung("siemens"), manuel, "Welle").zeilen
pruefe(any("C4=-450.000" in z for z in ohne_modulo), "ohne Moduloachse nicht fortlaufend")
lcnc_modulo = pp.programm([spirale], pp.steuerung("linuxcnc"), modulo, "Welle").zeilen
pruefe(any("C-450.000" in z for z in lcnc_modulo), "LinuxCNC nicht fortlaufend")
weit = dataclasses.replace(
    spirale,
    befehle=[C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0}), C("G1", {"C": -400.0, "F": 0.05})],
)
pruefe(
    any("Umdrehung" in h for h in pp.programm([weit], pp.steuerung("siemens"), modulo).hinweise),
    "kein Hinweis bei einer ganzen Umdrehung in einem Satz",
)
eilgang = dataclasses.replace(spirale, befehle=[C("G0", {"C": 0.0}), C("G0", {"C": -4000.0})])
pruefe(
    not any(
        "Umdrehung" in h for h in pp.programm([eilgang], pp.steuerung("siemens"), modulo).hinweise
    ),
    "Hinweis bei einem Eilgang (dort ist die Richtung gleich)",
)
# F6: Eine Rundum-Operation nach der anderen – die nächste zählt dort weiter, wo die Rundachse
# steht (um ganze Umdrehungen verschoben), statt mit „G0 C0“ über hundert Umdrehungen zurück zu
# drehen. Nicht nach höchstens einer Umdrehung (Achse mit Anschlag), nie über die größte Zahl der
# Steuerung, nicht nach einer geschwenkten Lage (danach steht die Achse auf 0).


def c_der_zweiten(ende, kennung, maschine=manuel, fest=None):
    """Die Rundachse der zweiten von zwei Rundum-Operationen; die erste endet bei C `ende`."""
    eine, zweite = (
        dataclasses.replace(spirale, drehsinn=("C", -1), befehle=befehle, fest=lage)
        for befehle, lage in (
            ([C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0}), C("G0", {"C": ende})], fest),
            (
                [
                    C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0}),
                    C("G1", {"X": 38.0, "C": 90.0, "F": 5.0}),
                    C("G1", {"Z": -1.0, "C": 540.0, "F": 5.0}),
                ],
                None,
            ),
        )
    )
    zeilen_2 = pp.programm([eine, zweite], pp.steuerung(kennung), maschine, "Welle").zeilen
    return [w for z in zeilen_2 if z[:2] in ("G0", "G1") for w in z.split() if w[0] == "C"][2:]


for kennung, ende, soll in (
    ("linuxcnc", 44824.0, ["C45000.000", "C45090.000", "C45540.000"]),
    ("siemens", 44824.0, ["C4=45000.000", "C4=45090.000", "C4=45540.000"]),
    ("linuxcnc", -44824.0, ["C-45000.000", "C-44910.000", "C-44460.000"]),
    ("linuxcnc", 360.0, ["C0.000", "C90.000", "C540.000"]),
    ("fanuc", 99900.0, ["C99360.000", "C99450.000", "C99900.000"]),
):
    ist = c_der_zweiten(ende, kennung)
    pruefe(ist == soll, f"{kennung} nach C {ende}: {ist} statt {soll}")
ist = c_der_zweiten(44824.0, "siemens", modulo)
pruefe(
    ist == ["C4=ACN(0.000)", "C4=ACP(90.000)", "C4=ACP(180.000)"],
    f"Moduloachse nach C 44824: {ist}",
)
lage = types.SimpleNamespace(rund={"C": 0.0}, hoehe=None)
ist = c_der_zweiten(44824.0, "linuxcnc", fest=lage)
pruefe(
    ist == ["C0.000", "C0.000", "C90.000", "C540.000"],
    f"nach geschwenkter Lage (Achse auf 0): {ist}",
)
# Auch ohne belegte größte Zahl der Steuerung wächst der Winkel nicht ohne Ende: drei Operationen zu
# je 60000° zählten bis 180240. Nie über 99999,999, und das Teil steht in jedem Satz gleich.
drei = [
    dataclasses.replace(
        spirale,
        drehsinn=("C", -1),
        befehle=[C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0})]
        + [C("G1", {"X": 38.0 - i, "C": 15000.0 * i + 30.0 * (i % 4), "F": 5.0}) for i in range(5)],
    )
    for _ in range(3)
]
lagen_c = [0.0] + [(15000.0 * i + 30.0 * (i % 4)) % 360.0 for i in range(5)]
for kennung in ("heidenhain", "haas", "linuxcnc", "siemens", "fanuc"):
    text = "\n".join(pp.programm(drei, pp.steuerung(kennung), manuel, "Welle").zeilen)
    winkel = [
        float(w)
        for w in re.findall(r"(?m)^(?:\d+ )?(?:G[01]|L) .*?\bC(?:4=)?([+-]?\d+\.\d+)", text)
    ]
    pruefe(len(winkel) >= 15, f"{kennung}: nur {len(winkel)} Winkel im Programm")
    groesster = max(map(abs, winkel), default=0.0)
    pruefe(groesster <= 99999.999, f"{kennung}: C {groesster} nach drei Rundum-Operationen")
    print(ascii(f"{kennung}: {len(winkel)} Winkel, C hoechstens {groesster}"))
    pruefe(
        {round(w % 360.0, 3) for w in winkel} == set(lagen_c),
        f"{kennung}: andere Stellungen {sorted({round(w % 360.0, 3) for w in winkel})}",
    )
# B04: „Radius in X“ stand direkt über „X64.000“, obwohl das Programm X im Durchmesser schreibt.
satz_1 = C("(4-Achs rundum: C dreht das Teil, Radius in X, Vorschub G93)")
mit_satz = dataclasses.replace(spirale, befehle=[satz_1, *spirale.befehle])
im_radius = dataclasses.replace(manuel, x_durchmesser=False)
for kennung, maschine, sprache_, soll in (
    ("siemens", manuel, "de", "; 4-Achs rundum: C dreht das Teil, X im Durchmesser, Vorschub G93"),
    ("siemens", im_radius, "de", "; 4-Achs rundum: C dreht das Teil, Radius in X, Vorschub G93"),
    ("fanuc", manuel, "en", "4-AXIS ALL-ROUND: C TURNS THE PART, X AS DIAMETER, FEED G93"),
):
    sprache.setze_sprache(sprache_)
    zeilen_s = pp.programm([mit_satz], pp.steuerung(kennung), maschine, "Welle").zeilen
    sprache.setze_sprache("de")
    pruefe(
        any(soll.upper() in z.upper() for z in zeilen_s),
        f"{kennung} {sprache_}: {[z for z in zeilen_s if '4-' in z]} statt {soll}",
    )
# Das Rohteil für die Simulation (Manuel, 2026-10-05: „WORKPIECE muss doch mit rein!“): an der
# Fräse ein Quader, an der Drehmaschine die Stange – aus dem Rohteil des Jobs; Haken aus oder eine
# andere Steuerung: keins; an der Fräse mit Bahnen um eine Rundachse auch keins.
quader = ((-30.0, -20.0, 0.0), (30.0, 20.0, 25.0))
mit_rohteil = pp.programm([tasche], pp.steuerung("siemens"), rohteil=quader).zeilen
pruefe(
    'WORKPIECE(,"",,"BOX",240,25.000,0.000,0.000,-30.000,-20.000,30.000,20.000)' in mit_rohteil
    and mit_rohteil.index("G17 G71 G90 G40 G94")
    < mit_rohteil.index(
        'WORKPIECE(,"",,"BOX",240,25.000,0.000,0.000,-30.000,-20.000,30.000,20.000)'
    )
    < min(i for i, z in enumerate(mit_rohteil) if z.startswith(("G0 ", "G1 "))),
    f"Siemens Rohteil Fräse: {mit_rohteil[:8]}",
)
stange_box = ((-22.5, -22.5, -80.0), (22.5, 22.5, 21.0))
dreh_rohteil = pp.programm([rundum], pp.steuerung("siemens"), dreh, "Welle", rohteil=stange_box)
pruefe(
    'WORKPIECE(,,,"CYLINDER",192,21.000,-80.000,-80.000,45.000)' in dreh_rohteil.zeilen,
    f"Siemens Rohteil Drehmaschine: {dreh_rohteil.zeilen[:8]}",
)
befunde, _saetze = pp.nachlesen(dreh_rohteil, pp.steuerung("siemens"), dreh)
pruefe(not befunde, f"Rohteil nachgelesen: {[(b.art, b.satz) for b in befunde]}")
ohne_haken = pp.steuerung("siemens").ersetzt(rohteil=False)
pruefe(
    not any("WORKPIECE" in z for z in pp.programm([tasche], ohne_haken, rohteil=quader).zeilen),
    "Rohteil trotz Haken aus",
)
pruefe(
    not any(
        "WORKPIECE" in z
        for z in pp.programm([tasche], pp.steuerung("linuxcnc"), rohteil=quader).zeilen
    ),
    "Rohteil an LinuxCNC",
)
fraese_4 = pp.Maschineninfo("Fräse 4 Achsen", False, False, {"A": "A1"})
rund_4 = dataclasses.replace(
    rundum, befehle=[C("G0", {"X": 0.0, "Y": 0.0, "Z": 30.0, "A": 0.0}), C("G1", {"A": 90.0})]
)
pruefe(
    not any(
        "WORKPIECE" in z
        for z in pp.programm([rund_4], pp.steuerung("siemens"), fraese_4, rohteil=quader).zeilen
    ),
    "Quader an der Fräse mit Rundachse",
)
haas = pp.programm([rundum], pp.steuerung("haas"), dreh, "Welle").zeilen
pruefe("T101" in haas and "M154" in haas and "M133 P3000" in haas, f"Haas: {haas[:9]}")
pruefe("G98" in haas and "G94" not in haas, "Haas: G98 statt G94 an der Drehmaschine")
pruefe("G1 X76.000 Z0.000 C90.000 F3.00000" in haas, "Haas: C ohne Nummer")
pruefe("M135" in haas and "M155" in haas, f"Haas aus: {haas[-7:]}")
fanuc = pp.programm([rundum], pp.steuerung("fanuc"), dreh, "Welle")
pruefe("T0101" in fanuc.zeilen, f"Fanuc Wechsel: {fanuc.zeilen[:6]}")
pruefe(
    len(fanuc.hinweise) == 2 and all("Maschinenhersteller" in x for x in fanuc.hinweise),
    f"Fanuc Hinweise (C-Achse und Antrieb): {fanuc.hinweise}",
)
# Zum Wechselpunkt (Manuel, 2026-10-03): vor jedem Werkzeugwechsel und am Ende, zuerst X allein
# (an der Drehmaschine zieht X das Werkzeug weg), X im Durchmesser; in MKS mit G53 bzw. Siemens
# SUPA, in WKS als G0.
dreh_wp = pp.Maschineninfo(
    "Drehmaschine", True, True, {"C": "C4"}, {1: "3", 2: "3"}, {"X": 150.0, "Z": 300.0}
)
zweites = dataclasses.replace(rundum, name="Rundum schlichten T2", werkzeug=2)
siemens_wp = pp.programm([rundum, zweites], pp.steuerung("siemens"), dreh_wp, "Welle").zeilen
wp = [z for z in siemens_wp if z.startswith("G0 SUPA D0")]
pruefe(
    wp == ["G0 SUPA D0 X300.000", "G0 SUPA D0 X300.000 Z300.000"] * 3,
    f"Siemens Wechselpunkt: {wp}",
)
pruefe(
    siemens_wp.index("G0 SUPA D0 X300.000 Z300.000") < siemens_wp.index("T1 D1")
    and siemens_wp.index("T1 D1") < siemens_wp.index("T2 D1"),
    "Wechselpunkt nicht vor dem Wechsel",
)
haas_wp = pp.programm([rundum], pp.steuerung("haas"), dreh_wp, "Welle").zeilen
pruefe("G53 G0 X300.000" in haas_wp and "G53 G0 X300.000 Z300.000" in haas_wp, f"Haas: {haas_wp}")
wks = dataclasses.replace(dreh_wp, wechsel_wks=True)
lcnc_wks = pp.programm([rundum], pp.steuerung("linuxcnc"), wks, "Welle").zeilen
pruefe(
    "G0 X300.000 Z300.000" in lcnc_wks and not any("G53" in z for z in lcnc_wks),
    f"WKS: {lcnc_wks}",
)
pruefe(not any("SUPA" in z for z in siemens), "ohne Wechselpunkt trotzdem SUPA")
# Ein Befehl ohne {achsen} (ShopTurns F_HOME kennt den Punkt selbst): einmal je Wechsel und am
# Ende – auch ohne Wechselpunkt an der Maschine.
f_home = pp.steuerung("siemens", {"wechselpunkt_mks": "F_HOME"})
zwei_plaetze = dataclasses.replace(dreh, angetrieben={1: "3", 2: "3"})
mit_f_home = pp.programm([rundum, zweites], f_home, zwei_plaetze, "Welle").zeilen
pruefe(
    mit_f_home.count("F_HOME") == 3
    and mit_f_home.index("F_HOME") < mit_f_home.index("T1 D1")
    and not any("SUPA" in z for z in mit_f_home),
    f"F_HOME: {[z for z in mit_f_home if 'F_HOME' in z or z.startswith('T')]}",
)
# --- Die Haken und das Glätten (P-2026-10-03-27; Spezifikation Steuerung, Abschnitte 5, 7, 8) ---
# Siemens vorbelegt: G64, G642, CTOL mit der Toleranz, SOFT im Kopf – COMPCAD (Option) nicht.
kopf = siemens[: siemens.index("; Rundum schruppen T1")]
pruefe(
    all(z in kopf for z in ("G64", "G642", "CTOL=0.010", "SOFT")) and "COMPCAD" not in kopf,
    f"Siemens-Kopf: {kopf}",
)
lcnc = pp.programm([tasche], pp.steuerung("linuxcnc"), None, "Platte").zeilen
pruefe("G64 P0.010 Q0.010" in lcnc, f"LinuxCNC G64: {lcnc[:5]}")
mit_compcad = pp.programm(
    [rundum],
    pp.steuerung("siemens", {"glaetten": ["g64", "compcad"], "toleranz": 0.02}),
    dreh,
    "Welle",
)
pruefe(
    "COMPCAD" in mit_compcad.zeilen
    and "G642" not in mit_compcad.zeilen
    and any("COMPCAD" in h for h in mit_compcad.hinweise),
    f"COMPCAD: {mit_compcad.zeilen[:8]} {mit_compcad.hinweise}",
)
pruefe(
    pp.steuerung("siemens", {"toleranz": 5.0, "kuehlung": "nein", "g93": 1}).toleranz == 1.0
    and pp.steuerung("siemens", {"kuehlung": "nein"}).kuehlung is True,
    "falsche Werte angenommen",
)
# Alles aus: keine Kommentare, keine Kühlung, kein Wechselpunkt, keine C-Achse ein/aus.
aus = {"kommentare": False, "kuehlung": False, "wechselpunkt": False, "c_achse": False}
ohne_alles = pp.programm([rundum, tasche], pp.steuerung("siemens", aus), dreh_wp, "Welle").zeilen
pruefe(
    not any(z.startswith(";") for z in ohne_alles)
    and "M8" not in ohne_alles
    and not any("SUPA" in z or "SPOS" in z or "SPCOF" in z for z in ohne_alles),
    f"alles aus: {ohne_alles[:12]}",
)
# Satznummern: N10, N20 … – nicht vor „%“, „O0001“ und Kommentaren.
fanuc_n = pp.programm([tasche], pp.steuerung("fanuc", {"satznummern": True}), None, "P").zeilen
pruefe(
    fanuc_n[:3] == ["%", "O0001 (P)", "N10 G17 G21 G40 G49 G80 G90 G94"]
    and fanuc_n[-1] == "%"
    and all(z.startswith(("N", "(", "%", "O")) for z in fanuc_n),
    f"Satznummern: {fanuc_n[:6]} … {fanuc_n[-3:]}",
)
# Eigene Befehle vor und nach dem Wechsel: „M1“ davor, an GRBL das Antasten danach.
mit_eigen = pp.steuerung(
    "grbl", {"vor_wechsel": "M1 (T{t})", "nach_wechsel": "G38.2 Z-50 F100\nG10 L20 P1 Z5\nG0 Z10"}
)
z_e = pp.programm([tasche], mit_eigen, None, "E").zeilen
k = z_e.index("M0") if "M0" in z_e else -1
pruefe(
    k > 0 and z_e[k - 1] == "M1 (T3)" and z_e[k + 1 : k + 4] == ["G38.2 Z-50 F100", "G10 L20 P1 Z5", "G0 Z10"],
    f"vor/nach dem Wechsel: {z_e[k - 3 : k + 5]}",
)  # fmt: skip
# Ohne Leerzeichen (Haken aus): „G1X…“ – Kommentare bleiben; nachgelesen ohne Befund; die Siemens
# bleibt mit Leerzeichen (SUPA D0).
ohne_l = pp.programm([tasche], pp.steuerung("fanuc", {"leerzeichen": False}), None, "P")
pruefe(
    "G17G21G40G49G80G90G94" in ohne_l.zeilen
    and any(x.startswith("G1Z") or x.startswith("G1X") for x in ohne_l.zeilen)
    and "O0001(P)" in ohne_l.zeilen
    and any(x.startswith("(") and " " in x for x in ohne_l.zeilen),
    f"ohne Leerzeichen: {ohne_l.zeilen[:14]}",
)
pruefe(
    not pp.nachlesen(ohne_l, pp.steuerung("fanuc", {"leerzeichen": False}), None)[0], "nachgelesen"
)
mit_s = pp.programm([tasche], pp.steuerung("siemens", {"leerzeichen": False}), None, "P").zeilen
pruefe("G17 G71 G90 G40 G94" in mit_s, f"Siemens ohne Leerzeichen: {mit_s[:3]}")
# Die Programmnummer des Jobs im Kopf: Fanuc vierstellig, Haas fünfstellig, höchstens die größte.
pruefe(
    pp.programm([tasche], pp.steuerung("fanuc"), None, "P", nummer=1234).zeilen[1] == "O1234 (P)",
    "Fanuc O1234",
)
pruefe(
    pp.programm([tasche], pp.steuerung("haas"), None, "P", nummer=7).zeilen[1] == "O00007 (P)",
    "Haas O00007",
)
pruefe(
    pp.programm([tasche], pp.steuerung("fanuc"), None, "P", nummer=123456).zeilen[1] == "O9999 (P)",
    "Fanuc über O9999",
)
# Mit Marken N1 … N12 bekommt kein Satz die Nummer einer Marke (sonst fände die Suche nach N10
# den Satz); über der höchsten Nummer (Fanuc: fünf Stellen) wieder ab N10.
zwoelf = [pp.Abschnitt(f"Op{i}", i, 1000.0, False, "None", tasche.befehle) for i in range(1, 13)]
s_n = pp.steuerung("fanuc", {"satznummern": True}).ersetzt(satznummer_max=200)
z_nn = pp.programm(zwoelf, s_n, None, "P").zeilen
nummern = [int(z.split()[0][1:]) for z in z_nn if re.match(r"N\d+ ", z)]
pruefe("N10" in z_nn and "N12" in z_nn, f"Marken N10, N12: {z_nn[:30]}")
pruefe(
    10 not in nummern and 20 in nummern and max(nummern) <= 200 and nummern.count(30) >= 2,
    f"Satznummern neben Marken, bis 200: {nummern[:40]}",
)
# Fanuc liest höchstens acht Ziffern (±99999.999): eine fortlaufend gezählte Rundachse darüber –
# ein Hinweis; LinuxCNC kennt keine Grenze.
weit_rund = pp.Abschnitt(
    "Rund", 1, 1000.0, False, "None", [C("G1", {"X": 1.0, "A": 120000.0, "F": 1.0})]
)
p_weit = pp.programm([weit_rund], pp.steuerung("fanuc"), None, "W")
pruefe(any("A120000.000" in h for h in p_weit.hinweise), f"Fanuc A120000: {p_weit.hinweise}")
pruefe(
    not any(
        "99999" in h for h in pp.programm([weit_rund], pp.steuerung("linuxcnc"), None, "W").hinweise
    ),
    "LinuxCNC: Hinweis Ziffern",
)
# Ohne G93 (S5): F in mm/min, so dass die Zeit stimmt – von X42 Z3 C0 nach X38 Z0 C90 in
# 1/3 min: √(4² + 3² + 90²) · 3 = 270,416 mm/min; kein G93, kein G94.
ohne_g93 = pp.programm([rundum], pp.steuerung("siemens", {"g93": False}), dreh, "Welle").zeilen
pruefe(
    "G1 X76.000 Z0.000 C4=90.000 F270.416" in ohne_g93
    and "G93" not in ohne_g93
    and "G94" not in ohne_g93,
    f"ohne G93: {[z for z in ohne_g93 if z.startswith(('G1', 'G9'))]}",
)

geaendert = pp.steuerung("fanuc", {"angetrieben_ein": "M{m}3 S{s}", "unbekannt": "x"})
pruefe("M33 S3000" in pp.programm([rundum], geaendert, dreh).zeilen, "geänderter Befehl gilt nicht")
vorschau = pp.programm([tasche, tasche], pp.steuerung("linuxcnc"), None, vorschau=2)
pruefe(vorschau.saetze == 2 and "Vorschau endet" in vorschau.zeilen[-1], "Vorschau")

# --- Aus der Maschine: die Beispiel-Drehmaschine mit den Nummern von Manuels Maschine ---------
for nummern, erwartet in (
    ((4, 1), ("4", "S4", {"C": "C4"}, "1", {"1": "C1"})),
    ((1, 3), ("1", "S1", {"C": "C1"}, "3", {"3": "C3"})),
):
    asm, ma = bm.drehmaschine(
        bm.DrehmaschinenMasse(hauptspindel=nummern[0], werkzeugantrieb=nummern[1])
    )
    info = pp.maschineninfo_dokument(asm.Document)
    antriebe = set(info.angetrieben.values())
    ist = (info.hauptspindel, info.hauptspindel_name, info.rundachsen, *antriebe, info.antrieb_c)
    pruefe(
        info.drehmaschine
        and len(antriebe) == 1
        and len(info.angetrieben) == 12
        and not info.antrieb_ohne_nummer
        and ist == erwartet,
        f"Maschine {nummern}: {ist}",
    )
    # An der Maschine aus dem Addon bleibt auf keinem Platz etwas aus. Erst wenn der Benutzer an
    # Platz 3 die Spindel wegnimmt, T3 – und ohne Ziffer im Namen der Spindel alle anderen.
    alle = [dataclasses.replace(rundum, name=f"T{t}", werkzeug=t) for t in range(1, 13)]
    p_a = pp.programm(alle, pp.steuerung("siemens"), info, "P")
    antrieb = f"M{erwartet[3]}=3 S{erwartet[3]}=3000"
    pruefe(
        not p_a.ohne_antrieb and sum(z.startswith("G1 ") for z in p_a.zeilen) == 12
        and antrieb in p_a.zeilen and not any(z.startswith("M3 ") for z in p_a.zeilen),
        f"Maschine {nummern}, alle Plätze: {p_a.ohne_antrieb} {p_a.hinweise}",
    )  # fmt: skip
    platz_3 = next(
        a for a in mm.aufnahmen(ma) if a.Art == mm.AUFNAHME_WERKZEUG and int(a.Platz) == 3
    )
    spindel_3, platz_3.Spindel = platz_3.Spindel, None
    spindel_3.NcName = "Antrieb"
    info = pp.maschineninfo_dokument(asm.Document)
    pruefe(
        not info.angetrieben
        and info.antrieb_ohne_nummer == {t: "Antrieb" for t in range(1, 13) if t != 3},
        f"Spindel ohne Nummer: {info.angetrieben} {info.antrieb_ohne_nummer}",
    )
    FreeCAD.closeDocument(asm.Document.Name)
pruefe(
    bm.DrehmaschinenMasse(hauptspindel=2, werkzeugantrieb=2).fehler()
    and bm.DrehmaschinenMasse(hauptspindel=0).fehler(),
    "gleiche oder ungültige Spindelnummern gehen durch",
)

# --- Ein echter Job: Welle, Rundum schruppen, durch abschnitte() -------------------------------
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
schaft = wz.Werkzeug(nummer=1, durchmesser=12, schneiden=3, schneidenlaenge=26)
schaft.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHRUPPEN, ae=4.8, ap=2, vc=120, fz=0.05)]
ue.uebergeben(wz.Bibliothek([schaft]))
doc = FreeCAD.newDocument("Post")
welle = doc.addObject("Part::Feature", "Welle")
welle.Shape = Part.makeCylinder(30, 60, V(), V(1, 0, 0))
doc.recompute()
stirn = next(
    f
    for f in welle.Shape.Faces
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
)
achse = va.zugewiesen("C")
lage = vr.berechne(welle.Shape, stirn, achse, durchmesser=70)
job = vr.richte_ein(doc, welle, lage, vr.Stange(70.0, frei_hinten=20.0), achse, beschriftung="W")
tc = js.controller_ohne_transaktion(doc, job, schaft, schaft.einsaetze(wz.ALLE)[0])
op = vo.lege_an(job, tc, achse, zustellung=2.0, steigung=4.8, aufmass=0.3)
doc.recompute()
teile = pp.abschnitte(job)
pruefe(len(teile) == 1 and teile[0].werkzeug == 1, f"Abschnitte: {[a.name for a in teile]}")
# Die Kühlart (kuehlung.kuehlart): ohne Magazin die Vorgabe außen (Manuel, 2026-12-09: „Ja,
# Vorgabe außen, bau das so“ – ein Magazin gibt es nicht immer, ein Werkzeug im Job schon); wie im
# Magazin beladen; am Werkzeug im Job gewählt auch gegen das Magazin; ein Controller von vor 0.443
# (ohne die Eigenschaft) wie an der Operation.
pruefe(teile[0].kuehlung == "aussen", f"ohne Magazin: {teile[0].kuehlung}")
bib_k = wz.Bibliothek([schaft])
magazin_k = wz.Magazin("Kühlung")
magazin_k.hinzufuegen(schaft).kuehlung = "innen"
mit_mag = pp._abschnitte_des_jobs(job, None, bib_k, magazin_k)
pruefe(mit_mag[0].kuehlung == "innen", f"aus dem Magazin: {mit_mag[0].kuehlung}")
kl.setze([tc], "luft")
mit_mag = pp._abschnitte_des_jobs(job, None, bib_k, magazin_k)
pruefe(mit_mag[0].kuehlung == "luft", f"am Werkzeug im Job gewählt: {mit_mag[0].kuehlung}")
kl.setze([tc], "")
magazin_k.eintraege[0].kuehlung = ""
mit_mag = pp._abschnitte_des_jobs(job, None, bib_k, magazin_k)
pruefe(mit_mag[0].kuehlung == "aussen", f"Magazin ohne Wahl: {mit_mag[0].kuehlung}")
tc.removeProperty(kl.EIGENSCHAFT)
alt = pp._abschnitte_des_jobs(job, None, bib_k, None)
pruefe(alt[0].kuehlung == pp.kuehlart(op.CoolantMode), f"alter Controller: {alt[0].kuehlung}")
kl.vorgabe_setzen(tc)
p_job = pp.programm(teile, pp.steuerung("siemens"), dreh, job.Label)
saetze_g93 = [x for x in p_job.zeilen if x.startswith("G1") and "C4=" in x]
pruefe(saetze_g93 and all(" F" in x for x in saetze_g93), "G93-Sätze ohne F oder ohne C4")
pruefe(p_job.saetze > 100, f"Sätze: {p_job.saetze}")
pruefe(pp.dateiname(job, pp.steuerung("siemens")).endswith(".mpf"), "Dateiname")
print(ascii(f"Job: {p_job.saetze} Saetze, {len(p_job.zeilen)} Zeilen"))
# Nachgelesen wie an der Steuerung (programm_pruefen): an jeder Steuerung nichts; an Fanuc und
# Haas kein G90 (dort an der Drehmaschine der Längsdrehzyklus) – auch nicht aus der Bahn.
for kennung in pp.STEUERUNGEN:
    s = pp.steuerung(kennung)
    if s.dialekt in ("klartext", "mpr"):
        continue  # Heidenhain-Klartext und woodWOP nur an der Fräse – eigens (test_mpr)
    p_k = pp.programm(teile, s, dreh, job.Label)
    befunde, _saetze = pp.nachlesen(p_k, s, dreh)
    pruefe(not befunde, f"Job {kennung}: {[(b.art, b.satz) for b in befunde[:3]]}")
    if kennung in ("fanuc", "haas"):
        g90 = [x for x in p_k.zeilen if "G90" in x.split() or "G91" in x.split()]
        pruefe(not g90, f"Job {kennung}: {g90[:3]}")

# --- Bohrzyklen (Spezifikation Steuerung, E8): Siemens CYCLE81/83/85 statt G81 ff. -------------
# G98: Rückzug auf die Höhe davor (5), G99: auf R (2); Tiefbohren mit der ersten Tiefe R − Q.
# LinuxCNC und die Drehmaschine behalten den G-Code.
bohren = pp.Abschnitt(
    "Bohren",
    2,
    900.0,
    False,
    "None",
    [
        C("G90"),
        C("G0", {"Z": 20.0}),
        C("G98"),
        C("G0", {"X": 10.0, "Y": 10.0}),
        C("G0", {"Z": 5.0, "F": 0.0}),  # wie FreeCADs Bohren: F0 im Eilgang fällt weg
        C("G81", {"X": 10.0, "Y": 10.0, "Z": -8.0, "R": 2.0, "F": 2.0}),
        C("G83", {"X": 30.0, "Y": 10.0, "Z": -20.0, "R": 2.0, "Q": 5.0, "F": 2.0}),
        C("G80"),
        C("G99"),
        C("G85", {"X": 50.0, "Y": 10.0, "Z": -6.0, "R": 2.0, "F": 1.0}),
        C("G80"),
        C("G0", {"Z": 20.0}),
    ],
    "Bohrer",
)
fraese = pp.Maschineninfo("Fräse")
siemens_b = pp.programm([bohren], pp.steuerung("siemens"), fraese, "B").zeilen
soll = [
    "G0 Z5.000",
    "F120.000",
    "CYCLE81(5.000,2.000,0,-8.000)",
    "G0 X30.000 Y10.000",
    "F120.000",
    "CYCLE83(5.000,2.000,0,-20.000,,-3.000,,0,0,0,1,1)",
    "G0 X50.000 Y10.000",
    "F60.000",
    "CYCLE85(2.000,2.000,0,-6.000,,0,60.000,60.000)",
]
erste = siemens_b.index(soll[0]) if soll[0] in siemens_b else -1
pruefe(siemens_b[erste : erste + len(soll)] == soll, f"Siemens Bohrzyklen: {siemens_b}")
pruefe(
    not any(x.split(" ")[0] in ("G80", "G81", "G83", "G85", "G98", "G99") for x in siemens_b),
    f"Siemens: G8x/G98/G99 übrig: {siemens_b}",
)
# Das nächste Werkzeug gleich nach dem Wechsel vorwählen (Fanuc „T2“, Heidenhain „TOOL DEF 2“),
# beim letzten keins; Haken aus: keine Vorwahl; an der Drehmaschine nie.

zwei = pp.programm([tasche, bohren], pp.steuerung("fanuc"), fraese, "V").zeilen
k = zwei.index("T3 M6") if "T3 M6" in zwei else -1
pruefe(
    k > 0 and zwei[k + 1] == "T2" and zwei.count("T2") == 1, f"Fanuc Vorwahl: {zwei[k - 1 : k + 3]}"
)
ohne_v = pp.programm(
    [tasche, bohren], pp.steuerung("fanuc", {"werkzeug_vorwahl": False}), fraese, "V"
)
pruefe("T2" not in ohne_v.zeilen, "Vorwahl trotz Haken aus")
p_hv = pp.programm([tasche, bohren], pp.steuerung("heidenhain"), fraese, "V")
s_hv = [re.sub(r"^\d+ ", "", x) for x in p_hv.zeilen]
k = s_hv.index("TOOL CALL 3 Z S2000") if "TOOL CALL 3 Z S2000" in s_hv else -1
pruefe(k > 0 and s_hv[k + 1] == "TOOL DEF 2", f"Heidenhain Vorwahl: {s_hv[k - 1 : k + 3]}")
pruefe(
    not pp.nachlesen(p_hv, pp.steuerung("heidenhain"), fraese)[0], "Heidenhain Vorwahl nachgelesen"
)
pruefe(
    not any(
        x == "T2" for x in pp.programm([tasche, bohren], pp.steuerung("fanuc"), dreh, "V").zeilen
    ),
    "Vorwahl an der Drehmaschine",
)
# Warten, bis die Spindel läuft (die Hochlaufzeit an der Maschine): GRBL, LinuxCNC, Mach von
# selbst „G4 P2.000“ nach M3; Fanuc erst mit dem Haken, dann „G4 X2.000“ (X mit Punkt: Sekunden);
# Siemens „G4 F2.000“; Heidenhain Zyklus 9. Ohne Hochlaufzeit ein Hinweis statt einer Wartezeit.
hoch = pp.Maschineninfo("Fräse")
hoch.hochlauf = {"haupt": 2.0}
for kennung, soll in (("linuxcnc", "G4 P2.000"), ("grbl", "G4 P2.000"), ("mach", "G4 P2.000")):
    z_h = pp.programm([tasche], pp.steuerung(kennung), hoch, "H").zeilen
    k = z_h.index("M3 S2000") if "M3 S2000" in z_h else -1
    pruefe(k > 0 and z_h[k + 1] == soll, f"{kennung} Hochlauf: {z_h[k : k + 3]}")
pruefe(
    "G4 X2.000" not in pp.programm([tasche], pp.steuerung("fanuc"), hoch, "H").zeilen, "Fanuc aus"
)
an = {"hochlauf_warten": True}
for kennung, soll in (("fanuc", "G4 X2.000"), ("mazak", "G4 X2.000"), ("siemens", "G4 F2.000")):
    z_h = pp.programm([tasche], pp.steuerung(kennung, an), hoch, "H").zeilen
    pruefe(soll in z_h, f"{kennung} Hochlauf an: {z_h}")
z_h = [
    re.sub(r"^\d+ ", "", x)
    for x in pp.programm([tasche], pp.steuerung("heidenhain", an), hoch, "H").zeilen
]
pruefe("CYCL DEF 9.1 V.ZEIT 2" in z_h, f"Heidenhain Hochlauf: {z_h}")
null = pp.Maschineninfo("Fräse")
null.hochlauf = {"haupt": 0.0}  # die Spindel ist da, ihre Hochlaufzeit nicht eingetragen
ohne_h = pp.programm([tasche], pp.steuerung("linuxcnc"), null, "H")
pruefe(
    not any(x.startswith("G4") for x in ohne_h.zeilen)
    and any("Hochlaufzeit" in h for h in ohne_h.hinweise),
    f"ohne Hochlaufzeit: {ohne_h.hinweise}",
)
# Eine Vorlage geleert (Tiefbohren im ISO-Modus): die anderen gelten weiter, G98/G99 bleiben.
teil_b = pp.programm([bohren], pp.steuerung("siemens", {"tiefbohren": ""}), fraese, "B").zeilen
pruefe(
    "CYCLE81(5.000,2.000,0,-8.000)" in teil_b
    and any(x.startswith("G83 ") for x in teil_b)
    and "G98" in teil_b,
    f"Siemens ohne Tiefbohr-Vorlage: {teil_b}",
)
lcnc_b = pp.programm([bohren], pp.steuerung("linuxcnc"), fraese, "B").zeilen
pruefe(
    any(x.startswith("G83 ") and "Q5.000" in x for x in lcnc_b) and "G98" in lcnc_b,
    f"LinuxCNC Bohrzyklen: {lcnc_b}",
)
# An der Drehmaschine ausgeschrieben (Siemens kennt G81 nur im ISO-Modus, Fanuc-Drehmaschinen
# haben kein G81, LinuxCNC bohrte in G18 längs Y): X im Durchmesser, Verweilen wie die Steuerung.
for kennung in ("siemens", "fanuc", "linuxcnc"):
    dreh_b = pp.programm([bohren], pp.steuerung(kennung), dreh, "B").zeilen
    nach_kopf = dreh_b[next(i for i, x in enumerate(dreh_b) if x.startswith("M3")) :]
    woerter_b = " ".join(x for x in nach_kopf if not x.startswith(("(", ";"))).split()
    pruefe(
        not set(woerter_b) & {"G80", "G81", "G82", "G83", "G85", "G98", "G99"}
        and "G0 X20.000 Y10.000" in dreh_b
        and "G1 Z-8.000 F120.000" in dreh_b,
        f"{kennung} Drehmaschine Bohren: {dreh_b}",
    )
# Eine Drehmaschine ohne Y: „Y0“ fällt weg, ein anderes Y bleibt (Alarm statt falscher Stelle) –
# mit Hinweis.
ohne_y = pp.Maschineninfo("Drehmaschine", True, True, {"C": "C4"}, {1: "3"})
ohne_y.linear = {"X", "Z"}
mitte = dataclasses.replace(
    bohren,
    befehle=[C("G0", {"X": 0.0, "Y": 0.0, "Z": 5.0}), C("G81", {"X": 0.0, "Y": 0.0, "Z": -8.0, "R": 2.0, "F": 2.0})],
)  # fmt: skip
p_my = pp.programm([mitte], pp.steuerung("siemens"), ohne_y, "Y")
pruefe(
    not any(" Y" in x for x in p_my.zeilen if not x.startswith(";")) and not p_my.hinweise,
    f"Y0 ohne Y-Achse: {p_my.zeilen[-12:]} {p_my.hinweise}",
)
# Eine Fräse mit anders benannter Achse („Hub“ statt Z): nichts fällt weg, auch nicht Z0.
hub = pp.Maschineninfo("Fräse")
hub.linear = {"X", "Y", "H"}
z_hub = pp.programm([mitte], pp.steuerung("linuxcnc"), hub, "H").zeilen
pruefe(
    any(" Y0.000" in x for x in z_hub)
    and not pp.programm([mitte], pp.steuerung("linuxcnc"), hub, "H").hinweise,
    f"Fräse ohne Z-Name: {z_hub[-8:]}",
)
p_y5 = pp.programm([bohren], pp.steuerung("siemens"), ohne_y, "Y")
pruefe(any("keine Y-Achse" in h for h in p_y5.hinweise), f"Y10 ohne Y-Achse: {p_y5.hinweise}")
gewinde_d = pp.Abschnitt(
    "Gewinde", 4, 255.0, False, "None",
    [C("G0", {"X": 0.0, "Z": 24.0}), C("G84", {"X": 0.0, "Z": 6.5, "R": 24.0, "S": 255.0, "F": 1.5}),
     C("G80")],
    "M10",
)  # fmt: skip
p_gd = pp.programm([gewinde_d], pp.steuerung("siemens"), dreh, "G")
pruefe(
    not any("G84" in x or "CYCLE84" in x for x in p_gd.zeilen if not x.startswith(";"))
    and any("Drehmaschine" in h for h in p_gd.hinweise),
    f"Gewinde an der Drehmaschine: {p_gd.zeilen[-8:]} {p_gd.hinweise}",
)
# LinuxCNC mit „synchron“: G33.1 längs Z auch an der Drehmaschine, X im Durchmesser.
gewinde_x = dataclasses.replace(
    gewinde_d,
    befehle=[C("G0", {"X": 0.0, "Z": 24.0}),
             C("G84", {"X": 5.0, "Z": 6.5, "R": 24.0, "S": 255.0, "F": 1.5}), C("G80")],
)  # fmt: skip
z_lg = pp.programm(
    [gewinde_x], pp.steuerung("linuxcnc", {"gewinde_synchron": True}), dreh, "G"
).zeilen
k = z_lg.index("G33.1 Z6.500 K1.500") if "G33.1 Z6.500 K1.500" in z_lg else -1
pruefe(
    k > 2 and z_lg[k - 3] == "G0 X10.000",
    f"LinuxCNC G33.1 an der Drehmaschine: {z_lg[k - 3 : k + 2]}",
)


# Der Nullpunkt aus dem Job (Fixtures): vorbelegt an (Heidenhain aus); am Anfang und in jedem Einstieg vor
# dem Wechselpunkt, je Steuerung ihr Befehl – Siemens ab dem fünften G505 (G58 ist dort axial),
# Fanuc G54.1 P, Haas G154 P, Mach G59 P, Heidenhain Zyklus 247; GRBL kennt nach G59 keinen.
def mit_nullpunkt(*register):
    return [dataclasses.replace(a, nullpunkte=register) for a in (tasche, bohren)]


oben = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 250.0})
aus_n = pp.programm(
    mit_nullpunkt("G54"), pp.steuerung("linuxcnc", {"nullpunkt_setzen": False}), oben, "N"
).zeilen
pruefe("G54" not in aus_n, f"Nullpunkt ohne Haken: {aus_n}")
pruefe(
    "G54" in pp.programm(mit_nullpunkt("G54"), pp.steuerung("linuxcnc"), oben, "N").zeilen
    and not any("247" in x for x in pp.programm(mit_nullpunkt("G54"), pp.steuerung("heidenhain"), oben, "N").zeilen),
    "Nullpunkt vorbelegt an (Heidenhain aus)",
)  # fmt: skip
an_n = {"nullpunkt_setzen": True}
z_n = pp.programm(mit_nullpunkt("G54"), pp.steuerung("linuxcnc", an_n), oben, "N").zeilen
k = z_n.index("G54") if "G54" in z_n else -1
pruefe(
    k > 0 and z_n[k + 1] == "G53 G0 Z250.000" and z_n.count("G54") == 2,
    f"LinuxCNC Nullpunkt je Einstieg vor dem Wechselpunkt: {z_n}",
)
pruefe("(Nullpunkt: G54)" in z_n, f"Nullpunkt im Kopf: {z_n[:12]}")
for kennung, register, soll in (
    ("siemens", "G56", "G56"),
    ("siemens", "G58", "G505"),
    ("siemens", "G59.1", "G507"),
    ("linuxcnc", "G59.2", "G59.2"),
    ("fanuc", "G59.2", "G54.1 P2"),
    ("fanuc", "G54.1 P3", "G54.1 P3"),
    ("mazak", "G59.1", "G54.1 P1"),
    ("haas", "G59.2", "G154 P2"),
    ("mach", "G59.2", "G59 P8"),
    ("grbl", "G55", "G55"),
):
    p_n = pp.programm(mit_nullpunkt(register), pp.steuerung(kennung, an_n), oben, "N")
    pruefe(soll in p_n.zeilen, f"{kennung} {register} → {soll}: {p_n.zeilen}")
    pruefe(not p_n.hinweise, f"{kennung} {register} Hinweis: {p_n.hinweise}")
    befunde_n = pp.nachlesen(p_n, pp.steuerung(kennung, an_n), oben)[0]
    pruefe(not befunde_n, f"{kennung} {register} nachgelesen: {[b.art for b in befunde_n]}")
k_s = pp.programm(mit_nullpunkt("G58"), pp.steuerung("siemens", an_n), oben, "N").zeilen
pruefe("; Nullpunkt: G58 – im Programm G505" in k_s, f"Siemens Kopf: {k_s[:6]}")
p_g = pp.programm(mit_nullpunkt("G59.1"), pp.steuerung("grbl", an_n), oben, "N")
pruefe(
    not any(x.startswith("G59") for x in p_g.zeilen) and any("G59.1" in h for h in p_g.hinweise),
    f"GRBL G59.1: {p_g.hinweise}",
)
p_m = pp.programm(mit_nullpunkt("G54", "G55"), pp.steuerung("linuxcnc", an_n), oben, "N")
pruefe(
    "G55" not in p_m.zeilen and any("G54, G55" in h for h in p_m.hinweise),
    f"mehrere Nullpunkte: {p_m.hinweise}",
)
p_hn = pp.programm(mit_nullpunkt("G55"), pp.steuerung("heidenhain", an_n), oben, "N")
s_hn = [re.sub(r"^\d+ ", "", x) for x in p_hn.zeilen]
k = (
    s_hn.index("CYCL DEF 247 BEZUGSPUNKT SETZEN ~")
    if "CYCL DEF 247 BEZUGSPUNKT SETZEN ~" in s_hn
    else -1
)
pruefe(
    k > 0 and s_hn[k + 1] == "  Q339=+2 ;BEZUGSPUNKT-NUMMER" and "M91" in s_hn[k + 2],
    f"Heidenhain Zyklus 247: {s_hn[k - 1 : k + 4]}",
)
pruefe(
    not pp.nachlesen(p_hn, pp.steuerung("heidenhain", an_n), oben)[0],
    "Heidenhain Zyklus 247 nachgelesen",
)

# --- Heidenhain im Klartext (P-2026-10-05-01; Manuel: „Heidenhain muss mit rein … vor allem
# iTNC 530“): Sätze wie im Programm einer iTNC 530 – BEGIN/END PGM wie die Datei, BLK FORM,
# TOOL CALL mit Drehzahl, M3 allein, L mit Vorzeichen, FMAX, CC/C, M91 zum Wechselpunkt; die
# Bohrzyklen ausgeschrieben (G98: zurück auf die Höhe davor, G99: auf R); Satznummern ab 0.

from camaddon import klartext as kt  # noqa: E402
from camaddon import programm_pruefen as prp  # noqa: E402

kreise = pp.Abschnitt(
    "Kreise",
    3,
    2000.0,
    False,
    "Flood",
    [
        C("G0", {"Z": 15.0}),
        C("G0", {"X": 10.0, "Y": 5.0}),
        C("G1", {"Z": -2.0, "F": 5.0}),
        C("G2", {"X": 20.0, "Y": 5.0, "I": 5.0, "J": 0.0, "F": 10.0}),
        C("G3", {"X": 20.0, "Y": 5.0, "I": -5.0, "J": 0.0}),  # Vollkreis
        C("G2", {"X": 25.0, "Y": 10.0, "Z": -4.0, "I": 5.0, "J": 0.0}),  # Schraube
        C("G0", {"Z": 15.0}),
    ],
    "Fräser Ø 12",
)
wp = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 0.0, "X": -200.0})
hh = pp.steuerung("heidenhain")
p_hh = pp.programm(
    [kreise, bohren], hh, wp, "Teil", datei="/x/Teil_1.h", rohteil=((0, 0, -20), (60, 40, 0))
)
z_hh = p_hh.zeilen
saetze_hh = [re.sub(r"^\d+ ", "", x) for x in z_hh]
pruefe(
    all(x.startswith(f"{i} ") for i, x in enumerate(z for z in z_hh if not z.startswith("  "))),
    f"Heidenhain Nummern: {z_hh[:3]}",
)
pruefe(
    saetze_hh[0] == "BEGIN PGM Teil_1 MM"
    and saetze_hh[-1] == "END PGM Teil_1 MM"
    and saetze_hh[-2] == "M30"
    and saetze_hh[1:3] == ["BLK FORM 0.1 Z X+0.000 Y+0.000 Z-20.000", "BLK FORM 0.2 X+60.000 Y+40.000 Z+0.000"],
    f"Heidenhain Anfang/Ende: {saetze_hh[:3]} … {saetze_hh[-2:]}",
)  # fmt: skip
k = saetze_hh.index("TOOL CALL 3 Z S2000") if "TOOL CALL 3 Z S2000" in saetze_hh else -1
nach_call = [x for x in saetze_hh[k + 1 : k + 4] if not x.startswith("TOOL DEF")]  # die Vorwahl
pruefe(k > 0 and nach_call[:2] == ["M3", "M8"], f"TOOL CALL: {saetze_hh[k - 2 : k + 4]}")
pruefe(
    "L Z+0.000 R0 FMAX M91" in saetze_hh and "L X-200.000 Z+0.000 R0 FMAX M91" in saetze_hh,
    f"Wechselpunkt M91: {saetze_hh[:16]}",
)
for satz in (
    "L Z-2.000 R0 F300",
    "CC X+15.000 Y+5.000",
    "C X+20.000 Y+5.000 DR- R0 F600",
    "C X+10.000 Y+5.000 DR+ R0",  # der Vollkreis in zwei Hälften
    # Die Schraube um den Pol (P-2026-10-25-73): von X20 Y5 um −90° nach X25 Y10, Z −2 → −4.
    "CC X+25.0000 Y+5.0000",
    "CP IPA-90 IZ-2.000 DR- R0",
):
    pruefe(satz in saetze_hh, f"Heidenhain fehlt „{satz}“")
pruefe(
    not any("Bogen" in h for h in p_hh.hinweise),
    f"Schraube trotzdem in Geraden: {p_hh.hinweise}",
)
# Ein Bogen über 0,005° (Sehne 0,0004 mm): gerundet stünden Anfang und Ende gleich – jede
# Steuerung führe einen Vollkreis. Er wird eine Gerade ohne Weg und entfällt (VR-13); ein Bogen
# über 359,995° bleibt der Vollkreis, der ihm am nächsten ist.
for grad, soll_g in ((0.005, None), (-0.005, "G2")):  # −0,005°: im Uhrzeigersinn 359,995°
    a_w = math.radians(180.0 - grad)
    bogen_w = pp.Abschnitt(
        "W", 1, 1000.0, False, "None",
        [C("G0", {"X": 20.0, "Y": 5.0, "Z": 5.0}), C("G1", {"Z": -2.0, "F": 5.0}),
         C("G2", {"X": 25.0 + 5.0 * math.cos(a_w), "Y": 5.0 + 5.0 * math.sin(a_w), "I": 5.0, "J": 0.0})],
    )  # fmt: skip
    z_bw = pp.programm([bogen_w], pp.steuerung("fanuc"), None, "W").zeilen
    quer_bw = [x[:2] for x in z_bw if x.startswith(("G1 X", "G2 ", "G1 Y"))]
    pruefe(quer_bw == ([soll_g] if soll_g else []), f"Bogen {grad}°: {z_bw[-8:]}")
# Eine Schraube mit kaum Drehung (0,005°) ist eine Gerade, kein „CP IPA+0“.
winzig = dataclasses.replace(
    kreise,
    befehle=[C("G0", {"X": 20.0, "Y": 5.0, "Z": 15.0}), C("G1", {"Z": -2.0, "F": 5.0}),
             C("G2", {"X": 20.0 - 5.0 * (1 - math.cos(math.radians(0.005))),
                      "Y": 5.0 + 5.0 * math.sin(math.radians(0.005)), "Z": -2.1, "I": 5.0, "J": 0.0})],
)  # fmt: skip
z_w = [re.sub(r"^\d+ ", "", x) for x in pp.programm([winzig], hh, wp, "W").zeilen]
pruefe(not any(x.startswith("CP ") for x in z_w), f"winzige Schraube: {z_w[-8:]}")
# Die Bohrzyklen als Zyklen der TNC (P-2026-10-25-65): G81 → 200 (eine Zustellung, Q204 zurück
# auf 5), G83 → 200 mit Q202 = 5, G85 → 201 (heraus im Vorschub, G99: Q204 0); je Loch M99.


def zyklus(nummer, name):
    k = (
        saetze_hh.index(f"CYCL DEF {nummer} {name} ~")
        if f"CYCL DEF {nummer} {name} ~" in saetze_hh
        else -1
    )
    if k < 0:
        return k, []
    ende = next(i for i in range(k + 1, len(saetze_hh)) if not saetze_hh[i].startswith("  "))
    return ende, [x.strip().split(" ;")[0] for x in saetze_hh[k + 1 : ende]]


ende, q = zyklus(200, "BOHREN")
pruefe(
    q[:7] == ["Q200=+0", "Q201=-10", "Q206=+120", "Q202=+10", "Q210=+0",
              "Q203=+2", "Q204=+3"]
    and saetze_hh[ende] == "CYCL CALL",
    f"Zyklus 200 (G81): {q} {saetze_hh[ende:ende + 2]}",
)  # fmt: skip
pruefe(
    "  Q202=+5 ;ZUSTELL-TIEFE ~" in saetze_hh and "L X+30.000 R0 FMAX M99" in saetze_hh,
    f"Zyklus 200 (G83): {saetze_hh}",
)
# Tieflochbohren: Q200 ist auch der Abstand, den die TNC nach dem Entspanen im Eilgang über der
# letzten Tiefe lässt (Zyklenhandbuch, Zyklus 200, Ablauf) – mit 0 setzte der Bohrer im Eilgang auf
# dem Grund auf. 0,5 mm Luft; R (2), Grund (−20) und Rückzug (5) bleiben. Nur mit mehreren Hüben.


def tief_werte(q_, r=2.0, z=-20.0, davor=5.0, art="G83"):
    """Die Q-Werte des Zyklus für ein Loch mit Zustellung `q_`, von der Höhe `davor`."""
    loch = [C("G0", {"X": 0.0, "Y": 0.0, "Z": davor}), C("G98")]
    loch += [C(art, {"X": 0.0, "Y": 0.0, "Z": z, "R": r, "Q": q_, "F": 2.0}), C("G80")]
    z_ = pp.programm([dataclasses.replace(bohren, befehle=loch)], hh, wp, "T").zeilen
    return {k_: float(w) for k_, w in re.findall(r"^  (Q\d+)=(\S+)", "\n".join(z_), re.MULTILINE)}


for q_hub, r_t, tief_t, davor_t, luft_t in (
    (5.0, 2.0, -20.0, 5.0, 0.5),
    (5.0, 2.0, -20.0, 2.0, 0.5),  # zurück nur bis R
    (22.0, 2.0, -20.0, 5.0, 0.0),  # ein Hub: nichts, worauf der Eilgang zurückkommt
    (0.2, 2.0, 1.6, 5.0, 0.0),  # flacher als die Luft
):
    w = tief_werte(q_hub, r_t, tief_t, davor_t)
    soll_t = (luft_t, r_t, tief_t, davor_t, q_hub)
    ist_t = (
        w["Q200"],
        w["Q203"] + w["Q200"],
        w["Q203"] + w["Q201"],
        w["Q203"] + w["Q204"],
        w["Q202"],
    )
    pruefe(
        all(abs(a - b) < 1e-6 for a, b in zip(ist_t, soll_t, strict=True)),
        f"Tiefbohren (Luft, R, Grund, Rückzug, Hub): {ist_t} statt {soll_t}",
    )
w = tief_werte(5.0, art="G73")  # Spanbrechen fährt nicht heraus: wie bisher
pruefe(w["Q200"] == 0.0 and w["Q203"] == 2.0 and w["Q201"] == -22.0, f"Spanbrechen: {w}")
ende, q = zyklus(201, "REIBEN")
pruefe(
    q == ["Q200=+0", "Q201=-8", "Q206=+60", "Q211=+0", "Q208=+60",
          "Q203=+2", "Q204=+0"],
    f"Zyklus 201 (G85): {q}",
)  # fmt: skip
# Ohne den Haken „Bohrzyklen der TNC“: ausgeschrieben wie bisher.
saetze_l = [
    re.sub(r"^\d+ ", "", x)
    for x in pp.programm(
        [bohren], pp.steuerung("heidenhain", {"bohrzyklen": False}), wp, "L"
    ).zeilen
]
for satz in (
    "L Z-8.000 R0 F120",  # G81
    "L Z-20.000 R0",  # G83 bis zur Tiefe
    "L Z-17.500 R0 FMAX",  # G83: im Eilgang bis knapp über die letzte Tiefe
    "L Z-6.000 R0 F60",  # G85 hinein …
):
    pruefe(satz in saetze_l, f"Heidenhain ausgeschrieben fehlt „{satz}“")
g85 = saetze_l.index("L Z-6.000 R0 F60") if "L Z-6.000 R0 F60" in saetze_l else -1
pruefe(saetze_l[g85 + 1] == "L Z+2.000 R0", f"G85 im Vorschub heraus: {saetze_l[g85:g85 + 3]}")
pruefe(
    not any(
        x.split()[0] in ("G0", "G1", "G2", "G3", "G81", "G83", "G85")
        for x in saetze_hh
        if x.strip()
    ),
    "Heidenhain: G-Code übrig",
)
befunde, saetze = pp.nachlesen(p_hh, hh, wp)
pruefe(not befunde and saetze > 10, f"Heidenhain nachgelesen: {[(b.art, b.satz) for b in befunde]}")
pruefe(
    pp.dateiname(job, hh).endswith(".h") and pp.dateiname(job, pp.steuerung("heidenhain_tnc640")).endswith(".h"),
    "Heidenhain Endung",
)  # fmt: skip
# Der Prüfer findet: einen falschen Kreis, eine springende Nummer, F fehlt, die Spindel steht.
kaputt = "\n".join(
    [
        "0 BEGIN PGM K MM",
        "1 TOOL CALL 1 Z S1000",
        "2 L X+0.000 Y+0.000 Z+5.000 R0 FMAX",
        "3 L Z-1.000 R0",
        "4 M3",
        "5 L X+10.000 R0 F100",
        "6 CC X+15.000 Y+0.000",
        "7 C X+15.000 Y+6.000 DR+ R0",
        "9 M30",
        "10 END PGM K MM",
    ]
)
arten = {b.art for b in kt.pruefe(kaputt).befunde}
pruefe(
    {prp.SPINDEL, prp.VORSCHUB, prp.KREIS, kt.NUMMER} <= arten,
    f"Klartext-Prüfer: {sorted(arten)}",
)
# An der Drehmaschine: der Hinweis, dass Klartext hier für Fräsen gebaut ist.
p_hd = pp.programm([kreise], hh, dreh, "W")
pruefe(
    any("Fräsmaschinen" in h for h in p_hd.hinweise), f"Heidenhain Drehmaschine: {p_hd.hinweise}"
)
print(ascii(f"Heidenhain: {len(z_hh)} Saetze, {saetze} nachgelesen"))


# --- Gewindebohren (P-2026-10-25-64): FreeCADs Gewinde schreibt in F die Steigung, in S die
# Drehzahl – der Vorschub ist ihr Produkt (bis dahin stand für M10 × 1,5 bei 255 1/min „F90“ da,
# die Steigung als mm/s). Siemens CYCLE84 (SDAC wie vorher), Fanuc M29 davor, Heidenhain Zyklus
# 207 mit M99/CYCL CALL und danach wieder M3; links (G74) die Steigung negativ.
def gewinde_abschnitt(g, rueckwaerts):
    return pp.Abschnitt(
        "Gewinde",
        4,
        255.0,
        rueckwaerts,
        "None",
        [
            C("G90"),
            C("G0", {"Z": 26.0}),
            C("G98"),
            C("G0", {"X": 60.0, "Y": 30.0, "Z": 24.0}),
            C(g, {"X": 60.0, "Y": 30.0, "Z": 6.5, "R": 24.0, "S": 255.0, "F": 1.5}),
            C("G80"),
            C("G0", {"Z": 26.0}),
        ],
        "M10",
    )


rechts, links = gewinde_abschnitt("G84", False), gewinde_abschnitt("G74", True)
g84 = "G84 X60.000 Y30.000 Z6.500 R24.000 F382.500"
for kennung in ("linuxcnc", "haas", "mach"):
    z_g = pp.programm([rechts], pp.steuerung(kennung), fraese, "G").zeilen
    pruefe(g84 in z_g and not any(x.startswith("M29") for x in z_g), f"{kennung} G84: {z_g}")
z_g = pp.programm([rechts], pp.steuerung("fanuc"), fraese, "G").zeilen
i_g = z_g.index(g84) if g84 in z_g else -1
pruefe(i_g > 0 and z_g[i_g - 1] == "M29 S255", f"Fanuc M29 vor G84: {z_g[i_g - 2 : i_g + 1]}")
z_g = pp.programm([rechts], pp.steuerung("siemens"), fraese, "G").zeilen
pruefe(
    "CYCLE84(24.000,24.000,0,6.500,,0.000,3,,1.500,0,255,255)" in z_g
    and not any(x.startswith("G84") for x in z_g),
    f"Siemens CYCLE84: {z_g}",
)
# Mazak (Series M): synchron als G84.2 / G84.3, F ist die Steigung (Handbuch 14-5-21).
z_m = pp.programm([rechts], pp.steuerung("mazak"), fraese, "G")
pruefe("G84.2 X60.000 Y30.000 Z6.500 R24.000 F1.5000" in z_m.zeilen, f"Mazak G84.2: {z_m.zeilen}")
pruefe(not pp.nachlesen(z_m, pp.steuerung("mazak"), fraese)[0], "Mazak nachgelesen")
z_m = pp.programm([links], pp.steuerung("mazak"), fraese, "G").zeilen
pruefe("G84.3 X60.000 Y30.000 Z6.500 R24.000 F1.5000" in z_m, f"Mazak G84.3: {z_m}")
z_g = pp.programm([links], pp.steuerung("siemens"), fraese, "G").zeilen
pruefe("CYCLE84(24.000,24.000,0,6.500,,0.000,4,,-1.500,0,255,255)" in z_g, f"links: {z_g}")
# „Gewindebohren synchron“ aus – für ein Ausgleichsfutter: Siemens CYCLE840, Fanuc ohne M29, Mazak
# G84 … H0 mit F = Steigung · Drehzahl, Heidenhain Zyklus 206 (danach kein M3: Er kehrt die
# Drehrichtung selbst um); LinuxCNC mit dem Haken an: G33.1 – G81 behält dabei G98.
aus = {"gewinde_synchron": False}
z_g = pp.programm([rechts], pp.steuerung("siemens", aus), fraese, "G").zeilen
pruefe("CYCLE840(24.000,24.000,0,6.500,,0.000,0,3,1,,1.500)" in z_g, f"Siemens CYCLE840: {z_g}")
z_g = pp.programm([rechts], pp.steuerung("fanuc", aus), fraese, "G").zeilen
pruefe(g84 in z_g and not any(x.startswith("M29") for x in z_g), f"Fanuc ohne M29: {z_g}")
z_g = pp.programm([rechts, links], pp.steuerung("mazak", aus), fraese, "G").zeilen
pruefe(
    "G84 Z6.500 R24.000 F382.500 H0" in z_g and "G74 Z6.500 R24.000 F382.500 H0" in z_g,
    f"Mazak mit Ausgleichsfutter: {z_g}",
)
z_g = pp.programm(
    [rechts, bohren], pp.steuerung("linuxcnc", {"gewinde_synchron": True}), fraese, "G"
).zeilen
k = z_g.index("G33.1 Z6.500 K1.500") if "G33.1 Z6.500 K1.500" in z_g else -1
pruefe(
    k > 0
    and z_g[k - 1] == "G0 Z24.000"
    and z_g[k + 1] == "G0 Z24.000"
    and "G98" in z_g
    and any(x.startswith("G81 ") for x in z_g),
    f"LinuxCNC G33.1: {z_g}",
)
pruefe(
    not pp.steuerung("haas").gewinde_waehlbar() and pp.steuerung("mazak").gewinde_waehlbar(),
    "Haken nur, wo er etwas ändert",
)
p_g = pp.programm([rechts], pp.steuerung("heidenhain", aus), fraese, "G")
saetze_g = [re.sub(r"^\d+ ", "", x) for x in p_g.zeilen]
k = (
    saetze_g.index("CYCL DEF 206 GEWINDEBOHREN NEU ~")
    if "CYCL DEF 206 GEWINDEBOHREN NEU ~" in saetze_g
    else -1
)
pruefe(
    k > 0
    and "  Q206=+382.5 ;VORSCHUB TIEFENZUST. ~" in saetze_g[k : k + 7]
    and saetze_g[k + 7] == "CYCL CALL"
    and saetze_g[k + 8] != "M3",
    f"Heidenhain 206: {saetze_g[k : k + 10]}",
)
pruefe(
    not pp.nachlesen(p_g, pp.steuerung("heidenhain", aus), fraese)[0], "Heidenhain 206 nachgelesen"
)
langsam = pp.Maschineninfo("Fräse")
langsam.drehzahl_max = 200.0  # über der Höchstdrehzahl: S und F im selben Maß
z_g = pp.programm([rechts], pp.steuerung("linuxcnc"), langsam, "G").zeilen
pruefe(any(x.startswith("G84") and x.endswith("F300.000") for x in z_g), f"begrenzt: {z_g}")
for g, abschnitt, m, q239 in (("G84", rechts, "M3", "+1.5"), ("G74", links, "M4", "-1.5")):
    p_g = pp.programm([abschnitt], hh, fraese, "G")
    saetze_g = [re.sub(r"^\d+ ", "", x) for x in p_g.zeilen]
    k = (
        saetze_g.index("CYCL DEF 207 GEW.-BOHREN GS NEU ~")
        if saetze_g.count("CYCL DEF 207 GEW.-BOHREN GS NEU ~")
        else -1
    )
    pruefe(
        k > 0
        and saetze_g[k + 1 : k + 6]
        == [
            "  Q200=+0 ;SICHERHEITS-ABST. ~",
            "  Q201=-17.5 ;TIEFE ~",
            f"  Q239={q239} ;GEWINDESTEIGUNG ~",
            "  Q203=+24 ;KOOR. OBERFLAECHE ~",
            "  Q204=+0 ;2. SICHERHEITS-ABST.",
        ]
        and saetze_g[k + 6 : k + 8] == ["CYCL CALL", m],
        f"Heidenhain {g}: {saetze_g[k - 2 : k + 9]}",
    )
    befunde, _n = pp.nachlesen(p_g, hh, fraese)
    pruefe(not befunde, f"Heidenhain {g} nachgelesen: {[(b.art, b.satz) for b in befunde]}")
    pruefe(
        not any(x.split()[0] in ("G84", "G74") for x in saetze_g if x.strip()),
        f"Heidenhain {g}: G-Code übrig",
    )

# --- F in G93: höchstens acht Ziffern (Fanuc, Mazak, Haas) -----------------------------------
# F = 1 ÷ Zeit stand mit fünf Stellen hinter dem Punkt da: F1736.36364 hat neun Ziffern, Fanuc und
# Mazak lesen acht (Alarm 003 „zu viele Ziffern“). Ein sehr kurzer Satz käme sogar über 99999.999.
F_ZEITEN = (0.5, 999.99999, 1736.36364, 9999.99999, 45000.0, 3.0e8)
F_KURZ = ["0.50000", "999.99999", "1736.3636", "10000.000", "45000.000", "99999.999"]
F_LANG = ["0.50000", "999.99999", "1736.36364", "9999.99999", "45000.00000", "300000000.00000"]
bahn_f = [C("G93"), C("G0", {"X": 40.0, "Z": 0.0, "C": 0.0})]
bahn_f += [
    C("G1", {"X": 40.0, "Z": -1.0 - i, "C": 5.0 * i, "F": wert / 60.0})
    for i, wert in enumerate(F_ZEITEN)
]
bahn_f.append(C("G94"))
rundum_f = pp.Abschnitt("Rundum", 1, 2000.0, False, "None", bahn_f, "Fräser Ø 6")
for kennung in ("fanuc", "mazak", "haas", "siemens", "linuxcnc"):
    programm_f = pp.programm(
        [rundum_f], pp.steuerung(kennung), pp.Maschineninfo("Drehmaschine"), "F"
    )
    saetze_f = [z for z in programm_f.zeilen if z.startswith("G1 ") and " F" in z]
    ist_f = [z.rpartition(" F")[2] for z in saetze_f]
    soll_f = F_LANG if kennung in ("siemens", "linuxcnc") else F_KURZ
    pruefe(ist_f == soll_f, f"{kennung}: F in G93 {ist_f}")

# --- Heidenhain: ein vollständiger Einstieg nach Werkzeugwechsel und Schwenken -----------------
# TOOL CALL und PLANE lassen offen, wo die Achsen stehen; nach dem Schwenken ist derselbe
# Zahlenwert ein anderer Ort. Bis P-2026-12-26 schrieb der Klartext nur, was sich gegenüber dem
# Stand davor änderte: In der zweiten Ebene mit demselben Loch X0 Y0 stand „CYCL CALL“ ohne Position.


def hh_loch(name, werkzeug, zyklus_, ebene_=None, lage=("X", "Y"), xy=(0.0, 0.0), tief=-20.0):
    """Ein Loch als Bearbeitung, gebohrt (G83) oder mit Gewinde (G84); `lage`: was die Bahn nennt."""
    wo = {a: w for a, w in zip(("X", "Y"), xy, strict=True) if a in lage}
    satz_ = {"Z": tief, "R": 3.0, **({"Q": 5.0, "F": 5.0} if zyklus_ == "G83" else {"F": 1.0})}
    if zyklus_ == "G84":
        satz_["S"] = 400.0
    befehle_ = [C("G90"), C("G0", {"Z": 26.0}), C("G98"), C("G0", wo), C(zyklus_, {**wo, **satz_})]
    befehle_ += [C("G80"), C("G0", {"Z": 26.0})]
    drehzahl_ = 2000.0 if zyklus_ == "G83" else 400.0
    return pp.Abschnitt(
        name, werkzeug, drehzahl_, False, "None", befehle_, f"W{werkzeug}", schwenkung=ebene_
    )


def hh_saetze(abschnitte_, maschine, **aenderung):
    """(Sätze ohne Nummer, Arten der Befunde beim Nachlesen) für die iTNC 530."""
    s_ = pp.steuerung("heidenhain", {"rohteil": False, **aenderung})
    p_ = pp.programm(abschnitte_, s_, maschine, "E")
    return ohne_nummer(p_.zeilen), [b.art for b in pp.nachlesen(p_, s_, maschine)[0]]


def hh_ebene(ort, c_):
    lage_ = FreeCAD.Placement(V(*ort), FreeCAD.Rotation(c_, 0.0, 90.0))
    return types.SimpleNamespace(
        ebene=lage_, rund={"A": 90.0, "C": c_}, hoehe=200.0, ueber=None, richtung=-1,
        richtung_achse="", versatz=None,
    )  # fmt: skip


nur_z = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 0.0})
seite_1, seite_2 = hh_ebene((50.0, 0.0, -20.0), 0.0), hh_ebene((100.0, 40.0, -20.0), 90.0)
z_e, arten_e = hh_saetze(
    [hh_loch("Seite 1", 1, "G83", seite_1), hh_loch("Seite 2", 1, "G83", seite_2)], nur_z
)
ab = [i for i, x in enumerate(z_e) if x.startswith("PLANE SPATIAL")]
pruefe(len(ab) == 2, f"zwei Ebenen: {z_e}")
for i in ab:
    ruf = next((k for k in range(i, len(z_e)) if "M99" in z_e[k] or "CYCL CALL" in z_e[k]), i)
    pruefe("L X+0.000 Y+0.000 R0 FMAX" in z_e[i:ruf], f"Loch ohne Position: {z_e[i : ruf + 1]}")
pruefe(not arten_e, f"zwei Ebenen nachgelesen: {arten_e}")
# Zwei Werkzeuge auf demselben Y: Die Bahn nennt nur X – in derselben Ebene kommt Y dazu, und F
# steht wieder da (für den Einstieg an der Marke). Nach dem Schwenken NIE: Das Y stammt aus der
# alten Ebene und wäre ein falscher Ort – dort meldet es das Nachlesen.
fraesen_1 = pp.Abschnitt(
    "Nut 1", 1, 2000.0, False, "None",
    [C("G0", {"Z": 26.0}), C("G0", {"X": 6.0, "Y": 7.0}), C("G1", {"Z": -1.0, "F": 5.0})], "W1",
)  # fmt: skip
fraesen_2 = dataclasses.replace(
    fraesen_1, name="Nut 2", werkzeug=2,
    befehle=[C("G0", {"Z": 26.0}), C("G0", {"X": 6.0}), C("G1", {"Z": -1.0, "F": 5.0})],
)  # fmt: skip
z_y, arten_y = hh_saetze([fraesen_1, fraesen_2], nur_z)
ab_2 = z_y[max(i for i, x in enumerate(z_y) if x.startswith("TOOL CALL 2")) :]
pruefe(
    "L X+6.000 Y+7.000 R0 FMAX" in ab_2 and "L Z-1.000 R0 F300" in ab_2 and not arten_y,
    f"zweites Werkzeug auf demselben Y: {arten_y} {ab_2}",
)
# Der Wechselpunkt gehört nicht zur Bahn: Steht er mit X und Y da, kam als Y seine Zahl (500) in den
# Satz (Werkstückkoordinaten) oder keine (Maschinenkoordinaten) – nie die des Jobs.
for wks_ in (True, False):
    wechsel_ = pp.Maschineninfo(
        "Fräse", wechselpunkt={"X": 300.0, "Y": 500.0, "Z": 400.0}, wechsel_wks=wks_
    )
    z_y, arten_y = hh_saetze([fraesen_1, fraesen_2], wechsel_)
    ab_2 = z_y[max(i for i, x in enumerate(z_y) if x.startswith("TOOL CALL 2")) :]
    pruefe(
        "L X+6.000 Y+7.000 R0 FMAX" in ab_2 and prp.EINSTIEG not in arten_y,
        f"Wechselpunkt statt Job ergänzt (WKS {wks_}): {arten_y} {ab_2}",
    )
z_y, arten_y = hh_saetze(
    [fraesen_1, dataclasses.replace(fraesen_2, werkzeug=1, schwenkung=seite_1)], nur_z
)
ab_2 = z_y[max(i for i, x in enumerate(z_y) if x.startswith("PLANE SPATIAL")) :]
pruefe(
    "L X+6.000 R0 FMAX" in ab_2 and not any("Y+7.000" in x for x in ab_2),
    f"Y aus der alten Ebene ergänzt: {ab_2}",
)
pruefe(arten_y == [prp.EINSTIEG], f"fehlendes Y nach dem Schwenken nicht gemeldet: {arten_y}")
# Auch G91 zählt nach dem Schwenken nicht vom Punkt der alten Ebene aus weiter.
kette = [C("G0", {"Z": 26.0}), C("G91"), C("G0", {"X": 5.0, "Y": 5.0}), C("G90")]
fraesen_3 = dataclasses.replace(fraesen_2, werkzeug=1, befehle=[*kette, fraesen_1.befehle[-1]])
z_y, arten_y = hh_saetze([fraesen_1, fraesen_3], nur_z)
pruefe("L X+11.000 Y+12.000 R0 FMAX" in z_y and not arten_y, f"G91 in einer Ebene: {arten_y} {z_y}")
z_y, arten_y = hh_saetze([fraesen_1, dataclasses.replace(fraesen_3, schwenkung=seite_1)], nur_z)
pruefe(
    not any("X+11.000" in x for x in z_y) and arten_y == [prp.EINSTIEG],
    f"G91 aus der alten Ebene gerechnet: {arten_y} {z_y}",
)
pruefe("X, Y" in pp.nachgelesen_text([prp.Befund(prp.EINSTIEG, 3, "CYCL CALL")], 9), "Befundtext")
# Die TNC kennt nur einen „zuletzt definierten“ Zyklus: Dieselbe Bohrung um ein Gewinde herum rief
# der Bohrer mit dem Gewindezyklus auf, dasselbe Gewinde um eine andere Bohrung herum der
# Gewindebohrer mit dem Bohrzyklus. Mit und ohne Marken: jeder Ruf mit dem Zyklus seines Werkzeugs.
orte = ((10.0, 10.0), (60.0, 10.0))
for tiefen, marken_ in (((-20.0, -20.0), True), ((-20.0, -24.0), True), ((-20.0, -20.0), False)):
    folge_ = []
    for ort, tief_b in zip(orte, tiefen, strict=True):
        folge_.append(hh_loch(f"Bohren {ort[0]:.0f}", 1, "G83", xy=ort, tief=tief_b))
        folge_.append(hh_loch(f"Gewinde {ort[0]:.0f}", 2, "G84", xy=ort, tief=-15.0))
    z_z, arten_z = hh_saetze(folge_, nur_z, marken=marken_)
    werkzeug_z = zyklus_z = None
    rufe = []
    for x in z_z:
        if x.startswith("TOOL CALL "):
            werkzeug_z = int(x.split()[2])
        elif x.startswith("CYCL DEF 2"):
            zyklus_z = int(x.split()[2])
        elif "M99" in x or x == "CYCL CALL":
            rufe.append((werkzeug_z, zyklus_z))
    pruefe(rufe == [(1, 200), (2, 207)] * 2, f"Zyklus eines anderen Werkzeugs {tiefen}: {rufe}")
    pruefe(not arten_z, f"Bohren und Gewinde {tiefen} nachgelesen: {arten_z}")
fremder = """0 BEGIN PGM K MM
1 TOOL CALL 2 Z S400
2 M3
3 L X+0.000 Y+0.000 Z+5.000 R0 FMAX
4 CYCL DEF 207 GEW.-BOHREN GS NEU ~
  Q200=+0 ;SICHERHEITS-ABST.
5 CYCL CALL
6 TOOL CALL 1 Z S2000
7 M3
8 L Z+5.000 R0 FMAX
9 CYCL DEF 32.0 TOLERANZ
10 L X+9.000 Y+0.000 R0 FMAX M99
11 M30
12 END PGM K MM"""
gemeldet = [(b.art, b.zeile) for b in kt.pruefe(fremder).befunde]
pruefe(gemeldet == [(prp.ZYKLUS, 11)], f"Zyklus von vor dem Wechsel nicht gemeldet: {gemeldet}")

# --- „Siemens 840D (alt)“: ohne das, was die 840D vor SINUMERIK Operate nicht kennt -----------
# Zyklenhandbuch 11/2006: CYCLE800 mit 15 Werten (ein Wert zu viel: Alarm 12340); CTOL, WORKPIECE
# und die Messzyklen mit Werten in der Klammer gibt es dort nicht. Alles andere wie „Siemens 840D“.
neu_s, alt_s = pp.STEUERUNGEN["siemens"], pp.STEUERUNGEN["siemens_alt"]
pruefe(pp.VORGABE == "linuxcnc" and neu_s.name == "Siemens 840D", "Vorwahl oder Siemens geändert")
pruefe(list(pp.STEUERUNGEN)[1:3] == ["siemens", "siemens_alt"], f"Reihe: {list(pp.STEUERUNGEN)}")
pruefe(
    [g.kennung for g in neu_s.glaetten_an()] == ["g64", "g642", "ctol", "soft"], "Siemens glätten"
)
teile_a = [
    pp.Abschnitt("Fräsen Ø 6", 1, 2000.0, False, "None", list(fraesen_1.befehle), "Fräser Ø 6"),
    hh_loch("Bohren Ø 5", 2, "G83"),
    pp.Abschnitt(
        "Schräge",
        1,
        2000.0,
        False,
        "None",
        list(fraesen_1.befehle),
        "Fräser Ø 6",
        schwenkung=seite_1,
    ),
]
info_a = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 0.0})
programme_a = {
    k_: pp.programm(teile_a, pp.steuerung(k_), info_a, "Größe", rohteil=((0, 0, -9), (50, 40, 0)))
    for k_ in ("siemens", "siemens_alt")
}
neu_a, alt_a = (programme_a[k_].zeilen for k_ in ("siemens", "siemens_alt"))
zyklus_neu, zyklus_alt = (
    [x for x in z_ if x.startswith("CYCLE800(") and x != "CYCLE800()"] for z_ in (neu_a, alt_a)
)
pruefe(
    len(zyklus_neu) == len(zyklus_alt) == 1
    and zyklus_neu[0].count(",") == 15
    and zyklus_alt[0] == zyklus_neu[0].removesuffix(",1)") + ")",
    f"CYCLE800: {zyklus_neu} / {zyklus_alt}",
)
fremd_a = [x for x in alt_a if re.match(r"CTOL|WORKPIECE|CYCLE977|CYCLE832|COMPCAD", x)]
pruefe(not fremd_a, f"alte 840D: {fremd_a}")
pruefe(all(x.isascii() for x in alt_a), "alte 840D: Kommentar nicht in ASCII")
pruefe({"G64", "G642", "SOFT", "CYCLE800()"} <= set(alt_a), f"alte 840D: {alt_a[:12]}")
# Sonst Satz für Satz dasselbe Programm.
rest_neu = [pp.ascii_text(x) for x in neu_a if not re.match(r"CTOL|WORKPIECE|CYCLE800\(1", x)]
rest_alt = [x for x in alt_a if not x.startswith("CYCLE800(1")]
pruefe(rest_neu == rest_alt, f"alt weicht ab: {set(rest_neu) ^ set(rest_alt)}")
hinweise_a = {k_: [h for h in p_.hinweise if "CYCLE800" in h] for k_, p_ in programme_a.items()}
pruefe(not hinweise_a["siemens"] and len(hinweise_a["siemens_alt"]) == 1, f"Hinweis: {hinweise_a}")
befunde, _saetze = pp.nachlesen(programme_a["siemens_alt"], alt_s, info_a)
pruefe(not befunde, f"alte 840D nachgelesen: {[(b.art, b.satz) for b in befunde]}")
mit_832 = pp.steuerung("siemens_alt", {"glaetten": ["g64", "cycle832"], "toleranz": 0.02})
p_832 = pp.programm(teile_a[:1], mit_832, info_a, "A")
z_832 = p_832.zeilen
pruefe("CYCLE832(0.020)" in z_832, f"CYCLE832: {z_832[:8]}")
h_832 = [h for h in p_832.hinweise if "CYCLE832" in h]
pruefe(len(h_832) == 1 and h_832[0].startswith("CYCLE832(0.020) "), f"Hinweis CYCLE832: {h_832}")
pruefe(all(pp.glaetten_text("siemens_alt", g.kennung)[1] for g in alt_s.glaetten_angebot), "Texte")
pruefe(
    not any(getattr(alt_s, f_) for f_ in (*pp.MESSEN_SIEMENS, *pp.KORRIGIEREN_SIEMENS))
    and all(getattr(neu_s, f_) for f_ in (*pp.MESSEN_SIEMENS, *pp.KORRIGIEREN_SIEMENS)),
    "Messzyklen",
)

# --- Messstopp (Spezifikation Strategien 12.4): zum Messen an den Wechselpunkt ----------------
# Mit Wechselpunkt Z 150 (MKS) statt „G0 Z25“ der Weg dorthin, dann M5, M0, M3; an der Siemens
# mit „F_HOME“ als Befehl genau das; ohne Wechselpunkt bleibt „G0 Z25“.
from camaddon import messstopp as ms  # noqa: E402

messen = pp.Abschnitt(
    "Messstopp", 2, 900.0, False, "None", [C(z) for z in ms.zeilen(25.0, 900.0)], "Bohrer"
)
mit_wp = pp.Maschineninfo("Fräse")
mit_wp.wechselpunkt = {"Z": 150.0}
z_lcnc = pp.programm([bohren, messen], pp.steuerung("linuxcnc"), mit_wp, "M").zeilen
k = z_lcnc.index("(MESSSTOPP)") if "(MESSSTOPP)" in z_lcnc else -1
MSG = "(MSG, Messstopp: messen, dann NC-Start)"  # LinuxCNC zeigt die Meldung in der Oberfläche
pruefe(
    z_lcnc[k + 1 : k + 6] == ["G53 G0 Z150.000", "M5", "M9", MSG, "M0"], f"Messstopp: {z_lcnc[k:]}"
)
# Nach dem Halt kein rohes „M3“: Die Spindel schaltet die nächste Bearbeitung ein (P-2026-10-18-54).
pruefe(
    not any(x == "M3" or x.startswith("M3 ") for x in z_lcnc[k:]), f"Messstopp, M3: {z_lcnc[k:]}"
)
pruefe(ms.zeilen(25.0, 900.0, kuehlung="Flood")[-1] == "M8", "Messstopp: Kühlung wieder an")
# … im Programm aber nicht roh: Die nächste Bearbeitung schaltet ihre Kühlart selbst ein (H5) – an
# der Haas mit innen M88, kein M8 aus dem Einrichtblatt dazwischen.
messen_k = dataclasses.replace(
    messen, befehle=[C(z) for z in ms.zeilen(25.0, 900.0, kuehlung="Flood")]
)
danach = dataclasses.replace(tasche, werkzeug=2, kuehlung="innen")
z_mk = pp.programm([bohren, messen_k, danach], pp.steuerung("haas"), mit_wp, "M").zeilen
k = z_mk.index("M0") if "M0" in z_mk else -1
pruefe(k > 0 and "M8" not in z_mk[k:] and "M88" in z_mk[k:], f"nach dem Messstopp: {z_mk[k:]}")
# Tür auf und zu je Steuerung (W-023; Manuel: „es muss variabel bleiben“): vor M0 auf, danach zu.
mit_tuer = pp.steuerung("linuxcnc", {"tuer_auf": "M80\nM81", "tuer_zu": "M82"})
z_tuer = pp.programm([bohren, messen], mit_tuer, fraese, "M").zeilen
k = z_tuer.index("(MESSSTOPP)") if "(MESSSTOPP)" in z_tuer else -1
pruefe(
    z_tuer[k + 2 : k + 9] == ["M5", "M9", "M80", "M81", MSG, "M0", "M82"],
    f"Messstopp Tür: {z_tuer[k:k + 9]}",
)
fhome = pp.steuerung("siemens", {"wechselpunkt_mks": "F_HOME"})
z_sie = pp.programm([bohren, messen], fhome, mit_wp, "M").zeilen
k = z_sie.index("; MESSSTOPP") if "; MESSSTOPP" in z_sie else -1
pruefe(z_sie[k + 1 : k + 3] == ["F_HOME", "M5"], f"Siemens F_HOME: {z_sie[k:]}")
# Siemens: die Meldung in der Meldezeile vor dem Halt, nach dem Start weg.
k = z_sie.index("M0") if "M0" in z_sie else -1
pruefe(
    z_sie[k - 1 : k + 2] == ['MSG("Messstopp: messen, dann NC-Start")', "M0", "MSG()"],
    f"Siemens MSG: {z_sie[k - 2 : k + 3]}",
)
# Siemens fährt den Wechselpunkt mit „SUPA D0“ – D0 schaltet die Korrektur ab: Folgt kein Wechsel
# (Sprungmarken aus, dasselbe Werkzeug fräst weiter), schaltet der nächste Satz mit Z „D1“ wieder
# ein (P-2026-10-04-51); mit Wechsel kommt D1 mit M6, kein „D1“ dazu.
weiter = dataclasses.replace(tasche, name="Weiter", werkzeug=2)
ohne_marken = pp.steuerung("siemens", {"marken": False})
z_d1 = pp.programm([bohren, messen, weiter], ohne_marken, mit_wp, "M").zeilen
k = z_d1.index("; MESSSTOPP") if "; MESSSTOPP" in z_d1 else -1
nach_stopp = [x for x in z_d1[k:] if x.startswith(("G0", "G1")) and " Z" in x and "SUPA" not in x]
pruefe(
    k >= 0 and z_d1[k + 1].startswith("G0 SUPA D0") and nach_stopp and " D1 " in nach_stopp[0],
    f"Siemens nach SUPA D0 ohne D1: {z_d1[k:k + 12]}",
)
pruefe(sum(" D1" in x for x in z_d1) == 1, f"D1 zu oft: {[x for x in z_d1 if 'D1' in x]}")
z_ohne = pp.programm([bohren, messen], pp.steuerung("linuxcnc"), fraese, "M").zeilen
k = z_ohne.index("(MESSSTOPP)") if "(MESSSTOPP)" in z_ohne else -1
pruefe(z_ohne[k + 1] == "G0 G43 H2 Z25.000", f"ohne Wechselpunkt: {z_ohne[k:]}")

# Messen statt Halt (Plan C3b): Trägt der Messstopp ein Messmerkmal und kennt die Steuerung Taster
# und Zyklus, wechselt sie den Taster ein und misst – kein M0; die nächste Bearbeitung wechselt ihr
# Werkzeug neu ein, auch wenn es dasselbe ist wie vor dem Messen. Ohne Taster bleibt der Halt.
from camaddon import messen as mn  # noqa: E402

merkmal_t = mn.Merkmal(mn.TASCHE, 0.0, 0.0, laenge_x=59.4, laenge_y=39.4, z_oben=-1.0, z_mess=-8.5)
mit_merkmal = ms.zeilen(25.0, 900.0)
mit_merkmal.insert(1, ms.merkmal_zeile(merkmal_t, 0.02))
messen_m = pp.Abschnitt("Messstopp", 2, 900.0, False, "None", [C(z) for z in mit_merkmal], "Bohrer")
weiter_2 = dataclasses.replace(tasche, name="Weiter", werkzeug=2)
mit_taster = pp.steuerung(
    "linuxcnc",
    {
        "taster": "99",
        "taster_ein": "M64 P0",
        "messen_tasche": "O<messen_tasche> CALL [{x}] [{y}] [{lx}] [{ly}] [{z}] [{tol}]",
        "taster_aus": "M65 P0",
    },
)
z_t = pp.programm([bohren, messen_m, weiter_2], mit_taster, fraese, "M").zeilen
k = z_t.index("(MESSSTOPP)") if "(MESSSTOPP)" in z_t else -1
aufruf = "O<messen_tasche> CALL [0.000] [0.000] [59.400] [39.400] [-8.500] [0.020]"
nach_t = z_t[k:]
pruefe(
    k >= 0 and aufruf in nach_t and "M0" not in nach_t and "M64 P0" in nach_t,
    f"Messen mit Taster: {nach_t[:14]}",
)
i = nach_t.index(aufruf) if aufruf in nach_t else 0
# An der 4. Achse (Z 0 oben auf dem Mantel, Abschnitt.mantel): die Messsätze zählen vom selben
# Nullpunkt wie die Bahn – Z um den Radius tiefer, X und Y wie im Job (Zweifler 2026-11-15).
vierte = pp.Maschineninfo("4. Achse", rundachsen={"A": "A"})
mantel_m = [dataclasses.replace(a_, mantel=30.0) for a_ in (bohren, messen_m, weiter_2)]
z_mantel = pp.programm(mantel_m, mit_taster, vierte, "M").zeilen
aufruf_mantel = "O<messen_tasche> CALL [0.000] [0.000] [59.400] [39.400] [-38.500] [0.020]"
pruefe(aufruf_mantel in z_mantel, f"Messen an der 4. Achse: {[x for x in z_mantel if 'CALL' in x]}")
z_ohne_vierte = pp.programm(mantel_m, mit_taster, fraese, "M").zeilen
pruefe(aufruf in z_ohne_vierte, "Messen ohne 4. Achse verschoben")
pruefe(
    any("T99" in x for x in nach_t[:i]) and any("T2" in x for x in nach_t[i:]),
    f"Taster ein-, T2 wieder eingewechselt: {nach_t[:i + 8]}",
)
# Die Zyklen je Steuerung (Handbücher, Plan C3b): Siemens CYCLE977 mit der Parameterfolge der
# PROC-Zeile (S_STA1 0, dann vier leere bis S_NMSP 1), danach die eigene Abfrage über _OVR;
# Renishaw P9812 je Achse nur mit H; Heidenhain 423 mit Q309=1 und Q330=0.
for kennung, erwartet in (
    ("siemens", 'CYCLE977(5,,,1,,59.400,39.400,2,1,0,,,,,1,"",,0,0,0,0,0,1,0,,1,0)'),
    ("siemens", "IF (ABS(_OVR[16])>0.020) OR (ABS(_OVR[17])>0.020) GOTOF MESSEN_AUS1"),
    ("fanuc", "G65 P9812 X59.400 H0.020"),
    ("haas", "G65 P9812 Y39.400 H0.020"),
    ("heidenhain_tnc640", "Q309=+1 ;PGM-STOP BEI FEHLER ~"),
    ("heidenhain_tnc640", "Q284=+59.420 ;GROESSTMASS 1. SEITE ~"),
):
    z_k = pp.programm(
        [bohren, messen_m, weiter_2], pp.steuerung(kennung, {"taster": "99"}), fraese, "M"
    ).zeilen
    # (Heidenhain nummeriert die Sätze und rückt die Zeilen eines Zyklus ein.)
    i_k = next((i for i, x in enumerate(z_k) if "TCH PROBE" in x or "CYCLE977" in x), 0)
    pruefe(
        any(x.strip().endswith(erwartet) for x in z_k),
        f"{kennung}: „{erwartet}“ fehlt: {z_k[i_k - 3:i_k + 6]}",
    )
    pruefe("M0" not in z_k or kennung == "siemens", f"{kennung}: Halt trotz Taster")
z_ohne_t = pp.programm([bohren, messen_m, weiter_2], pp.steuerung("linuxcnc"), fraese, "M").zeilen
pruefe("M0" in z_ohne_t and not any("CALL" in x for x in z_ohne_t), "ohne Taster kein Halt")
# Mit Korrektur (Manuel: „ja mach das so“): Siemens CYCLE977 Nut in X mit Werkzeugkorrektur (203,
# S_KNUM1 1, S_TNAME, S_TDIF 0,5), ohne eigene Abfrage; Renishaw X mit T2 U0.5, Y nur geprüft.
mit_korr = ms.zeilen(25.0, 900.0)
mit_korr.insert(1, ms.merkmal_zeile(merkmal_t, 0.02, korrigieren=2))
messen_k = pp.Abschnitt("Messstopp", 2, 900.0, False, "None", [C(z) for z in mit_korr], "Bohrer")
# Der Zyklus korrigiert nur zwischen zwei Schnitten desselben Werkzeugs mit G41/G42.
ring = [C("G0", {"X": 50.0, "Y": 55.0, "Z": 25.0}), C("G1", {"Z": 10.0, "F": 5.0})]
ring += [C("(KOMP ANFANG G41 X50.0 Y40.0)"), C("G1", {"X": 50.0, "Y": 46.0, "Z": 10.0, "F": 9.0})]
for x_r, y_r in ((60.0, 40.0), (60.0, 20.0), (40.0, 20.0), (40.0, 40.0), (50.0, 40.0)):
    ring += [C(f"(KOMP X{x_r} Y{y_r})"), C("G1", {"X": x_r, "Y": y_r + 6.0, "Z": 10.0, "F": 9.0})]
ring += [C("(KOMP ENDE X50.0 Y55.0)"), C("G1", {"X": 50.0, "Y": 55.0, "Z": 10.0, "F": 9.0})]
schnitt_k1 = pp.Abschnitt("Schnitt 1", 2, 900.0, False, "None", ring, "Fräser")
schnitt_k2 = pp.Abschnitt("Schnitt 2", 2, 900.0, False, "None", ring, "Fräser")
z_sk = pp.programm(
    [schnitt_k1, messen_k, schnitt_k2], pp.steuerung("siemens", {"taster": "99"}), fraese, "M"
).zeilen
erwartet_sk = 'CYCLE977(203,,1,1,59.400,,,2,1,0,,,,1,1,"2",,0,0.5,0.020,-0.020,0,1,0,,1,1)'
pruefe(erwartet_sk in z_sk, f"Siemens mit Korrektur: {[x for x in z_sk if 'CYCLE977' in x]}")
pruefe(not any("_OVR" in x for x in z_sk), "Siemens mit Korrektur: eigene Abfrage")
z_fk = pp.programm(
    [schnitt_k1, messen_k, schnitt_k2], pp.steuerung("fanuc", {"taster": "99"}), fraese, "M"
).zeilen
pruefe(
    "G65 P9812 X59.400 T2 U0.5" in z_fk and "G65 P9812 Y39.400 H0.020" in z_fk,
    f"Renishaw mit Korrektur: {[x for x in z_fk if 'P981' in x]}",
)
# Heidenhain: derselbe Zyklus 423 mit Q330 = T2 (die TNC trägt die Abweichung in DR ein) und den
# Grenzen ±0,5 statt der Toleranz – angehalten nur bei einem groben Fehler.
for kennung in ("heidenhain", "heidenhain_tnc640"):
    z_hk = pp.programm(
        [schnitt_k1, messen_k, schnitt_k2], pp.steuerung(kennung, {"taster": "99"}), fraese, "M"
    ).zeilen
    for erwartet in ("Q330=+2 ;WERKZEUG", "Q284=+59.900 ;GROESSTMASS 1. SEITE ~"):
        pruefe(
            any(x.strip().endswith(erwartet) for x in z_hk),
            f"{kennung} mit Korrektur: „{erwartet}“ fehlt",
        )

# Ohne Taster sagt die Meldung am Halt das Sollmaß (Siemens MSG, ASCII: ± als „+-“).
z_msg = pp.programm([bohren, messen_m, weiter_2], pp.steuerung("siemens"), fraese, "M").zeilen
msg = next((x for x in z_msg if x.startswith('MSG("Messstopp')), "")
pruefe("Tasche 59" in msg and "39" in msg and "0" in msg.split("+-")[-1], f"Meldung: {msg}")

# An der Drehmaschine mit angetriebenem Werkzeug (Manuels CLX, Siemens): Der Messstopp schaltet
# den Antrieb aus („M3=5“ der Spindel 3), nicht die Hauptspindel („M5“); nach dem Halt schaltet die
# nächste Bearbeitung ihren Antrieb mit ihrer Drehzahl wieder ein (P-2026-10-18-54).
messen_dreh = pp.Abschnitt(
    "Messstopp", 1, 3000.0, False, "None", [C(z) for z in ms.zeilen(25.0, 2000.0)], "Fräser"
)
schlichten_dreh = dataclasses.replace(rundum, name="Rundum schlichten T1", drehzahl=2000.0)
z_dreh = pp.programm(
    [rundum, messen_dreh, schlichten_dreh], pp.steuerung("siemens"), dreh, "Welle"
).zeilen
k = z_dreh.index("; MESSSTOPP") if "; MESSSTOPP" in z_dreh else -1
nach = z_dreh[k:]
halt = nach.index("M0") if "M0" in nach else -1
pruefe(
    k >= 0 and "M3=5" in nach[:halt] and "M5" not in nach[:halt],
    f"Drehmaschine Messstopp aus: {nach[:halt + 1]}",
)
pruefe(
    halt >= 0 and "M3=3 S3=2000" in nach[halt:] and not any(x.startswith("M3 ") for x in nach),
    f"Drehmaschine nach dem Halt: {nach[halt:halt + 8]}",
)


# „Kühlung aus“ im Messstopp nur einmal (P-2026-12-12-11): Die Bearbeitung davor schaltet ihre
# Kühlung am Ende selbst aus – das rohe M9 der Messstopp-Zeilen stand danach noch einmal da
# („M9 / … / M5 / M9 / M0“), und im echten Job (der Messstopp trägt die Kühlart seines Werkzeugs)
# sogar „M9 / M8 / … / M5 / M9 / M0 / M9“. Je Steuerung: vom letzten Einschalten bis zum Halt
# genau ein Ausschalten, kein Einschalten vor dem Halt, keins zwischen Halt und nächstem Ein.
def um_den_halt(zeilen):
    """(vor, nach): die Zeilen vom Programmanfang bis zum Halt des Messstopps und die danach –
    ohne Satznummern; (None, None) ohne Halt (woodWOP)."""
    z_ = ohne_nummer(zeilen)
    stopp_ = max((n for n, x in enumerate(z_) if "MESSSTOPP" in x.upper()), default=None)
    if stopp_ is None or "M0" not in z_[stopp_:]:
        return None, None
    halt_ = stopp_ + z_[stopp_:].index("M0")
    return z_[:halt_], z_[halt_ + 1 :]


for kennung in sorted(pp.STEUERUNGEN):
    s_k = pp.steuerung(kennung)
    for art in ("aussen", "innen", "luft"):
        ein_k, aus_k = pp.kuehlbefehle(s_k, art) if s_k.kuehlung else ("", "")
        alle_aus = {s_k.kuehlung_aus, s_k.kuehlung_innen_aus, s_k.kuehlung_luft_aus} - {""}
        davor_k = dataclasses.replace(tasche, kuehlung=art)
        danach_k = dataclasses.replace(tasche, name="Danach", kuehlung=art)
        for art_stopp, flag in ((art, True), ("keine", True), ("keine", False)):
            stopp_k = pp.Abschnitt(
                "Messstopp",
                3,
                2000.0,
                False,
                art_stopp,
                [C(z) for z in ms.zeilen(25.0, 2000.0, kuehlung="Flood")],
                "Fräser Ø 12",
                messstopp=flag,
            )
            for info_k in (fraese, mit_wp):
                vor, nach = um_den_halt(
                    pp.programm([davor_k, stopp_k, danach_k], s_k, info_k, "K").zeilen
                )
                fall = f"{kennung} {art} Stopp {art_stopp} {flag}"
                if vor is None:
                    continue
                if not ein_k:
                    # Kein Befehl für diese Kühlart: Das Programm hat nichts geschaltet – das
                    # rohe „Kühlung aus“ bleibt vor dem Halt (nie mit Kühlung in den Halt).
                    pruefe(vor.count("M9") == 1, f"{fall}: M9 bleibt: {vor[-8:]}")
                    continue
                seit_ein = vor[len(vor) - vor[::-1].index(ein_k) :]
                aus_zahl = sum(x in alle_aus for x in seit_ein)
                pruefe(
                    aus_zahl == 1 and aus_k in seit_ein, f"{fall}: aus einmal ({aus_k}): {seit_ein}"
                )
                pruefe(vor.count(ein_k) == 1, f"{fall}: kein Ein vor dem Halt: {vor[-10:]}")
                bis_ein = nach[: nach.index(ein_k)] if ein_k in nach else nach
                pruefe(
                    ein_k in nach and not any(x in alle_aus for x in bis_ein),
                    f"{fall}: nach dem Halt erst wieder ein: {nach[:10]}",
                )
    # Die Messstopp-Zeilen in einer Bearbeitung, die ihre Kühlung selbst einschaltet (ohne das
    # Kennzeichen „Messstopp“): Dann ist sie vor dem Halt an – ihr „aus“ muss dort stehen, mit
    # dem Befehl ihrer Kühlart (Haas innen: M89, nicht das rohe M9), und am Ende nicht noch einmal.
    for art in ("aussen", "innen", "luft"):
        ein_k, aus_k = pp.kuehlbefehle(s_k, art) if s_k.kuehlung else ("", "")
        selbst = pp.Abschnitt(
            "Messstopp", 3, 2000.0, False, art, [C(z) for z in ms.zeilen(25.0, 2000.0)], "Fräser"
        )
        for folge_k in ([selbst], [tasche, selbst]):
            vor, nach = um_den_halt(pp.programm(folge_k, s_k, mit_wp, "K").zeilen)
            if vor is None or not ein_k:
                continue
            seit_ein = vor[len(vor) - vor[::-1].index(ein_k) :]
            pruefe(
                seit_ein.count(aus_k) == 1 and aus_k not in nach,
                f"{kennung} {art} selbst: aus vor dem Halt, danach nicht: {seit_ein} / {nach}",
            )
    # Haken „Kühlung“ aus und „noch nie an“: Das Programm schaltet nichts – das rohe M9 bleibt.
    for s_aus, folge_k in (
        (pp.steuerung(kennung, {"kuehlung": False}), [tasche, messen]),
        (s_k, [bohren, messen]),
        (s_k, [messen]),
    ):
        vor, nach = um_den_halt(pp.programm(folge_k, s_aus, mit_wp, "K").zeilen)
        if vor is not None:
            pruefe(vor.count("M9") == 1 and vor.index("M9") > vor.index("M5"), f"{kennung}: {vor}")
# Haas innen: M88 … M89, dann der Halt – kein M9 dazu, und kein M88 vor dem Halt.
stopp_k = dataclasses.replace(
    messen_k, werkzeug=3, drehzahl=2000.0, kuehlung="innen", messstopp=True
)
z_mk = pp.programm(
    [dataclasses.replace(tasche, kuehlung="innen"), stopp_k, danach],
    pp.steuerung("haas"),
    mit_wp,
    "M",
).zeilen
k = z_mk.index("M0") if "M0" in z_mk else -1
pruefe(
    k > 0 and z_mk[:k].count("M88") == 1 and z_mk[:k].count("M89") == 1 and "M9" not in z_mk[:k],
    f"Haas innen vor dem Messstopp: {z_mk[:k + 1]}",
)
# Drehmaschine mit angetriebenem Werkzeug (Siemens): mit Kühlung an der Bearbeitung davor ein M9
# vor dem Halt (ihr eigenes), der Antrieb aus mit „M3=5“ – wie oben; ohne Kühlung bleibt das rohe.
rundum_k = dataclasses.replace(rundum, kuehlung="aussen")
for flag in (False, True):
    stopp_d = dataclasses.replace(messen_dreh, messstopp=flag)
    for art_stopp in ("keine", "aussen"):
        vor, nach = um_den_halt(
            pp.programm(
                [rundum_k, dataclasses.replace(stopp_d, kuehlung=art_stopp), rundum_k],
                pp.steuerung("siemens"),
                dreh,
                "Welle",
            ).zeilen
        )
        fall = f"Drehmaschine Messstopp {flag} {art_stopp}"
        seit_ein = vor[len(vor) - vor[::-1].index("M8") :] if vor and "M8" in vor else []
        pruefe(seit_ein.count("M9") == 1 and "M3=5" in seit_ein, f"{fall}: {seit_ein}")
        if flag or art_stopp == "keine":
            pruefe(vor is not None and vor.count("M8") == 1, f"{fall}: kein M8 vor dem Halt: {vor}")
        bis_ein = nach[: nach.index("M8")] if nach and "M8" in nach else ["M9"]
        pruefe("M9" not in bis_ein, f"{fall}: nach dem Halt: {nach}")
    vor, nach = um_den_halt(
        pp.programm([rundum, stopp_d, rundum], pp.steuerung("siemens"), dreh, "Welle").zeilen
    )
    pruefe(vor is not None and vor.count("M9") == 1, f"Drehmaschine {flag}, nie an: {vor}")


# Der Messstopp schaltet die Spindel nicht ein (P-2026-12-12-14): Mit anderer Drehzahl als die
# Bearbeitung davor stand „M5 / M3 S900“ vor der Fahrt zum Halt, nach einem Messstopp und als
# erster Abschnitt „M3 S2000“ – eine laufende Spindel auf dem Weg zum Messen. Je Steuerung: vor
# dem Halt kein Einschalten aus dem Messstopp, die Spindel aus; steht sie schon, bleibt das Aus
# trotzdem. Die Bearbeitung danach schaltet selbst ein.
def spindel_ein(zeile):
    """Schaltet die Zeile eine Spindel ein? „M3 S2000“, „M3“ (Heidenhain), „M3=3 S3=2000“."""
    return re.match(r"M(\d+=)?0?[34]( |$)", zeile) is not None


def stopp_s(drehzahl, name="Messstopp", werkzeug=3):
    return pp.Abschnitt(
        name,
        werkzeug,
        drehzahl,
        False,
        "aussen",
        [C(z) for z in ms.zeilen(25.0, drehzahl)],
        "Fräser Ø 12",
        messstopp=True,
    )


for kennung in sorted(pp.STEUERUNGEN):
    s_k = pp.steuerung(kennung)
    aus_s = s_k.spindel_aus.split("\n")[-1] if s_k.spindel_aus else "M5"
    for fall, folge_k, ein_soll, halte in (
        ("andere Drehzahl", [tasche, stopp_s(900.0), tasche], 1, 1),
        ("zwei Stopps", [tasche, stopp_s(2000.0), stopp_s(2000.0, "Messstopp 2"), tasche], 1, 2),
        ("Stopp zuerst", [stopp_s(2000.0), tasche], 0, 1),
    ):
        for info_k in (fraese, mit_wp):
            z_k = ohne_nummer(pp.programm(folge_k, s_k, info_k, "K").zeilen)
            stopp_ = max((n for n, x in enumerate(z_k) if "MESSSTOPP" in x.upper()), default=None)
            if stopp_ is None or "M0" not in z_k[stopp_:]:
                continue  # woodWOP: kein Halt
            halt_ = stopp_ + z_k[stopp_:].index("M0")
            vor, nach = z_k[:halt_], z_k[halt_ + 1 :]
            text_k = f"{kennung} {fall}"
            pruefe(
                sum(spindel_ein(x) for x in vor) == ein_soll,
                f"{text_k}: Spindel ein vor dem Halt: {[x for x in vor if spindel_ein(x)]}",
            )
            letzte = [x for x in vor if spindel_ein(x) or x == aus_s]
            pruefe(letzte and letzte[-1] == aus_s, f"{text_k}: aus vor dem Halt: {vor[-8:]}")
            pruefe(vor.count(aus_s) >= halte, f"{text_k}: je Halt ein Aus: {vor.count(aus_s)}")
            pruefe(any(spindel_ein(x) for x in nach), f"{text_k}: danach wieder ein: {nach[:10]}")
# Drehmaschine mit angetriebenem Werkzeug (Siemens): kein „M3=3 S3=…“ aus dem Messstopp, auch
# nicht mit anderer Drehzahl und nach einem Messstopp; das Aus ist immer das des Antriebs
# („M3=5“), nie M5 der Hauptspindel – auch wenn der Antrieb schon steht.
for fall, folge_k in (
    ("andere Drehzahl", [rundum, stopp_s(2000.0, werkzeug=1), rundum]),
    (
        "zwei Stopps",
        [rundum, stopp_s(3000.0, werkzeug=1), stopp_s(3000.0, "Messstopp 2", 1), rundum],
    ),
    ("Stopp zuerst", [stopp_s(3000.0, werkzeug=1), rundum]),
):
    z_k = pp.programm(folge_k, pp.steuerung("siemens"), dreh, "Welle").zeilen
    halt_ = len(z_k) - 1 - z_k[::-1].index("M0")
    vor, nach = z_k[:halt_], z_k[halt_ + 1 :]
    ein_vor = [x for x in vor if spindel_ein(x)]
    pruefe(
        len(ein_vor) == (0 if fall == "Stopp zuerst" else 1) and "M5" not in vor,
        f"Drehmaschine {fall}: {ein_vor} {vor[-10:]}",
    )
    pruefe(
        vor.count("M3=5") == z_k.count("M0")
        and [x for x in vor if spindel_ein(x) or x == "M3=5"][-1] == "M3=5",
        f"Drehmaschine {fall}: Antrieb aus je Halt: {vor[-10:]}",
    )
    pruefe("M3=3 S3=3000" in nach, f"Drehmaschine {fall}: danach wieder ein: {nach[:8]}")

# Ein Messstopp über der Höchstdrehzahl der Maschine: kein Hinweis „Drehzahl begrenzt“ für ihn –
# er schaltet die Spindel nicht ein (P-2026-12-12-19); die Bearbeitung behält ihren Hinweis.
traege = dataclasses.replace(fraese, drehzahl_max=1500.0)
p_k = pp.programm([tasche, stopp_s(2000.0), tasche], pp.steuerung("siemens"), traege, "K")
begrenzt = [h for h in p_k.hinweise if "Messstopp" in h and "1500" in h]
pruefe(not begrenzt, f"Messstopp: Hinweis Drehzahl begrenzt: {begrenzt}")

# --- Keine Dopplungen (P-2026-10-04-15): derselbe Eilgang zweimal hintereinander und „M5“ nach
# „M5“ am Ende schreibt er nur einmal; ebenso ein G1 zur Stelle, an der er schon steht (VR-13).
doppelt = pp.Abschnitt(
    "Doppelt",
    1,
    1000.0,
    False,
    "None",
    [
        C("G0", {"X": 10.0, "Y": 5.0, "Z": 5.0}),
        C("G0", {"X": 10.0, "Y": 5.0, "Z": 5.0}),
        C("G1", {"Z": 0.0, "F": 5.0}),
        C("G1", {"Z": 0.0}),
        C("G0", {"Z": 5.0}),
    ],
    "Fräser",
)
for kennung in ("siemens", "linuxcnc"):
    z = pp.programm([doppelt], pp.steuerung(kennung), pp.Maschineninfo("Fräse"), "D").zeilen
    pruefe(
        sum(x.startswith("G0 ") and x.endswith("X10.000 Y5.000 Z5.000") for x in z) == 1,
        f"{kennung}: Eilgang doppelt: {z}",
    )
    g1 = [x for x in z if x.startswith("G1 Z0.000")]
    pruefe(g1 == ["G1 Z0.000 F300.000"], f"{kennung}: G1 ohne Bewegung: {z}")
    pruefe(
        not any(a == b == "M5" for a, b in zip(z, z[1:], strict=False)),
        f"{kennung}: M5 nach M5: {z[-6:]}",
    )
# Mit Wechselpunkt: „M5“, der Weg dorthin, dann das Ende – ohne zweites „M5“ (0.376.1).
mit_wp = pp.Maschineninfo("Fräse", wechselpunkt={"X": 0.0, "Y": 0.0, "Z": 150.0})
for kennung in ("siemens", "linuxcnc", "heidenhain", "fanuc"):
    z = pp.programm([doppelt], pp.steuerung(kennung), mit_wp, "D").zeilen
    aus = [zeile for zeile in z if zeile.split()[-1:] == ["M5"] or zeile.strip() == "M5"]
    pruefe(len(aus) == 1, f"{kennung}: M5 {len(aus)}-mal: {z[-8:]}")

# Fein geprüfte Simultanbahnen: lineare und Moduloachsen nicht auf drei Stellen runden;
# die Glättung muss innerhalb des reservierten Qualitätsbudgets bleiben.
fein = pp.Abschnitt(
    "Fein",
    1,
    2000,
    False,
    befehle=[
        C("G0", {"X": 0.0, "Z": 10.0, "C": 0.0}),
        C("G1", {"X": 1.1234564, "Z": 9.9999994, "C": 0.0000006, "F": 5.0}),
    ],
    koordinatenstellen=6,
)
feines_programm = pp.programm(
    [fein],
    pp.steuerung("siemens"),
    pp.Maschineninfo("Fräse", rundachsen={"C": "C4"}, modulo={"C"}),
)
pruefe(
    any("X1.123456" in z and "C4=ACP(0.000001)" in z for z in feines_programm.zeilen),
    "Feine Koordinaten oder kleine Moduloachsfahrt verloren",
)
pruefe("CTOL=0.000100" in feines_programm.zeilen, "Zu große Glättung der geprüften Bahn")
feiner_klartext = pp.programm([fein], pp.steuerung("heidenhain"), pp.Maschineninfo("Fräse"))
pruefe(
    any("X+1.123456" in z and "C+0.000001" in z for z in feiner_klartext.zeilen),
    "Klartext hat die feine Bahn erneut gerundet",
)
pruefe(
    any("CYCL DEF 32.1 T0.000100" in z for z in feiner_klartext.zeilen),
    "Zu große Klartext-Glättung der geprüften Bahn",
)

# Brennschneiden wie FreeCADs Plasma-Postprozessor in 26.3 (Leon im Forum, t=107926): „G1 F0“
# ohne Weg (Zünden) fällt weg, F0 kommt in keinen Vorschubsatz, das Mittelpunktsmaß quer zur
# Ebene (K0 in G17, J0 in G18) entfällt – Mach3 und LinuxCNC lehnen beides ab. Ein K, das nicht 0
# ist, bleibt (das wäre eine andere Bahn).
brennen = pp.Abschnitt(
    "Brennen",
    1,
    0.0,
    False,
    "None",
    [
        C("G0", {"X": 0.824, "Y": 0.835}),
        C("G1", {"F": 0.0}),
        C("G3", {"X": 0.949, "Y": 0.710, "I": 0.125, "J": 0.0, "F": 50 / 60}),
        C("G3", {"X": 1.237, "Y": 0.998, "I": 0.0, "J": 0.289, "K": 0.0, "F": 50 / 60}),
        C("G0", {"X": 1.498, "Y": 2.490}),
        C("G1", {"X": 1.498, "Y": 2.490, "F": 0.0}),
        C("G1", {"X": 2.0, "Y": 2.490, "F": 0.0}),
        C("G2", {"X": 3.0, "Y": 2.490, "I": 0.5, "J": 0.0, "K": 0.3, "F": 50 / 60}),
    ],
    "Brenner",
)
for kennung in ("mach", "linuxcnc"):
    zb = [
        re.sub(r"^N\d+ ", "", x)
        for x in pp.programm(
            [brennen], pp.steuerung(kennung), pp.Maschineninfo("Fräse"), "P"
        ).zeilen
    ]
    bewegt = [x for x in zb if x.split()[:1] in (["G0"], ["G1"], ["G2"], ["G3"])]
    pruefe(not any(re.search(r"F0\.0+\b", x) for x in zb), f"{kennung}: F0 {bewegt}")
    pruefe("G3 X1.237 Y0.998 I0.000 J0.289 F50.000" in zb, f"{kennung}: K0 in G17 {bewegt}")
    pruefe("G2 X3.000 Y2.490 I0.500 J0.000 K0.300 F50.000" in zb, f"{kennung}: K≠0 {bewegt}")
    pruefe(
        [x for x in bewegt if x.split()[0] == "G1"] == ["G1 X2.000 Y2.490"],
        f"{kennung}: G1 ohne Weg {bewegt}",
    )
drehbogen = pp.Abschnitt(
    "Drehbogen",
    1,
    1000.0,
    False,
    "None",
    [
        C("G0", {"X": 10.0, "Z": 2.0}),
        C("G2", {"X": 12.0, "Z": 0.0, "I": 2.0, "J": 0.0, "K": 0.0, "F": 1.0}),
    ],
    "Drehmeißel",
)
zd = pp.programm(
    [drehbogen], pp.steuerung("linuxcnc"), pp.Maschineninfo("Drehmaschine", True), "P"
).zeilen
pruefe(
    any(x.startswith("G2 ") and " J" not in x and " K0.000" in x for x in zd),
    f"J0 in G18: {[x for x in zd if x.startswith('G2')]}",
)

# --- Sätze ohne Bewegung nach dem Runden, F unter G93 (VR-13) ------------------------------------
# Schritte unter der letzten Stelle stehen im Programm als derselbe Punkt – mit F bis 4,8e8. Sie
# entfallen bei jeder Steuerung; was sonst am Satz hängt (ein anderes F, die Werkzeuglänge), bleibt,
# und nach einer Zeile dazwischen gilt derselbe Punkt als neue Fahrt. Fanuc liest höchstens 99999.999.
kurz_ = pp.Abschnitt(
    "Kurz",
    1,
    1000.0,
    False,
    "None",
    [
        C("G0", {"X": 0.0, "Y": 0.0, "Z": 30.0, "A": 0.0}),
        C("G93"),
        C("G1", {"X": 1.0, "Z": 10.0, "A": 1.0, "F": 2.0}),
        C("G1", {"X": 1.0004, "Z": 10.0002, "A": 1.0001, "F": 5.0e6}),  # derselbe Punkt
        C(
            "G1", {"X": 1.0008, "Z": 10.0002, "A": 1.0001, "F": 5.0e6}
        ),  # gerundet 1.001: ein Schritt
        C("G1", {"X": 2.0, "Z": 10.0, "A": 2.0, "F": 2.0}),
        C("G94"),
        C("G1", {"X": 3.0, "F": 5.0}),
        C("G1", {"X": 3.0, "F": 5.0}),  # dasselbe F: nichts Neues
        C("G1", {"X": 3.0, "F": 10.0}),  # ein anderes F gilt für den nächsten Satz
        C("G1", {"X": 4.0}),
        C("(Notiz)"),
        C("G2", {"X": 4.0, "Y": 0.0, "I": 5.0, "J": 0.0, "F": 10.0}),  # ein Vollkreis fährt
        C("G0", {"Z": 30.0}),
    ],
    "Fräser",
)
info_kurz = pp.Maschineninfo("Fräse", rundachsen={"A": "A"})
for kennung in ("siemens", "fanuc", "haas", "linuxcnc", "mach", "grbl", "mazak"):
    s_kurz = pp.steuerung(kennung)
    z = pp.programm([kurz_], s_kurz, info_kurz, "K").zeilen
    z = [re.sub(r"^N\d+ ", "", x) for x in z]
    bei = f"{kennung}: {[x for x in z if x[:2] in ('G0', 'G1', 'G2')]}"
    if s_kurz.g93:
        pruefe(sum(x.startswith("G1 X1.000 ") for x in z) == 1, f"ohne Bewegung bleibt – {bei}")
        f_groesste = max(float(x.split("F")[1]) for x in z if x.startswith("G1") and "F" in x)
        soll = 99999.999 if s_kurz.zahl_max or s_kurz.f_ziffern else 3.0e8
        pruefe(abs(f_groesste - soll) < 0.5, f"größtes F {f_groesste} statt {soll} – {bei}")
    pruefe(sum(x.startswith("G1 X1.001 ") for x in z) == 1, f"der Schritt fehlt – {bei}")
    x3 = [x for x in z if x.startswith("G1 X3.000")]
    pruefe([x.split("F")[1] for x in x3] == ["300.000", "600.000"], f"F verloren – {bei}")
    pruefe(sum(x.startswith("G2 ") for x in z) == 1, f"der Vollkreis fehlt – {bei}")
    pruefe(sum(x.startswith("G0 ") and "Z30.000" in x for x in z) >= 2, f"Eilgang fehlt – {bei}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
