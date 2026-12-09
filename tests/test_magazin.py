# Prüft ohne Oberfläche die Nummern im Job aus dem Magazin der Maschine (W-002 Stufe H2; Manuel,
# 2026-10-05: „E3 a ja, E7 a ja“): An der Fräse ruft das Programm ein Werkzeug mit der T-Nummer
# aus dem Magazin auf; eins, das dort fehlt, bekommt eine Nummer, die weder im Magazin noch im
# Job vergeben ist; hat der Job das Werkzeug schon, bleibt seine Nummer. Am Revolver der Platz,
# auf dem es beladen ist – sonst der erste freie, auf dem nichts beladen ist. Die Listen: beladen
# vorn, dann das Magazin, dann der Rest „nicht im Magazin“. „Ins Magazin übernehmen“. Die
# Rüstliste (Stufe H3): beladen, einsetzen, anlegen, umnummerieren; „Nummern aus dem Magazin“
# (E4); im Kopf des Programms und der Name an der Steuerung im Wechsel.
import os
import sys
import tempfile
from types import SimpleNamespace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

from camaddon import bestueckung as bs
from camaddon import job_schnittwerte as js
from camaddon import magazin as mg
from camaddon import sprache
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def job_mit(*paare):
    """Ein Job (nur, was magazin liest) mit Controllern: (Werkzeug, T-Nummer)."""
    controller = [
        SimpleNamespace(ToolNumber=n, Tool=SimpleNamespace(ToolBitID=js.PRAEFIX + w.kennung))
        for w, n in paare
    ]
    return SimpleNamespace(Tools=SimpleNamespace(Group=controller))


vorher = sprache.gewaehlte_sprache() or ""
sprache.setze_sprache("de")
ordner = tempfile.mkdtemp()
fraese = os.path.join(ordner, "dmu.FCStd")

fraeser12 = wz.Werkzeug(nummer=1, name="VHM 12", durchmesser=12, schneiden=3)
anbohrer = wz.Werkzeug(nummer=2, art=wz.NC_ANBOHRER, durchmesser=10)
bohrer = wz.Werkzeug(nummer=3, art=wz.BOHRER, durchmesser=8.5)
fase = wz.Werkzeug(nummer=0, art=wz.FASENFRAESER, durchmesser=10)
bib = wz.Bibliothek([fraeser12, anbohrer, bohrer, fase])
magazin = bib.neues_magazin("DMU", fraese)
magazin.hinzufuegen(anbohrer, 1)  # an dieser Maschine ist T1 der Anbohrer
magazin.hinzufuegen(fraeser12, 7)
magazin.eintrag_von(fraeser12).platz = 4

# Der Halter am Magazinplatz (W-024, P-2026-10-17-42): Steht einer im Eintrag, gilt er an dieser
# Maschine für Prüfung und Länge; sonst der des Werkzeugs. Gespeichert wird er mit.
hsk = bib.neuer_halter("weldon_20")  # irgendein Halter der Vorlagen
vdi = bib.neuer_halter("vdi_axial_er20")
fraeser12.halter = hsk.kennung
pruefe(bib.halter_fuer_pruefung(fraeser12) is hsk, "ohne Magazin: der Halter des Werkzeugs")
magazin.eintrag_von(fraeser12).halter = vdi.kennung
bib.magazin_fuer_pruefung = magazin
pruefe(bib.halter_im_magazin(fraeser12) is vdi, "Halter aus dem Magazin")
pruefe(bib.halter_fuer_pruefung(fraeser12) is vdi, "Prüfung nicht mit dem Halter des Magazins")
pruefe(bib.halter_im_magazin(anbohrer) is None, "Anbohrer: Halter aus dem Magazin ohne Eintrag")
fraeser12.laenge_spindelnase = (
    123.0  # gemessen im eigenen Halter – zählt im Halter des Magazins nicht
)
pruefe(
    abs(bib.laenge_ab_spindelnase(fraeser12) - wz.laenge_mit_halter(fraeser12, vdi)) < 1e-9
    and bib.laenge_ab_spindelnase(fraeser12) != 123.0,
    "Länge nicht aus dem Halter des Magazins",
)
fraeser12.ausspannlaenge = 40.0
pruefe(
    abs(bib.laenge_ab_spindelnase(fraeser12) - (vdi.laenge + 40.0)) < 1e-9,
    "Länge im Halter des Magazins nicht Halterlänge + Ausspannlänge",
)
fraeser12.ausspannlaenge = 0.0
bib.magazin_fuer_pruefung = None
pruefe(bib.laenge_ab_spindelnase(fraeser12) == 123.0, "ohne Magazin: das Maß ab Spindelnase")
wieder = wz.MagazinEintrag.aus_dict(magazin.eintrag_von(fraeser12).als_dict())
pruefe(wieder.halter == vdi.kennung, "Halter nicht gespeichert")
magazin.eintrag_von(fraeser12).halter = ""
fraeser12.laenge_spindelnase = 0.0

