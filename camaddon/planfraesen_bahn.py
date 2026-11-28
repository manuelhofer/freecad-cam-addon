# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Bahn „Planfräsen“ (W-006 S3, 4.1 Punkt 1): eine Fläche oben eben – Zeilen hin und her,
in Lagen vom Rohteil bis auf die Fläche plus Aufmaß.

- Je gewählter ebener Fläche nach oben (hoehenfeld.ebenen_oben) die Lagen in gleichen
  Schritten von höchstens der Zustellung, von der Oberkante (das Rohteil) bis auf ihre Höhe
  plus Aufmaß.
- Zeilen in der längeren Richtung der Fläche (längs x oder längs y), quer höchstens den
  Zeilenabstand (ae) auseinander; der ebene Teil der Stirn ragt seitlich um SEITE_ANTEIL · Ø
  über den Rand – so bleibt dort kein Grat –, eine Zeile in der Mitte, wenn die Fläche
  schmaler ist. Zeilen, unter denen kein Rohteil liegt, fallen weg (keine Leerzeile, W-006
  Grundsatz 5).
- Längs reicht jede Zeile um den Überlauf (UEBERLAUF_ANTEIL · Ø, W-006 4.1.1) über die Fläche
  hinaus; wo die Hüllfläche (hoehenfeld.je_zeile, das Teil ohne diese Fläche) höher liegt als
  die Lage – eine Wand, ein Absatz nach oben –, hält sie an. Hin und her
  (vierachs_bahn._fahrten): Am Ende einer Zeile ein Halbkreis (G2/G3) zur nächsten, wo beide
  Zeilen dort frei sind; sonst in der Tiefe quer hinüber, oder abheben. Die erste Zeile einer
  Lage beginnt an dem Ende, das in der Luft liegt.
- Hinein: in der Luft (neben dem Rohteil) senkrecht mit dem Eintauchvorschub – beginnt die
  Zeile mit der Mitte der Stirn neben dem Rohteil, so weit daneben, dass der Fräser frei ist,
  und seitlich hinein; neben einer Zeile, die auf der Lage schon gefräst ist, senkrecht (nur
  ihr Streifen ae steht unter der Stirn); sonst im Material mit der Helix am Anfang der Zeile
  (_helix_platz: 0,9 R oder 0,45 R, die Mitte auf der Zeile oder einen Radius nach innen, alles
  im Kreis erlaubt) und hinüber an ihren Anfang; nur ohne Platz für den Kreis über die Rampe mit
  dem Eintauchwinkel längs der ersten Zeile (vierachs_bahn._rampe).
- Beim Austritt aus dem Rohteil fährt die Zeile mit AUSTRITT_ANTEIL des Vorschubs (W-006 E6,
  erster Schritt: Grat beim Austritt).
- Gleichlauf durchgehend (Grundsatz 4) kommt mit der Spirale von außen nach innen, sobald das
  Bahnmodell Konturen versetzen kann (S3e); hin und her ist jede zweite Zeile Gegenlauf.
- Mit Materialstand (W-012, materialstand): Was die Operationen davor schon weggenommen haben,
  fräst es nicht noch einmal. Die Lagen beginnen am höchsten Material, das die Zeilen
  erreichen; je Lage fährt eine Zeile nur, wo ihre Stirn Material über der Lage trifft – über
  eine kurze Lücke im Vorschub hinweg (wie das Räumen). Senkrecht hinein, wo unter der Stirn
  höchstens am Rand ein Streifen ae steht (wie neben der vorigen Zeile) – Helix oder Rampe nur,
  wo Material unter ihrer Mitte steht; der Eilgang hinab endet über dem Material unter der Stirn.

Gerechnet in (u, v, z): u längs der Zeilen, v quer, z nach oben; die Punkte am Ende in x und
y des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import dataclasses
import math
from dataclasses import dataclass

import numpy as np

from . import bahn as bn
from . import hoehenfeld as hf
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_planbahn as vp
from .sprache import tr

UEBERLAUF_ANTEIL = 0.6  # vom Fräser-Ø: so weit läuft die Mitte längs über die Fläche hinaus
SEITE_ANTEIL = 0.2  # vom Fräser-Ø: so weit ragt der ebene Teil der Stirn seitlich über den Rand
UEBERSTAND = 1.0  # mm – so weit überragt der ebene Teil der Stirn den Rand des Rohteils mindestens
WANDZEILE_NAH = 0.05  # mm – liegt eine Zeile so nah an der Zeile an der Wand, fährt sie allein
AUSTRITT_ANTEIL = 0.5  # vom Vorschub: so langsam beim Austritt aus dem Rohteil
# × Vorschub: so schnell durchs Freie hinter dem Rohteil – der Überlauf am Zeilenende und der
# Halbkreis zur nächsten Zeile, wenn der ganze Fräser neben dem Rohteil steht (G1, wie
# raeumen_bahn.RUECKWEG). Der Prüfstand zählt nach, dass dabei nichts abgetragen wird.
SCHNELL = 3.0
SCHRITT = hf.SCHRITT  # mm – Raster längs der Zeilen
VORSCHAU_SCHRITT = 1.0  # mm – für die Vorschau im Assistenten
GLEICH = vb.GLEICH
# Mit Materialstand: So viel muss über einer Lage stehen, damit es als Material zählt; eine Lücke
# im Weggefrästen bis LUECKE Durchmesser (mindestens LUECKE_MIN) fährt die Zeile im Vorschub durch
# – Abheben und wieder Einfahren dauert länger (wie raeumen_bahn).
MATERIAL = 0.05  # mm
LUECKE = 2.0
LUECKE_MIN = 20.0  # mm


@dataclass(frozen=True)
class Planwerte:
    """Was das Planfräsen braucht; Längen in mm, z nach oben im Job."""

    form: object  # fraeserform.Form des Fräsers – mit ebener Stirn (Schaft-, Torus-, Planfräser)
    zustellung: float  # ap: höchstens so tief je Lage
    zeilenabstand: float  # ae: höchstens so weit rücken die Zeilen quer
    aufmass: float  # bleibt auf der Fläche stehen (0: fertig)
    oben: float  # z der Oberkante: das Rohteil (hier beginnen die Lagen)
    sicher: float  # z für den Eilgang über allem
    rohteil: tuple  # (x_von, x_bis, y_von, y_bis) des Rohteils von oben
    ueberlauf: float = None  # längs über die Fläche hinaus (Mitte des Fräsers); None: Vorschlag
    seite: float = None  # seitlich über den Rand (ebener Teil der Stirn); None: Vorschlag
    sicherheit: float = vb.SICHERHEIT  # so weit über dem Material endet der Eilgang hinab
    eintauchwinkel: float = vb.EINTAUCHWINKEL  # Grad, für die Rampe ins Material
    austritt: float = AUSTRITT_ANTEIL
    # Die Zeilen längs x (True) oder längs y (False); None: beide rechnen, die schnellere nehmen
    # (Grundsatz 0 der Strategien: die Zeit entscheidet).
    laengs: bool = None
    vorschub: float = 0.0  # mm/min – für die Zeit im Vergleich; 0: 1000
    eintauchen: float = 0.0  # mm/min senkrecht ins Material; 0: wie der Vorschub
    # Die Maschine des Jobs (maschinenspeicher.dynamik_des_jobs; Frage 13): Eilgang (mm/min) und
    # Beschleunigung (mm/s²) für die Zeit, nach der die Variante fällt; 0: die Vorgaben.
    eilgang: float = 0.0
    beschleunigung: float = 0.0
    # Nur im Gleichlauf (Manuel 2026-10-02: „auswählbar, ob er abhebt und wieder von vorne
    # anfängt“): jede Zeile in dieselbe Richtung, danach abheben und von vorne
    # (vierachs_bahn._einzeln);
    # sonst hin und her. `gleichlauf`: die Richtung dafür bei M3 (spindel.fuer_m3).
    nur_gleichlauf: bool = False
    gleichlauf: bool = True
    # Die Zeilen abwechselnd von beiden offenen Seiten nach innen, alle im Gleichlauf, so wenige
    # wie möglich (_von_beiden_seiten; Frage 2, Manuel am 2026-11-13: „1. ok“) – wo das schneller
    # ist als ohne. Wo es nicht geht (eine Wand quer oder am Zeilenende, Materialstand mit
    # Lücken) oder langsamer wäre, gilt `nur_gleichlauf`.
    beidseitig: bool = False


@dataclass
class Planbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    flaechen: int  # so viele Flächen
    lagen: int  # Lagen, über alle Flächen
    zeilen: int  # Zeilen, über alle Flächen und Lagen
    z_min: float  # die tiefste Spitze (mm)
    laenge: float  # mm im Vorschub
    richtungen: tuple = ()  # je gefräster Fläche: True = Zeilen längs x, False = längs y
    zeit: float = 0.0  # Minuten (bahn.zeit: Vorschub, Eilgang, Beschleunigung, Ecken)
    zeit_andere: float = None  # Minuten in der anderen Zeilenrichtung; None: nicht gerechnet
    # Mit Materialstand (W-012): was über den Flächen noch steht und was die Operationen davor
    # dort schon weggenommen haben (mm³), und welche das waren.
    noch: float = 0.0
    weg: float = 0.0
    davor: list = None


@dataclass
class _Ebene:
    """Die Bahn über eine Fläche in einer Zeilenrichtung."""

    punkte: list
    lagen: int
    zeilen: int
    z_min: float
    laenge: float
    laengs_x: bool
    zeit: float  # Minuten
    noch: float = 0.0  # mit Materialstand: wie Planbahn
    weg: float = 0.0
    davor: tuple = ()
    getaucht: int = 0  # so oft senkrecht ins Material (neben der Zeile davor: der Streifen ae)


def ueberlauf_vorschlag(form):
    """Der Überlauf längs, wenn nichts anderes gesagt ist: UEBERLAUF_ANTEIL · Ø."""
    return UEBERLAUF_ANTEIL * 2 * form.radius


def rest_an_der_wand(zeilenabstand):
    """So viel lässt das Planfräsen an einer Wand höchstens stehen – so breit ist der Rest für
    die Kontur danach (P-2026-10-02-17): ein Zeilenabstand und die Zugabe der Hüllfläche. Seit
    der Zeile an der Wand (P-2026-10-02-18) ist es meist nur die Zugabe; der Zeilenabstand
    bleibt die sichere Grenze (Bögen zwischen Zeilenenden an runden Wänden)."""
    return zeilenabstand + hf.TOLERANZ + vb.RAND


