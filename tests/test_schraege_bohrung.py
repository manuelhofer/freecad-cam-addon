# Prüft „Schräge Bohrung“ an der 3-Achs-Fräse (schraege_bohrung_bahn, schraege_bohrung): Erkennen,
# Vorbohren (der größte senkrechte Zylinder, der größte Bohrer), Vorarbeiten (Bohrung fräsen im
# Zylinder) und das Fertigfräsen mit Werkzeugen, die unter den Rand reichen – Vollradius-Scheibe
# (Simtek simmill PX R 1), Lollipop, T-Nutenfräser mit Eckradius. Jede Bahn wird mit EIGENER Rechnung
# gegen das Modell nachgemessen: das Netz der Wand (OpenCascade, 0,005 mm), je Punkt der Wand der
# waagrechte Abstand zur Achse des Werkzeugs und dessen Profil in dieser Höhe – analytisch, nicht aus
# fraeserform.Umriss. Gemessen: Eindringen (≤ Netz-Toleranz), Rest (≤ Kammhöhe + Sehnenfehler), Hals
# frei, Vorbohren und Vorarbeiten nie näher als das Aufmaß. Dazu die Operation im Job (nur G3 im
# Bogen, Programm für LinuxCNC). Am kleinen Skript-Teil und an Manuels Beispielteil.
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD  # noqa: E402
import numpy as np  # noqa: E402
import Part  # noqa: E402

from camaddon import fraeserform as ff  # noqa: E402
from camaddon import schraege_bohrung_bahn as sb  # noqa: E402
from camaddon import sprache  # noqa: E402
from camaddon import werkzeuge as wz  # noqa: E402
from camaddon import zugang as zg  # noqa: E402

V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLER:", ascii(text))


# --- Die Teile -----------------------------------------------------------------------------------


def skript_teil(neigung=5.0, durch=True):
    """Platte 70 × 70 × 20, darin eine Bohrung Ø 30, um `neigung` um X gekippt – ohne `durch` mit
    Boden: gebohrt von oben bis 6 mm über der Unterseite (der Grund quer zur Achse)."""
    platte = Part.makeBox(70, 70, 20, V(-35, -35, 0))
    achse = V(0, -math.sin(math.radians(neigung)), math.cos(math.radians(neigung)))
    unten = -10.0 if durch else 6.0
    start = achse * (unten / achse.z)
    return platte.cut(Part.makeCylinder(15.0, 60.0, start, achse))


def schraege(form):
    liste = sb.schraege_bohrungen(form)
    pruefe(len(liste) == 1, f"erkannt: {liste}")
    return liste[0]


klein = skript_teil()
b_klein = schraege(klein)
pruefe(b_klein.durch and abs(b_klein.neigung - 5.0) < 1e-6, f"klein: {b_klein}")
pruefe(abs(b_klein.hinterschnitt - 20 * math.tan(math.radians(5))) < 1e-6, "Hinterschnitt")
mit_boden = skript_teil(durch=False)
b_boden = sb.schraege_bohrungen(mit_boden)
pruefe(len(b_boden) == 1 and not b_boden[0].durch, f"mit Boden: {b_boden}")
# Eine senkrechte Bohrung und ein schräger Zapfen sind keine schräge Bohrung.
senkrecht = Part.makeBox(40, 40, 10).cut(Part.makeCylinder(8, 10, V(20, 20, 0)))
pruefe(not sb.schraege_bohrungen(senkrecht), "senkrechte Bohrung erkannt")
zapfen = Part.makeBox(60, 60, 5, V(-30, -30, -5)).fuse(
    Part.makeCylinder(10, 20, V(0, 0, -5), V(0, math.sin(0.1), math.cos(0.1)))
)
pruefe(not sb.schraege_bohrungen(zapfen), "schräger Zapfen erkannt")