# Fräse: die Nummer aus dem Magazin – nicht die aus der Werkzeugverwaltung.
pruefe(mg.nummer(magazin, None, anbohrer) == 1, "Anbohrer nicht T1")
pruefe(mg.nummer(magazin, None, fraeser12) == 7, "Fräser nicht T7")
# Nicht im Magazin (E3 a): die kleinste, die weder im Magazin noch im Job vergeben ist.
pruefe(mg.nummer(magazin, None, bohrer) == 2, f"Bohrer: {mg.nummer(magazin, None, bohrer)}")
job = job_mit((fraeser12, 7), (fase, 2))
pruefe(mg.nummer(magazin, job, bohrer) == 3, f"Bohrer im Job: {mg.nummer(magazin, job, bohrer)}")
pruefe(
    mg.nummer(magazin, job, bohrer, vorgemerkt={3: fase.kennung}) == 4,
    "vorgemerkte Nummer vergeben",
)
# Hat der Job das Werkzeug schon, behält es seine Nummer (E4: umnummeriert nur auf Knopfdruck).
pruefe(mg.nummer(magazin, job, fase) == 2, "Nummer im Job nicht behalten")
pruefe(mg.nummer(magazin, job_mit((anbohrer, 9)), anbohrer) == 9, "Anbohrer im Job nicht T9")

# bestueckung.platz_fuer mit der Maschine: an der Fräse (ohne Revolver) die aus dem Magazin.
pruefe(bs.platz_fuer(None, anbohrer, bib, [], maschine=fraese) == 1, "platz_fuer Fräse")
pruefe(bs.platz_fuer(None, bohrer, bib, [], maschine=fraese) == 2, "platz_fuer frei")
# Eine Maschine ohne Magazin: wie bisher die Nummer der Werkzeugverwaltung.
andere = os.path.join(ordner, "andere.FCStd")
pruefe(bs.platz_fuer(None, anbohrer, bib, [], maschine=andere) == 2, "ohne Magazin")
# Am Revolver (Plätze 1–6): der beladene Platz; sonst der erste freie, auf dem nichts beladen ist.
plaetze = list(range(1, 7))
pruefe(bs.platz_fuer(None, fraeser12, bib, plaetze, maschine=fraese) == 4, "beladen nicht P4")
magazin.eintrag_von(anbohrer).platz = 1
pruefe(bs.platz_fuer(None, bohrer, bib, plaetze, maschine=fraese) == 2, "frei: nicht P2")
pruefe(
    bs.platz_fuer(None, fraeser12, bib, plaetze, {4: bohrer.kennung}, maschine=fraese) == 2,
    "P4 im Job belegt: nicht P2",
)
pruefe(
    bs.platz_fuer(None, bohrer, bib, plaetze, {2: fase.kennung}, maschine=fraese) == 3,
    "frei nach vorgemerkt: nicht P3",
)
# Alle freien beladen: der erste freie (dann rüstet der Bediener um).
voll = dict.fromkeys((2, 3, 5, 6), fase.kennung)
pruefe(bs.platz_fuer(None, bohrer, bib, plaetze, voll, maschine=fraese) == 1, "alles beladen")
voll[1] = fraeser12.kennung
voll[4] = anbohrer.kennung
pruefe(bs.platz_fuer(None, bohrer, bib, plaetze, voll, maschine=fraese) is None, "alles belegt")
magazin.eintrag_von(anbohrer).platz = 0