def planen(netz, werte, ebenen, schritt=SCHRITT, stand=None):
    """Die Bahn „Planfräsen“ (Planbahn) über die Flächen `ebenen` ([hoehenfeld.Ebene]) mit den
    Werten `werte`; `netz` ist das Teil ohne diese Flächen (hoehenfeld.netz_ohne). Je Fläche
    die Zeilen längs x oder längs y – ohne Vorgabe (`werte.laengs` None) beide gerechnet und
    die schnellere genommen (bahn.zeit mit Vorschub, Eilgang und Beschleunigung). `stand`: der
    Materialstand davor (materialstand, W-012) – was die Operationen davor weggenommen haben,
    fräst es nicht noch einmal. ValueError mit einem Satz, wenn es nicht geht."""
    w = werte
    form = w.form
    r_eben = vp.ebener_radius(form)
    if r_eben <= 0:
        raise ValueError(tr("pf.fehler.form"))
    if w.zustellung <= 0 or w.zeilenabstand <= 0:
        raise ValueError(tr("pf.fehler.werte"))
    if w.zeilenabstand > 2 * r_eben:
        raise ValueError(tr("pf.fehler.zeilenabstand"))
    if not ebenen:
        raise ValueError(tr("pf.fehler.keine_ebene"))
    ueberlauf = ueberlauf_vorschlag(form) if w.ueberlauf is None else w.ueberlauf
    seite = SEITE_ANTEIL * 2 * form.radius if w.seite is None else w.seite
    toleranz = hf.netz_fuer(netz, ebenen[0]).toleranz if ebenen else hf.TOLERANZ
    zugabe = toleranz + vb.RAND
    geformt = form.mit_aufmass(toleranz)
    punkte = []
    lagen_gesamt = zeilen_gesamt = gefraest = 0
    z_min = math.inf
    laenge = zeit = zeit_andere = 0.0
    richtungen = []
    noch = weg = 0.0
    davor = []
    kandidaten = (True, False) if w.laengs is None else (bool(w.laengs),)
    fertig = []  # die Flächen darüber, schon in dieser Bahn
    zu_schmal = []  # Flächen, zwischen deren Wänden der Fräser keine Zeile unterbringt
    for ebene in sorted(ebenen, key=lambda e: -e.z):
        # Liegt die Fläche ganz unter einer, die diese Bahn schon geplant hat (der Boden einer
        # Tasche unter der Oberseite), beginnen ihre Lagen dort – darüber ist weggeräumt, wie
        # beim Räumen (P-2026-10-01-49; vorher ab dem Rohteil, die oberen Lagen in der Luft).
        oben = w.oben
        for darueber in fertig:
            if _umfasst(darueber, ebene):
                oben = min(oben, darueber.z + w.aufmass)
        fertig.append(ebene)
        tiefere = [e for e in ebenen if e.z < ebene.z - GLEICH]
        ergebnisse = []
        for laengs_x in kandidaten:
            e = _ebene(
                hf.netz_fuer(netz, ebene),
                w,
                ebene,
                laengs_x,
                r_eben,
                ueberlauf,
                seite,
                zugabe,
                geformt,
                schritt,
                oben,
                tiefere,
                stand,
            )
            if w.beidseitig and e != ZU_SCHMAL and e is not None:
                # Von beiden Seiten nur, wo es schneller ist als ohne (und nicht dafür ins
                # Material taucht): Mit vielen schmalen Zeilen (Ø 12, ae 1,5) kostet das Abheben
                # je Zeile mehr, als der Gleichlauf bringt – am Block 60 × 40 mit Absatz 3,20
                # statt 2,28 min (gemessen 2026-11-13). Mit dem Planfräser gewinnt es über die
                # Zeilenzahl.
                ohne = _ebene(
                    hf.netz_fuer(netz, ebene),
                    dataclasses.replace(w, beidseitig=False),
                    ebene,
                    laengs_x,
                    r_eben,
                    ueberlauf,
                    seite,
                    zugabe,
                    geformt,
                    schritt,
                    oben,
                    tiefere,
                    stand,
                )
                if ohne != ZU_SCHMAL and ohne is not None and ohne.lagen:
                    rang = lambda b: (b.getaucht > 0 and not w.nur_gleichlauf, b.zeit)  # noqa: E731
                    if not e.lagen or rang(ohne) <= rang(e):
                        e = ohne
            if e == ZU_SCHMAL:
                if ebene.name not in zu_schmal:
                    zu_schmal.append(ebene.name)
            elif e is not None:
                ergebnisse.append(e)
        if stand is not None and ergebnisse:
            # Was über der Fläche noch steht und wer dort schon war – aus der ersten Richtung.
            noch += ergebnisse[0].noch
            weg += ergebnisse[0].weg
            davor += [name for name in ergebnisse[0].davor if name not in davor]
            ergebnisse = [e for e in ergebnisse if e.lagen]
        if not ergebnisse:
            continue
        # Die schnellere Richtung – aber zuerst die, in der nirgends senkrecht ins Material
        # getaucht wird (Grundsatz Einfahren; ein Messerkopf taucht nicht). Seit die Stücke neben
        # einer Insel aus der Luft kommen, gewann sonst an zwei Zapfen die Richtung, in der das
        # Stück zwischen ihnen bleibt: 12-mal 5 mm senkrecht mit dem Ø 32 für 0,2 min (nachgestellt
        # am 2026-11-13).
        # Nicht „nur im Gleichlauf“: Dort beginnt vor einer Wand jede Zeile so, das ist gewählt.
        ergebnisse.sort(key=lambda e: (e.getaucht > 0 and not w.nur_gleichlauf, e.zeit))
        beste = ergebnisse[0]
        punkte.extend(beste.punkte)
        gefraest += 1
        lagen_gesamt += beste.lagen
        zeilen_gesamt += beste.zeilen
        z_min = min(z_min, beste.z_min)
        laenge += beste.laenge
        zeit += beste.zeit
        richtungen.append(beste.laengs_x)
        if zeit_andere is not None:
            zeit_andere = zeit_andere + ergebnisse[1].zeit if len(ergebnisse) > 1 else None
    if gefraest == 0:
        if davor:
            from . import materialstand as mst  # erst hier: es bringt den Job mit

            raise mst.schon_weg(davor)
        if zu_schmal:
            # Manuels Messspitzenhalter (2026-10-18): Ringfläche 8 mm breit zwischen Bund und Rand,
            # Fräser Ø 12 – „steht nichts“ hieß es, dabei kam er nur nicht hinein.
            from .reichweite import weg_text

            raise ValueError(
                tr(
                    "pf.fehler.zu_schmal",
                    flaechen=", ".join(zu_schmal),
                    d=weg_text(2 * form.radius),
                )
            )
        raise ValueError(tr("pf.fehler.nichts"))
    return Planbahn(
        punkte,
        gefraest,
        lagen_gesamt,
        zeilen_gesamt,
        z_min if math.isfinite(z_min) else 0.0,
        laenge,
        tuple(richtungen),
        zeit,
        zeit_andere,
        noch,
        weg,
        davor,
    )


def _umfasst(oben, unten):
    """Liegt die Fläche `unten` (hoehenfeld.Ebene) in der Ausdehnung von `oben` und tiefer?"""
    return (
        unten.z < oben.z - GLEICH
        and oben.x_von - GLEICH <= unten.x_von
        and unten.x_bis <= oben.x_bis + GLEICH
        and oben.y_von - GLEICH <= unten.y_von
        and unten.y_bis <= oben.y_bis + GLEICH
    )


ZU_SCHMAL = "zu schmal"  # _ebene: der Fräser kommt mit keiner Zeile zwischen die Wände