datei = os.path.join(ADDON, "beispiele", "testteil_schräge_bohrung_mit_rundnutfraeser.FCStd")
dok = FreeCAD.openDocument(datei)
manuel = dok.getObject("Body").Shape
b_manuel = schraege(manuel)
pruefe(
    abs(b_manuel.radius - 25) < 1e-6
    and abs(b_manuel.neigung - 3.0) < 1e-3
    and b_manuel.durch
    and abs(b_manuel.z_oben - 30) < 1e-6
    and abs(b_manuel.z_unten) < 1e-6
    and abs(b_manuel.z_frei - 30) < 1e-6,
    f"Manuels Teil: {b_manuel}",
)
pruefe(abs(b_manuel.hinterschnitt - 1.5722) < 1e-3, f"Hinterschnitt {b_manuel.hinterschnitt}")
# Zugang: an der 3-Achs-Fräse kommt die Wand von oben dran.
zugang = zg.ohne_schwenken(zg.zugang(manuel), form=manuel)
oben = zugang.richtungen[0] if zugang.richtungen else None
pruefe(oben is not None and b_manuel.name in oben.flaechen, f"Zugang von oben: {zugang}")
pruefe(b_manuel.name not in zugang.unerreichbar, "Wand unerreichbar")


# --- Die Werkzeuge -------------------------------------------------------------------------------


def nutenfraeser(d, b, e, hals_d, hals_l, schaft):
    return wz.Werkzeug(
        art=wz.NUTENFRAESER, durchmesser=d, schneiden=3, schneidenbreite=b, eckradius=e,
        hals_d=hals_d, hals_laenge=hals_l, schaft=schaft, gesamtlaenge=hals_l + 60,
    )  # fmt: skip


simtek = nutenfraeser(11.7, 2.0, 1.0, 6.7, 40.0, 16.0)
lolli = wz.Werkzeug(art=wz.LOLLIPOPFRAESER, durchmesser=8.0, schneiden=4, hals_d=4.0,
                    hals_laenge=35.0, schaft=8.0, gesamtlaenge=90.0)  # fmt: skip
tnut = nutenfraeser(16.0, 3.0, 0.5, 8.0, 35.0, 16.0)
schaft12 = wz.standardwerkzeug()


def profil(w):
    """Das Profil des Werkzeugs analytisch – unabhängig von fraeserform: ρ(h) der Schneide und
    der Radius von Hals und Schaft, h über der Spitze."""
    r = w.durchmesser / 2
    if w.art == wz.LOLLIPOPFRAESER:
        return (lambda h: np.sqrt(np.maximum(r * r - (h - r) ** 2, 0.0))), (0.0, 2 * r), r, r
    b, e = w.schneidenbreite, w.eckradius

    def rho(h):
        h = np.asarray(h, dtype=float)
        unten = r - e + np.sqrt(np.maximum(e * e - (e - h) ** 2, 0.0))
        oben = r - e + np.sqrt(np.maximum(e * e - (h - (b - e)) ** 2, 0.0))
        return np.where(h < e, unten, np.where(h > b - e, oben, r))

    return rho, (0.0, b), b, b


u = ff.umriss(simtek)
pruefe(abs(u.ueberstand - 2.5) < 1e-9 and abs(u.h_mitte - 1.0) < 1e-9, f"Umriss {u.ueberstand}")
s_theorie = 2 * math.sqrt(2 * 1.0 * 0.01 - 0.01**2)
pruefe(abs(u.abstand_fuer(0.01) - s_theorie) < 0.01, f"Abstand {u.abstand_fuer(0.01)}")
pruefe(ff.hinterschneidend(simtek) and ff.hinterschneidend(lolli) and ff.hinterschneidend(tnut),
       "hinterschneidend")  # fmt: skip
pruefe(not ff.hinterschneidend(schaft12), "Schaftfräser hinterschneidet")
ohne_hals = nutenfraeser(11.7, 2.0, 1.0, 6.7, 0.0, 0.0)  # kein Hals eingetragen: Schaft = D
pruefe(not ff.hinterschneidend(ohne_hals), "ohne Hals hinterschneidend")


# --- Die eigene Rechnung gegen das Modell --------------------------------------------------------


def netz(form, b):
    """Punkte der Wand (OpenCascade, 0,005 mm) – (n, 3)."""
    flaeche = form.Faces[int(b.name[4:]) - 1]
    punkte, _dreiecke = flaeche.tessellate(0.005)
    return np.array([[p.x, p.y, p.z] for p in punkte])


def zu_strecken(p, a, c):
    """Waagrechter Abstand der Punkte p (n, 2) zu den Strecken a–c (m, 2) – (n, m)."""
    d = c - a
    laenge = np.maximum((d * d).sum(axis=1), 1e-18)
    t = ((p[:, None, :] - a[None, :, :]) * d[None, :, :]).sum(axis=2) / laenge[None, :]
    t = np.clip(t, 0.0, 1.0)
    naechst = a[None, :, :] + t[:, :, None] * d[None, :, :]
    return np.linalg.norm(p[:, None, :] - naechst, axis=2)