# Die Listen (E7 a): beladen vorn, dann das Magazin nach seiner Nummer, dann die anderen.
reihe = mg.sortiert(bib.werkzeuge, magazin)
pruefe(reihe == [fraeser12, anbohrer, bohrer, fase], f"Reihenfolge: {[w.nummer for w in reihe]}")
pruefe(mg.sortiert(bib.werkzeuge, None)[0] is fraeser12, "ohne Magazin nicht nach Nummer")
pruefe(mg.zeile(fraeser12, magazin).startswith("T7 · P4  "), mg.zeile(fraeser12, magazin))
pruefe(mg.zeile(fraeser12, magazin, platz=False).startswith("T7  "), "ohne Platz")
pruefe(mg.zeile(anbohrer, magazin).startswith("T1  "), mg.zeile(anbohrer, magazin))
pruefe(
    mg.zeile(bohrer, magazin).startswith("–  ") and "nicht im Magazin" in mg.zeile(bohrer, magazin),
    mg.zeile(bohrer, magazin),
)
pruefe(mg.zeile(bohrer, None) == wz.zeile(bohrer), "ohne Magazin andere Zeile")
satz = mg.fehlt_text(bohrer, magazin)
pruefe("nicht im Magazin „DMU“" in satz and "Bohrer" in satz, f"gelber Satz: {satz!r}")
pruefe(not mg.fehlt_text(anbohrer, magazin) and not mg.fehlt_text(bohrer, None), "Satz zu viel")

# „Ins Magazin übernehmen“: mit der Nummer, die es im Job hat, wenn sie im Magazin frei ist –
# sonst der nächsten freien; die Werkzeugverwaltung gespeichert.
gespeichert = []
bib.speichern = lambda pfad=None: gespeichert.append(pfad)
eintrag = mg.uebernehmen(bib, magazin, bohrer, job_mit((bohrer, 5)))
pruefe(eintrag.nummer == 5 and magazin.eintrag_von(bohrer) is eintrag, f"übernommen: {eintrag}")
eintrag = mg.uebernehmen(bib, magazin, fase, job_mit((fase, 7)))  # T7 ist der Fräser
pruefe(eintrag.nummer == 2, f"belegte Nummer übernommen: {eintrag}")
pruefe(len(gespeichert) == 2 and len(magazin.eintraege) == 4, "nicht gespeichert")

# --- Die Rüstliste (Stufe H3): was an der Maschine zu tun ist ---------------------------------
# Jetzt im Magazin: T1 Anbohrer, T7 Fräser (P4), T5 Bohrer, T2 Fase.
pruefe(mg.ruesten(fraeser12, magazin, 7) == (mg.GERUESTET, "beladen auf P4"), "T7 beladen")
pruefe(mg.ruesten(anbohrer, magazin, 1)[0] == mg.EINSETZEN, "T1 einsetzen")
pruefe(mg.ruesten(anbohrer, magazin, 1, revolver=True)[1].endswith("auf P1 einsetzen"), "P1")
pruefe(
    mg.ruesten(fraeser12, magazin, 3)
    == (mg.UMNUMMERIEREN, "im Magazin T7 – Nummern aus dem Magazin"),
    f"T3 statt T7: {mg.ruesten(fraeser12, magazin, 3)}",
)
pruefe(mg.ruesten(fraeser12, magazin, 3, revolver=True)[0] == mg.UMNUMMERIEREN, "P3 statt P4")
pruefe(mg.ruesten(fraeser12, magazin, 4, revolver=True)[0] == mg.GERUESTET, "P4 am Revolver")
neu = wz.Werkzeug(nummer=9, durchmesser=6)
pruefe(mg.ruesten(neu, magazin, 9)[0] == mg.ANLEGEN, "nicht im Magazin: anlegen")
pruefe(mg.ruesten(None, magazin, 9)[0] == mg.ANLEGEN, "ohne Werkzeugverwaltung: anlegen")
pruefe(mg.ruesten(neu, None, 9) == ("", ""), "ohne Magazin")
pruefe(mg.genannt(fraeser12, magazin) == "T7" and mg.genannt(fraeser12, None) == "T1", "genannt")
pruefe(mg.genannt(neu, magazin) == wz.kurz(neu), "genannt ohne Eintrag")


# „Nummern aus dem Magazin“ (E4): Fräse – wie im Magazin, der Rest frei und nicht im Magazin.
def eintrag(werkzeug, *nummern):
    controller = [SimpleNamespace(ToolNumber=n, Label=f"T{n} Schruppen") for n in nummern]
    return bs.Eintrag("wz:" + werkzeug.kennung, werkzeug, controller)