def _ebene(
    netz,
    w,
    ebene,
    laengs_x,
    r_eben,
    ueberlauf,
    seite,
    zugabe,
    geformt,
    schritt,
    oben,
    tiefere=(),
    stand=None,
    gesenkt=False,
):
    """Die Bahn über eine Fläche mit den Zeilen längs x (`laengs_x`) oder längs y, die Lagen ab
    `oben` – None, wenn nichts zu fräsen ist (nichts drüber, keine Zeile mit Rohteil).
    `tiefere`: die tieferen Flächen derselben Bahn (_abgedeckt). `stand`: der Materialstand
    davor – ohne Lage, wenn über der Fläche nichts mehr steht, was die Zeilen erreichen;
    `gesenkt`: `oben` kommt schon aus ihm."""
    punkte = []
    lagen_gesamt = zeilen_gesamt = 0
    getaucht = []  # wo eine Fahrt senkrecht ins Material taucht (_einfahrt)
    z_min = math.inf
    laenge = 0.0
    ziel = ebene.z + w.aufmass
    if oben <= ziel + GLEICH:
        return None  # steht nichts drüber
    if laengs_x:
        u_von, u_bis, v_von, v_bis = ebene.x_von, ebene.x_bis, ebene.y_von, ebene.y_bis
        roh_u, roh_v = w.rohteil[0:2], w.rohteil[2:4]
    else:
        u_von, u_bis, v_von, v_bis = ebene.y_von, ebene.y_bis, ebene.x_von, ebene.x_bis
        roh_u, roh_v = w.rohteil[2:4], w.rohteil[0:2]
    # Das Raster längs: die Zeilen reichen um den Überlauf über die Fläche hinaus, die
    # Hüllfläche um den halben Zeilenabstand weiter – dort prüft der Halbkreis, ob er frei ist.
    halb = w.zeilenabstand / 2
    u0, u1 = u_von - ueberlauf - halb, u_bis + ueberlauf + halb
    anzahl = max(2, int(math.ceil((u1 - u0) / schritt - 1e-9)) + 1)
    u_stellen = np.linspace(u0, u1, anzahl)
    schritt_u = float(u_stellen[1] - u_stellen[0])
    # Der Rand der Fläche quer: Vor einer Wand fährt die Wandfahrt über die erste und letzte
    # Zeile hinaus bis an den Rand – so weit es dort erlaubt ist (_wandfahrt).
    v_rand = (float(v_von), float(v_bis))
    roh_rand = hf.je_zeile(netz, geformt, v_rand, u0, schritt_u, anzahl, laengs_x).T
    hoehe_rand = roh_rand + zugabe
    # Offen: am Rand, mehr als R von den Enden der Fläche weg (dort reichte die Stirn an eine Wand
    # quer, etwa den Absatz neben der Fläche – um R berührt sie ihn gerade), steht nichts höher
    # als die Fläche.
    mitte = (u_von + u_bis) / 2
    weg_vom_ende = r_eben + zugabe + schritt_u
    von, bis = min(u_von + weg_vom_ende, mitte), max(u_bis - weg_vom_ende, mitte)
    am_rand = np.abs(u_stellen - np.clip(u_stellen, von, bis)) <= schritt_u / 2 + GLEICH
    offen = [not np.any(roh_rand[i][am_rand] > ziel + GLEICH) for i in (0, 1)]
    abgedeckt = [_abgedeckt(tiefere, laengs_x, (u_von, u_bis), (v_von, v_bis), i) for i in (0, 1)]
    # Die Lagen. Steht vor der ersten Zeile eine Wand (in einer Tasche immer), hat sie keine
    # freie Seite und schneidet in voller Breite: dann je Lage höchstens so tief, dass
    # 2 R · Tiefe nicht über ae · ap liegt (P-2026-10-01-49; im Taschenboden der Platte 20 tief).
    zustellung = w.zustellung
    if not offen[0] or abgedeckt[0]:
        zustellung = min(zustellung, w.zeilenabstand * w.zustellung / (2 * r_eben))
    anzahl_lagen = max(1, int(math.ceil((oben - ziel - hf.LAGEN_SPIEL) / zustellung)))
    lagen = oben - (oben - ziel) * np.arange(1, anzahl_lagen + 1) / anzahl_lagen
    # Auf einer offenen Seite (am Rand steht nichts höher als die Fläche, keine Wand) greifen
    # die erste und die letzte Zeile höchstens so breit ins Rohteil, dass Breite · Tiefe der
    # Lage nicht über ae · ap liegt (P-2026-10-01-49): Mit SEITE_ANTEIL allein griff die erste
    # Zeile 0,8 · Ø breit – auf der Platte 20 mm tief, ein Vollschnitt; ragt das Rohteil weiter
    # als R über die Fläche, war es ein Schlitz in voller Breite. Flache Lagen (Planen 1 mm)
    # behalten den Überlauf.
    tiefe_lage = (oben - ziel) / anzahl_lagen
    breit = max(
        w.zeilenabstand,
        min(2 * r_eben - seite, w.zeilenabstand * w.zustellung / max(tiefe_lage, GLEICH)),
    )
    v_start = v_von + r_eben - seite
    v_ende = v_bis - (r_eben - seite)
    # Über die offene Seite bis an den Rand des Rohteils – außer eine tiefere Fläche derselben
    # Bahn liegt dahinter: Deren Lagen beginnen am Rohteil und räumen es dort ohnehin; am Zapfen
    # fräste die Oberseite sonst die ganze Platte 1 mm ab und der Boden darum danach noch einmal
    # (P-2026-10-02-21). Ohne Ausgriff schneidet die erste Zeile dann in voller Breite – darum
    # oben die Zustellung wie vor einer Wand.
    if offen[0] and not abgedeckt[0]:
        v_start = min(v_start, roh_v[0] - r_eben + breit)
    if offen[1] and not abgedeckt[1]:
        v_ende = max(v_ende, roh_v[1] + r_eben - breit)
    v_zeilen = _zeilen_quer(v_start, v_ende, 0.0, w.zeilenabstand)
    # Im Gleichlauf von beiden Seiten (beide offen): so wenige Zeilen, wie es geht. Die äußeren
    # dürfen bis `breit` ins Rohteil greifen; der ebene Teil der Stirn muss nur den Rand des
    # Rohteils überdecken, nicht um SEITE_ANTEIL · Ø überragen – an Manuels Platte mit dem Plan 50
    # sechs Zeilen zu 35 statt sieben zu 30 (Frage 2, Manuel am 2026-11-13: „1. ok“).
    beidseitig = w.beidseitig and offen[0] and offen[1] and not abgedeckt[0] and not abgedeckt[1]
    if beidseitig:
        innen_a = max(v_start, min(roh_v[0] - r_eben + breit, roh_v[0] + r_eben - UEBERSTAND))
        innen_e = min(v_ende, max(roh_v[1] + r_eben - breit, roh_v[1] - r_eben + UEBERSTAND))
        if innen_e - innen_a > GLEICH:
            n_zeilen = int(math.ceil((innen_e - innen_a) / w.zeilenabstand - 1e-9)) + 1
            luft = max((n_zeilen - 1) * w.zeilenabstand - (innen_e - innen_a), 0.0) / 2
            v_zeilen = np.linspace(
                max(v_start, innen_a - luft), min(v_ende, innen_e + luft), n_zeilen
            )
    # Vor einer Wand längs der Zeilen (die Seite ist nicht offen) ragte die letzte Zeile in die
    # Wand und fiel weg – die vorige ließ an ihr bis zu einem Zeilenabstand stehen (gemessen
    # 0,5 mm, P-2026-10-02-18). Dazu eine Zeile, die an der Wand entlang fräst: die Stirn im
    # Abstand der Zugabe von ihr.
    r_voll = float(w.form.radius)
    for seite_zu, v_wand in (
        (not offen[0], v_von + r_voll + zugabe),
        (not offen[1], v_bis - r_voll - zugabe),
    ):
        if seite_zu and not np.any(np.abs(v_zeilen - v_wand) < WANDZEILE_NAH):
            v_zeilen = np.sort(np.append(v_zeilen, v_wand))
    # Keine Leerzeile: nur Zeilen, unter denen das Rohteil liegt.
    v_zeilen = v_zeilen[
        (v_zeilen + r_eben > roh_v[0] + GLEICH) & (v_zeilen - r_eben < roh_v[1] - GLEICH)
    ]
    if not len(v_zeilen):
        return ZU_SCHMAL  # zwischen den Wänden kein Platz für eine Zeile (planen sagt es)
    huelle = hf.je_zeile(netz, geformt, v_zeilen, u0, schritt_u, anzahl, laengs_x)
    roh = huelle.T  # (Zeilen, Stellen); −inf, wo er nichts trifft
    hoehe = roh + zugabe
    # Zwischen weit auseinanderliegenden Zeilen: Prüfzeilen für Schritt, Halbkreis und die
    # Fahrten an der Wand – auch vor der ersten und hinter der letzten bis an den Rand.
    zwischen_v, zwischen_von = vb._zwischen(v_zeilen, r_voll)
    rand_v, rand_von = [], []
    for seite_i, (a, b) in enumerate(((v_rand[0], v_zeilen[0]), (v_zeilen[-1], v_rand[1]))):
        werte_rand, _von = vb._zwischen(np.array([a, b]), r_voll)
        rand_v.extend(werte_rand)
        rand_von.extend([seite_i] * len(werte_rand))
    pruef_v = np.concatenate([zwischen_v, np.array(rand_v)])
    if len(pruef_v):
        roh_zw = hf.je_zeile(netz, geformt, pruef_v, u0, schritt_u, anzahl, laengs_x).T
    else:
        roh_zw = np.zeros((0, anzahl))
    hoehe_zw = roh_zw + zugabe
    im_ueberlauf = (u_stellen >= u_von - ueberlauf - GLEICH) & (
        u_stellen <= u_bis + ueberlauf + GLEICH
    )
    im_rohteil = (u_stellen + r_eben > roh_u[0] + GLEICH) & (u_stellen - r_eben < roh_u[1] - GLEICH)
    material = None
    noch = weg = 0.0
    davor = ()
    if stand is not None:
        r_voll = float(w.form.radius)
        innen, aussen = max(r_voll - stand.schritt, 0.0), r_voll + stand.schritt
        uu, vv = np.meshgrid(u_stellen, v_zeilen)  # (Zeilen, Stellen)
        xx, yy = (uu, vv) if laengs_x else (vv, uu)
        # Was über der Fläche noch steht und wer dort schon war: wohin die Stirn auf ihr kommt.
        boden = ((hoehe <= ziel + GLEICH) | (roh <= ziel + GLEICH)) & im_ueberlauf[None, :]
        bereich = stand.maske_um_punkte(xx[boden], yy[boden], r_voll)
        noch, weg = stand.volumen(bereich, ziel)
        davor = tuple(stand.wer(bereich))
        # Was die Zeilen überhaupt erreichen (auf der obersten Lage dürfen sie am weitesten).
        frei_oben = ((hoehe <= oben + GLEICH) | (roh <= ziel + GLEICH)) & im_ueberlauf[None, :]
        reich = stand.maske_um_punkte(xx[frei_oben], yy[frei_oben], innen)
        voll = bool(reich.any()) and bool((stand.quader.h[reich] >= oben - GLEICH).all())
        if not voll:  # sonst steht überall noch das ganze Rohteil: wie ohne Materialstand
            if not reich.any():
                return ZU_SCHMAL  # die Stirn kommt nirgends auf die Lage: zu eng zwischen Wänden
            hoechste = stand.hoechste(reich)
            if hoechste is None or hoechste <= ziel + MATERIAL:
                return _Ebene([], 0, 0, math.inf, 0.0, laengs_x, 0.0, noch, weg, davor)
            if not gesenkt and hoechste < oben - GLEICH:
                # Die Lagen beginnen am höchsten Material, das die Zeilen erreichen.
                return _ebene(
                    netz,
                    w,
                    ebene,
                    laengs_x,
                    r_eben,
                    ueberlauf,
                    seite,
                    zugabe,
                    geformt,
                    schritt,
                    hoechste,
                    tiefere,
                    stand,
                    True,
                )
            mitte = max(r_voll - w.zeilenabstand, 0.0)  # der Teil der Stirn ohne den Streifen ae
            material = (xx, yy, innen, aussen, max(LUECKE * 2.0 * r_voll, LUECKE_MIN), mitte)
    vorige = oben
    vorher_drin = None
    for lage in lagen:
        lage = float(lage)
        # Die Lage darf dorthin, wo die Hüllfläche nicht höher liegt – und über den Rand
        # der Fläche hinaus auch, wo nichts höher steht als die Fläche selbst: Die
        # Seitenwand des Teils endet genau auf ihrer Höhe, die Zugabe hielte die unterste
        # Lage sonst vor ihr an (wie bei Plan indexiert, P-2026-10-01-10).
        erlaubt = (hoehe <= lage + GLEICH) | (roh <= ziel + GLEICH)
        erlaubt_rand = (hoehe_rand <= lage + GLEICH) | (roh_rand <= ziel + GLEICH)
        erlaubt_zw = (hoehe_zw <= lage + GLEICH) | (roh_zw <= ziel + GLEICH)
        zwischen = np.ones((max(len(v_zeilen) - 1, 0), anzahl), dtype=bool)
        for k, m in enumerate(zwischen_von):
            zwischen[m] &= erlaubt_zw[k]
        zum_rand = np.ones((2, anzahl), dtype=bool)
        for k, seite_i in enumerate(rand_von):
            zum_rand[seite_i] &= erlaubt_zw[len(zwischen_von) + k]
        drin = erlaubt & im_ueberlauf[None, :]  # die Zeilen selbst
        mitte_frei = None
        if material is not None:
            # Nur, wo die Stirn Material über der Lage trifft – über kurze Lücken hinweg; wo
            # unter der Mitte der Stirn nichts steht, senkrecht hinein.
            xx, yy, innen, aussen, luecke, mitte = material
            ganz = drin
            drin = drin & stand.trifft(lage, innen, xx, yy)
            drin = _luecken_zu(drin, ganz, schritt_u, luecke)
            mitte_frei = ~stand.trifft(lage, mitte, xx, yy)
        if not drin.any():
            vorige = lage
            continue
        raster = _Raster(
            u_stellen,
            v_zeilen,
            drin,
            erlaubt,
            im_rohteil,
            laengs_x,
            roh_u,
            r_eben,
            w.zeilenabstand,
            v_rand,
            erlaubt_rand,
            zwischen,
            zum_rand,
            mitte_frei,
            vorher_drin,
            stand if material is not None else None,
            material[3] if material is not None else 0.0,
        )
        # Von dem Ende beginnen, das in der Luft liegt – sonst vom Anfang. In der Luft heißt: die
        # Mitte der Stirn neben dem Rohteil (dort taucht _einfahrt so weit daneben ein, dass der
        # Fräser frei ist). Bis 0.366.0 zählte, ob die Stirn das Rohteil berührt – steht es 1 mm
        # über die Fläche, tat sie das am freien Ende um 0,05 mm, und die Lage begann an der Wand
        # mit der Helix im Material (im Grundfall der Prüfung 1,94 statt 1,82 min).
        erste = int(np.flatnonzero(drin.any(axis=1))[0])
        js = np.flatnonzero(drin[erste])
        daneben = (u_stellen < roh_u[0] - GLEICH) | (u_stellen > roh_u[1] + GLEICH)
        if not daneben[js[0]] and daneben[js[-1]]:
            raster = raster.umgekehrt()
        mit_luecke = np.zeros((len(v_zeilen), anzahl + 2), dtype=bool)
        mit_luecke[:, 1:-1] = raster.drin
        von_beiden = None
        if beidseitig and material is None:
            von_beiden = _von_beiden_seiten(
                raster,
                mit_luecke,
                _steigend(raster, w.gleichlauf),
                lage > lagen[-1] + GLEICH,
                float(w.form.radius),
            )
        if beidseitig and von_beiden is None:
            # Hier geht es nicht von beiden Seiten: alles wie ohne (auch die Zeilen quer).
            return _ebene(
                netz,
                dataclasses.replace(w, beidseitig=False),
                ebene,
                laengs_x,
                r_eben,
                ueberlauf,
                seite,
                zugabe,
                geformt,
                schritt,
                oben,
                tiefere,
                stand,
                gesenkt,
            )
        if von_beiden is not None:
            fahrten = [(raster, fahrt) for fahrt in von_beiden]
        elif w.nur_gleichlauf:
            fahrten = vb._einzeln(mit_luecke, _steigend(raster, w.gleichlauf))
            fahrten = [(raster, fahrt) for fahrt in fahrten]
        else:
            fahrten = _zellenfahrten(raster, mit_luecke)
        gefraest = set()  # (x, y) der Stellen, die auf dieser Lage schon gefräst sind
        for raster_fahrt, fahrt in fahrten:
            laenge += _fahrt(
                punkte, fahrt, raster_fahrt, lage, vorige, w, gefraest, getaucht, von_beiden is None
            )
            zeilen_gesamt += len({m for art, m, _js in fahrt if art == "zeile"})
        lagen_gesamt += 1
        vorige = lage
        vorher_drin = drin
        z_min = min(z_min, lage)
    zeit = bn.zeit(
        punkte,
        w.vorschub if w.vorschub > 0 else 1000.0,
        w.eintauchen or None,
        eilgang=w.eilgang or None,
        beschleunigung=w.beschleunigung or None,
    )
    if lagen_gesamt == 0 and not davor:
        # Über der Fläche steht etwas, Zeilen gäbe es – aber auf keiner Lage kommt die Stirn
        # zwischen die Wände (Manuels Ringfläche 8 mm breit, Fräser Ø 12): planen() sagt es.
        # Waren Operationen davor dort (davor), ist nur ihr Aufmaß an den Wänden geblieben: „Hier
        # ist nichts mehr zu tun“ (szenario_raeumen_materialstand, seit P-2026-10-18-104 falsch
        # „keinen Platz für eine Zeile“).
        return ZU_SCHMAL
    return _Ebene(
        punkte,
        lagen_gesamt,
        zeilen_gesamt,
        z_min,
        laenge,
        laengs_x,
        zeit,
        noch,
        weg,
        davor,
        len(getaucht),
    )