def nachmessen(b, bahn, w, punkte):
    """(Eindringen, Rest, Hals–Wand) in mm, gemessen am Netz: je Höhe des Umlaufs die Strecken der
    Achse; je Punkt der Wand in Reichweite der Schneide ihr Profil in seiner Höhe."""
    rho, (h_a, h_b), hals_ab, _ = profil(w)
    r_hals = w.hals_d / 2
    eindringen, hals = -math.inf, math.inf
    rest = np.full(len(punkte), math.inf)
    for z_b, _mitte, richtungen, s in bahn.lagen:
        mitte = np.array(b.mitte(z_b + ff.umriss(w).h_mitte))
        achse = mitte + s[:, None] * np.stack((np.cos(richtungen), np.sin(richtungen)), axis=1)
        a, c = achse, np.roll(achse, -1, axis=0)
        h = punkte[:, 2] - z_b
        in_schneide = (h >= h_a) & (h <= h_b)
        if in_schneide.any():
            abstand = zu_strecken(punkte[in_schneide, :2], a, c).min(axis=1)
            luecke = abstand - rho(h[in_schneide])
            eindringen = max(eindringen, float(-luecke.min()))
            idx = np.flatnonzero(in_schneide)
            rest[idx] = np.minimum(rest[idx], luecke)
        am_hals = (h > hals_ab) & (h <= hals_ab + w.hals_laenge)
        if am_hals.any():
            abstand = zu_strecken(punkte[am_hals, :2], a, c).min(axis=1)
            hals = min(hals, float((abstand - r_hals).min()))
    return eindringen, float(rest[np.isfinite(rest)].max()), hals


def fertig(b, w, kamm=0.01):
    werte = sb.Fertigwerte(umriss=ff.umriss(w), kammhoehe=kamm, sicher=b.z_frei + 10,
                           vorschub=500.0)  # fmt: skip
    return sb.fertig_planen(b, werte)


wand = {"klein": netz(klein, b_klein), "manuel": netz(manuel, b_manuel)}
for name_teil, b, punkte in (
    ("klein", b_klein, wand["klein"]),
    ("manuel", b_manuel, wand["manuel"]),
):
    for name_w, w in (("simtek", simtek), ("lollipop", lolli), ("tnut", tnut)):
        bahn = fertig(b, w)
        schneide, luft_hals = sb.pruefen(b, bahn.punkte, ff.umriss(w))
        eindringen, rest, hals = nachmessen(b, bahn, w, punkte)
        sehne = max(s.max() for *_r, s in bahn.lagen) * (1 - math.cos(math.pi / sb.RICHTUNGEN))
        print(ascii(
            f"{name_teil} {name_w}: {bahn.hoehen} Hoehen je {bahn.abstand:.3f}, {bahn.zeit:.1f} min"
            f" (vf 500), Rest {rest:.4f} (Sehne {sehne:.4f}), Eindringen {eindringen:.5f},"
            f" eigene Pruefung {schneide:.5f}, Hals-Wand {hals:.3f} / {luft_hals:.3f}"
        ))  # fmt: skip
        pruefe(bahn.reicht, f"{name_teil} {name_w}: reicht nicht ({bahn.rest})")
        pruefe(schneide >= -1e-6, f"{name_teil} {name_w}: eigene Prüfung {schneide}")
        pruefe(eindringen <= 0.002, f"{name_teil} {name_w}: Eindringen {eindringen}")
        pruefe(rest <= 0.01 + sehne + 0.002, f"{name_teil} {name_w}: Rest {rest}")
        pruefe(hals >= sb.SPIEL_HALS - 0.002, f"{name_teil} {name_w}: Hals {hals}")
        pruefe(luft_hals >= sb.SPIEL_HALS - 1e-6, f"{name_teil} {name_w}: Hals {luft_hals}")
        # Gleichlauf: gegen den Uhrzeigersinn (die Winkel steigen), Bögen G3.
        _z, _m, r_, _s = bahn.lagen[0]
        pruefe(np.sin(r_[1] - r_[0]) > 0, f"{name_teil} {name_w}: nicht gegen den Uhrzeigersinn")
        pruefe(all(not p.bogen[2] for p in bahn.punkte if p.bogen), "Bogen im Uhrzeigersinn")
        # An- und Abfahrt in der Mitte; nichts im Eilgang unter der Oberkante.
        pruefe(all(p.z >= b.z_frei for p in bahn.punkte if p.eilgang), f"{name_w}: Eilgang im Teil")