e_fraeser, e_neu, e_fase = eintrag(fraeser12, 1), eintrag(neu, 7), eintrag(fase, 3, 4)
ziel = bs.nummern_nach_magazin([e_fraeser, e_neu, e_fase], magazin)
pruefe(
    (ziel[id(e_fraeser)], ziel[id(e_fase)], ziel[id(e_neu)]) == (7, 2, 3),
    f"Fräse: {ziel[id(e_fraeser)]}, {ziel[id(e_fase)]}, {ziel[id(e_neu)]}",
)
e_neu2 = eintrag(neu, 9)  # T9 vergibt das Magazin nicht: bleibt
pruefe(bs.nummern_nach_magazin([e_neu2], magazin)[id(e_neu2)] == 9, "T9 nicht behalten")
# Revolver (P1–P6): beladen auf P4; P1 frei; der neue auf den ersten freien ohne Beladung.
magazin.eintrag_von(anbohrer).platz = 1
e_anbohrer = eintrag(anbohrer, 4)
ziel = bs.nummern_nach_magazin([e_fraeser, e_anbohrer, e_neu], magazin, plaetze)
pruefe(
    (ziel[id(e_fraeser)], ziel[id(e_anbohrer)], ziel[id(e_neu)]) == (4, 1, 2),
    f"Revolver: {ziel[id(e_fraeser)]}, {ziel[id(e_anbohrer)]}, {ziel[id(e_neu)]}",
)
# Die Controller folgen, ihr Name auch.
geaendert = bs._nummer_setzen(e_fase.controller, 2)
pruefe(
    [tc.ToolNumber for tc in e_fase.controller] == [2, 2]
    and e_fase.controller[0].Label == "T2 Schruppen"
    and len(geaendert) == 2,
    "Controller nicht umnummeriert",
)

# Der Kopf des Programms: je Werkzeug, was zu tun ist; der Name an der Steuerung im Wechsel
# (Siemens T="…"); im Fenster je Art ein Satz.
from camaddon import postprozessor as pp  # noqa: E402


def abschnitt(nummer, art, satz, name=""):
    befehle = [("G0", {"X": 0.0, "Y": 0.0, "Z": 5.0}), ("G1", {"Z": -1.0, "F": 300.0})]
    return pp.Abschnitt(
        f"Op T{nummer}", nummer, 3000.0, False, "None", befehle, f"Fräser {nummer}",
        name_steuerung=name, ruesten_art=art, ruesten=satz,
    )  # fmt: skip


siemens = pp.STEUERUNGEN["siemens"].ersetzt(wechsel_fraesen='T="{werkzeug}" M6')
fertig = pp.programm(
    [
        abschnitt(7, mg.GERUESTET, "beladen auf P4", "FRAESER_D12"),
        abschnitt(3, mg.UMNUMMERIEREN, "im Magazin T5 – Nummern aus dem Magazin"),
        abschnitt(9, mg.ANLEGEN, "nicht im Magazin – an der Steuerung anlegen und vermessen"),
    ],
    siemens,
    pp.Maschineninfo(name="DMU"),
    name="Teil",
)
text = fertig.text
for soll in (
    '  T7 "FRAESER_D12" Fräser 7 – beladen auf P4',
    "  T3 Fräser 3 – im Magazin T5 – Nummern aus dem Magazin",
    'T="FRAESER_D12" M6',
    'T="Fraeser 3" M6',
):
    pruefe(soll in text, f"im Programm fehlt {soll!r}:\n{text[:900]}")
hinweise = " ".join(fertig.hinweise)
pruefe(
    "T3: Im Magazin der Maschine hat das Werkzeug eine andere Nummer" in hinweise
    and "T9: nicht im Magazin der Maschine" in hinweise
    and "einsetzen" not in hinweise,
    f"Hinweise: {fertig.hinweise}",
)