def _zellen(drin):
    """Die Zellen des Bereichs (Zeilen × Stellen, mit der Lücke an beiden Enden): Stücke
    benachbarter Zeilen, die sich eins zu eins überlappen – teilt sich der Bereich an einer Insel
    oder läuft er hinter ihr wieder zusammen, endet die Zelle. [[(m, anfang, länge), …], …] in
    der Reihenfolge ihrer ersten Zeile."""
    stuecke = [vb._bereiche(drin[m]) for m in range(drin.shape[0])]
    zellen, offen = [], {}  # offen: Stück der vorigen Zeile → Nummer seiner Zelle

    def ueber(a, laenge, liste):
        return [k for k, (b, l_b) in enumerate(liste) if b <= a + laenge - 1 and a <= b + l_b - 1]

    for m, liste in enumerate(stuecke):
        vorher = stuecke[m - 1] if m else []
        neu = {}
        for k, (anfang, laenge) in enumerate(liste):
            oben = ueber(anfang, laenge, vorher)
            if len(oben) == 1 and oben[0] in offen and ueber(*vorher[oben[0]], liste) == [k]:
                neu[k] = offen[oben[0]]
                zellen[neu[k]].append((m, anfang, laenge))
                continue
            zellen.append([(m, anfang, laenge)])
            neu[k] = len(zellen) - 1
        offen = neu
    return zellen


def _monoton(zelle, vor=0):
    """Die Zelle in Stücke, die sich in einer Richtung fahren lassen, ohne dass ein Ende der
    Zeile über das der vorigen hinaus vorrückt (mehr als `vor` Stellen): Vor einer Insel fräste
    das vorrückende Stück sonst neben ihr waagrecht in voller Breite (Spezifikation Strategien,
    Abschnitt 11). [(Zeilen, aufwärts erlaubt, abwärts erlaubt)] – aufwärts: zur letzten Zeile
    hin."""
    teile, start, auf, ab = [], 0, True, True
    for i in range(len(zelle) - 1):
        _m0, a0, l0 = zelle[i]
        _m1, a1, l1 = zelle[i + 1]
        e0, e1 = a0 + l0 - 1, a1 + l1 - 1
        weiter_auf = auf and not (a1 < a0 - vor or e1 > e0 + vor)
        weiter_ab = ab and not (a0 < a1 - vor or e0 > e1 + vor)
        if not (weiter_auf or weiter_ab):
            teile.append((zelle[start : i + 1], auf, ab))
            start, auf, ab = i + 1, True, True
        else:
            auf, ab = weiter_auf, weiter_ab
    teile.append((zelle[start:], auf, ab))
    return teile


def _bereit(fertig, zeilen, auf):
    """Darf die Zelle so beginnen? Ihre erste Zeile braucht daneben – vor ihr in Fahrtrichtung –
    schon Gefrästes oder kein Material: Sonst schnitte sie in voller Breite (an der Platte 253 mm,
    als eine Zelle über dem Zapfen von oben her begann, bevor die Zeilen darüber gefräst waren)."""
    m, anfang, laenge = zeilen[0] if auf else zeilen[-1]
    nachbar = m - 1 if auf else m + 1
    if not 0 <= nachbar < fertig.shape[0]:
        return True
    return bool(fertig[nachbar, anfang : anfang + laenge].all())


def _zellenfahrten(raster, mit_luecke):
    """Die Fahrten einer Lage Zelle für Zelle (Spezifikation Strategien, Abschnitt 11): Jede
    Zelle hin und her für sich, in einer Richtung, in der die Zeilenenden an einer Insel oder
    Wand nicht vorrücken (_monoton), und erst, wenn vor ihrer ersten Zeile schon gefräst ist
    (_bereit) – bis P-2026-10-03-29 wechselte die Bahn hinter einer Insel nach jeder Zeile die
    Seite, jede Zeile wurde eine Fahrt mit Rampe (am Zapfen 54). Die nächste Zelle: lieber eine,
    die in der Luft beginnt, sonst die nächstgelegene. [(Raster, Fahrt)] – das Raster gespiegelt
    für Zellen, die zur ersten Zeile hin laufen."""
    gespiegelt = raster.gespiegelt()
    zeilen = len(raster.v_zeilen)
    n = mit_luecke.shape[1]
    stuecke = [t for zelle in _zellen(mit_luecke) for t in _monoton(zelle)]
    # Was schon gefräst ist – und was es nie wird (kein Material): beides „fertig“.
    fertig = ~mit_luecke
    hier = None  # (u, v) – wo der Fräser steht
    ergebnis = []
    while stuecke:
        beste = None
        for nur_bereite in (True, False):
            for nummer, (zeilen_, darf_auf, darf_ab) in enumerate(stuecke):
                for auf in [r for r, darf in ((True, darf_auf), (False, darf_ab)) if darf]:
                    if nur_bereite and not _bereit(fertig, zeilen_, auf):
                        continue
                    m, anfang, laenge = zeilen_[0] if auf else zeilen_[-1]
                    for stelle, richtung in ((anfang, 1), (anfang + laenge - 1, -1)):
                        j = min(max(stelle - 1, 0), len(raster.u_stellen) - 1)
                        u, v = float(raster.u_stellen[j]), float(raster.v_zeilen[m])
                        luft = not bool(raster.im_rohteil[j])
                        weg = 0.0 if hier is None else math.hypot(u - hier[0], v - hier[1])
                        schluessel = (not luft, weg, m if auf else zeilen - 1 - m)
                        if beste is None or schluessel < beste[0]:
                            beste = (schluessel, nummer, auf, richtung)
            if beste is not None:
                break
        _schluessel, nummer, auf, richtung = beste
        zeilen_, _darf_auf, _darf_ab = stuecke.pop(nummer)
        for m, anfang, laenge in zeilen_:
            fertig[m, anfang : anfang + laenge] = True
        r_ = raster if auf else gespiegelt
        feld = mit_luecke if auf else mit_luecke[::-1]
        folge = zeilen_ if auf else [(zeilen - 1 - m, a, l_) for m, a, l_ in reversed(zeilen_)]
        fahrten, fahrt, ende = [], None, 0
        for m, anfang, laenge in folge:
            letzte = anfang + laenge - 1
            teile = None
            if fahrt:
                teile = vb._anschluss(feld[m - 1], ende, anfang, laenge, richtung, m, n)
            if teile is None:
                if fahrt:
                    fahrten.append(fahrt)
                js = vb._von_bis(anfang, letzte) if richtung > 0 else vb._von_bis(letzte, anfang)
                fahrt = [("zeile", m, js)]
            else:
                fahrt.extend(teile)
            ende = int(fahrt[-1][2][-1])
            richtung = -richtung
        fahrten.append(fahrt)
        for teil in vb._geteilt(fahrten, r_.zwischen):
            ergebnis.extend((r_, stueck) for stueck in _von_der_luft(r_, teil))
        # `hier` bleibt das Ende der Fahrt, wie sie vor dem Umdrehen lief (das Ende in der Luft):
        # Von dort gewählt, liegt die nächste Zelle günstiger als vom wirklichen Ende an der Insel
        # – an Manuels Platte 23,98 statt 24,14 min, mit 6 mm Zugabe 23,74 statt 23,98 (2026-11-13).
        m_ende = int(fahrt[-1][1])
        j_ende = min(max(ende - 1, 0), len(raster.u_stellen) - 1)
        hier = (float(r_.u_stellen[j_ende]), float(r_.v_zeilen[m_ende]))
    return ergebnis