# Reicht nicht: der Hals Ø 10 lässt 0,85 mm Überstand – das Loch hängt 1,57 mm über.
dick = nutenfraeser(11.7, 2.0, 1.0, 10.0, 40.0, 16.0)
bahn, grund = sb.werkzeug_pruefen(b_manuel, dick)
pruefe(bahn is None and "0,65" in grund.replace(".", ",") and "1,77" in grund.replace(".", ","),
       f"Hals zu dick: {grund!r}")  # fmt: skip
bahn_dick = fertig(b_manuel, dick)
pruefe(abs(bahn_dick.rest - (1.5722 + 0.2 - 0.85)) < 0.03, f"Rest mit dickem Hals {bahn_dick.rest}")
# Die Wahl: die schnellste, die reicht – der Lollipop R 4 (größter Profilradius, 57 Höhen); die
# gerade Schneide des T-Nutenfräsers hilft an der geneigten Wand nicht, er braucht 108.
beste, gruende = sb.waehlen(b_manuel, [schaft12, dick, simtek, lolli, tnut])
pruefe(beste is lolli, f"Wahl: {beste and wz.zeile(beste)}")
pruefe(dick.kennung in gruende and schaft12.kennung not in gruende, f"Gründe: {gruende}")

# --- Vorbohren und Vorarbeiten -------------------------------------------------------------------
from camaddon import werkzeugkiste as wk  # noqa: E402

bohrer = [
    wz.Werkzeug(art=wz.BOHRER, durchmesser=d, schneiden=2, schneidenlaenge=lc)
    for d, lc in ((10.0, 60.0), (20.0, 60.0), (26.0, 15.0), (50.0, 90.0))  # Ø 26 zu kurz
]
for name_teil, b, punkte in (
    ("klein", b_klein, wand["klein"]),
    ("manuel", b_manuel, wand["manuel"]),
):
    mitte, r = sb.vorbohr_zylinder(b, sb.AUFMASS_VOR)
    abstand = np.hypot(punkte[:, 0] - mitte[0], punkte[:, 1] - mitte[1]) - r
    pruefe(abstand.min() >= sb.AUFMASS_VOR - 1e-3, f"{name_teil}: Zylinder {abstand.min()}")
    print(ascii(f"{name_teil}: senkrecht passt Ø {2 * r:.3f} (Aufmass {sb.AUFMASS_VOR})"))
    gewaehlt = sb.vorbohrer(b, bohrer)
    pruefe(gewaehlt is bohrer[1], f"{name_teil}: Bohrer {gewaehlt and gewaehlt.durchmesser}")
    loch = sb.vorbohr_bahn(b, gewaehlt, b.z_frei + 1, 200.0)
    pruefe(loch.hube >= 1 and loch.z_min < b.z_unten, f"{name_teil}: Bohren {loch}")
    arbeit = sb.vorarbeit_bahn(b, schaft12, schaft12.einsaetze(wz.ALLE)[1], b.z_frei + 1,
                               b.z_frei + 5, vorschub=900.0)  # fmt: skip
    x, y, z = sb._abgefahren(arbeit.punkte, 0.5)
    nah = math.inf
    for k in range(0, len(x), 400):
        stueck = slice(k, k + 400)
        d = np.hypot(punkte[:, None, 0] - x[None, stueck], punkte[:, None, 1] - y[None, stueck])
        ueber = punkte[:, None, 2] >= z[None, stueck] - 1e-9  # die Wand neben dem Fräser
        d = np.where(ueber, d - schaft12.durchmesser / 2, np.inf)
        nah = min(nah, float(d.min()))
    print(
        ascii(
            f"{name_teil}: Vorarbeiten {arbeit.lagen} Lagen, {arbeit.zeit:.1f} min, Abstand {nah:.3f}"
        )
    )
    pruefe(nah >= sb.AUFMASS_VOR - 1e-3, f"{name_teil}: Vorarbeiten an der Wand {nah}")
    pruefe(sb.vorarbeiten_noetig(b, 20.0) and not sb.vorarbeiten_noetig(b, 2 * r - 1.0),
           f"{name_teil}: vorarbeiten_noetig")  # fmt: skip