# Derselbe Fräser zweimal im Magazin (Manuel, 2026-10-18, CLX550: der 494W D12 als T1 im
# radialen und als T3 im axialen Halter): je Platz eine Kopie (magazin.je_platz) – mit seinem
# Eintrag, Halter, seiner Nummer und Zeile; die Bestückung im Job zählt sie getrennt.
zwilling_bib = wz.Bibliothek()
radial_h = zwilling_bib.neuer_halter("vdi30_radial")
axial_h = zwilling_bib.neuer_halter("vdi30_axial")
d12 = zwilling_bib.neues_werkzeug()
d12.nummer, d12.durchmesser, d12.name = 1, 12.0, "494W D12"
zwilling = zwilling_bib.neues_magazin("CLX550", "clx.FCStd")
erster = zwilling.hinzufuegen(d12, 1)
erster.platz, erster.halter = 1, radial_h.kennung
# wie im Fenster „Magazine“: eine zweite Zeile mit demselben Werkzeug
zweiter = wz.MagazinEintrag(3, d12.kennung, platz=4, halter=axial_h.kennung)
zwilling.eintraege.append(zweiter)
zwilling_bib.magazin_fuer_pruefung = zwilling
kopien = mg.sortiert(zwilling_bib.werkzeuge, zwilling, zwilling_bib)
pruefe(
    [w.magazin_nummer for w in kopien] == [1, 3], f"je Platz: {[w.magazin_nummer for w in kopien]}"
)
pruefe(all(w.kennung == d12.kennung for w in kopien), "andere Kennung")
pruefe(zwilling.eintrag_von(kopien[1]) is zweiter, "Eintrag der Kopie T3")
pruefe(zwilling.eintrag_von(d12) is erster, "ohne Kopie nicht der erste Eintrag")
pruefe(
    zwilling_bib.halter_fuer_pruefung(kopien[1]) is axial_h
    and zwilling_bib.halter_fuer_pruefung(kopien[0]) is radial_h,
    "Halter je Platz",
)
pruefe(mg.nummer(zwilling, None, kopien[1]) == 3, f"Nummer: {mg.nummer(zwilling, None, kopien[1])}")
zeilen = [mg.zeile(w, zwilling) for w in kopien]
pruefe(
    zeilen[1].startswith("T3 · P4") and axial_h.name in zeilen[1] and radial_h.name in zeilen[0],
    f"Zeilen: {zeilen}",
)
pruefe(
    mg.index_von(kopien, kopien[1]) == 1
    and mg.index_von(kopien, kennung=d12.kennung, nummer=4) == 1
    and mg.index_von(kopien, kennung=d12.kennung, nummer=1) == 0,
    "index_von",
)
pruefe(
    bs._schluessel(None, kopien[0]) != bs._schluessel(None, kopien[1])
    and bs._schluessel(None, d12) == "wz:" + d12.kennung,
    "Bestückung: ein Schlüssel für beide Plätze",
)
# Steht er nur einmal im Magazin: auch eine Kopie (die Liste zeigt das Magazin: Platz, Halter),
# im Job aber wie bisher – derselbe Schlüssel, die Nummer aus dem Magazin oder dem Job.
zwilling.eintraege.remove(zweiter)
einmal = mg.sortiert(zwilling_bib.werkzeuge, zwilling, zwilling_bib)
pruefe(
    len(einmal) == 1
    and einmal[0].magazin_nummer == 1
    and not einmal[0].magazin_mehrfach
    and radial_h.name in mg.zeile(einmal[0], zwilling)
    and bs._schluessel(None, einmal[0]) == "wz:" + d12.kennung,
    f"einmal: {einmal}",
)
# Je Platz, wie weit er herausschaut (Manuel, 2026-10-18: „der standartwert kommt aus werkzeugliste
# aber im magazin extra dafür ein wert“): der Standard 30 aus der Werkzeugliste, am Platz T1 45.
d12.ausspannlaenge = 30.0
erster.heraus = 45.0
zwilling_bib.magazin_fuer_pruefung = zwilling
gelesen = wz.MagazinEintrag.aus_dict(erster.als_dict())
pruefe(gelesen.heraus == 45.0, f"gespeichert: {gelesen}")
pruefe(wz.MagazinEintrag.aus_dict({"nummer": 1, "werkzeug": "x"}).heraus == 0.0, "alt ohne heraus")
pruefe(zwilling_bib.heraus_im_magazin(d12) == 45.0, "heraus am Platz")
pruefe(
    abs(zwilling_bib.laenge_ab_spindelnase(d12) - (radial_h.laenge + 45.0)) < 1e-9,
    f"Länge am Platz: {zwilling_bib.laenge_ab_spindelnase(d12)}",
)
# Die Kühlung je Platz (Manuel, 2026-12-09: „wenn ich das Werkzeug belade … muss ich ja
# entscheiden, ob ich Innenkühlung, Außenkühlung, Luftkühlung usw. habe“): gespeichert und gelesen;
# ältere Magazine und Unbekanntes lesen sich als „wie an der Bearbeitung“; ein neuer Eintrag kommt
# mit außen, ein Werkzeug mit Innenkühlung (Werkzeugliste) mit innen.
erster.kuehlung = "luft"
pruefe(wz.MagazinEintrag.aus_dict(erster.als_dict()).kuehlung == "luft", "Kühlung gespeichert")
pruefe(wz.MagazinEintrag.aus_dict({"nummer": 1, "werkzeug": "x"}).kuehlung == "", "alt: leer")
pruefe(wz.MagazinEintrag.aus_dict({"kuehlung": "Wasser"}).kuehlung == "", "unbekannt: leer")
neu_mag = wz.Magazin("Kühlung")
pruefe(neu_mag.hinzufuegen(d12).kuehlung == "aussen", "neu: außen")
ikz = wz.Werkzeug.aus_dict(d12.als_dict())
ikz.kennung, ikz.faehigkeiten = "ikz", {"kuehlung_innen": True}
pruefe(neu_mag.hinzufuegen(ikz).kuehlung == "innen", "mit Innenkühlung: innen")
texte = [wz.kuehlart_text(a) for a in ("", "aussen")]
pruefe(texte == ["wie an der Bearbeitung", "außen (Kühlschmierstoff)"], f"Texte: {texte}")
from camaddon import reichweite as rw  # noqa: E402