def _von_der_luft(r_, fahrt):
    """Die Fahrt als Liste von Fahrten, die aus der Luft kommen, wo es geht (Grundsatz Einfahren 1).
    Beginnt ihre erste Zeile im Rohteil, liegt deren anderes Ende aber daneben, fährt diese Zeile
    andersherum – aus der Luft hinein; folgen weitere Zeilen, werden sie eine eigene Fahrt (sie
    beginnt dort, wo die erste Zeile in der Luft endete). Sonst [fahrt], wie sie ist. So eine Fahrt
    entsteht hinter einer Insel oder vor einer Wand, wo es zwischen zwei Zeilen in der Tiefe nicht
    hinübergeht: Die zweite begann dort senkrecht im Material neben der ersten – an Manuels Platte
    mit dem Plan 50 zweimal je Lage neben dem Zapfen, 35 von 50 mm der Stirn im Material (gemessen
    2026-11-12; ein Messerkopf taucht nicht)."""
    art, m, js = fahrt[0]
    if art != "zeile":
        return [fahrt]
    # Die erste Zeile: alle Stücke am Anfang der Fahrt, die in ihr liegen.
    erste = 1
    while erste < len(fahrt) and fahrt[erste][0] == "zeile" and fahrt[erste][1] == m:
        erste += 1
    alle = np.concatenate([np.atleast_1d(js_) for _art, _m, js_ in fahrt[:erste]])
    beginn, schluss = int(alle[0]), int(alle[-1])
    von, bis = int(alle.min()), int(alle.max())
    if schluss not in (von, bis) or von == bis:
        return [fahrt]
    n = len(r_.u_stellen)

    def im_rohteil(stelle):
        return bool(r_.im_rohteil[min(max(stelle - 1, 0), n - 1)])

    def mitte_daneben(stelle):
        # Die Mitte der Stirn neben dem Rohteil: Dort beginnt _einfahrt so weit daneben, dass der
        # ganze Fräser frei ist (_daneben). Ragt das Rohteil über die Fläche hinaus, berührt die
        # Stirn es am Zeilenende noch – an Manuels Platte mit 6 mm Zugabe rundum blieb darum jedes
        # Eintauchen neben dem Zapfen (nachgestellt am 2026-11-13).
        u = float(r_.u_stellen[min(max(stelle - 1, 0), n - 1)])
        return u < r_.roh_u[0] - GLEICH or u > r_.roh_u[1] + GLEICH

    if not im_rohteil(beginn) or mitte_daneben(beginn) or not mitte_daneben(schluss):
        return [fahrt]
    gedreht = [("zeile", m, vb._von_bis(schluss, von if schluss == bis else bis))]
    # Was nach der ersten Zeile kommt: der Schritt zur nächsten entfällt, sie beginnt für sich.
    rest = fahrt[erste:]
    while rest and rest[0][0] != "zeile":
        rest = rest[1:]
    return [gedreht, rest] if rest else [gedreht]


def _von_beiden_seiten(raster, mit_luecke, steigend, kuerzen, r_voll):
    """Die Fahrten einer Lage „nur im Gleichlauf, von beiden Seiten“ (Frage 2, 2026-11-13): je
    Stück einer Zeile eine Fahrt. Die Zeilen von der ersten her laufen im Gleichlauf (`steigend`:
    mit wachsenden Stellen), die von der letzten her andersherum – dort liegt das Material auf der
    anderen Seite, also auch Gleichlauf –, immer abwechselnd: Jede endet an der Seite, an der die
    nächste beginnt, kein Rückweg quer über das Teil. Eine Zeile, die eine Insel teilt, kommt
    möglichst spät (ihre Nachbarn sind dann gefräst, der Eingriff liegt mittig); ihre Stücke
    kommen je aus der Luft (_von_der_luft). `kuerzen`: Die Zeile endet, sobald die Mitte der Stirn
    eine Stelle hinter der Kante des Rohteils steht (dahinter ist nichts mehr zu schneiden) – nicht
    auf der letzten Lage, dort läuft der Fräser ganz von der fertigen Fläche. Der Anfang in der
    Luft beginnt erst, wo der ganze Fräser (`r_voll`) gerade neben dem Rohteil steht. None, wenn
    eine Zeile nicht an beiden Enden in der Luft liegt (eine Wand am Zeilenende): dann wie bisher
    der Reihe nach, alle in einer Richtung."""
    r_ = raster
    n = len(r_.u_stellen)
    zeilen = mit_luecke.shape[0]

    def daneben(stelle):
        u = float(r_.u_stellen[min(max(stelle - 1, 0), n - 1)])
        return u < r_.roh_u[0] - GLEICH or u > r_.roh_u[1] + GLEICH

    stuecke = [vb._bereiche(mit_luecke[m]) for m in range(zeilen)]
    for liste in stuecke:
        # Jede Zeile muss an beiden Enden in der Luft liegen: Die Zeilen der einen Seite laufen
        # hin, die der anderen her – vor einer Wand am Zeilenende begänne die Hälfte im Material.
        if liste and not (daneben(liste[0][0]) and daneben(liste[-1][0] + liste[-1][1] - 1)):
            return None

    def ganz_frei(stelle):
        u = float(r_.u_stellen[min(max(stelle - 1, 0), n - 1)])
        return u <= r_.roh_u[0] - r_voll - GLEICH or u >= r_.roh_u[1] + r_voll + GLEICH

    def gekuerzt(js):
        """Vom Anfang weg, was ganz in der Luft liegt (bis auf eine Stelle), und – mit `kuerzen` –
        das Ende bis eine Stelle hinter die Kante des Rohteils."""
        anfang = 0
        while len(js) - anfang > 2 and ganz_frei(int(js[anfang + 1])):
            anfang += 1
        js = js[anfang:]
        if not kuerzen or len(js) < 3 or not daneben(int(js[-1])):
            return js
        ende = len(js)
        while ende > 2 and daneben(int(js[ende - 2])):
            ende -= 1
        return js[:ende]

    def fahrten_der(m, hin):
        ergebnis = []
        liste = stuecke[m] if hin else list(reversed(stuecke[m]))
        for anfang, laenge in liste:
            letzte = anfang + laenge - 1
            js = vb._von_bis(anfang, letzte) if hin else vb._von_bis(letzte, anfang)
            for fahrt in _von_der_luft(r_, [("zeile", m, js)]):
                art, m_, js_ = fahrt[0]
                ergebnis.append([(art, m_, gekuerzt(js_))])
        return ergebnis

    # Wo das Material liegt, das eine Zeile noch trifft: zwischen dem, was die Zeilen von unten
    # (wachsendes v) und von oben schon gefräst haben (der ebene Teil der Stirn), und dem Rand der
    # Fläche. Liegt es zum größeren Teil auf der anderen Seite ihrer Mitte als gedacht, läuft sie
    # andersherum – im Gleichlauf. Am Plan 50 auf der Leiste 150 × 50 (zwei Zeilen; die erste nahm
    # bis 3 mm vor die Mitte der zweiten) lief die zweite sonst im Gegenlauf (Bahn-Durchsicht
    # 2026-11-28: 177 mm, 88 %). In Richtung der Zeilennummern gemessen (d: +1, wenn v mit ihr
    # wächst).
    v_ = np.asarray(r_.v_zeilen, dtype=float)
    d = 1.0 if zeilen < 2 or v_[-1] >= v_[0] else -1.0
    v_ = d * v_
    rand = sorted((d * float(r_.v_rand[0]), d * float(r_.v_rand[1])))
    r_eben = float(r_.r_eben)
    bis_unten, ab_oben = -math.inf, math.inf

    def richtung(m):
        """`steigend`, wenn das Material der Zeile m zum größeren Teil bei wachsendem v liegt."""
        a, b = max(rand[0], bis_unten), min(rand[1], ab_oben)
        if b <= a + GLEICH:
            return steigend
        oben_mehr = d * (0.5 * (a + b) - float(v_[m])) >= -GLEICH  # im echten v
        return steigend if oben_mehr else not steigend

    ergebnis = []
    unten, oben = 0, zeilen - 1
    von_unten = True
    while unten <= oben:
        geteilt_unten, geteilt_oben = len(stuecke[unten]) > 1, len(stuecke[oben]) > 1
        if unten < oben and geteilt_unten != geteilt_oben:
            von_unten = geteilt_oben  # die ganze Zeile zuerst, die geteilte später
        if von_unten:
            ergebnis += fahrten_der(unten, richtung(unten))
            bis_unten = max(bis_unten, float(v_[unten]) + r_eben)
            unten += 1
        else:
            ergebnis += fahrten_der(oben, richtung(oben))
            ab_oben = min(ab_oben, float(v_[oben]) - r_eben)
            oben -= 1
        von_unten = not von_unten
    return [fahrt for fahrt in ergebnis if len(fahrt[0][2]) > 1]


def _luecken_zu(drin, ganz, schritt_u, laenge):
    """`drin` (Zeilen × Stellen: fährt die Zeile hier?) mit den Lücken je Zeile gefüllt, die
    höchstens `laenge` (mm) lang sind und ganz in `ganz` liegen – zwischen zwei Stücken
    derselben Zeile (wie raeumen_bahn._luecken_zu)."""
    ergebnis = drin.copy()
    for m in range(drin.shape[0]):
        stellen = np.flatnonzero(drin[m])
        for a, b in zip(stellen[:-1], stellen[1:], strict=True):
            if b - a > 1 and (b - a) * schritt_u <= laenge and ganz[m, a + 1 : b].all():
                ergebnis[m, a + 1 : b] = True
    return ergebnis


def _abgedeckt(tiefere, laengs_x, u, v, seite):
    """Liegt hinter der Seite `seite` (0: v_von, 1: v_bis) der Fläche mit den Ausdehnungen `u`
    und `v` eine der `tiefere` Flächen (hoehenfeld.Ebene) – über die ganze Länge der Fläche,
    von ihrem Rand an nach außen?"""
    for e in tiefere:
        eu = (e.x_von, e.x_bis) if laengs_x else (e.y_von, e.y_bis)
        ev = (e.y_von, e.y_bis) if laengs_x else (e.x_von, e.x_bis)
        if eu[0] > u[0] + GLEICH or eu[1] < u[1] - GLEICH:
            continue
        if seite == 0 and ev[0] < v[0] - GLEICH and ev[1] >= v[0] - GLEICH:
            return True
        if seite == 1 and ev[1] > v[1] + GLEICH and ev[0] <= v[1] + GLEICH:
            return True
    return False


def _steigend(raster, gleichlauf):
    """Läuft eine Zeile im Gleichlauf mit wachsenden Stellen? Die Zeilen folgen einander quer mit
    wachsendem v – dort liegt das Material; der Fräser zeigt nach unten (spindel.ist_gleichlauf,
    `gleichlauf` aus spindel.fuer_m3)."""
    r_ = raster
    du = 1.0 if len(r_.u_stellen) < 2 or r_.u_stellen[1] > r_.u_stellen[0] else -1.0
    fx, fy = r_.xy(du, 0.0)
    mx, my = r_.xy(0.0, 1.0)
    return sp.ist_gleichlauf((0.0, 0.0, -1.0), (fx, fy, 0.0), (mx, my, 0.0)) == bool(gleichlauf)