# Die Simtek-Platte in der Werkzeugkiste; mit langem Hals reicht sie an Manuels Teil.
reihe = wk.simtek_vollradius()
pruefe(reihe.kennung == wk.SIMTEK_VOLLRADIUS and reihe in wk.eingebaute(), "Simtek fehlt")
platte = wk.werkzeuge(reihe)[0]
pruefe(
    platte.art == wz.NUTENFRAESER and (platte.durchmesser, platte.schneidenbreite, platte.eckradius,
                                       platte.hals_d, platte.schneiden) == (11.7, 2.0, 1.0, 6.7, 3),
    f"Simtek: {wz.zeile(platte)}",
)  # fmt: skip
vorschlag = sb.vorschlag_werkzeug(b_manuel)
pruefe(vorschlag is not None and vorschlag.hals_laenge >= 30, f"Vorschlag {vorschlag}")

# --- Die Operation im Job ------------------------------------------------------------------------
import Path.Main.Job as PathJob  # noqa: E402

from camaddon import job_schnittwerte as js  # noqa: E402
from camaddon import materialstand as mst  # noqa: E402
from camaddon import postprozessor as pp  # noqa: E402
from camaddon import schraege_bohrung as sbop  # noqa: E402
from camaddon import uebergabe_werkzeuge as ue  # noqa: E402

profil_ordner = os.environ.get("FREECAD_USER_HOME", "")
if not profil_ordner or not FreeCAD.getUserAppDataDir().startswith(profil_ordner):
    raise AssertionError("Kein Testprofil – die Werkzeugverwaltung würde überschrieben.")
vorschlag.nummer = 6
wk.richtwerte_eintragen(vorschlag)
bibliothek = wz.Bibliothek([schaft12, vorschlag])
bibliothek.speichern()
ue.uebergeben(bibliothek)
doc = FreeCAD.newDocument("Schraeg")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = klein
doc.recompute()
job = PathJob.Create("Job", [objekt])
doc.recompute()
einsatz = vorschlag.einsaetze(wz.ALLE)[0]
tc = js.controller_ohne_transaktion(doc, job, vorschlag, einsatz)
tc1 = js.controller_ohne_transaktion(doc, job, schaft12, schaft12.einsaetze(wz.ALLE)[1])
doc.recompute()
klon = job.Model.Group[0].Shape
name = sb.schraege_bohrungen(klon)[0].name
vor = sbop.lege_an(job, tc1, sbop.SCHRITT_VORARBEITEN, [name], zustellung=20.0, zeilenabstand=2.0)
doc.recompute()
stand_vorher = mst.fuer(job)
op = sbop.lege_an(job, tc, sbop.SCHRITT_FERTIG, [name])
doc.recompute()
pruefe(js.operationsart(op) == "schraege_bohrung", f"Art {js.operationsart(op)}")
pruefe(op.Label == sprache.tr("sb.name.fertig", werkzeug="T6"), f"Name {op.Label}")
pruefe(vor.Hoehen >= 1 and len(vor.Path.Commands) > 10, f"Vorarbeiten: {vor.Hoehen}")
pruefe(op.Hoehen > 20 and float(op.Rest) < 0.02, f"Fertig: {op.Hoehen} Höhen, Rest {op.Rest}")
namen = [c.Name for c in op.Path.Commands]
pruefe("G3" in namen and "G2" not in namen, f"Gleichlauf: G2 {namen.count('G2')}")
stand_nachher = mst.fuer(job)
pruefe(
    stand_vorher is not None and np.array_equal(stand_vorher.quader.h, stand_nachher.quader.h),
    "Materialstand: das Fertigfräsen unter dem Rand senkt das Höhenfeld",
)
zeilen = pp.programm(pp.abschnitte(job), pp.steuerung("linuxcnc"), None, "Schraeg").zeilen
pruefe(any(z.startswith("G3") or " G3 " in f" {z} " for z in zeilen), "Programm ohne G3")
pruefe(len(zeilen) > 1000, f"Programm: {len(zeilen)} Zeilen")
print(ascii(f"Job: Vorarbeiten {len(vor.Path.Commands)} Befehle, Fertig {len(namen)}, "
            f"Programm {len(zeilen)} Zeilen"))  # fmt: skip
FreeCAD.closeDocument(doc.Name)
FreeCAD.closeDocument(dok.Name)

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