laenge_platz, quelle = rw.laenge_des_werkzeugs(d12, zwilling_bib)
pruefe(
    abs(laenge_platz - (radial_h.laenge + 45.0)) < 1e-9 and quelle == rw.LAENGE_AUSSPANN,
    f"Reichweite: {laenge_platz} {quelle}",
)
pruefe(d12.ausspannlaenge == 30.0, "der Standard geändert")
# „T1 auf 52 mm ausspannen“: in den Platz, nicht in die Werkzeugliste; der Verweis trägt den Platz.
rw.ausspannen_setzen(d12, 0.0, 52.0, zwilling_bib)
pruefe(erster.heraus == 52.0 and d12.ausspannlaenge == 30.0, f"ausspannen: {erster}")
kopie_t1 = mg.je_platz([d12], zwilling, zwilling_bib)[0]
ziel = rw.ausspannen_ziel(kopie_t1, 123.456, 55)
pruefe(rw.ausspannen_lesen(ziel) == (1, 123.456, 55.0, 1), f"Verweis: {ziel}")
pruefe(rw.ausspannen_lesen("ausspannen:1:111.000:41") == (1, 111.0, 41.0, None), "alter Verweis")
pruefe(rw.ausspannen_werkzeug(zwilling_bib, 1, 1).magazin_nummer == 1, "Werkzeug zum Verweis")
ohne_magazin = wz.Bibliothek()
w_ohne = ohne_magazin.neues_werkzeug()
w_ohne.ausspannlaenge = 30.0
rw.ausspannen_setzen(w_ohne, 0.0, 41.0, ohne_magazin)
pruefe(w_ohne.ausspannlaenge == 41.0, "ohne Magazin: in die Werkzeugliste")
erster.heraus = 0.0

# Mehrere Magazine einer Maschine (Standard-Beladungen): das am Job gewählte, sonst das geltende.
zweites = zwilling_bib.neues_magazin("CLX550 Satz 2", "clx.FCStd")
pruefe(not zweites.gilt and zwilling_bib.magazine_der_maschine("clx.FCStd")[0] is zwilling, "Folge")
pruefe(mg.des_jobs(None, zwilling_bib, "clx.FCStd") is zwilling, "ohne Wahl: das geltende")
pruefe(
    mg.des_jobs(None, zwilling_bib, "clx.FCStd", kennung=zweites.kennung) is zweites,
    "gewählt: das zweite",
)
pruefe(
    mg.des_jobs(None, zwilling_bib, "andere.FCStd", kennung=zweites.kennung) is None,
    "das Magazin einer anderen Maschine",
)

sprache.setze_sprache(vorher)
if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