def _zeilen_quer(v_von, v_bis, rand, abstand):
    """Die Zeilen quer: von v_von + rand bis v_bis − rand gleich weit auseinander, höchstens
    `abstand`; eine in der Mitte, wenn die Fläche dafür zu schmal ist."""
    breite = v_bis - v_von
    if breite <= 2 * rand + GLEICH:
        return np.array([(v_von + v_bis) / 2])
    anzahl = int(math.ceil((breite - 2 * rand) / abstand - 1e-9)) + 1
    return np.linspace(v_von + rand, v_bis - rand, anzahl)


@dataclass
class _Raster:
    """Eine Lage im Raster: die Stellen längs (in der Reihenfolge, in der die Fahrten gezählt
    werden), die Zeilen quer, wo gefräst wird, wo das Rohteil liegt."""

    u_stellen: np.ndarray  # (N,) in Zählrichtung
    v_zeilen: np.ndarray  # (Zeilen,)
    drin: np.ndarray  # (Zeilen, N): hier fährt die Zeile
    erlaubt: np.ndarray  # (Zeilen, N): die Lage darf dorthin – für den Halbkreis am Ende
    im_rohteil: np.ndarray  # (N,): die Stirn trifft dort das Rohteil
    laengs_x: bool
    roh_u: tuple  # (von, bis) des Rohteils längs
    r_eben: float
    zeilenabstand: float
    v_rand: tuple  # (von, bis) der Fläche quer – vor und hinter der ersten und letzten Zeile
    erlaubt_rand: np.ndarray  # (2, N): die Lage darf an den Rand – für die Wandfahrt
    zwischen: np.ndarray  # (Zeilen − 1, N): zwischen Zeile m und m + 1 frei (_zwischen)
    zum_rand: np.ndarray  # (2, N): vor der ersten, hinter der letzten Zeile bis an den Rand frei
    # Mit Materialstand: wo unter der Mitte der Stirn (ohne den Streifen ae) nichts über der
    # Lage steht, wo die Lage davor fuhr, der Stand und wie weit um eine Stelle das Material für
    # den Eilgang hinab zählt.
    mitte_frei: np.ndarray = None  # (Zeilen, N)
    vorher_drin: np.ndarray = None  # (Zeilen, N)
    stand: object = None
    aussen: float = 0.0

    def umgekehrt(self):
        return _Raster(
            self.u_stellen[::-1],
            self.v_zeilen,
            self.drin[:, ::-1],
            self.erlaubt[:, ::-1],
            self.im_rohteil[::-1],
            self.laengs_x,
            self.roh_u,
            self.r_eben,
            self.zeilenabstand,
            self.v_rand,
            self.erlaubt_rand[:, ::-1],
            self.zwischen[:, ::-1],
            self.zum_rand[:, ::-1],
            None if self.mitte_frei is None else self.mitte_frei[:, ::-1],
            None if self.vorher_drin is None else self.vorher_drin[:, ::-1],
            self.stand,
            self.aussen,
        )

    def gespiegelt(self):
        """Quer gespiegelt: die Zeilen von der letzten an gezählt – für Zellen, die zur ersten
        Zeile hin gefahren werden (_zellenfahrten)."""
        return _Raster(
            self.u_stellen,
            self.v_zeilen[::-1],
            self.drin[::-1],
            self.erlaubt[::-1],
            self.im_rohteil,
            self.laengs_x,
            self.roh_u,
            self.r_eben,
            self.zeilenabstand,
            (self.v_rand[1], self.v_rand[0]),
            self.erlaubt_rand[::-1],
            self.zwischen[::-1],
            self.zum_rand[::-1],
            None if self.mitte_frei is None else self.mitte_frei[::-1],
            None if self.vorher_drin is None else self.vorher_drin[::-1],
            self.stand,
            self.aussen,
        )

    def vor(self, v_a, v_b):
        """Liegt v_b in Zählrichtung der Zeilen mehr als GLEICH hinter v_a?"""
        steigend = len(self.v_zeilen) < 2 or self.v_zeilen[-1] >= self.v_zeilen[0]
        return (v_b - v_a if steigend else v_a - v_b) > GLEICH

    def xy(self, u, v):
        return (float(u), float(v)) if self.laengs_x else (float(v), float(u))


def _fahrt(punkte, fahrt, raster, lage, vorige, w, gefraest=None, getaucht=None, der_reihe=True):
    """Eine Fahrt (vierachs_bahn._fahrten mit Zeile = Zeile quer, Winkelschritt = Stelle
    längs, mit der Lücke an beiden Enden) an die Bahn: hinein über das erste Stück, die Zeilen,
    zwischen ihnen Halbkreis oder Schritt, am Ende hinauf. `gefraest`: die Stellen (x, y), die
    auf dieser Lage schon gefräst sind – die Fahrt trägt ihre ein. `getaucht`: Liste, an die
    _einfahrt hängt, wo sie senkrecht ins Material taucht. `der_reihe`: Die Zeilen folgen einander
    mit wachsender Nummer (nicht von beiden Seiten, _von_beiden_seiten). Gibt die Länge im Vorschub
    zurück."""
    r_ = raster
    teile = []  # (art, m, js) mit js ohne die Lücke (0 … N − 1)
    for art, m, js in fahrt:
        if art == "zeile":
            teile.append((art, m, np.asarray(js) - 1))
        else:
            teile.append((art, m, int(js) - 1))
    _art, m0, js0 = teile[0]
    # Nur im Gleichlauf: Lief die vorige Zeile schon über den Anfang, steht dort nur noch ihr
    # Streifen ae – senkrecht hinein statt der Rampe von oben.
    nachbar = w.nur_gleichlauf and der_reihe and m0 > 0 and bool(r_.drin[m0 - 1, int(js0[0])])
    # Auch hin und her: Ist die Zeile daneben auf dieser Lage am Anfang schon gefräst, steht
    # unter der Stirn nur ihr Streifen ae (am Zapfen begann so die Zeile neben ihm mit 213 mm
    # Rampe, obwohl die Zeile darüber schon gefahren war).
    nachbar = nachbar or _neben_gefraest(r_, m0, int(js0[0]), gefraest)
    laenge = _einfahrt(punkte, r_, m0, js0, lage, vorige, w, nachbar, getaucht)
    if w.nur_gleichlauf and der_reihe and len(js0) > 1:
        # Beginnt die Zeile an einer Wand, bliebe dort zwischen ihr und der vorigen die Ecke
        # der Stirn stehen (hin und her nimmt sie der Schritt): an der Wand hin und zurück.
        richtung = 1 if js0[-1] > js0[0] else -1
        start = r_.xy(r_.u_stellen[js0[0]], r_.v_zeilen[m0])
        da = abs(punkte[-1].x - start[0]) < GLEICH and abs(punkte[-1].y - start[1]) < GLEICH
        if da and _wand(r_, m0, int(js0[0]), -richtung):
            laenge += _wandfahrt(punkte, r_, m0, int(js0[0]), lage, teile, 0)
            laenge += _ueber_die_letzte(punkte, r_, m0, int(js0[0]), lage)
    # An einer Wand, an der alle Zeilen der Fahrt enden, am Ende ein Zug statt je zweiter Zeile
    # zurück und vor (Manuel, 2026-10-17, Frage 8: „(b) Ein Zug am Ende“) – _wandzug_plan.
    plan = _wandzug_plan(r_, teile)
    mit_zug = {seite for seite, _kette in plan}
    for nummer, (art, m, js) in enumerate(teile):
        if art == "zeile":
            laenge += _zeile(punkte, r_, m, js, lage, w, nummer == 0)
            continue
        laenge += _schritt(punkte, r_, m, js, lage, teile, nummer, mit_zug, w)
    art, m, js = teile[-1]
    if plan:
        laenge += _wandzug(punkte, r_, plan, lage)
    elif art == "zeile" and len(js) > 1 and _wand(r_, m, int(js[-1]), 1 if js[-1] > js[0] else -1):
        laenge += _wandfahrt(punkte, r_, m, int(js[-1]), lage, teile, len(teile), ende=True)
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    if gefraest is not None:
        for art, m, js in teile:
            if art == "zeile":
                for j in np.atleast_1d(js):
                    gefraest.add(_stelle(r_, m, int(j)))
    return laenge


def _stelle(r_, m, j):
    """Die Stelle j der Zeile m als (x, y), gerundet – Schlüssel für `gefraest`."""
    x, y = r_.xy(r_.u_stellen[j], r_.v_zeilen[m])
    return (round(x, 4), round(y, 4))


def _neben_gefraest(r_, m, j, gefraest):
    """Ist an der Stelle j die Zeile neben m (davor oder dahinter) schon gefräst?"""
    if not gefraest:
        return False
    return any(0 <= m + d < len(r_.v_zeilen) and _stelle(r_, m + d, j) in gefraest for d in (-1, 1))


def _wand(r_, m, j, richtung):
    """Endet Zeile m an der Stelle j in Richtung `richtung` vor einer Wand – die nächste Stelle
    ist dort nicht erlaubt? Am Rand des Rasters (dem Überlauf) nicht."""
    k = j + richtung
    return 0 <= k < len(r_.u_stellen) and not bool(r_.erlaubt[m, k])


def _wandfahrt(punkte, r_, m, j, lage, teile, nummer, ende=False):
    """Vor einer Wand (Zeile m endet an der Stelle j): An der Wand bleibt zwischen zwei Zeilen
    stehen, was keine der beiden mit der Rundung der Stirn erreicht – die Zeilen hin und her
    lassen jeden zweiten Zwischenraum an der Wand aus (der Schritt zur nächsten Zeile liegt am
    anderen Ende), und vor der ersten und hinter der letzten Zeile bleibt die Ecke. Darum fährt
    der Fräser hier an der Wand entlang: zurück zur vorigen Zeile, an die Stelle, die der Wand am
    nächsten liegt – vor der ersten Zeile bis an den Rand der Fläche, so weit es dort erlaubt ist
    – und wieder her; am `ende` einer Fahrt erst hinter die letzte Zeile bis an den Rand, dann
    zurück, ohne wieder herzukommen. Gibt die Länge zurück."""
    hier = punkte[-1]
    u = float(r_.u_stellen[j])
    v_m = float(r_.v_zeilen[m])
    ziele = []
    letzte = len(r_.v_zeilen) - 1
    if (
        ende
        and m == letzte
        and bool(r_.erlaubt_rand[1, j])
        and bool(r_.zum_rand[1, j])
        and r_.vor(v_m, r_.v_rand[1])
    ):
        ziele.append(r_.xy(u, r_.v_rand[1]))
    vorige = next(
        (js for art, m_, js in reversed(teile[:nummer]) if art == "zeile" and m_ == m - 1), None
    )
    unten = None
    if vorige is not None and len(vorige):
        # Die vorige Zeile an dieser Wand: ihre Stelle, die j am nächsten liegt – nicht ihr
        # Anfang: Vor einem Zapfen endet diese Zeile mitten in der Fläche, die vorige begann am
        # anderen Ende, und die Wandfahrt zu ihrem Anfang lief quer durch den Zapfen (der
        # Prüfstand fand es, P-2026-10-01-26).
        # Liegen die Zeilen weit auseinander (großer Fräser, großes ae), muss auch dazwischen
        # frei sein – am runden Zapfen lief die Fahrt sonst quer hinein (P-2026-10-02-30).
        k = int(vorige[int(np.argmin(np.abs(np.asarray(vorige) - j)))])
        if bool(r_.zwischen[m - 1, min(j, k) : max(j, k) + 1].all()):
            unten = (float(r_.u_stellen[k]), float(r_.v_zeilen[m - 1]))
    elif m >= 1 and bool(r_.erlaubt[m - 1, j]) and bool(r_.zwischen[m - 1, j]):
        unten = (u, float(r_.v_zeilen[m - 1]))
    if (
        m <= 1
        and bool(r_.erlaubt_rand[0, j])
        and bool(r_.zum_rand[0, j])
        and r_.vor(r_.v_rand[0], float(r_.v_zeilen[0]))
        and (m == 0 or (bool(r_.erlaubt[0, j]) and bool(r_.zwischen[0, j])))
    ):
        unten = (u, r_.v_rand[0])  # über die erste Zeile hinaus bis an den Rand
    if unten is not None:
        ziele.append(r_.xy(*unten))
    if not ziele:
        return 0.0
    if not ende:
        ziele.append((hier.x, hier.y))
    laenge = 0.0
    for x, y in ziele:
        punkt = bn.Punkt(False, x, y, lage)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge


def _einfahrt(punkte, r_, m, js, lage, vorige, w, nachbar=False, getaucht=None):
    """Über den Anfang der ersten Zeile im Eilgang, hinab bis knapp über das Material: in der
    Luft senkrecht mit dem Eintauchvorschub auf die Lage; im Rohteil senkrecht bis ans Material
    und dann mit der Helix (_helix_platz), ohne Platz für sie über die Rampe längs der Zeile –
    `nachbar` (neben der eben gefrästen Zeile, nur der Streifen ae am Rand der Stirn) senkrecht.
    Gibt die Länge von Helix oder Rampe zurück."""
    u = r_.u_stellen[js]
    v = float(r_.v_zeilen[m])
    x0, y0 = r_.xy(u[0], v)
    # Liegt die Mitte der Stirn neben dem Rohteil (die Zeile beginnt im Überlauf), taucht der
    # Fräser so weit daneben ein, dass er frei ist, und fährt seitlich hinein: Er berührte dort
    # nur die Kante – am Zapfen begann so jede Lage mit 193 bis 254 mm Rampe (Manuel,
    # 2026-10-04: „unnötige Bewegungen und Luft fräsen … das ist Quatsch“).
    daneben = _daneben(r_, u, w)
    if daneben is not None:
        xd, yd = r_.xy(daneben, v)
        punkte.append(bn.Punkt(True, xd, yd, w.sicher))
        knapp = min(w.sicher, lage + w.sicherheit)  # in der Luft: im Eilgang bis knapp darüber
        if knapp < w.sicher:
            punkte.append(bn.Punkt(True, xd, yd, knapp))
        punkte.append(bn.Punkt(False, xd, yd, lage, True))
        punkt = bn.Punkt(False, x0, y0, lage)
        laenge = bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        return laenge
    punkte.append(bn.Punkt(True, x0, y0, w.sicher))
    luft = not r_.im_rohteil[js[0]]
    oben = lage if luft else vorige
    if r_.stand is not None and not luft:
        # Mit Materialstand: Der Eilgang hinab endet über dem höchsten Material unter der Stirn –
        # fuhr die Lage davor hier, höchstens auf ihr; steht unter der Mitte nichts, senkrecht.
        hoch = r_.stand.hoechste_bei(x0, y0, r_.aussen)
        if r_.vorher_drin is not None and bool(r_.vorher_drin[m, js[0]]):
            hoch = min(hoch, vorige)
        if hoch <= lage + MATERIAL:
            luft, oben = True, lage
        else:
            nachbar = nachbar or bool(r_.mitte_frei[m, js[0]])
            oben = hoch if nachbar else max(vorige, hoch)
    knapp = min(w.sicher, oben + w.sicherheit)
    if knapp < w.sicher:
        punkte.append(bn.Punkt(True, x0, y0, knapp))
    if luft or len(js) < 2 or vorige <= lage + GLEICH or nachbar:
        if getaucht is not None and not luft and vorige > lage + GLEICH:
            getaucht.append((x0, y0, lage))  # senkrecht ins Material – zählt bei der Richtung
        punkte.append(bn.Punkt(False, x0, y0, lage, True))
        return 0.0
    helix = _helix_platz(r_, m, u, w)
    if helix is not None:
        # Eine Helix statt der Rampe längs der Zeile (Manuel, 2026-10-12: Zickzack nur in der
        # geschlossenen Nut, „wobei selbst da … auf eine helix“; 2026-10-16 am Planfräsen: „das
        # is zickzack fahren obwohl wir gesagt haben das ist keine sinnvolle strategie“) – um
        # einen Punkt einen Radius weit in der Zeile (oder um einen Radius nach innen versetzt),
        # dann hinüber an den Anfang der Zeile.
        from . import kontur_bahn as kb

        radius, (u_mitte, v_mitte) = helix
        mitte = r_.xy(u_mitte, v_mitte)
        oben_helix = oben
        if r_.stand is not None:
            winkel = np.linspace(0.0, 2 * math.pi, 8, endpoint=False)
            kreis = [
                (mitte[0] + radius * math.cos(t), mitte[1] + radius * math.sin(t)) for t in winkel
            ]
            hoch = max(r_.stand.hoechste_bei(x, y, r_.aussen) for x, y in [mitte, *kreis])
            oben_helix = max(oben, min(hoch, vorige))
        knapp_helix = min(w.sicher, oben_helix + w.sicherheit)
        laenge = kb._helix_hinab(punkte, mitte, radius, knapp_helix, oben_helix, lage, w)
        punkt = bn.Punkt(False, x0, y0, lage)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        return laenge
    punkte.append(bn.Punkt(False, x0, y0, vorige, True))  # bis ans Material
    tiefe = np.full(len(u), lage)
    still = np.zeros(len(u))
    laenge = 0.0
    for stelle_u, stelle_z, _phi in vb._rampe(u, tiefe, still, 0, len(u) - 1, vorige, w):
        x, y = r_.xy(stelle_u, v)
        punkt = bn.Punkt(False, x, y, float(stelle_z))
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge


def _helix_platz(r_, m, u, w):
    """(Radius, (u, v) der Mitte) einer Helix am Anfang der Zeile m (Stellen `u` in
    Fahrtrichtung) – 0,9 R, sonst 0,45 R (wie bohrung_bahn); die Mitte einen Radius weit in der
    Zeile, sonst um einen Radius quer versetzt (am Rand der Fläche nach innen) –, wenn jede Stelle
    der Zeilen und Zwischenräume, die der Kreis überdeckt, in dieser Lage erlaubt ist (nicht ins
    Teil) und der Kreis im Raster liegt; sonst None (dann die Rampe)."""
    from . import bohrung_bahn as bb

    if len(u) < 2:
        return None
    richtung = 1.0 if float(u[-1]) > float(u[0]) else -1.0
    v0 = float(r_.v_zeilen[m])
    v_zeilen = r_.v_zeilen
    u_min, u_max = float(r_.u_stellen.min()), float(r_.u_stellen.max())
    for anteil in (bb.KERN_ANTEIL, bb.KERN_ANTEIL / 2):
        radius = anteil * float(w.form.radius)
        if abs(float(u[-1]) - float(u[0])) < radius - GLEICH:
            continue  # die Zeile ist kürzer als der Weg zur Mitte
        u_mitte = float(u[0]) + richtung * radius
        if u_mitte - radius < u_min - GLEICH or u_mitte + radius > u_max + GLEICH:
            continue  # der Kreis reicht längs über das Raster hinaus
        stellen = np.flatnonzero(np.abs(r_.u_stellen - u_mitte) <= radius + GLEICH)
        if not len(stellen):
            continue
        for v_mitte in (v0, v0 + radius, v0 - radius):
            unten, oben = v_mitte - radius, v_mitte + radius
            if unten < float(v_zeilen[0]) - GLEICH or oben > float(v_zeilen[-1]) + GLEICH:
                continue  # quer über die äußeren Zeilen hinaus: dort ist nichts geprüft
            # Die Zeilen, zwischen denen der Kreis liegt, mit ihnen die Zwischenräume.
            von = int(np.flatnonzero(v_zeilen <= unten + GLEICH)[-1])
            bis = int(np.flatnonzero(v_zeilen >= oben - GLEICH)[0])
            zeilen_frei = bool(r_.erlaubt[von : bis + 1][:, stellen].all())
            zwischen_frei = bis == von or bool(r_.zwischen[von:bis][:, stellen].all())
            if zeilen_frei and zwischen_frei:
                return radius, (u_mitte, v_mitte)
    return None


def _daneben(r_, u, w):
    """Beginnt die Zeile (Stellen u längs, in Fahrtrichtung) mit der Mitte der Stirn neben dem
    Rohteil, die Stelle längs, an der der ganze Fräser frei davon ist (höchstens die Zeile
    selbst, sonst ein Stück zurück) – None, wenn die Mitte über dem Rohteil beginnt."""
    if len(u) < 2:
        return None
    von, bis = r_.roh_u
    r_voll = float(w.form.radius)
    if u[-1] > u[0] and u[0] < von - GLEICH:
        return min(float(u[0]), von - r_voll - GLEICH)
    if u[-1] < u[0] and u[0] > bis + GLEICH:
        return max(float(u[0]), bis + r_voll + GLEICH)
    return None


def _zeile(punkte, r_, m, js, lage, w, erste):
    """Die Zeile m über die Stellen js (in Fahrtrichtung): bis zum Ende, beim Austritt aus dem
    Rohteil langsamer. Den Anfang gibt es schon (Einfahrt oder Schritt). Gibt die Länge
    zurück."""
    v = float(r_.v_zeilen[m])
    u_a, u_b = float(r_.u_stellen[js[0]]), float(r_.u_stellen[js[-1]])
    laenge = 0.0
    if abs(u_b - u_a) < GLEICH:
        return 0.0
    vorwaerts = u_b > u_a
    kante = r_.roh_u[1] - r_.r_eben if vorwaerts else r_.roh_u[0] + r_.r_eben
    zwischen = (u_a < kante < u_b) if vorwaerts else (u_b < kante < u_a)
    ganz_drin = (u_b <= kante + GLEICH) if vorwaerts else (u_b >= kante - GLEICH)
    if zwischen:
        x, y = r_.xy(kante, v)
        punkt = bn.Punkt(False, x, y, lage)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    anteil = 1.0 if ganz_drin else w.austritt
    # Langsam nur, solange noch geschnitten wird: Steht die Mitte an der Kante des Rohteils, hat
    # die Stirn alles in ihrer Bahn überstrichen – der Überlauf dahinter ist Luft. Bis 0.366.2
    # fuhr er ganz im halben Vorschub: an Manuels Platte mit dem Plan 50 3,5 von 23,7 min
    # (zerlegt und gegengerechnet am 2026-11-13).
    aus = r_.roh_u[1] if vorwaerts else r_.roh_u[0]
    hier = kante if zwischen else u_a
    dahinter = (hier < aus < u_b - GLEICH) if vorwaerts else (u_b + GLEICH < aus < hier)
    if not ganz_drin and dahinter:
        x, y = r_.xy(aus, v)
        punkt = bn.Punkt(False, x, y, lage, anteil=anteil)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        anteil = SCHNELL  # dahinter Luft: kein Arbeitsvorschub (Manuel, 2026-10-04: „gib Gas“)
    x, y = r_.xy(u_b, v)
    punkt = bn.Punkt(False, x, y, lage, anteil=anteil)
    laenge += bn.weg(punkte[-1], punkt)
    punkte.append(punkt)
    return laenge


def _schritt(punkte, r_, m, j, lage, teile, nummer, mit_zug=(), w=None):
    """Von Zeile m zur nächsten an der Stelle j: ein Halbkreis in Fahrtrichtung hinaus, wenn
    beide Zeilen dort und auf dem Bogen frei sind – sonst gerade quer, vor einer Wand erst
    noch an ihr entlang zur vorigen Zeile und zurück (_wandfahrt). Gibt die Länge
    zurück."""
    v_von, v_bis = float(r_.v_zeilen[m]), float(r_.v_zeilen[m + 1])
    u = float(r_.u_stellen[j])
    x1, y1 = r_.xy(u, v_bis)
    # Die Richtung der Zeile davor: hin (wachsende Stellen) oder zurück.
    richtung = 1
    for art, _m, js in reversed(teile[:nummer]):
        if art == "zeile" and len(js) > 1:
            richtung = 1 if js[-1] > js[0] else -1
            break
    halb = abs(v_bis - v_von) / 2
    schritt_u = abs(float(r_.u_stellen[1] - r_.u_stellen[0])) if len(r_.u_stellen) > 1 else 1.0
    weit = int(math.ceil(halb / schritt_u - 1e-9))
    bis = j + richtung * weit
    frei = 0 <= bis < len(r_.u_stellen)
    if frei:
        stellen = np.arange(j, bis + richtung, richtung)
        frei = bool(
            r_.erlaubt[m, stellen].all()
            and r_.erlaubt[m + 1, stellen].all()
            and r_.zwischen[m, stellen].all()
        )
    laenge = 0.0
    if frei and halb > GLEICH:
        u_mitte = u
        # `richtung` zählt in Stellen – im umgekehrten Raster (_ebene: vom Ende in der Luft her)
        # fallen die u. Ohne das Vorzeichen schwenkte der Halbkreis dort zurück über die Zeilen
        # statt hinaus: mit dem Ø 50 11,7 mm in einen Zapfen neben dem Zeilenende (nachgestellt am
        # 2026-11-13, Platte mit Wand links; so seit 2026-10-01).
        steigend = len(r_.u_stellen) < 2 or float(r_.u_stellen[1]) >= float(r_.u_stellen[0])
        u_durch = u + richtung * (halb if steigend else -halb)
        v_mitte = (v_von + v_bis) / 2
        mx, my = r_.xy(u_mitte, v_mitte)
        durch = r_.xy(u_durch, v_mitte)
        von = (punkte[-1].x, punkte[-1].y)
        uhr = bn.im_uhrzeigersinn(von, (x1, y1), durch)
        # Steht der ganze Fräser dabei neben dem Rohteil (der Bogen schwenkt hinaus), ist der
        # Halbkreis Luft: schnell. An Manuels Platte waren es 1,5 von 23,7 min im Arbeitsvorschub.
        r_voll = float(w.form.radius) if w is not None else math.inf
        neben = u - r_voll >= r_.roh_u[1] + GLEICH or u + r_voll <= r_.roh_u[0] - GLEICH
        hinaus = (u_durch > u) == (u > r_.roh_u[1])
        anteil = SCHNELL if neben and hinaus else 1.0
        punkt = bn.Punkt(False, x1, y1, lage, bogen=(mx, my, uhr), anteil=anteil)
    else:
        if _wand(r_, m, j, richtung) and richtung not in mit_zug:
            laenge += _wandfahrt(punkte, r_, m, j, lage, teile, nummer)
        punkt = bn.Punkt(False, x1, y1, lage)
    laenge += bn.weg(punkte[-1], punkt)
    punkte.append(punkt)
    if punkt.bogen is None and _wand(r_, m, j, richtung) and richtung not in mit_zug:
        laenge += _ueber_die_letzte(punkte, r_, m + 1, j, lage)
    return laenge


def _wandenden(r_, teile):
    """{Seite: {Zeile m: Stelle j}} – wo die Zeilen der Fahrt an einer Wand enden; Seite −1: die
    Wand liegt bei kleineren Stellen, +1: bei größeren."""
    enden = {-1: {}, 1: {}}
    for art, m, js in teile:
        if art != "zeile" or len(js) < 2:
            continue
        richtung = 1 if js[-1] > js[0] else -1
        for j, seite in ((int(js[0]), -richtung), (int(js[-1]), richtung)):
            if _wand(r_, m, j, seite):
                enden[seite][m] = j
    return enden


def _wandzug_plan(r_, teile):
    """[(Seite, [(Zeile, Stelle)])] – die Züge an den Wänden am Ende der Fahrt: zuerst an der Wand,
    an der die letzte Zeile endet, von ihr Zeile für Zeile zur ersten; dann, von dort auf der Zeile
    hinüber, an der Wand gegenüber zurück. Nur an einer geraden Wand quer zu den Zeilen, wenn der
    Zug alle Zeilen erreicht, die dort enden, und dazwischen frei ist – sonst (eine Insel, ein
    Zapfen, Zeilen, die nicht alle dort enden) bleibt es bei _wandfahrt. Leer: keiner."""
    enden = _wandenden(r_, teile)
    art, m_letzte, js = teile[-1]
    if art != "zeile" or len(js) < 2:
        return []

    def kette(seite, m, schritt):
        k = enden[seite][m]
        folge = [(m, k)]
        while m + schritt in enden[seite]:
            k_neu = enden[seite][m + schritt]
            unten = min(m, m + schritt)
            if not bool(r_.zwischen[unten, min(k, k_neu) : max(k, k_neu) + 1].all()):
                break
            m, k = m + schritt, k_neu
            folge.append((m, k))
        return folge

    # Zuerst die Wand, an der die letzte Zeile endet – endet sie im Freien, die an ihrem Anfang
    # (dann auf ihr zurück an die Wand).
    richtung = 1 if js[-1] > js[0] else -1
    seite = next((s for s in (richtung, -richtung) if m_letzte in enden[s]), None)
    if seite is None:
        return []

    def gerade(folge):
        """Eine gerade Wand quer zu den Zeilen: alle Enden an derselben Stelle (um eine Insel
        enden die Zeilen versetzt – dort fuhren sie nie zurück und vor, der Zug brächte nur Weg)."""
        stellen = {k for _m, k in folge}
        return max(stellen) - min(stellen) <= 1

    erste = kette(seite, m_letzte, -1)
    if len(erste) != len(enden[seite]) or len(erste) < 2 or not gerade(erste):
        return []
    plan = [(seite, erste)]
    m_unten = erste[-1][0]
    if m_unten in enden[-seite]:
        zweite = kette(-seite, m_unten, 1)
        if len(zweite) == len(enden[-seite]) and len(zweite) >= 2 and gerade(zweite):
            plan.append((-seite, zweite))
    return plan


def _wandzug(punkte, r_, plan, lage):
    """Die Züge an den Wänden (_wandzug_plan): an der Wand der letzten Zeile erst hinter sie bis an
    den Rand der Fläche, dann an der Wand entlang bis zur ersten Zeile (und vor ihr bis an den
    Rand); an der Wand gegenüber von der ersten Zeile zurück bis zur letzten (und hinter ihr bis an
    den Rand). Was die Zeilen hin und her an der Wand stehen ließen, nimmt der Zug in einer
    Richtung – vorher fuhr der Fräser je zweite Zeile zur vorigen zurück und wieder vor.
    Gibt die Länge zurück."""
    laenge = 0.0
    letzte = len(r_.v_zeilen) - 1

    def hin(x, y):
        nonlocal laenge
        hier = punkte[-1]
        if abs(hier.x - x) < GLEICH and abs(hier.y - y) < GLEICH:
            return
        punkt = bn.Punkt(False, x, y, lage)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)

    def stelle(m, j):
        return r_.xy(float(r_.u_stellen[j]), float(r_.v_zeilen[m]))

    def rand(seite_v, m, j):
        """Bis an den Rand der Fläche vor der ersten (0) bzw. hinter der letzten Zeile (1) – wo
        es dort erlaubt ist; sonst None."""
        if seite_v == 1:
            gut = m == letzte and r_.vor(float(r_.v_zeilen[m]), r_.v_rand[1])
        else:
            gut = m == 0 and r_.vor(r_.v_rand[0], float(r_.v_zeilen[0]))
        if gut and bool(r_.erlaubt_rand[seite_v, j]) and bool(r_.zum_rand[seite_v, j]):
            return r_.xy(float(r_.u_stellen[j]), r_.v_rand[seite_v])
        return None

    for nummer, (_seite, kette) in enumerate(plan):
        m0, j0 = kette[0]
        hin(*stelle(m0, j0))  # auf der Zeile an diese Wand
        weiter = nummer + 1 < len(plan)
        if nummer == 0:
            oben = rand(1, m0, j0)
            if oben is not None:
                hin(*oben)
                hin(*stelle(m0, j0))
        for m, k in kette[1:]:
            hin(*stelle(m, k))
        m_ende, k_ende = kette[-1]
        ende = rand(0 if nummer == 0 else 1, m_ende, k_ende)
        if ende is not None:
            hin(*ende)
            if weiter:
                hin(*stelle(m_ende, k_ende))
    return laenge


def _ueber_die_letzte(punkte, r_, m, j, lage):
    """Beginnt die letzte Zeile m vor einer Wand (an der Stelle j), bleibt hinter ihr an der
    Wand die Ecke stehen: erst an der Wand entlang bis an den Rand der Fläche und zurück, so
    weit es dort erlaubt ist (wie _wandfahrt vor der ersten Zeile). Gibt die Länge zurück."""
    v_m = float(r_.v_zeilen[m])
    if (
        m != len(r_.v_zeilen) - 1
        or not bool(r_.erlaubt_rand[1, j])
        or not bool(r_.zum_rand[1, j])
        or not r_.vor(v_m, r_.v_rand[1])
    ):
        return 0.0
    hier = punkte[-1]
    laenge = 0.0
    for x, y in (r_.xy(float(r_.u_stellen[j]), r_.v_rand[1]), (hier.x, hier.y)):
        punkt = bn.Punkt(False, x, y, lage)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge
