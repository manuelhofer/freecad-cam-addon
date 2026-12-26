# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Bahn „Plan indexiert“ (Spezifikation W-003, Stufe V4c; W-006, 4.3.2): Eine ebene Fläche
längs der Stange wird gefräst wie beim Planfräsen – die Rundachse steht so, dass die Fläche
zum Werkzeug schaut, der Fräser mit ebener Stirn fährt Zeilen längs der Achse und rückt quer
(bei C mit dem Y) um den Zeilenabstand weiter; in Lagen von oben bis auf die Fläche plus
Aufmaß.

Manuel (2026-09-29): „bei einer maschine mit y achse kann man ja auch diese verfahren um
eventuelle stellen besser zu erreichen“ – eine Abflachung, eine Schlüsselfläche, der Boden
einer Nut: Mit dem Fräser auf dem Strahl von der Achse (Spirale, hin und her, Linien) steht
seine Stirn schräg zur Fläche, am Rand und in den Ecken bleibt etwas stehen; so wird sie eben.

- Jede gewählte ebene Fläche, deren Außennormale quer zur Stange von der Achse weg zeigt
  (ebenen()), kommt einmal dran: die Rundachse auf den Winkel ihrer Normale, dann die Lagen.
- **Schräg zur Achse** (P-2026-10-03-09; Manuels Teil: die flache Seite des D-Profils fällt
  längs um 8,6° und geht hinten unter die Drehmitte – „den Winkel richtig stellen und die
  Y-Achse verfahren … dass sie im Flow eine schöne Gerade fahren kann“): Neigt sich die Fläche
  längs bis SCHRAEG_HOECHSTENS, steht die Rundachse auf den Winkel ihrer Normale quer zur
  Stange, und jede Zeile fährt längs eine Gerade, deren Höhe der Fläche folgt (Ebene.hoehe) –
  auch unter die Drehmitte. Die ebene Stirn steht dann um die Neigung schräg zur Fläche (die
  Rundachse kippt nur quer zur Stange; längs bräuchte es eine Schwenkachse): Zwischen zwei
  Zeilen bleibt (R − √(R² − (s/2)²)) · tan α stehen. Die Lagen fräsen mit dem Zeilenabstand bis
  auf die Fläche, danach fährt eine Schlichtlage auf ihr mit dem Abstand, bei dem höchstens
  GRAT_SCHRAEG stehen bleibt (grat_zeilenabstand).
- Lagen: von dem, was über der Fläche steht (die Stange, oder nach dem Schruppen der Rest), in
  gleichen Schritten von höchstens der Zustellung bis auf ihre Tiefe plus Aufmaß.
- Zeilen je Lage: quer von Rand zu Rand der Fläche – der ebene Teil der Stirn reicht bis an den
  Rand –, höchstens den Zeilenabstand auseinander; eine in der Mitte, wenn die Fläche schmaler
  ist als die Stirn. Zeilen, die in einer Lage nur Luft träfen (neben der Stange), fallen weg.
- Längs reicht eine Zeile über die Fläche hinaus, so weit der Fräser breit ist, plus Überlauf;
  wo die Hüllfläche (vierachs_huelle.je_versatz – das Teil ohne diese Fläche, mit dem Versatz
  der Zeile) höher liegt als die Lage, etwa an einer Wand oder am Zylinder vor der Fläche, hält
  sie an. Über das Ende der Fläche hinaus ragt die Stirn nur, wo nichts höher steht als die
  Fläche selbst – ein Absatz nach unten, das Ende der Stange –, nicht über den Zylinder neben
  der Wand, auch wenn eine Lage ihn gerade noch streifen dürfte (Ø 20, Lage 10: die äußeren
  Zeilen liefen 1,5 mm weiter als die mittlere); der ist Sache der Rundum-Bahnen. Hin und her
  (vierachs_bahn._fahrten): Am Ende einer Zeile geht es in der Tiefe quer zur nächsten, wo die
  dort auch fräst; sonst hebt der Fräser ab.
- Hinein wie beim Schruppen: senkrecht mit dem Eintauchvorschub, wo die Zeile vor der Stange
  beginnt, sonst über die Rampe mit dem Eintauchwinkel längs der Zeile.
- **Eilgang mit Abstand** (B-038; Manuel: ein Eilgang nie im oder dicht am Material, im Freien
  schnell): Ein Eilgang hinab hält den Sicherheitsabstand auch seitlich zu Teil, Schutz vor dem
  Reitstock und Material (_frei_ab: der Fräser um ihn größer gegen das Teil, dazu das Material
  im Umkreis Fräserradius + Sicherheitsabstand, Fahrt für Fahrt im Raster _Stand – auch das
  Rohteil hinter dem Ende der Zeilen und neben der Fläche). In der Luft taucht die Zeile so weit
  draußen ein, dass das reicht (_hinaus) – ganz vor der Stange im Eilgang bis den
  Sicherheitsabstand über die Lage –, die Helix beginnt an einer Stelle ihres Kreises, an der es
  reicht (_helix_anfangen); sonst fährt der Rest im Eintauchvorschub. Die allgemeine Prüfung
  (vierachs_bahn.eilgaenge_sichern, wie bei den Rundum-Bahnen) sieht jede Fahrt gegen das Material
  vor ihr durch, am Ende die ganze Bahn gegen das Teil. An der Welle mit Reitstock tauchte die
  Helix bis 0.379 im Eilgang 0,37 mm neben der Schulter ein, neben stehendem Rohteil bis 0,12 mm.
  Die sichere Höhe liegt mit Reitstock auch über dem Schutz vor der Stange
  (vierachs_bahn.sicher_radius): An der Stange Ø 40 fuhr die Anfahrt einer Querbohrung bis 0.379.2
  auf r 22 durch ihn (r 22,5 mit dem Abstand zum Futter).
- **Stiche von der offenen Seite** (Planwerte.weg, P-2026-10-12-146; Manuel, 2026-10-12: „fährt
  mir der Fräser in einem Zickzack-Eintauch ins Teil … aber für was? außenrum ist alles frei …
  so dass er D's fährt“): Statt der Zeilen räumt das 3-Achs-Räumen (raeumen_bahn, Variante
  „stiche“) die Fläche in ihrem Rahmen (_rahmen) – aus der Luft vor der Stange hinein, hinaus und
  im Bogen zurück, im Gleich- oder Gegenlauf, mit seiner Bremse, wo es tief eingreift. Das Feld
  ist das der Zeilen: quer die Ränder der Fläche, hinten die Mitte bis a_von − R − Überlauf (als
  Wände dazugelegt); was daneben steht, nehmen die Rundum-Bahnen. Die Stange (oder der Rest nach
  dem Schruppen) ist das Rohteil (_stand_im_rahmen). Am Nasen-Testteil: 2,5 statt 3,8 min,
  7 statt 11-mal eintauchen. Nur parallel zur Stange; geht es dort nicht, fährt die Fläche Zeilen.

- **Nut** (Passfedernut, P-2026-10-02-05): Ist die Fläche der Grund eines Langlochs (zwei
  parallele Wände, an den Enden Halbkreise – nuten()), fräst sie die Bahn „Nut“ des Quaders
  (nut_bahn: in voller Breite mit der Helix am Ende – ohne Platz dafür mit der Zickzack-Rampe –,
  sonst in Bögen, zuletzt die Wand rundum) – gerechnet im Rahmen der Fläche (x längs, z ihre Normale, y = z × x), zurück mit
  a = x, Höhe = z, Versatz = −y und der Rundachse fest. Mit Zeilen kam der Fräser nicht an die
  Enden (4 mm blieben stehen) und mit dem Fräser so breit wie die Nut gar nicht hinein.

- **Querbohrung** (P-2026-10-02-07): Eine gewählte Bohrung quer zur Stange (eine ganze
  Zylinderfläche, ihre Achse rechtwinklig zur Stange, das Material außen – bohrungen()) fräst
  die Bahn „Bohrung fräsen“ des Quaders (bohrung_bahn: in der Helix hinab, Ringe, die Wand
  rundum) im Rahmen der Bohrung – die Rundachse auf ihre Öffnung, die Spitze längs ihrer Achse,
  quer versetzt mit dem Y, wenn sie nicht durch die Mitte geht. Eine durchgehende von beiden
  Seiten je bis zur Mitte der Stange.
- **Radial bohren** (P-2026-10-02-08): Mit einem Bohrer (Planwerte.bohrer) werden die
  Querbohrungen gebohrt statt gefräst (gebohrt_punkte(): wie „Bohren“ im Quader, tiefer als
  3 × D in Hüben) – mit seinem Durchmesser, eine Sackbohrung nur mit seiner Spitze unten; eine
  durchgehende von beiden Seiten, jede Seite mit der Spitze über die Mitte hinaus (so hat sie
  überall den vollen Durchmesser, und X muss nur um die Länge der Spitze unter null).
- **Nut auf dem Mantel** (P-2026-10-02-09): Ist die gewählte Fläche der Grund einer Nut um die
  Stange (ein Zylinder um die Achse über einen Teil des Umfangs, abgewickelt ein Rechteck –
  mantelnuten()), dreht die Rundachse: in der Mitte in voller Breite eine Zickzack-Rampe wie die
  Vollnut, ist die Nut breiter, Zeilen zu beiden Seiten bis an die Wände (_mantelnut_punkte).
  „Rundum schruppen“ kam mit dem Fräser in Nutbreite gar nicht hinein.

Gerechnet wird in (a, Höhe, Winkel, Versatz) wie vierachs_bahn.Punkt – die Höhe längs der
Werkzeugachse, der Winkel der der Rundachse, der Versatz quer. Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass

import numpy as np

from . import einheiten, shape_caches
from . import formteile as ft
from . import fraeserform as ff
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_huelle as vh
from .sprache import tr

GERADE = 1e-6  # so wenig darf eine Normale längs der Stange zeigen
SCHRAEG_HOECHSTENS = 30.0  # Grad – so weit darf sich eine ebene Fläche längs neigen
GRAT_SCHRAEG = 0.01  # mm – so viel bleibt auf einer schrägen Fläche höchstens zwischen Zeilen
LUFT = vb.RING_LUFT  # mm – so weit bleibt eine Zeile vom Rand der Fläche weg (wie der Ring)
UEBERLAUF_LAENGS = vb.UEBERLAUF_ZUGABE  # mm – so weit über Fläche und Fräser hinaus längs
TOLERANZ = vb.TOLERANZ_SCHLICHTEN  # mm – so fein wird das Teil vernetzt: Wände genau
VORSCHAU_TOLERANZ = 0.05  # mm – für die Vorschau im Assistenten
SEHNE = 0.005  # mm – so weit weicht eine Sehne höchstens vom Bogen der Nut ab
NUT_AE_ANTEIL = 0.25  # × D: höchstens dieses ae für die Bögen in der Nut
NUT_LUFT = 0.01  # mm – so weit bleibt der Fräser in der Nut von den Enden und Wänden weg
DURCH_TIEFER = 0.5  # mm – so weit fährt die Spitze in einer durchgehenden Kurvennut unter die Wand
KURVE_WAND = 0.3  # so viel darf die Normale einer Nutwand längs des Strahls von der Achse zeigen
KURVE_RAND = 0.25  # mm – so dicht wird der Rand der Kurvennut abgetastet
KURVE_SCHRITT = 0.5  # mm – so dicht liegen die Stellen ihrer Mittellinie
KURVE_GLATT = 1.0  # mm – über so viel Rand wird seine Richtung gemittelt
KURVE_BREITE_GLEICH = 0.3  # mm – so gleich muss die Kurvennut überall breit sein
# Der Weg über einer ebenen Fläche (Planwerte.weg): Zeilen hin und her – oder Stiche von der
# offenen Seite (das 3-Achs-Räumen im Rahmen der Fläche) im Gleich- oder Gegenlauf.
WEG_ZEILEN = "zeilen"
WEG_STICHE_GLEICHLAUF = "stiche_gleichlauf"
WEG_STICHE_GEGENLAUF = "stiche_gegenlauf"


@dataclass(frozen=True)
class Ebene:
    """Eine ebene Fläche längs der Stange: wohin sie schaut und wo sie liegt – längs (a) und
    quer (q) in ihrem Rahmen: die Höhe längs ihrer Normale, quer = längs × Normale."""

    name: str  # „Face3“
    phi: float  # Grad – der Winkel der Außennormale: dorthin stellt die Rundachse die Fläche
    tiefe: float  # mm – ihr Abstand von der Achse (bei a = 0): die Höhe der Spitze auf ihr
    a_von: float
    a_bis: float
    q_von: float
    q_bis: float
    # mm je mm längs: so steigt die Fläche längs der Werkzeugachse (schräg zur Stange,
    # P-2026-10-03-09); 0 – parallel zur Stange.
    steigung: float = 0.0

    def hoehe(self, a):
        """Die Höhe der Fläche längs der Werkzeugachse an der Stelle `a` (auch numpy)."""
        return self.tiefe + self.steigung * a

    @property
    def neigung(self):
        """Grad – so weit neigt sich die Fläche längs gegen die Stange."""
        return math.degrees(math.atan(abs(self.steigung)))

    @property
    def hoechste(self):
        """Die größte Höhe der Fläche über ihre Länge (mm)."""
        return float(max(self.hoehe(self.a_von), self.hoehe(self.a_bis)))


_EBENEN = OrderedDict()  # (Form, Achsen, Namen, …) -> [Ebene] – der Assistent fragt oft dasselbe
shape_caches.register(_EBENEN)


def ebenen(form, laengs, radial, namen, toleranz=VORSCHAU_TOLERANZ, zur_achse=True):
    """ebenen_rechnen(), gemerkt je Form, Achsen, Namen, Vernetzung und `zur_achse`: Der
    4-Achs-Assistent fragt beim Wechsel zu Schritt 2 achtmal dasselbe, und die Strahlen vor einer
    Fläche zur Achse (_frei_vor) kosteten dabei 0,26 s (P-2026-10-11-55)."""
    namen = tuple(namen)
    schluessel = (
        vh.form_kennung(form),
        tuple(float(c) for c in laengs),
        tuple(float(c) for c in radial),
        tuple(namen),
        float(toleranz),
        bool(zur_achse),
    )
    return vh.gemerkt(
        _EBENEN,
        schluessel,
        lambda: ebenen_rechnen(form, laengs, radial, namen, toleranz, zur_achse),
    )


def ebenen_rechnen(form, laengs, radial, namen, toleranz=VORSCHAU_TOLERANZ, zur_achse=True):
    """[Ebene] – die Flächen `namen` („Face3“ …) von `form` (Part.Shape), die eben sind und
    deren Außennormale quer zur Stangenachse zeigt – auch längs geneigt bis SCHRAEG_HOECHSTENS
    (Ebene.steigung). Andere zählen nicht: Zylinder, eine Stirn oder ein Absatz quer zur Achse.
    Eine Ebene, die zur Achse schaut, mit `zur_achse` nur, wenn der Weg längs ihrer Normale frei
    ist (_frei_vor – Manuel, 2026-10-11, Frage 10: die flache Seite der Nase zur Mitte macht der
    Schruppfräser, „das steht ja in der maschine“): Die Spitze steht dann unter der Mitte
    (Ebene.tiefe < 0); was im Weg liegt, hält die Zeile an wie sonst auch (die Hüllfläche ohne
    die Fläche), ob X so weit fährt, sagt „Auf der Maschine prüfen“. Die Wände einer Nut schauen
    einander an – vor ihnen liegt das Teil, sie zählen nicht. Die Ausdehnung längs und quer
    kommt aus der Vernetzung der Fläche (`toleranz`)."""
    from . import vierachs_flaechen as vf
    from . import vierachs_rohteil as vr

    l_, u_, v_ = vh.rahmen(laengs, radial)
    ergebnis = []
    for nummer, flaeche in ft.flaechen(form, vf.nummern(namen)):
        if not vr.ist_eben(flaeche):
            continue
        normale = vr.aussennormale(flaeche)
        n = np.array([normale.x, normale.y, normale.z], dtype=float)
        laengs_anteil = float(n @ l_)
        if abs(laengs_anteil) > math.sin(math.radians(SCHRAEG_HOECHSTENS)):
            continue
        # Die Normale quer zur Stange: dorthin zeigt das Werkzeug; die Höhe längs ihr fällt
        # oder steigt längs um −(n·l) ÷ (n·n_quer).
        n_quer = n - laengs_anteil * l_
        quer_anteil = float(np.linalg.norm(n_quer))
        n_quer = n_quer / quer_anteil
        if abs(laengs_anteil) <= GERADE:
            laengs_anteil = 0.0
        punkte, _dreiecke = flaeche.copy().tessellate(toleranz)
        if not punkte:
            continue
        p = np.array([[pt.x, pt.y, pt.z] for pt in punkte], dtype=float)
        a = p @ l_
        ebene = Ebene(
            f"Face{nummer + 1}",
            math.degrees(math.atan2(float(n_quer @ v_), float(n_quer @ u_))),
            float(np.mean(p @ n)) / quer_anteil,
            float(a.min()),
            float(a.max()),
            float((p @ np.cross(l_, n_quer)).min()),
            float((p @ np.cross(l_, n_quer)).max()),
            -laengs_anteil / quer_anteil,
        )
        if ebene.hoechste <= GERADE and not (zur_achse and _frei_vor(form, p, n_quer)):
            continue  # schaut zur Achse hin, und davor liegt das Teil: nicht zu fräsen
        ergebnis.append(ebene)
    return ergebnis


SEITE_HOECHSTENS = math.cos(math.radians(45.0))  # |n · Richtung zur Fläche| einer Seite


def mit_dem_schaft(
    form, ebene, laengs, radial, stange_radius, fraeser_radius, aufmass, schneide, toleranz
):
    """Eine Seite für den Schaft (Manuel, 2026-10-11, Frage 10: die Seiten der Nase „beide
    variationen anbieten“): Die Rundachse dreht 90° weiter, die Werkzeugachse liegt in der
    Fläche, der Fräser steht mit seinem Umfang daran und geht in Lagen bis an ihre Unterkante.
    Für planen() eine gedachte schmale Ebene: ihre Normale die Werkzeugachse, eine Zeile quer im
    Abstand Fräserradius + Aufmaß + Vernetzung vor der Fläche, ihre Tiefe die Unterkante längs der
    Werkzeugachse. Von den zwei Seiten, von denen das geht, die mit dem kürzeren Weg in die Stange.
    None, wenn `ebene` keine Seite ist (ihre Normale zeigt zur Achse hin oder von ihr weg – eine
    Abflachung, die Unterseite einer Nase), längs schräg, oder der Fräser (`schneide`, mm: so
    tief reicht er hinunter, ohne mit dem Schaft anzustoßen – Schneide und Hals, die Auskragung N;
    0: unbekannt) nicht bis zur Unterkante reicht – dann bleibt sie bei der Stirn. Die Lagen
    darüber hat die Schneide schon fertig, bevor die Spitze tiefer geht; am Hals ist Platz."""
    lage = schaft_lage(form, ebene, laengs, radial, stange_radius)
    if lage is None or schneide <= 0 or lage[2] > schneide + GERADE:
        return None
    t, unten, _weg = lage
    l_, u_, v_ = vh.rahmen(laengs, radial)
    rad = math.radians(ebene.phi)
    n = math.cos(rad) * u_ + math.sin(rad) * v_
    quer = np.cross(l_, t)
    q = float(n @ quer) * (ebene.tiefe + fraeser_radius + aufmass + toleranz + vb.RAND)
    return Ebene(
        ebene.name,
        math.degrees(math.atan2(float(t @ v_), float(t @ u_))),
        unten,
        ebene.a_von,
        ebene.a_bis,
        q,
        q,
    )


def schaft_lage(form, ebene, laengs, radial, stange_radius):
    """(Werkzeugachse t, Unterkante längs t, wie lang die Schneide sein muss) für eine Seite mit
    dem Schaft (mit_dem_schaft) – von den zwei Richtungen die mit dem kürzeren Weg in die Stange;
    None, wenn `ebene` keine Seite ist oder längs schräg."""
    if abs(ebene.steigung) > GERADE:
        return None
    nummer = int(ebene.name[4:]) - 1
    punkte, _dreiecke = ft.flaeche(form, nummer).copy().tessellate(VORSCHAU_TOLERANZ)
    if not punkte:
        return None
    l_, u_, v_ = vh.rahmen(laengs, radial)
    p = np.array([[pt.x, pt.y, pt.z] for pt in punkte], dtype=float)
    rad = math.radians(ebene.phi)
    n = math.cos(rad) * u_ + math.sin(rad) * v_
    mitte = p.mean(axis=0)
    mitte = mitte - float(mitte @ l_) * l_
    if np.linalg.norm(mitte) < GERADE:
        return None
    if abs(float(n @ mitte) / float(np.linalg.norm(mitte))) > SEITE_HOECHSTENS:
        return None  # zeigt zur Achse hin oder von ihr weg: keine Seite
    beste = None
    for vorzeichen in (1.0, -1.0):
        t = vorzeichen * np.cross(l_, n)
        unten = float((p @ t).min())
        if beste is None or unten > beste[1]:
            beste = (t, unten, stange_radius - unten)
    return beste


FREI_STRAHLEN = 5  # so viele Strahlen prüft _frei_vor je Fläche
FREI_EINGERUECKT = 0.8  # die Strahlen so weit zur Mitte der Fläche hin (nicht auf der Kante)
FREI_ABSTAND = 0.05  # mm: so weit vor der Fläche beginnt ein Strahl


def _frei_vor(form, punkte, richtung):
    """Liegt vor der Fläche (ihre Punkte `punkte`, (n, 3)) längs `richtung` nirgends das Teil
    `form`? Strahlen aus der Mitte und von den äußersten Punkten (zur Mitte hin eingerückt) bis
    aus dem Teil hinaus – schneidet keiner das Teil, kommt der Fräser von dort an die Fläche."""
    import FreeCAD
    import Part

    mitte = punkte.mean(axis=0)
    weit = float(form.BoundBox.DiagonalLength) + 1.0
    auswahl = [mitte]
    for spalte in range(3):
        auswahl += [
            punkte[int(np.argmin(punkte[:, spalte]))],
            punkte[int(np.argmax(punkte[:, spalte]))],
        ]
    gesehen = []
    for punkt in auswahl:
        punkt = mitte + FREI_EINGERUECKT * (punkt - mitte)
        if any(np.linalg.norm(punkt - q) < 1e-6 for q in gesehen):
            continue
        gesehen.append(punkt)
        von = FreeCAD.Vector(*(punkt + FREI_ABSTAND * richtung))
        bis = FreeCAD.Vector(*(punkt + weit * richtung))
        drin = form.common(Part.makeLine(von, bis))
        if drin.Edges and sum(e.Length for e in drin.Edges) > 1e-3:
            return False
        if len(gesehen) >= FREI_STRAHLEN:
            break
    return True


def _anheben(form, steigung):
    """So hoch (mm) muss die Spitze über einer Fläche stehen, die längs mit `steigung` steigt,
    damit die Stirn (fraeserform.Form) sie bergauf nicht schneidet: das Größte von
    |Steigung| · ρ − z(ρ) über die Stirn – die ebene Stirn trägt am Rand (R · tan α)."""
    if abs(steigung) <= GERADE:
        return 0.0
    rho = np.linspace(0.0, form.radius, 201)
    return float(np.max(abs(steigung) * rho - form.hoehe(rho)))


def grat_zeilenabstand(ebene, r_eben, grat=GRAT_SCHRAEG):
    """Der Zeilenabstand (mm), bei dem auf der schrägen Fläche höchstens `grat` zwischen zwei
    Zeilen stehen bleibt: Die ebene Stirn (Radius r_eben) steht um die Neigung α schräg, an der
    Seite der Zeile im Abstand y bleibt (r − √(r² − y²)) · tan α – None, wenn die Fläche nicht
    schräg ist oder jeder Abstand bis 2 r reicht."""
    tan_a = abs(ebene.steigung)
    if tan_a <= GERADE or r_eben <= 0:
        return None
    rest = r_eben - grat / tan_a
    if rest <= 0:
        return None
    return 2.0 * math.sqrt(max(r_eben * r_eben - rest * rest, 0.0))


def netz_ohne(form, namen, toleranz=TOLERANZ):
    """Das Netz des Teils ohne die Flächen `namen` (vierachs_huelle.Netz): Dagegen rechnet die
    Hüllfläche – die Fläche selbst gibt die Tiefe vor, das Netz nur, was sonst im Weg ist."""
    from . import vierachs_flaechen as vf

    fnetz = vf.vernetze(form, toleranz)
    bleibt = ~np.isin(fnetz.flaeche, np.asarray(vf.nummern(namen), dtype=np.int64))
    return vh.Netz(fnetz.netz.punkte, fnetz.netz.dreiecke[bleibt], toleranz)


@dataclass(frozen=True)
class Planwerte:
    """Was „Plan indexiert“ braucht; Längen in mm, a längs der Stangenachse im Job."""

    form: object  # fraeserform.Form des Fräsers – mit ebener Stirn (Schaft-, Torus-, Planfräser)
    stange_radius: float
    zustellung: float  # ap: höchstens so tief je Lage, längs der Flächennormale
    zeilenabstand: float  # ae: höchstens so weit rücken die Zeilen quer
    aufmass: float  # bleibt auf der Fläche stehen (0: fertig)
    a_stange_vorne: float
    a_futter: float
    sicherheit: float = vb.SICHERHEIT
    ueberlauf: float = None  # längs über die Fläche hinaus (Mitte des Fräsers); None: Vorschlag
    abstand_futter: float = vb.ABSTAND_FUTTER
    halter: float = 0.0  # wie bei vierachs_bahn.Schruppwerte
    eintauchwinkel: float = vb.EINTAUCHWINKEL  # Grad, für die Rampe ins Material
    rest: tuple = None  # (a, φ rad, r) nach dem Schruppen (restmaterial.Stange); None: Stange
    # (Durchmesser, Spitzenwinkel) eines Bohrers: Die Querbohrungen werden radial gebohrt statt
    # gefräst (gebohrt()), ebene Flächen nicht; None: ein Fräser mit ebener Stirn.
    bohrer: tuple = None
    # Im Gleichlauf für M3 (spindel.fuer_m3): Nut, Bohrung und die Wände der Mantelnut; False –
    # andersherum (M4). P-2026-10-02-23
    gleichlauf: bool = True
    # Die Zeilen auf ebenen Flächen nur im Gleichlauf: jede von vorne zum Futter, danach abheben
    # und von vorne (P-2026-10-02-24); sonst hin und her.
    nur_gleichlauf: bool = False
    # Der Weg über den ebenen Flächen: WEG_ZEILEN, WEG_STICHE_GLEICHLAUF, WEG_STICHE_GEGENLAUF.
    weg: str = WEG_ZEILEN
    # Die Stirnseite, die hinten an eine Ebene grenzt, in derselben Stellung mit dem Umfang – die
    # Ebene mit der Stirn (vierachs_stirnkombi; Auftrag 2, an der Nase Face3 mit Face8).
    stirnseite: bool = False
    # So oft fährt der letzte Umlauf einer Nut im Mantel noch einmal, ohne Zustellung (Manuel,
    # 2026-11-15: „vorarbeiten auf 0.3 … und leer durchfahrten je arbeitsgang“).
    leerfahrten: int = 0
    netz_hoehe: float = 0.0  # wie bei vierachs_bahn.Schruppwerte (vierachs_bahn.mit_netz_hoehe)


@dataclass
class Planbahn:
    """Ergebnis von planen()."""

    punkte: list  # [vierachs_bahn.Punkt], der erste ist der Start (Eilgang, vor der Stange)
    flaechen: int  # so viele Flächen
    lagen: int  # Lagen, über alle Flächen
    zeilen: int  # Zeilen, über alle Flächen und Lagen
    r_min: float  # die tiefste Spitze: Höhe längs der Werkzeugachse (mm)
    hinten_frei: float = 0.0  # wie bei vierachs_bahn.Bahn
    nuten: int = 0  # so viele Flächen davon als Nut (nut_bahn)
    bohrungen: int = 0  # so viele Bohrungen quer – eine durchgehende einmal, von beiden Seiten
    huebe: int = 0  # mit dem Bohrer: so oft fährt er hinab, über alle Seiten
    seiten: int = 0  # mit dem Bohrer: von so vielen Seiten gebohrt
    mantelnuten: int = 0  # so viele Flächen davon als Nut auf dem Mantel (Rundachse dreht)
    # So viele Eilgänge hat die allgemeine Prüfung (vierachs_bahn.eilgaenge_sichern) geändert:
    # Sie kamen dem Teil oder dem Material näher als den Sicherheitsabstand.
    eilgaenge_gesichert: int = 0
    # mm – so weit steht in der Ecke einer Fläche an einer Wand noch Material (VR-08); 0: nichts
    ecken_rest: float = 0.0
    # The names of the faces on which most of the material is left: the cutter does not fit there.
    # They are not counted in `flaechen`.
    stehen: tuple = ()


def ebener_radius(form):
    """Der Radius des ebenen Teils der Stirn (mm): der Schaftfräser ganz, der Torusfräser bis
    zum Eckradius, der Planfräser bis zu den Platten – 0 bei Kugel- und Kegelspitze."""
    erstes = form.stuecke[0]
    return float(erstes.rho_bis) if erstes.art == ff.EBEN else 0.0


def nuten(form, laengs, radial, flaechen):
    """{Name: [nut_bahn.Nut]} – die Ebenen `flaechen` (ebenen()), die der Grund einer Nut sind:
    im Rahmen der Ebene (_rahmen) erkennt nut_bahn das Langloch wie im Quader."""
    from . import nut_bahn as nb

    ergebnis = {}
    for ebene in flaechen:
        if ebene.steigung:
            continue  # ein Nutgrund liegt parallel zur Stange
        lokal = form.copy()
        lokal.transformShape(_rahmen(laengs, radial, ebene))
        gefunden = nb.nuten(lokal, [ebene.name])
        if gefunden:
            ergebnis[ebene.name] = gefunden
    return ergebnis


def bohrungen(form, laengs, radial, namen):
    """[(Ebene, bohrung_bahn.Bohrung)] – die Flächen `namen` von `form`, die eine Bohrung quer zur
    Stange sind: eine ganze Zylinderfläche, ihre Achse rechtwinklig zur Stange, das Material
    außen. Je Seite, von der sie gefräst wird, ein Paar: die Ebene (φ zur Öffnung, die Tiefe ihr
    Grund, längs und quer ihr Umriss) und die Bohrung im Rahmen der Ebene (_rahmen) – eine
    durchgehende von beiden Seiten, je bis zur Mitte der Stange."""
    from . import vierachs_flaechen as vf

    nummern = vf.nummern(namen)  # nur sie zählen (_bohrungen)
    schluessel = (
        form.hashCode(),
        nummern,
        tuple(float(w) for w in laengs),
        tuple(float(w) for w in radial),
    )
    gemerkt = _BOHRUNGEN.get(schluessel)
    if gemerkt is not None and gemerkt[0].isSame(form):
        return list(gemerkt[1])
    ergebnis = _bohrungen(form, laengs, radial, vf.namen(nummern))
    _BOHRUNGEN[schluessel] = (form, tuple(ergebnis))
    while len(_BOHRUNGEN) > 16:
        del _BOHRUNGEN[next(iter(_BOHRUNGEN))]
    return ergebnis


# bohrungen(): (hashCode, Flächen, Achsen) → (Form, ((Ebene, Bohrung), …)) – der 4-Achs-Assistent
# fragt je Klick 12- bis 14-mal dasselbe (gemessen 2026-11-15 an der Kurvennut).
_BOHRUNGEN = {}
shape_caches.register(_BOHRUNGEN)


def _bohrungen(form, laengs, radial, namen):
    """bohrungen() ohne Merken."""
    import dataclasses

    import Part

    from . import bohrung_bahn as bb
    from . import vierachs_flaechen as vf

    l_, u_, v_ = vh.rahmen(laengs, radial)
    ergebnis = []
    for nummer, flaeche in ft.flaechen(form, vf.nummern(namen)):
        zylinder = flaeche.Surface
        if not isinstance(zylinder, Part.Cylinder):
            continue
        d = np.array(tuple(zylinder.Axis), dtype=float)
        if abs(float(d @ l_)) > GERADE:
            continue  # längs der Stange: keine Querbohrung
        u0, u1, _v0, _v1 = flaeche.ParameterRange
        if u1 - u0 < 2 * math.pi - 1e-6:
            # Nur ein Stück eines Zylinders: bohrung_bahn.bohrungen nähme es ohnehin nicht (dieselbe
            # Bedingung) – vorher hier vernetzt und die ganze Form kopiert, umsonst: Die Kurvennut
            # des Testteils sind 201 Zylinderstreifen, 8,6 s je Klick im Fenster (2026-11-15).
            continue
        mitte = np.array(tuple(zylinder.Center), dtype=float)
        punkte, _dreiecke = flaeche.copy().tessellate(VORSCHAU_TOLERANZ)
        if not punkte:
            continue
        p = np.array([[pt.x, pt.y, pt.z] for pt in punkte], dtype=float)
        t = (p - mitte) @ d
        enden = (mitte + d * float(t.min()), mitte + d * float(t.max()))
        weit = [float(np.linalg.norm(e - l_ * float(e @ l_))) for e in enden]
        richtungen = []
        for ende, gegen in ((0, 1), (1, 0)):
            if weit[ende] >= weit[gegen] - VORSCHAU_TOLERANZ:
                n = enden[ende] - enden[gegen]
                n = n - l_ * float(n @ l_)
                richtungen.append(n / np.linalg.norm(n))
        durch = len(richtungen) == 2
        for n in richtungen:
            phi = math.degrees(math.atan2(float(n @ v_), float(n @ u_)))
            name = f"Face{nummer + 1}"
            vorlaeufig = Ebene(name, phi, 0.0, 0.0, 0.0, 0.0, 0.0)
            lokal = form.copy()
            lokal.transformShape(_rahmen(laengs, radial, vorlaeufig))
            gefunden = bb.bohrungen(lokal, [name])
            if not gefunden:
                continue
            b = gefunden[0]
            if durch or b.durch:
                # durchgehend: von dieser Seite bis zur Mitte der Stange (die andere fräst den Rest)
                b = dataclasses.replace(b, z_unten=max(b.z_unten, 0.0), durch=False, spitze=0.0)
            if b.z_oben <= b.z_unten + vb.GLEICH:
                continue
            ebene = Ebene(
                name,
                phi,
                b.z_unten,
                b.mitte[0] - b.radius,
                b.mitte[0] + b.radius,
                -b.mitte[1] - b.radius,
                -b.mitte[1] + b.radius,
            )
            ergebnis.append((ebene, b))
    return ergebnis


@dataclass(frozen=True)
class Kegelgrund:
    """Der Grund einer gebohrten Sackbohrung: die Spitze des Bohrers, ein Kegel – im Rahmen
    ihrer Ebene (a längs, q quer, die Höhe längs der Normale)."""

    a: float  # die Achse der Bohrung, längs
    q: float  # … und quer
    spitze: float  # die Höhe der Spitze
    radius: float  # der Radius der Bohrung
    laenge: float  # so lang ist die Spitze: oben hat sie den Radius


@dataclass(frozen=True)
class Mantelnut:
    """Eine Nut auf dem Mantel (W-006 4.3.4): ihr Grund ein Zylinder um die Stangenachse über
    einen Teil des Umfangs, in der Abwicklung ein Rechteck – längs von a_von bis a_bis, rundum
    von phi_von bis phi_bis (Grad, phi_von < phi_bis); an den Enden Wände in Ebenen durch die
    Achse, längs Wände quer zu ihr (eine Nut, mit Revolution oder Nut in PartDesign gemacht)."""

    name: str
    radius: float  # der Grund
    a_von: float
    a_bis: float
    phi_von: float
    phi_bis: float


def mantelnuten(form, laengs, radial, namen, toleranz=VORSCHAU_TOLERANZ):
    """[Mantelnut] – die Flächen `namen` von `form`, die der Grund einer Nut auf dem Mantel
    sind: ein Zylinder um die Stangenachse, das Material innen (die Normale zeigt von der Achse
    weg), über weniger als den ganzen Umfang, der Rand in der Abwicklung ein Rechteck. Andere
    zählen nicht (der ganze Umfang ist Sache von „Rundum schruppen“)."""
    import Part

    from . import vierachs_flaechen as vf

    l_, u_, v_ = vh.rahmen(laengs, radial)
    ergebnis = []
    for nummer, flaeche in ft.flaechen(form, vf.nummern(namen)):
        zylinder = flaeche.Surface
        if not isinstance(zylinder, Part.Cylinder):
            continue
        d = np.array(tuple(zylinder.Axis), dtype=float)
        mitte = np.array(tuple(zylinder.Center), dtype=float)
        if abs(abs(float(d @ l_)) - 1.0) > 1e-6 or np.linalg.norm(mitte - l_ * (mitte @ l_)) > 1e-4:
            continue  # nicht um die Stangenachse
        radius = float(zylinder.Radius)
        u0, u1, v0, v1 = flaeche.ParameterRange
        p = np.array(tuple(flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)), dtype=float)
        n = np.array(tuple(flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)), dtype=float)
        aussen = p - l_ * (p @ l_)
        if float(n @ aussen) <= 0:
            continue  # das Material außen: eine Bohrung längs, kein Nutgrund
        phi_m = math.atan2(float(p @ v_), float(p @ u_))
        rand = []
        for kante in flaeche.Edges:
            rand.extend(kante.discretize(Deflection=toleranz))
        if not rand:
            continue
        q = np.array([[pt.x, pt.y, pt.z] for pt in rand], dtype=float)
        a = q @ l_
        phi = np.angle(np.exp(1j * (np.arctan2(q @ v_, q @ u_) - phi_m)))
        a_von, a_bis = float(a.min()), float(a.max())
        f_von, f_bis = float(phi.min()), float(phi.max())
        if f_bis - f_von > math.radians(359.0) or a_bis - a_von < 1e-3:
            continue  # rundum
        eng = 2 * toleranz
        am_rand = (
            (np.abs(a - a_von) < eng)
            | (np.abs(a - a_bis) < eng)
            | (np.abs(phi - f_von) * radius < eng)
            | (np.abs(phi - f_bis) * radius < eng)
        )
        if not am_rand.all():
            continue  # in der Abwicklung kein Rechteck
        ergebnis.append(
            Mantelnut(
                f"Face{nummer + 1}",
                radius,
                a_von,
                a_bis,
                math.degrees(phi_m + f_von),
                math.degrees(phi_m + f_bis),
            )
        )
    return ergebnis + kurvennuten(form, laengs, radial, namen, toleranz)


@dataclass(frozen=True)
class Kurvennut:
    """Eine Nut im Mantel mit beliebigem Verlauf (Manuel, 2026-11-15, nach einem Bild aus dem
    Discord: ein Rohr, mitten drin eine gewundene, durchgehende Nut – „mit einer fräser fröse
    heist wenn die nur 12 ist .. ein 12 fräser mittig fertrig .. udn wenn man nen 8 fräser nimmt
    muss er das ja als kontur fahren können“). In der Abwicklung ein Band gleicher Breite längs
    einer Mittellinie, die Enden rund; die Wände stehen parallel zur Achse des Fräsers, der sie
    auf der Mittellinie schnitte. `mitte`: ((a, φ Grad), …) von einem Ende zum anderen, φ
    fortlaufend. `radius`: so tief fährt die Spitze – der Grund, bei einer durchgehenden Nut
    DURCH_TIEFER unter der Innenwand."""

    name: str
    namen: tuple  # alle Wandflächen der Nut
    radius: float
    r_aussen: float  # dort öffnet sich die Nut
    halb: float  # die halbe Breite
    mitte: tuple
    durch: bool
    a_von: float
    a_bis: float
    phi_von: float
    phi_bis: float

    @property
    def breite(self):
        return 2.0 * self.halb


def _rand_aussen(flaechen, l_, u_, v_, toleranz):
    """(Kanten am größten Radius der Flächen, dieser Radius, der kleinste Radius): die Kanten, an
    denen sich die Nut nach außen öffnet."""
    kanten, radien = [], []
    for _nummer, flaeche in flaechen:
        for kante in flaeche.Edges:
            q = np.array([[p.x, p.y, p.z] for p in kante.discretize(Deflection=toleranz)])
            r = np.hypot(q @ u_, q @ v_)
            kanten.append((kante, float(r.min()), float(r.max())))
            radien.extend((float(r.min()), float(r.max())))
    if not radien:
        return [], 0.0, 0.0
    r_aussen, r_innen = max(radien), min(radien)
    eng = max(2 * toleranz, 0.02)
    aussen = [k for k, r0, r1 in kanten if r0 > r_aussen - eng]
    return aussen, r_aussen, r_innen


def _mittellinie(a, s, r):
    """(Mittellinie (N, 2) in (a, s), halbe Breite, Schwankung der Breite) aus dem geschlossenen
    Rand der Nut in der Abwicklung (a längs, s rundum in mm am Radius `r`) – None, wenn es kein
    Band mit zwei Enden ist. Jede Stelle des Rands um die halbe Breite nach innen: An den Seiten
    wandert sie mit (die Mittellinie), an den runden Enden bleibt sie stehen (ihr Mittelpunkt).
    Die halbe Breite ist die gerade, die der Fräser quer fährt – nicht der Bogen am Umfang: Eine
    Passfedernut 8 breit auf Ø 30 galt sonst als 8,10 breit und wurde es auch (VR-03)."""
    n = len(a)
    if n < 12:
        return None
    p = np.column_stack([a, s])
    nach = np.roll(p, -1, axis=0)
    flaeche = 0.5 * float(np.sum(p[:, 0] * nach[:, 1] - nach[:, 0] * p[:, 1]))
    # Die Richtung des Rands über KURVE_GLATT mm gemittelt: Ein Rand aus vielen kurzen Bögen
    # (die Nut mit dem Fräser selbst geschnitten, Schritt für Schritt) hat an jeder Naht einen
    # Knick – die Stelle innen spränge dort.
    schritt_ = float(np.median(np.linalg.norm(nach - p, axis=1)))
    weit = max(1, int(round(KURVE_GLATT / max(schritt_, 1e-9))))
    t_ = np.roll(p, -weit, axis=0) - np.roll(p, weit, axis=0)
    t_ /= np.maximum(np.linalg.norm(t_, axis=1, keepdims=True), 1e-12)
    innen = np.column_stack([-t_[:, 1], t_[:, 0]]) * (1.0 if flaeche > 0 else -1.0)
    # Die Breite je Stelle: der Strahl nach innen bis zum Rand gegenüber.
    d = nach - p  # (n, 2) Stücke des Rands
    breiten = np.full(n, np.inf)
    for i in range(n):
        o, r_ = p[i], innen[i]
        nenner = r_[0] * d[:, 1] - r_[1] * d[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            w0 = p - o
            t_i = (w0[:, 0] * d[:, 1] - w0[:, 1] * d[:, 0]) / nenner
            u_i = (w0[:, 0] * r_[1] - w0[:, 1] * r_[0]) / nenner
        gut = np.isfinite(t_i) & (t_i > 1e-3) & (u_i >= -1e-9) & (u_i <= 1.0 + 1e-9)
        gut[i] = gut[i - 1] = False
        if gut.any():
            breiten[i] = float(t_i[gut].min())
    endlich = np.isfinite(breiten)
    if endlich.sum() < n // 2:
        return None
    # Arc on the unrolled mantle -> straight chord across the slot (only the part around the axis).
    bogen = breiten[endlich]
    breiten[endlich] = np.hypot(
        bogen * innen[endlich, 0], 2 * r * np.sin(bogen * innen[endlich, 1] / (2 * r))
    )
    halb = float(np.median(breiten[endlich])) / 2.0
    # … and back: half the chord from the rim towards the centre line, unrolled again.
    mitten = p + np.column_stack(
        [halb * innen[:, 0], r * np.arcsin(np.clip(halb * innen[:, 1] / r, -1.0, 1.0))]
    )
    schritt_rand = np.linalg.norm(nach - p, axis=1)
    schritt_mitte = np.linalg.norm(np.roll(mitten, -1, axis=0) - mitten, axis=1)
    wandert = schritt_mitte > 0.3 * np.maximum(schritt_rand, 1e-9)
    # Einzelne Ausreißer an den Nähten glätten: die Mehrheit im Fenster zählt.
    fenster = 2 * weit + 1
    anteil = np.convolve(
        np.concatenate([wandert[-weit:], wandert, wandert[:weit]]), np.ones(fenster), "valid"
    )
    wandert = anteil > fenster / 2.0
    if wandert.all() or not wandert.any():
        return None  # kein Ende: ein Ring rundum – oder nur ein Loch
    start = int(np.argmin(wandert))  # eine Stelle an einem Ende
    reihe = np.roll(np.arange(n), -start)
    laeufe, lauf = [], []
    for i in reihe:
        if wandert[i]:
            lauf.append(i)
        elif lauf:
            laeufe.append(lauf)
            lauf = []
    if lauf:
        laeufe.append(lauf)
    laeufe.sort(key=len, reverse=True)
    if len(laeufe) < 2 or len(laeufe[1]) < 0.5 * len(laeufe[0]):
        return None  # nicht zwei Seiten
    seite = np.array(laeufe[0])
    linie = mitten[seite]
    schwankung = float(np.ptp(breiten[seite][np.isfinite(breiten[seite])]))
    # Bis in die Mittelpunkte der Enden: die stehenden Stellen davor und danach.
    davor = [i for i in reihe[: list(reihe).index(seite[0])] if not wandert[i]][-8:]
    danach_ab = list(reihe).index(seite[-1]) + 1
    danach = [i for i in reihe[danach_ab : danach_ab + 8] if not wandert[i]]
    if davor:
        linie = np.vstack([mitten[davor].mean(axis=0), linie])
    if danach:
        linie = np.vstack([linie, mitten[danach].mean(axis=0)])
    # Gleichmäßig alle KURVE_SCHRITT mm, leicht geglättet (der Rand ist ein Linienzug).
    weg = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(linie, axis=0), axis=1))])
    behalten = np.concatenate([[True], np.diff(weg) > 1e-9])
    linie, weg = linie[behalten], weg[behalten]
    if weg[-1] < 2 * halb:
        return None
    stellen = np.linspace(0.0, weg[-1], max(2, int(math.ceil(weg[-1] / KURVE_SCHRITT)) + 1))
    glatt = np.column_stack([np.interp(stellen, weg, linie[:, k]) for k in (0, 1)])
    if len(glatt) > 4:
        kern = np.array([0.25, 0.5, 0.25])
        innen_ = np.column_stack([np.convolve(glatt[:, k], kern, mode="valid") for k in (0, 1)])
        glatt = np.vstack([glatt[:1], innen_, glatt[-1:]])
    return glatt, halb, schwankung


_KURVENNUTEN = {}  # (hashCode, Flächen, Achsen) → (Form, [Kurvennut])
shape_caches.register(_KURVENNUTEN)


def kurvennuten(form, laengs, radial, namen, toleranz=VORSCHAU_TOLERANZ):
    """[Kurvennut] – aus den Flächen `namen` die Wände von Nuten im Mantel mit beliebigem Verlauf:
    Flächen, deren Normale quer zum Strahl von der Achse steht (Wände, auch die runden Enden),
    außen ein geschlossener Rand, in der Abwicklung ein Band gleicher Breite mit zwei Enden.
    Unabhängig von der Art der Flächen (eine Freiformwand oder viele Zylinderstreifen)."""
    from . import vierachs_flaechen as vf

    vorab = _wandartig_gemerkt(form, laengs, radial)
    l_, u_, v_ = vorab["rahmen"]
    wandartig, nachbarn = vorab["wandartig"], vorab["nachbarn"]
    gewaehlt = {nr for nr in vf.nummern(namen) if nr in wandartig}
    gruppen, gesehen = [], set()
    for start in sorted(gewaehlt):
        if start in gesehen:
            continue
        gruppe, offen = set(), [start]
        while offen:
            nr = offen.pop()
            if nr in gruppe:
                continue
            gruppe.add(nr)
            offen.extend(nachbarn[nr] - gruppe)
        gesehen |= gruppe
        gruppen.append(sorted(gruppe))
    ergebnis = []
    for gruppe in gruppen:
        schluessel = (tuple(gruppe), float(toleranz))
        nuten = vorab["gruppen"].get(schluessel)
        if nuten is None:
            nuten = _kurvennuten_der_gruppe(form, wandartig, gruppe, l_, u_, v_, toleranz)
            vorab["gruppen"][schluessel] = nuten
        ergebnis.extend(nuten)
    return ergebnis


def _wandartig_gemerkt(form, laengs, radial):
    """Was kurvennuten() unabhängig von den gewählten Flächen braucht – je Form (isSame) und
    Achse gemerkt: die Flächen, die wie eine Nutwand stehen, ihre Nachbarn über gemeinsame
    Kanten und je Gruppe die fertigen Kurvennuten. Bis 0.383.2 hing das Merken an den gewählten
    Namen, und der 4-Achs-Assistent fragt je Klick mit verschiedenen Teilmengen: 11- bis 12-mal
    kalt je 0,25 s im Fenster (gemessen 2026-11-15)."""
    schluessel = (form.hashCode(), tuple(laengs), tuple(radial))
    gemerkt = _KURVENNUTEN.get(schluessel)
    if gemerkt is not None and gemerkt[0].isSame(form):
        return gemerkt[1]
    l_, u_, v_ = vh.rahmen(laengs, radial)
    # Alle Flächen des Teils, die wie eine Nutwand stehen – ein Klick auf eine bringt die ganze
    # Nut mit (am Testteil aus dem Fräserschnitt 201 Streifen: niemand klickt die einzeln).
    wandartig = {}
    for nummer, flaeche in enumerate(form.Faces):
        try:
            u0, u1, v0, v1 = flaeche.ParameterRange
            p = np.array(tuple(flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)), dtype=float)
            n = np.array(tuple(flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)), dtype=float)
        except Exception:  # noqa: BLE001 – OCC: entartete Fläche
            continue
        strahl = p - l_ * (p @ l_)
        lang = float(np.linalg.norm(strahl))
        if lang < 1e-6 or abs(float(n @ strahl)) / lang > KURVE_WAND:
            continue  # zeigt nach außen oder innen: ein Grund, eine ebene Fläche, der Mantel
        wandartig[nummer] = flaeche
    an_kante = {}
    for nummer, flaeche in wandartig.items():
        for kante in flaeche.Edges:
            an_kante.setdefault(kante.hashCode(), []).append(nummer)
    nachbarn = {nummer: set() for nummer in wandartig}
    for nummern_ in an_kante.values():
        for nr in nummern_:
            nachbarn[nr].update(nummern_)
    vorab = {
        "rahmen": (l_, u_, v_),
        "wandartig": wandartig,
        "nachbarn": nachbarn,
        "gruppen": {},  # (Gruppe, Toleranz) → [Kurvennut]
    }
    _KURVENNUTEN[schluessel] = (form, vorab)
    while len(_KURVENNUTEN) > 8:
        del _KURVENNUTEN[next(iter(_KURVENNUTEN))]
    return vorab


def _kurvennuten_der_gruppe(form, wandartig, gruppe, l_, u_, v_, toleranz):
    """[Kurvennut] – die Nuten einer Gruppe zusammenhängender Wände (kurvennuten())."""
    import FreeCAD
    import Part

    ergebnis = []
    waende = [(nr, wandartig[nr]) for nr in gruppe]
    aussen, r_aussen, r_innen = _rand_aussen(waende, l_, u_, v_, toleranz)
    for kette in Part.sortEdges(aussen) if aussen else ():
        draht = Part.Wire(kette)
        if not draht.isClosed():
            continue
        anzahl = max(48, int(draht.Length / KURVE_RAND))
        q_ = np.array([[pt.x, pt.y, pt.z] for pt in draht.discretize(Number=anzahl)], dtype=float)
        if np.linalg.norm(q_[0] - q_[-1]) < 1e-6:
            q_ = q_[:-1]
        a = q_ @ l_
        phi = np.unwrap(np.arctan2(q_ @ v_, q_ @ u_))
        if abs(phi[-1] - phi[0]) > math.pi:
            continue  # der Rand läuft um die Achse: keine Nut mit zwei Enden
        linie = _mittellinie(a, r_aussen * phi, r_aussen)
        if linie is None:
            continue
        mitte, halb, schwankung = linie
        if schwankung > KURVE_BREITE_GLEICH:
            continue  # nicht überall gleich breit: kein Fräser fährt sie mittig
        # Die Wände dieser Nut: die mit einer Kante in diesem Rand.
        namen_ = []
        im_rand = {}  # hashCode → [Kante] – vorher je Wand jede Kante gegen jede (isSame)
        for e in kette:
            im_rand.setdefault(e.hashCode(), []).append(e)
        for nummer, flaeche in waende:
            if any(any(k.isSame(e) for e in im_rand.get(k.hashCode(), ())) for k in flaeche.Edges):
                namen_.append(f"Face{nummer + 1}")
        if not namen_:
            continue
        # Durchgehend? Unter der Innenwand, mitten in der Nut, ist kein Material.
        a_m, s_m = mitte[len(mitte) // 2]
        f_m = s_m / r_aussen
        r_probe = r_innen - 0.3
        stelle = l_ * a_m + (u_ * math.cos(f_m) + v_ * math.sin(f_m)) * r_probe
        durch = r_probe <= 0 or not form.isInside(FreeCAD.Vector(*stelle), 1e-4, True)
        grad = np.degrees(mitte[:, 1] / r_aussen)
        rand_a = halb
        rand_f = math.degrees(math.asin(min(1.0, halb / r_aussen)))
        ergebnis.append(
            Kurvennut(
                namen_[0],
                tuple(namen_),
                r_innen - (DURCH_TIEFER if durch else 0.0),
                r_aussen,
                halb,
                tuple((float(x), float(f)) for x, f in zip(mitte[:, 0], grad, strict=True)),
                durch,
                float(mitte[:, 0].min()) - rand_a,
                float(mitte[:, 0].max()) + rand_a,
                float(grad.min()) - rand_f,
                float(grad.max()) + rand_f,
            )
        )
    return ergebnis


def kurvennut_an_kante(form, laengs, radial, kante):
    """Die Kurvennut, an deren Rand die Kante `kante` („Edge12“) liegt – oder None. Die Kante am
    Rand sagt mehr als ein Wandstreifen (Manuel, 2026-11-15: „zum auswählen die kante
    aussagekräftiger“): Ein Klick auf sie bringt die ganze Nut."""
    import Part

    try:
        gesucht = form.Edges[int(kante[4:]) - 1]
    except (ValueError, IndexError):
        return None
    alle = form.Faces
    namen = []
    for nachbar in form.ancestorsOfType(gesucht, Part.Face):
        for nummer, flaeche in enumerate(alle):
            if flaeche.isSame(nachbar):
                namen.append(f"Face{nummer + 1}")
                break
    for nut in kurvennuten(form, laengs, radial, namen):
        if set(nut.namen) & set(namen):
            return nut
    return None


def _kurve_versetzt(nut, d):
    """Die Mittellinie um `d` nach links (in Fahrtrichtung, in der Abwicklung a → rechts, s →
    oben) versetzt: [(a, φ Grad, q)] – der Fräser bleibt dabei parallel zu der Achse, mit der
    die Nut auf der Mittellinie geschnitten wäre: längs um d · n_a, quer (q, die Querachse) um
    d · n_s; die Rundachse steht wie auf der Mittellinie. So liegt seine Flanke über die ganze
    Tiefe an der Wand (um den Winkel gedreht stünde sie nur an einem Radius an)."""
    m = np.array(nut.mitte, dtype=float)
    a, s = m[:, 0], np.radians(m[:, 1]) * nut.r_aussen
    ta, ts = np.gradient(a), np.gradient(s)
    lang = np.maximum(np.hypot(ta, ts), 1e-12)
    na, ns = -ts / lang, ta / lang
    return [(float(a[i] + d * na[i]), float(m[i, 1]), float(d * ns[i])) for i in range(len(m))]


def _kurvennut_punkte(nut, w, oben, sicher):
    """([vierachs_bahn.Punkt], Lagen, Fahrten) – die Kurvennut: Die Rundachse dreht, der Fräser
    folgt der Mittellinie. In der Mitte in voller Breite hinab – wie die Nut auf dem Mantel: am
    Eintauchwinkel je Lage die Rampe hin und eben zurück, ist die Nut dafür zu kurz, im Zickzack
    –, vorwärts und rückwärts durch die ganze Nut. Ist der Fräser so breit wie die Nut, ist sie
    damit fertig. Ist er kleiner, danach die Kontur: in voller Tiefe an der einen Wand entlang,
    um das Ende, an der anderen zurück (im Gleichlauf), höchstens ae je Runde, bis an die Wände.
    ValueError mit einem Satz, wenn der Fräser nicht hineinpasst."""
    from . import nut_bahn as nb

    radius = float(w.form.radius)
    breit_text = einheiten.text(nut.breite, einheiten.LAENGE)
    if 2 * radius > nut.breite + 2 * NUT_LUFT + bh_gleich():
        fraeser = einheiten.text(2 * radius, einheiten.LAENGE)
        raise ValueError(tr("vp.fehler.mantel_breit", fraeser=fraeser, breite=breit_text))
    # Mit Aufmaß bleibt es an den Wänden stehen – dafür muss der Fräser schmaler sein als die Nut
    # weniger zweimal das Aufmaß (vorarbeiten auf 0,3, dann ein zweiter Gang auf 0).
    aufmass_wand = max(float(w.aufmass), 0.0)
    _passt_mit_aufmass(nut.breite, w)
    mitte = _kurve_versetzt(nut, 0.0)
    m = np.array(nut.mitte, dtype=float)
    schritte = np.hypot(np.diff(m[:, 0]), np.radians(np.diff(m[:, 1])) * nut.r_aussen)
    weg = np.concatenate([[0.0], np.cumsum(schritte)])
    laenge = float(weg[-1])
    z_ende = nut.radius + (0.0 if nut.durch else w.aufmass)
    ap = w.zustellung if w.zustellung > vb.GLEICH else 2 * radius
    ap = min(ap, nb.VOLLNUT_AP * 2 * radius)
    steil = laenge * math.tan(math.radians(max(w.eintauchwinkel, 0.1)))
    stufe = max(min(steil, ap / 2), nb.MIN_RAMPE)
    k = min(max(w.zeilenabstand, vb.GLEICH) / (2 * radius), 0.5)
    anteil = 2 * math.sqrt(k * (1 - k))
    a0, f0, _q = mitte[0]
    punkte = [
        vb.Punkt(True, a0, sicher, f0),
        vb.Punkt(True, a0, oben + w.sicherheit, f0),
        vb.Punkt(False, a0, oben, f0, True),  # bis ans Material, in der Luft
    ]

    def fahrt(z_von, z_bis, vorwaerts):
        """Einmal durch die Nut, die Höhe längs des Wegs von z_von nach z_bis."""
        reihe = range(1, len(mitte)) if vorwaerts else range(len(mitte) - 2, -1, -1)
        for i in reihe:
            anteil_weg = weg[i] / laenge if vorwaerts else 1.0 - weg[i] / laenge
            z = z_von + (z_bis - z_von) * anteil_weg
            punkte.append(vb.Punkt(False, mitte[i][0], z, mitte[i][1], anteil=anteil))

    z, vorn, fahrten = oben, True, 0  # vorn: der Fräser steht am Anfang der Mittellinie
    if steil >= ap - vb.GLEICH:
        while z > z_ende + vb.GLEICH:
            neu = max(z - ap, z_ende)
            fahrt(z, neu, vorn)  # die Rampe hinab
            fahrt(neu, neu, not vorn)  # eben zurück: nimmt den Keil
            z = neu
            fahrten += 2
    else:
        while z > z_ende + vb.GLEICH:
            neu = max(z - stufe, z_ende)
            fahrt(z, neu, vorn)
            z, vorn = neu, not vorn
            fahrten += 1
        fahrt(z_ende, z_ende, vorn)  # unten einmal eben hinüber
        vorn = not vorn
        fahrten += 1
    # Die Kontur: Runden um die Mittellinie bis an die Wände (mit Aufmaß davor).
    frei = max(nut.halb - radius - NUT_LUFT - aufmass_wand, 0.0)
    letzte_runde = None
    if frei > vb.GLEICH:
        anzahl = max(1, int(math.ceil(frei / max(w.zeilenabstand, vb.GLEICH) - 1e-9)))
        for nummer in range(1, anzahl + 1):
            d = frei * nummer / anzahl
            links, rechts = _kurve_versetzt(nut, d), _kurve_versetzt(nut, -d)
            # Im Gleichlauf (M3): die Wand rechts der Fahrt. Von außen gesehen (a nach rechts)
            # zeigt +φ nach unten – links der Mittellinie vorwärts liegt die Wand dann rechts.
            hin, her = (links, rechts) if w.gleichlauf else (rechts, links)
            # Steht der Fräser am Ende der Mittellinie, beginnt die Runde dort.
            runde = hin + list(reversed(her)) if vorn else list(reversed(her)) + hin
            runde.append(runde[0])
            for a, f, q in runde:
                punkte.append(vb.Punkt(False, a, z_ende, f, q=q))
            fahrten += 1
            letzte_runde = runde
        # Leerfahrten: der letzte Umlauf noch einmal, ohne Zustellung.
        for _ in range(max(int(w.leerfahrten), 0)):
            for a, f, q in letzte_runde[1:]:
                punkte.append(vb.Punkt(False, a, z_ende, f, q=q))
            fahrten += 1
        ende = mitte[0] if vorn else mitte[-1]  # zurück in die Mitte, dann hinaus
        punkte.append(vb.Punkt(False, ende[0], z_ende, ende[1]))
    else:
        # Der Fräser so breit wie die Nut: die Leerfahrten durch die ganze Nut, hin und her.
        for _ in range(max(int(w.leerfahrten), 0)):
            fahrt(z_ende, z_ende, vorn)
            vorn = not vorn
            fahrten += 1
    letzter = punkte[-1]
    punkte.append(vb.Punkt(True, letzter.a, sicher, letzter.phi))
    lagen = max(1, int(math.ceil((oben - z_ende) / ap - 1e-9)))
    return punkte, lagen, fahrten


def _mantelnut_punkte(nut, w, oben, sicher):
    """([vierachs_bahn.Punkt], Lagen, Fahrten) – die Nut auf dem Mantel: Die Rundachse dreht,
    der Fräser fährt längs der Nut rundum. Erst in der Mitte in voller Breite eine Zickzack-Rampe
    hinab wie die Vollnut im Quader (nut_bahn._vollnut: je Fahrt höchstens ap / 2, der Vorschub
    so viel kleiner, dass der Span so dick ist wie beim Einsatz mit ae), unten einmal hinüber;
    ist die Nut breiter, dann Zeilen zu beiden Seiten in voller Tiefe, höchstens ae auseinander,
    bis an die Wände. An den Enden bleibt die Stirn – am Grund am breitesten – vor den Wänden
    durch die Achse. ValueError mit einem Satz, wenn der Fräser nicht hineinpasst."""
    from . import nut_bahn as nb

    radius = float(w.form.radius)
    breite = nut.a_bis - nut.a_von
    breit_text = einheiten.text(breite, einheiten.LAENGE)
    if 2 * radius > breite + 2 * NUT_LUFT + bh_gleich():
        fraeser = einheiten.text(2 * radius, einheiten.LAENGE)
        raise ValueError(tr("vp.fehler.mantel_breit", fraeser=fraeser, breite=breit_text))
    _passt_mit_aufmass(breite, w)
    aufmass = max(float(w.aufmass), 0.0)  # bleibt am Grund und an den Wänden (VR-06)
    halb = math.degrees(math.asin(min(1.0, (radius + NUT_LUFT + aufmass) / nut.radius)))
    f_von, f_bis = nut.phi_von + halb, nut.phi_bis - halb
    if f_bis < f_von:
        raise ValueError(tr("vp.fehler.mantel_kurz", breite=breit_text))
    a_mitte = (nut.a_von + nut.a_bis) / 2
    frei = max(breite / 2 - radius - NUT_LUFT - aufmass, 0.0)
    zeilen = []
    if frei > vb.GLEICH:
        anzahl = max(1, int(math.ceil(frei / max(w.zeilenabstand, vb.GLEICH) - 1e-9)))
        for k in range(1, anzahl + 1):
            zeilen.extend((a_mitte + frei * k / anzahl, a_mitte - frei * k / anzahl))
    z_ende = nut.radius + w.aufmass
    ap = w.zustellung if w.zustellung > vb.GLEICH else 2 * radius
    ap = min(ap, nb.VOLLNUT_AP * 2 * radius)
    laenge = nut.radius * math.radians(max(f_bis - f_von, 0.0))
    steil = laenge * math.tan(math.radians(max(w.eintauchwinkel, 0.1)))
    stufe = max(min(steil, ap / 2), nb.MIN_RAMPE)
    k = min(max(w.zeilenabstand, vb.GLEICH) / (2 * radius), 0.5)
    anteil = 2 * math.sqrt(k * (1 - k))
    punkte = [
        vb.Punkt(True, a_mitte, sicher, f_von),
        vb.Punkt(True, a_mitte, oben + w.sicherheit, f_von),
        vb.Punkt(False, a_mitte, oben, f_von, True),  # bis ans Material, in der Luft
    ]
    z, dort, fahrten = oben, f_von, 0
    if steil >= ap - vb.GLEICH:
        # Lang genug, um am Eintauchwinkel in einer Fahrt eine ganze Zustellung tief zu kommen:
        # je Lage die Rampe hin und eben zurück (die ebene Fahrt nimmt den Keil) – ohne Umkehr
        # beim Hinabfahren, so viele Fahrten wie im Zickzack (wie nut_bahn._vollnut, P-29;
        # P-2026-10-18-57, Manuel: „das auch wirklich alle zickzack fahrten weg sind“).
        while z > z_ende + vb.GLEICH:
            z = max(z - ap, z_ende)
            for _ in range(2):  # die Rampe hinab, dann eben zurück
                dort = f_bis if dort == f_von else f_von
                punkte.append(vb.Punkt(False, a_mitte, z, dort, anteil=anteil))
                fahrten += 1
    else:
        while z > z_ende + vb.GLEICH:
            z = max(z - stufe, z_ende)
            dort = f_bis if dort == f_von else f_von
            punkte.append(vb.Punkt(False, a_mitte, z, dort, anteil=anteil))
            fahrten += 1
        dort = f_bis if dort == f_von else f_von
        punkte.append(vb.Punkt(False, a_mitte, z_ende, dort, anteil=anteil))
        fahrten += 1

    # Die Zeilen an den Wänden im Gleichlauf (P-2026-10-02-23): Liegt das Material längs vorn
    # (+), muss die Rundachse für M3 mit fallendem φ fahren, hinten mit steigendem – je Paar
    # zuerst die Zeile, die dort beginnt, wo der Fräser steht; zurück die andere.
    def steigt(seite):
        return sp.ist_gleichlauf((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, seite)) == bool(
            w.gleichlauf
        )

    for paar in range(0, len(zeilen), 2):
        reihe = [(a, 1.0 if a > a_mitte else -1.0) for a in zeilen[paar : paar + 2]]
        reihe.sort(key=lambda zeile: steigt(zeile[1]) != (dort == f_von))
        for a, seite in reihe:
            anfang, ende = (f_von, f_bis) if steigt(seite) else (f_bis, f_von)
            if dort != anfang:  # am Ende der Nut quer hinüber (in ihr)
                punkte.append(vb.Punkt(False, punkte[-1].a, z_ende, anfang))
            punkte.append(vb.Punkt(False, a, z_ende, anfang))
            punkte.append(vb.Punkt(False, a, z_ende, ende))
            dort = ende
            fahrten += 1
    punkte.append(vb.Punkt(True, punkte[-1].a, sicher, dort))
    lagen = max(1, int(math.ceil((oben - z_ende) / ap - 1e-9)))
    return punkte, lagen, fahrten


def _mantel_ueber(w, nut, radius):
    """So hoch steht über der Nut noch Material: die Stange – oder nach dem Schruppen der Rest
    über ihr und so weit daneben, wie der Fräser reicht."""
    if w.rest is None:
        return float(w.stange_radius)
    rest_a, rest_phi, rest_r = w.rest
    laengs = (rest_a >= nut.a_von - radius) & (rest_a <= nut.a_bis + radius)
    mitte = math.radians((nut.phi_von + nut.phi_bis) / 2)
    weit = math.radians((nut.phi_bis - nut.phi_von) / 2) + radius / nut.radius
    quer = np.abs(np.angle(np.exp(1j * (rest_phi - mitte)))) <= weit
    if not laengs.any() or not quer.any():
        return float(w.stange_radius)
    return min(float(w.stange_radius), float(np.max(rest_r[np.ix_(laengs, quer)])))


def bh_gleich():
    """So genau muss der Fräser zur Breite der Nut passen (mm) – wie der Bohrer zur Bohrung."""
    from . import bohren as bh

    return bh.GLEICH_D


def boden_der_bohrung(laengs, radial, ebene, bohrung, bohrer=None, durch=False):
    """(Ebene, Part.Face): der Grund der Bohrung als Kreisscheibe im Job – für den Vergleich auf
    der Stange (restmaterial.boden_radien). Mit `bohrer` ((Durchmesser, Spitzenwinkel), radial
    gebohrt) ist der Grund einer Sackbohrung die Spitze des Bohrers: (Ebene, Kegelgrund); eine
    durchgehende (`durch`) behält die Scheibe in der Mitte."""
    import FreeCAD
    import Part

    if bohrer is not None and not durch:
        from . import bohren as bh

        lang = bh.spitze(*bohrer)
        x, y = bohrung.mitte
        return ebene, Kegelgrund(x, -y, bohrung.z_unten - lang, bohrung.radius, lang)
    l_, u_, v_ = vh.rahmen(laengs, radial)
    phi = math.radians(ebene.phi)
    n = u_ * math.cos(phi) + v_ * math.sin(phi)
    quer = np.cross(l_, n)
    x, y = bohrung.mitte
    mitte = l_ * x + quer * (-y) + n * bohrung.z_unten
    kreis = Part.makeCircle(
        bohrung.radius, FreeCAD.Vector(*(float(c) for c in mitte)), FreeCAD.Vector(*n)
    )
    return ebene, Part.Face(Part.Wire(kreis))


def _passt_mit_aufmass(breite, w):
    """ValueError with a sentence when the cutter fits between walls `breite` apart, but not with
    the allowance left on both of them – the same one as for the Kurvennut."""
    aufmass = max(float(w.aufmass), 0.0)
    durchmesser = 2 * float(w.form.radius)
    if aufmass <= vb.GLEICH or durchmesser > breite + bh_gleich():
        return  # nothing to leave, or too wide anyway: that has its own sentence
    if durchmesser > breite - 2 * aufmass + bh_gleich():
        raise ValueError(
            tr(
                "vp.fehler.kurve_aufmass",
                aufmass=einheiten.text(aufmass, einheiten.LAENGE),
                hoechstens=einheiten.text(breite - 2 * aufmass, einheiten.LAENGE),
            )
        )


def _bohrung_punkte(bohrung, ebene, w, oben, sicher, durch=False):
    """([vierachs_bahn.Punkt], bohrung_bahn.Bohrbahn) – die Bohrung mit der Bahn „Bohrung
    fräsen“ (Helix, Ringe, die Wand rundum), zurück in den Rahmen der Stange wie die Nut. Das
    Aufmaß (Planwerte.aufmass) bleibt an der Wand und auf dem Grund stehen – `durch`: die Seite
    einer durchgehenden, die hat in der Mitte keinen."""
    from . import bohrung_bahn as bb

    radius = float(w.form.radius)
    _passt_mit_aufmass(2 * bohrung.radius, w)
    werte = bb.Bohrwerte(
        fraeser_radius=radius,
        zustellung=w.zustellung,
        zeilenabstand=min(w.zeilenabstand, NUT_AE_ANTEIL * 2.0 * radius),
        aufmass=0.0,
        oben=oben,
        sicher=sicher,
        eintauchwinkel=w.eintauchwinkel,
        sicherheit=w.sicherheit,
        gleichlauf=w.gleichlauf,
        helix_min=0.0,
    )
    bahn = bb.planen(werte, [_bohrung_eingeengt(bohrung, radius, w.aufmass, durch)])
    return _zurueck(bahn.punkte, ebene), bahn


def _bohrung_eingeengt(bohrung, radius, aufmass=0.0, durch=False):
    """Die Bohrung um NUT_LUFT enger, wo sie breiter ist als der Fräser – wie bei der Nut –, und
    um das Aufmaß enger und (nicht `durch`) flacher."""
    import dataclasses

    aufmass = max(float(aufmass), 0.0)
    enger = min(NUT_LUFT + aufmass, max(bohrung.radius - radius, 0.0))
    grund = bohrung.z_unten + (0.0 if durch else aufmass)
    return dataclasses.replace(bohrung, radius=bohrung.radius - enger, z_unten=grund)


def bohrer_passt(paare, bohrer):
    """Bohrt der Bohrer `bohrer` ((Durchmesser, Spitzenwinkel)) alle Querbohrungen `paare`
    ([(Ebene, Bohrung)], bohrungen()) – mit seinem Durchmesser, eine Sackbohrung mit seiner
    Spitze unten? So prüft auch gebohrt_punkte(); False ohne Bohrung."""
    from . import bohren as bh

    if not paare or not bohrer:
        return False
    durchmesser, winkel = bohrer
    seiten = {}
    for ebene, _b in paare:
        seiten[ebene.name] = seiten.get(ebene.name, 0) + 1
    for ebene, b in paare:
        if abs(2 * b.radius - durchmesser) > bh.GLEICH_D:
            return False
        if seiten[ebene.name] < 2 and (b.spitze <= 0 or abs(b.spitze - winkel) > bh.GLEICH_WINKEL):
            return False
    return True


def gebohrt_punkte(bohrung, ebene, w, oben, sicher, durch):
    """([vierachs_bahn.Punkt], Hübe, tiefste Spitze) – die Bohrung radial mit dem Bohrer
    `w.bohrer` gebohrt, im Rahmen ihrer Ebene wie „Bohren“ (bohren.planen): über der Bohrung auf
    die Ebene R knapp über dem Material, im Vorschub hinab – tiefer als 3 × D in Hüben von 1 × D,
    je Hub zurück auf R und im Eilgang bis knapp über den Grund davor –, zuletzt auf die sichere
    Höhe. Die Spitze geht um ihre Länge unter den Grund der Wand: bis dort hat die Bohrung den
    vollen Durchmesser. `durch`: die Seite einer durchgehenden (bis zur Mitte; bohrungen()) –
    sonst eine Sackbohrung, die unten die Spitze des Bohrers haben muss. ValueError mit einem
    Satz, wenn der Bohrer nicht passt."""
    from . import bahn as bn
    from . import bohren as bh

    durchmesser, winkel = w.bohrer
    soll = einheiten.text(2 * bohrung.radius, einheiten.LAENGE)
    if abs(2 * bohrung.radius - durchmesser) > bh.GLEICH_D:
        bohrer = einheiten.text(durchmesser, einheiten.LAENGE)
        raise ValueError(tr("bh.fehler.durchmesser", bohrer=bohrer, durchmesser=soll))
    if not durch and bohrung.spitze <= 0:
        raise ValueError(tr("vp.fehler.sack", durchmesser=soll))
    if not durch and abs(bohrung.spitze - winkel) > bh.GLEICH_WINKEL:
        raise ValueError(
            tr(
                "bh.fehler.spitze",
                durchmesser=soll,
                spitze=f"{bohrung.spitze:.0f}",
                winkel=f"{winkel:.0f}",
            )
        )
    unten = bohrung.z_unten - bh.spitze(durchmesser, winkel)
    r_ebene = min(oben + w.sicherheit, sicher)
    hub = bh.hub_fuer(oben - unten, durchmesser)
    x, y = bohrung.mitte
    punkte = [bn.Punkt(True, x, y, sicher), bn.Punkt(True, x, y, r_ebene)]
    tiefe = r_ebene
    huebe = 0
    while tiefe > unten + 1e-9:
        if hub > 0 and tiefe < r_ebene - 1e-9:
            punkte.append(bn.Punkt(True, x, y, min(r_ebene, tiefe + bh.ABSTAND_HUB)))
        ziel = max(unten, tiefe - hub) if hub > 0 else unten
        punkte.append(bn.Punkt(False, x, y, ziel, True))
        huebe += 1
        tiefe = ziel
        if hub > 0 and tiefe > unten + 1e-9:
            punkte.append(bn.Punkt(True, x, y, r_ebene))
    punkte.append(bn.Punkt(True, x, y, sicher))
    return _zurueck(punkte, ebene), huebe, unten


def _zurueck(punkte_lokal, ebene):
    """[vierachs_bahn.Punkt] – Punkte im Rahmen der Ebene (bahn.Punkt) zurück: a = x, die Höhe
    = z, q = −y, die Rundachse fest auf der Ebene; Bögen in Sehnen."""
    punkte = []
    vorher = None
    for p in punkte_lokal:
        if vorher is not None and p.bogen is not None and not p.eilgang:
            for x, y, z in _sehnen(vorher, p):
                punkte.append(vb.Punkt(False, x, z, ebene.phi, p.eintauchen, -y, p.anteil))
        else:
            punkte.append(vb.Punkt(p.eilgang, p.x, p.z, ebene.phi, p.eintauchen, -p.y, p.anteil))
        vorher = p
    return punkte


def _rahmen(laengs, radial, ebene):
    """FreeCAD.Matrix: vom Job in den Rahmen der Ebene – x längs, z ihre Normale (zum
    Werkzeug), y = z × x; der Ursprung auf der Achse. Dort ist a = x, die Höhe = z, q = −y."""
    import FreeCAD

    l_, u_, v_ = vh.rahmen(laengs, radial)
    phi = math.radians(ebene.phi)
    n = u_ * math.cos(phi) + v_ * math.sin(phi)
    y = np.cross(n, l_)
    zeilen = [float(c) for zeile in (l_, y, n) for c in (*zeile, 0.0)]
    return FreeCAD.Matrix(*zeilen, 0.0, 0.0, 0.0, 1.0)


def _flaeche_im_teil(form_teil, laengs, radial, ebene):
    """(Part.Face, FreeCAD.Matrix back from the frame of the face, _rahmen) – None without a shape
    or for a face that is none of the part's (a bore's)."""
    nummer = ebene.name[4:] if ebene.name.startswith("Face") else ""
    if form_teil is None or not nummer.isdigit() or int(nummer) > len(form_teil.Faces):
        return None
    return form_teil.Faces[int(nummer) - 1], _rahmen(laengs, radial, ebene).inverse()


def _sehnen(von, nach):
    """[(x, y, z)] – der Bogen von `von` nach `nach` (bahn.Punkt mit `bogen`) in Sehnen, die
    höchstens SEHNE vom Bogen abweichen; der letzte Punkt ist `nach`."""
    from . import bahn as bn

    mx, my, uhr = nach.bogen
    r = math.hypot(von.x - mx, von.y - my)
    winkel = bn.winkel(von, nach)
    schritt = 2.0 * math.acos(max(-1.0, 1.0 - SEHNE / r)) if r > SEHNE else math.pi / 8
    n = max(2, int(math.ceil(winkel / max(schritt, 1e-3))))
    a0 = math.atan2(von.y - my, von.x - mx)
    ergebnis = []
    for i in range(1, n + 1):
        t = i / n
        a = a0 - t * winkel if uhr else a0 + t * winkel
        ergebnis.append((mx + r * math.cos(a), my + r * math.sin(a), von.z + (nach.z - von.z) * t))
    return ergebnis


def _als_nut(liste, radius):
    """Die Nuten aus `liste`, die die Bahn „Nut“ mit dem Fräser `radius` fräst: in voller Breite
    oder in Bögen – eine zu schmale auch (sie sagt es); eine zu breite (eine Abflachung
    zwischen zwei Wänden) fährt Zeilen."""
    from . import nut_bahn as nb

    return [n for n in liste if nb.verfahren(n, radius, offen_breit=False) != "zu_breit"]


DIESELBE_NUT = 0.2  # mm – so genau liegen Mittellinie und Enden derselben Nut aufeinander


def _schon_als_nut(mantelnut, flaechen, nuten_, radius):
    """Is this Kurvennut the same slot as one of the flat ones (`flaechen` with `nuten_`) that the
    „Nut“ path mills anyway? A keyway picked by floor and walls came out as both and was milled
    twice (VR-03)."""
    if not isinstance(mantelnut, Kurvennut) or not nuten_:
        return False
    m = np.array(mantelnut.mitte, dtype=float)
    for ebene in flaechen:
        for nut in _als_nut(nuten_.get(ebene.name, []), radius):
            if nut.bogen is not None or nut.offen:
                continue
            quer = mantelnut.r_aussen * np.sin(np.radians(m[:, 1] - ebene.phi))
            vorn = np.cos(np.radians(m[:, 1] - ebene.phi)) > 0
            enden = sorted((nut.a[0], nut.b[0]))
            if (
                vorn.all()
                and np.all(np.abs(quer + nut.a[1]) < DIESELBE_NUT)
                and np.all(np.abs(quer + nut.b[1]) < DIESELBE_NUT)
                and abs(float(m[:, 0].min()) - enden[0]) < DIESELBE_NUT
                and abs(float(m[:, 0].max()) - enden[1]) < DIESELBE_NUT
            ):
                return True
    return False


def _eingeengt(nut, radius, aufmass=0.0):
    """Die Nut um NUT_LUFT kürzer an jedem geschlossenen Ende und, wo sie breiter ist als der
    Fräser `radius`, um so viel schmaler: Läge der Fräser genau an, sähe ihn der Abtrag auf der
    Stange (Raster 0,5 mm × 1°), wo ein Punkt genau auf dem Ende liegt, 4 mm in der Wand. Das
    Aufmaß bleibt am Grund und an den Wänden stehen: so viel flacher und schmaler (VR-06)."""
    import dataclasses

    aufmass = max(float(aufmass), 0.0)
    nut = dataclasses.replace(nut, z_unten=nut.z_unten + aufmass, radius=nut.radius - aufmass)
    ux, uy = nut.b[0] - nut.a[0], nut.b[1] - nut.a[1]
    laenge = math.hypot(ux, uy)
    if laenge <= 2 * NUT_LUFT:
        return nut
    ux, uy = ux / laenge * NUT_LUFT, uy / laenge * NUT_LUFT
    a = nut.a if nut.offen_a else (nut.a[0] + ux, nut.a[1] + uy)
    b = nut.b if nut.offen_b else (nut.b[0] - ux, nut.b[1] - uy)
    enger = min(NUT_LUFT, max(nut.radius - radius, 0.0))
    return dataclasses.replace(nut, a=a, b=b, radius=nut.radius - enger)


def _nut_punkte(liste, ebene, w, oben, sicher):
    """([vierachs_bahn.Punkt], nut_bahn.Nutbahn) – die Nuten `liste` mit der Bahn „Nut“
    (nut_bahn.planen: in voller Breite mit der Helix am Ende – ohne Platz dafür die
    Zickzack-Rampe –, sonst in Bögen, zuletzt die Wand rundum), zurück in den Rahmen der Stange: a = x, die Höhe = z, q = −y, die Rundachse fest
    auf der Ebene; Bögen in Sehnen."""
    from . import nut_bahn as nb

    radius = float(w.form.radius)
    werte = nb.Nutwerte(
        fraeser_radius=radius,
        zustellung=w.zustellung,
        zeilenabstand=min(w.zeilenabstand, NUT_AE_ANTEIL * 2.0 * radius),
        oben=oben,
        sicher=sicher,
        eintauchwinkel=w.eintauchwinkel,
        sicherheit=w.sicherheit,
        gleichlauf=w.gleichlauf,
    )
    for nut in liste:
        _passt_mit_aufmass(2 * nut.radius, w)
    bahn = nb.planen(werte, [_eingeengt(n, radius, w.aufmass) for n in liste])
    return _zurueck(bahn.punkte, ebene), bahn


def _reihe(winkel):
    """The sort key for an angle (deg): after saving and loading the job the same faces come out
    a few 1e-14 degrees apart, and two at the same angle swapped places (VR-14)."""
    return round(winkel, 6)


def planen(
    netz,
    laengs,
    radial,
    werte,
    flaechen,
    schritt_a=vh.SCHRITT_A,
    nuten_=None,
    bohrungen_=(),
    mantelnuten_=(),
    form_teil=None,
):
    """Die Bahn „Plan indexiert“ (Planbahn) über die Flächen `flaechen` ([Ebene], ebenen())
    mit den Werten `werte`; `netz` ist das Teil ohne diese Flächen (netz_ohne()), `laengs` und
    `radial` wie in vierachs_huelle; `nuten_` ({Name: [nut_bahn.Nut]}, nuten()): diese Flächen
    als Nut; `bohrungen_` ([(Ebene, Bohrung)], bohrungen()): Querbohrungen; `mantelnuten_`
    ([Mantelnut], mantelnuten()): Nuten auf dem Mantel; `form_teil` (Part.Shape im Job): das Teil
    für die Stiche (Planwerte.weg) – ohne fahren alle Flächen Zeilen. ValueError mit einem Satz,
    wenn es nicht geht."""
    w = vb.mit_netz_hoehe(werte, netz, laengs, radial)  # mit Reitstock: über dem Schutz
    form = w.form
    radius = form.radius
    if w.bohrer is not None:
        flaechen = []  # ein Bohrer fräst keine Fläche
        mantelnuten_ = ()
        if not bohrungen_:
            raise ValueError(tr("vp.fehler.keine_bohrung"))
        r_eben = radius
    else:
        r_eben = ebener_radius(form)
        if r_eben <= 0:
            raise ValueError(tr("vp.fehler.form"))
        if w.zustellung <= 0 or w.zeilenabstand <= 0:
            raise ValueError(tr("vp.fehler.werte"))
        if w.zeilenabstand > 2 * r_eben:
            raise ValueError(tr("vp.fehler.zeilenabstand"))
    if not flaechen and not bohrungen_ and not mantelnuten_:
        raise ValueError(tr("vp.fehler.keine_ebene"))
    teil_vorne, teil_hinten = _enden(
        netz, laengs, radial, list(flaechen) + [e for e, _b in bohrungen_] + list(mantelnuten_)
    )
    ueberlauf = vb.ueberlauf_vorschlag(radius) if w.ueberlauf is None else w.ueberlauf
    a_anfang = w.a_stange_vorne + radius + w.sicherheit
    a_ende = vb._ende(teil_hinten, ueberlauf, radius, w)
    if a_ende >= teil_vorne + radius:
        raise ValueError(vb._kein_platz(radius, w))
    hinten_frei = max(0.0, a_ende - radius - teil_hinten)
    # Die Hüllfläche: der um die Vernetzung größere Fräser, das Ergebnis um sie und den Rand
    # gehoben – so bleibt er überall aus dem Teil; die Fläche selbst liegt nicht im Netz.
    zugabe = netz.toleranz + vb.RAND
    geformt = form.mit_aufmass(netz.toleranz)
    sicher = vb.sicher_radius(w)
    wand_bezug = (netz, laengs, radial, geformt, a_ende)
    andere_netze = _andere_gewaehlte(form_teil, flaechen, netz.toleranz)
    # So weit um das Feld führt _Stand das Material: wie der Fräser mit dem Sicherheitsabstand
    # reicht.
    weit_e = radius + w.sicherheit + 1.0
    # Wie tief ein Eilgang hinab darf (B-038): Der Fräser um den Sicherheitsabstand größer, rundum
    # wie von einer Kugel abgerollt, gegen das Teil mit dem Schutz vor dem Reitstock – so hält
    # jeder Eilgang den Sicherheitsabstand auch seitlich zu Wand und Hindernis, nicht nur über dem
    # Material (neben der Schulter tauchte er 0,37 mm von der Wand im Eilgang ein). Dieselbe
    # Prüfung wie bei den Rundum-Bahnen (vierachs_bahn.eilgang_tiefst).
    teil_tiefst, teil_oben = vb.eilgang_tiefst(netz, laengs, radial, form, w.sicherheit)

    zu_breit = []  # names of the faces the cutter could not take down (_steht_noch)
    ecken_rest = 0.0  # so weit steht in einer Ecke an der Wand noch Material (_an_der_wand)
    ungeprueft = []  # (von, bis) der Punkte, die vb.eilgaenge_sichern auslässt
    gesichert_material = 0  # so viele Eilgänge kamen dem Material zu nah (je Fahrt geprüft)
    punkte = [vb.Punkt(True, a_anfang, sicher, 0.0)]
    lagen_gesamt = zeilen_gesamt = flaechen_gefraest = nuten_gefraest = bohrungen_gefraest = 0
    r_min = math.inf
    gebohrt = set()  # Namen: eine durchgehende zählt einmal, auch von beiden Seiten gefräst
    seiten = {}
    for ebene, _b in bohrungen_:
        seiten[ebene.name] = seiten.get(ebene.name, 0) + 1
    huebe = seiten_gebohrt = 0
    for ebene, bohrung in sorted(bohrungen_, key=lambda eb: _reihe(eb[0].phi)):
        oben = _material_ueber(w, ebene, radius)
        durch = seiten[ebene.name] > 1
        grund = bohrung.z_unten + (0.0 if w.bohrer is not None or durch else w.aufmass)
        if oben <= grund + vb.GLEICH:
            continue  # steht nichts mehr drüber
        if w.bohrer is not None:
            # von beiden Seiten: eine durchgehende – jede Seite bis über die Mitte
            stueck, hub_zahl, z_min = gebohrt_punkte(bohrung, ebene, w, oben, sicher, durch)
            huebe += hub_zahl
            seiten_gebohrt += 1
        else:
            stueck, bohrbahn = _bohrung_punkte(bohrung, ebene, w, oben, sicher, durch)
            lagen_gesamt += bohrbahn.lagen
            zeilen_gesamt += max(1, int(math.ceil(bohrbahn.umlaeufe)))
            z_min = bohrbahn.z_min
        # In der Bohrung fährt der Eilgang zurück ins eigene Loch (Hübe, die zweite Seite einer
        # durchgehenden) – dort misst die allgemeine Prüfung die Wand der Bohrung, nicht Luft. Die
        # Anfahrt über die Bohrung (der erste Punkt) prüft sie: Bis 0.379 lag sie mit Reitstock
        # an der Stange Ø 40 im Schutz vor der Stirn (r 22 statt über 22,5 + Abstand).
        ungeprueft.append((len(punkte) + 1, len(punkte) + len(stueck) + 1))
        punkte.extend(stueck)
        letzter = punkte[-1]
        punkte.append(vb.Punkt(True, letzter.a, sicher, ebene.phi, q=letzter.q))
        if ebene.name not in gebohrt:
            flaechen_gefraest += 1
            bohrungen_gefraest += 1
        gebohrt.add(ebene.name)
        r_min = min(r_min, z_min)
    mantel_gefraest = 0
    mantelnuten_ = [n for n in mantelnuten_ if not _schon_als_nut(n, flaechen, nuten_, radius)]
    for nut in sorted(mantelnuten_, key=lambda n: _reihe(n.phi_von)):
        oben = _mantel_ueber(w, nut, radius)
        if oben <= nut.radius + w.aufmass + vb.GLEICH:
            continue  # steht nichts mehr drüber
        if isinstance(nut, Kurvennut):
            stueck, lagen, fahrten = _kurvennut_punkte(nut, w, min(oben, nut.r_aussen), sicher)
        else:
            stueck, lagen, fahrten = _mantelnut_punkte(nut, w, oben, sicher)
        punkte.extend(stueck)
        flaechen_gefraest += 1
        mantel_gefraest += 1
        lagen_gesamt += lagen
        zeilen_gesamt += fahrten
        r_min = min(r_min, nut.radius + (0.0 if getattr(nut, "durch", False) else w.aufmass))
    for ebene in sorted(flaechen, key=lambda e: _reihe(e.phi)):
        if w.stirnseite and form_teil is not None and abs(ebene.steigung) < GERADE:
            from . import vierachs_stirnkombi as vsk

            stirnen = vsk.stirnseiten(form_teil, laengs, radial, ebene)
            kombi = (
                vsk.punkte(form_teil, laengs, radial, ebene, stirnen[0], w, sicher, netz.toleranz)
                if stirnen
                else None
            )
            if kombi is not None:
                erster = kombi.punkte[0]
                beginn = len(punkte)
                _eilgang(punkte, erster.a, sicher, ebene.phi, erster.q)
                punkte.extend(kombi.punkte[1:])
                stueck, mehr = _im_stand_sichern(punkte[beginn:], punkte[beginn - 1], w, ebene)
                punkte[beginn:] = stueck
                gesichert_material += mehr
                flaechen_gefraest += 2  # die Ebene und die Stirnseite
                lagen_gesamt += kombi.lagen
                zeilen_gesamt += kombi.zuege
                r_min = min(r_min, kombi.r_min)
                continue
        # Das Aufmaß steht senkrecht auf der Fläche – längs der Werkzeugachse etwas mehr; auf
        # einer schrägen Fläche trägt die Stirn bergauf am Rand, die Spitze bleibt so viel höher.
        aufmass = w.aufmass * math.sqrt(1.0 + ebene.steigung**2) + _anheben(form, ebene.steigung)
        ziel = min(float(ebene.hoehe(ebene.a_von)), float(ebene.hoehe(ebene.a_bis))) + aufmass
        echte_flaeche = _flaeche_im_teil(form_teil, laengs, radial, ebene)
        oben = _material_ueber(w, ebene, radius)
        if oben <= ziel + vb.GLEICH:
            continue  # steht nichts mehr drüber
        als_nut = _als_nut(nuten_.get(ebene.name, []) if nuten_ else [], radius)
        if als_nut:
            stueck, nut = _nut_punkte(als_nut, ebene, w, oben, sicher)
            stueck, mehr = _im_stand_sichern(stueck, punkte[-1], w, ebene)
            gesichert_material += mehr
            punkte.extend(stueck)
            letzter = punkte[-1]
            punkte.append(vb.Punkt(True, letzter.a, sicher, ebene.phi, q=letzter.q))
            flaechen_gefraest += 1
            nuten_gefraest += nut.nuten
            lagen_gesamt += nut.lagen
            zeilen_gesamt += nut.boegen + nut.vollnut
            r_min = min(r_min, nut.z_min)
            continue
        if w.weg != WEG_ZEILEN and form_teil is not None and abs(ebene.steigung) < GERADE:
            stiche = _stiche_punkte(
                form_teil, laengs, radial, ebene, w, aufmass, sicher, a_ende, netz.toleranz
            )
            if stiche is not None:
                stueck, raeumbahn = stiche
                stand_e = _Stand(
                    w, ebene, a_ende - weit_e, ebene.q_von - weit_e, ebene.q_bis + weit_e
                )
                stueck, mehr = _im_stand_sichern(stueck, punkte[-1], w, ebene, stand_e)
                gesichert_material += mehr
                ab = len(punkte)
                punkte.extend(stueck)
                letzter = punkte[-1]
                punkte.append(vb.Punkt(True, letzter.a, sicher, ebene.phi, q=letzter.q))
                mehr, rest = _an_der_wand(
                    punkte, ab, w, ebene, wand_bezug, ziel, sicher, teil_tiefst, stand_e,
                    echte_flaeche, andere_netze(ebene),
                )  # fmt: skip
                gesichert_material += mehr
                if _steht_noch(stand_e, ebene, echte_flaeche, aufmass, a_ende):
                    zu_breit.append(ebene.name)
                else:
                    ecken_rest = max(ecken_rest, rest)
                flaechen_gefraest += 1
                lagen_gesamt += raeumbahn.lagen
                zeilen_gesamt += raeumbahn.ringe
                r_min = min(r_min, raeumbahn.z_min)
                continue
        # The other chosen faces are walls for this one: without them the rows ran on into the slope
        # beside a flat (2.5 mm deep) and a small cutter into the pin whose top was chosen too.
        netze = (netz, *andere_netze(ebene))
        q_zeilen = _zeilen_quer(ebene, r_eben + zugabe + LUFT, w.zeilenabstand)
        a_von = max(a_ende, ebene.a_von - radius - UEBERLAUF_LAENGS)
        a_bis = min(a_anfang, ebene.a_bis + radius + UEBERLAUF_LAENGS)
        vorn_offen = ebene.a_bis >= teil_vorne - vb.GLEICH
        if vorn_offen:
            # Die Fläche reicht vorn bis ans Ende des Teils: Die Zeilen reichen bis vor die
            # Stange, so beginnen sie dort in der Luft – senkrecht mit vollem ap hinein statt
            # über die Rampe im Material (Manuel, 2026-10-12, an der Nase; die Fahrt kehrt um,
            # wenn sie dort endet).
            a_bis = a_anfang
        vorn_zeilen = None  # je Zeile: von vorn offen, obwohl die Fläche vor dem Teil endet
        a_bis_flaeche = a_bis
        if not vorn_offen and abs(ebene.steigung) <= GERADE and a_bis < a_anfang - vb.GLEICH:
            # Ragt vor der Fläche etwas weiter vor – an der Nase die Flosse neben ihr –, sind
            # die Zeilen offen, vor denen bis vor die Stange nichts höher steht als die Fläche:
            # Sie beginnen dort in der Luft (Manuel, 2026-10-12, mit Bild: „einfach von außen
            # einfahren“ statt der Zickzack-Pakete hinten).
            anzahl_v = max(2, int(math.ceil((a_anfang - a_bis) / schritt_a - 1e-9)) + 1)
            schritt_v = (a_anfang - a_bis) / (anzahl_v - 1)
            roh_v = _hoechste(
                netze, laengs, radial, geformt, math.radians(ebene.phi), a_bis, schritt_v,
                anzahl_v, q_zeilen,
            )  # fmt: skip
            vorn_zeilen = np.all(roh_v + zugabe <= ebene.tiefe + aufmass + FLAECHE_GLEICH, axis=1)
            if vorn_zeilen.any():
                a_bis = a_anfang
            else:
                vorn_zeilen = None
        if a_bis <= a_von + vb.GLEICH:
            continue
        anzahl = max(2, int(math.ceil((a_bis - a_von) / schritt_a - 1e-9)) + 1)
        a_stellen = np.linspace(a_von, a_bis, anzahl)
        schritt = float(a_stellen[1] - a_stellen[0])
        rad = math.radians(ebene.phi)
        # Die Fläche je Stelle längs – bei einer schrägen steigt sie (ziel ist ihr tiefster Punkt).
        ziel_a = ebene.hoehe(a_stellen) + aufmass
        # Wo die Stirn über das Ende der Fläche ragt, nur, wenn dort nichts höher steht als
        # die Fläche selbst – nicht über den Zylinder neben der Wand, den eine Lage auf seinem
        # Radius gerade noch streifen dürfte.
        ragt = (a_stellen < ebene.a_von + radius + vb.GLEICH) | (
            a_stellen > ebene.a_bis - radius - vb.GLEICH
        )

        bezug = (netze, laengs, radial, geformt, rad, a_von, schritt, anzahl, radius, ragt, ziel_a)
        grob = _zeilen_rechnen(bezug, q_zeilen)
        oben_grob = _oben_je_zeile(w, ebene, q_zeilen, a_stellen, radius)
        # Die Lagen von dem aus, was wirklich über den Zeilen steht (nach dem Schruppen der
        # Rest unter der Stirn, _oben_je_zeile) – nicht vom Höchsten im ganzen Sektor: Das sind
        # die Flanken des Zylinders neben der Fläche, und von dort aus lagen die Lagen in der
        # Luft (Manuel, 2026-10-03: „keine ‚Was ist schon bearbeitet‘-Prüfung vorgeschaltet …
        # arbeitet hier in der Luft“; P-2026-10-03-17).
        steht = oben_grob[np.isfinite(oben_grob)]
        if steht.size:
            oben = min(oben, max(float(steht.max()), ziel))
        if oben <= ziel + vb.GLEICH:
            continue  # steht nichts mehr drüber
        anzahl_lagen = max(1, int(math.ceil((oben - ziel) / w.zustellung - 1e-9)))
        lagen = list(oben - (oben - ziel) * np.arange(1, anzahl_lagen + 1) / anzahl_lagen)
        # Schräg zur Stange: zuletzt eine Schlichtlage auf der Fläche mit dem Zeilenabstand, bei
        # dem höchstens GRAT_SCHRAEG stehen bleibt – wenn der Zeilenabstand mehr ließe.
        fein = grat_zeilenabstand(ebene, r_eben)
        q_fein = None
        if fein is not None and fein < w.zeilenabstand - vb.GLEICH and w.aufmass <= vb.GLEICH:
            q_fein = _zeilen_quer(ebene, r_eben + zugabe + LUFT, fein)
            lagen.append(None)  # die Schlichtlage
        flaechen_gefraest += 1
        vorige = oben
        # Was je Zeile und Stelle nach den Lagen davor noch steht – die Helix der Einfahrt nur, wo
        # nichts über `vorige` steht (am Drehteil fuhr ihr Eilgang sonst neben der Zeile, wo die
        # Stange noch rund stand, ins Material).
        stand = np.array(oben_grob, dtype=float)
        # Das Material über der Fläche, Fahrt für Fahrt (_Stand) – für die Eilgänge hinab.
        zeilen_ab = len(punkte)
        stand_e = _Stand(w, ebene, a_von - weit_e, ebene.q_von - weit_e, ebene.q_bis + weit_e)
        for lage in lagen:
            schlichtlage = lage is None
            if schlichtlage:  # auf der Fläche, mit dem feinen Zeilenabstand
                lage = ziel
                q_zeilen = q_fein
                roh, roh_zw, zw_von, frei = _zeilen_rechnen(bezug, q_zeilen)
                noetig = np.ones(anzahl, dtype=bool)
            else:
                lage = float(lage)
                roh, roh_zw, zw_von, frei = grob
                # Wo die Fläche über der Lage davor liegt, ist schon alles weg.
                noetig = ziel_a < vorige - vb.GLEICH
            hoehe = roh + zugabe
            lage_a = np.maximum(lage, ziel_a)  # schräg: die Lage, nie unter der Fläche
            # Wo der Fräser in der Lage stehen darf: nichts höher als sie (mit Aufmaß und
            # Toleranz) – oder nichts höher als die Fläche selbst. Am Rand der Fläche liegt die
            # Oberkante der Nachbarfläche genau auf ihrer Höhe; mit der Toleranz galt sie als höher,
            # und der letzten Lage fehlte dort ein Stück jeder Zeile – am Drehteil blieb vorn
            # Rohteil stehen, durch das der Eilgang danach fuhr (B-026).
            steht = (hoehe <= lage_a[None, :] + vb.GLEICH) | (
                roh <= ziel_a[None, :] + FLAECHE_GLEICH
            )
            # Zeilen, deren ebene Stirn in dieser Lage noch die Stange trifft.
            w_lage = math.sqrt(max(w.stange_radius**2 - lage * lage, 0.0))
            zeilen_da = np.abs(q_zeilen) - r_eben < w_lage - vb.GLEICH
            drin = steht & frei & zeilen_da[:, None] & noetig[None, :]
            # Wo der Fräser in dieser Lage stehen darf, ohne ins Teil zu fahren, und darüber
            # nichts mehr steht (nach dem Schruppen): dort taucht er in der Luft ein.
            luft = steht & frei & zeilen_da[:, None]
            if not schlichtlage:
                luft &= ~(oben_grob > lage_a[None, :] + vb.GLEICH)
            if not schlichtlage:  # nur, wo über der Lage noch Material steht
                drin &= oben_grob > lage_a[None, :] + vb.GLEICH
            if vorn_zeilen is not None:  # die anderen Zeilen enden, wo die Fläche endet
                sperre = (~vorn_zeilen)[:, None] & (a_stellen > a_bis_flaeche + vb.GLEICH)[None, :]
                drin &= ~sperre
                luft &= ~sperre
            if not drin.any():
                vorige = lage
                continue
            mit_luecke = np.zeros((len(q_zeilen), anzahl + 2), dtype=bool)
            mit_luecke[:, 1:-1] = drin
            auf_flaeche_zw = roh_zw <= ziel_a[None, :] + FLAECHE_GLEICH
            erlaubt_zw = ((roh_zw + zugabe <= lage_a[None, :] + vb.GLEICH) | auf_flaeche_zw) & (
                ~ragt[None, :] | auf_flaeche_zw
            )
            zwischen = np.ones((max(len(q_zeilen) - 1, 0), anzahl), dtype=bool)
            for k, m in enumerate(zw_von):
                zwischen[m] &= erlaubt_zw[k]
            if w.nur_gleichlauf:
                # Jede Zeile von vorne zum Futter (fallendes a, beginnt vor der Stange in der
                # Luft); die Zeilen quer in der Folge, in der das Material dafür auf der Seite
                # des Gleichlaufs liegt – im Rahmen der Fläche: a = x, q = −y, zum Fräser z.
                aufsteigend = sp.ist_gleichlauf(
                    (0.0, 0.0, -1.0), (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0)
                ) == bool(w.gleichlauf)
                fahrten = vb._einzeln(mit_luecke, False, absteigend=not aufsteigend)
            elif vorn_offen:
                # Die Fläche reicht vorn bis ans Teil: jede Zeile von vorn, aus der Luft vor der
                # Stange mit vollem ap, an der Fläche entlang – kein Hin und Her, dessen Fahrten
                # hinten im Material über die Rampe einfahren (Manuel, 2026-10-12: „da brauch ich
                # kein zickzack fahren … und meine planschneide kaputt machen“).
                fahrten = vb._einzeln(mit_luecke, False)
            elif vorn_zeilen is not None:
                # Die offenen Zeilen jede von vorn wie oben, die anderen hin und her.
                offene = mit_luecke & np.asarray(vorn_zeilen)[:, None]
                fahrten = vb._einzeln(offene, False) + vb._geteilt(
                    vb._fahrten(mit_luecke & ~offene), zwischen
                )
            else:
                fahrten = vb._geteilt(vb._fahrten(mit_luecke), zwischen)
            geraeumt = np.zeros((len(q_zeilen), anzahl), dtype=bool)  # in dieser Lage

            def hinein(
                fahrt,
                geraeumt=geraeumt,
                luft=luft,
                zwischen=zwischen,
                a_stellen=a_stellen,
                q_zeilen=q_zeilen,
                a_von=a_von,
                schritt=schritt,
                anzahl=anzahl,
                vorn_offen=vorn_offen,
                vorn_zeilen=vorn_zeilen,
            ):
                """(a, q, Zeile, offen) einer Fahrt – offen: hinab nur in der Luft."""
                a, q, m = _folge(fahrt, a_stellen, q_zeilen)
                offen = float(a[0]) - radius >= w.a_stange_vorne  # vor der Stange: nur Luft
                von_vorn = vorn_offen or (vorn_zeilen is not None and vorn_zeilen[int(m[0])])
                if von_vorn and not offen:
                    # Davor ist schon alles weg (nach dem Schruppen): eine Stelle früher in der
                    # Luft eintauchen, dann mit vollem ap ins Material – keine Rampe.
                    k1 = int(round((float(a[0]) - a_von) / schritt)) + 1
                    if k1 < anzahl and luft[int(m[0]), k1]:
                        a = np.concatenate([[a_stellen[k1]], a])
                        q = np.concatenate([[q[0]], q])
                        m = np.concatenate([[m[0]], m])
                        offen = True
                if not offen and float(a[-1]) - radius >= w.a_stange_vorne:
                    # Endet die Fahrt vor der Stange, beginnt sie dort: senkrecht in der Luft mit
                    # vollem ap hinein und an der Fläche entlang, nicht über die Rampe im Material
                    # (Manuel, 2026-10-12, an der Nase: „was kompletter blödsinn ist … einfach
                    # auf volle tiefe ap fahren und an der planfläche entlang fahren … da brauch
                    # ich kein zickzack fahren … und meine planschneide kaputt machen“).
                    return a[::-1], q[::-1], m[::-1], True
                if not offen:
                    # Daneben schon geräumt (eine Zeile weiter in dieser Lage): dort in der Luft
                    # hinab und quer hinein, mit vollem ap von der Seite statt über die Rampe –
                    # an der Nase die Zeilen dicht an der Flosse, die vorn nicht hinauskommen
                    # (Manuel, 2026-10-12, mit Bild: „einfach von außen einfahren“).
                    m0 = int(m[0])
                    k0 = int(round((float(a[0]) - a_von) / schritt))
                    for nachbar in (m0 - 1, m0 + 1):
                        if (
                            0 <= nachbar < len(q_zeilen)
                            and 0 <= k0 < anzahl
                            and geraeumt[nachbar, k0]
                            and zwischen[min(m0, nachbar), k0]
                        ):
                            a = np.concatenate([[a[0]], a])
                            q = np.concatenate([[q_zeilen[nachbar]], q])
                            m = np.concatenate([[-1], m])  # wie ein Schritt quer
                            return a, q, m, True
                return a, q, m, offen

            # Wer nirgends in der Luft hinein kann, wartet, bis daneben geräumt ist; erst wenn
            # keine mehr so hineinkommt, die übrigen über die Rampe.
            warten = list(fahrten)
            while warten:
                spaeter, folge = [], []
                for fahrt in warten:
                    weg = hinein(fahrt)
                    if not weg[3]:
                        spaeter.append(fahrt)
                        continue
                    folge.append(weg)
                    a, q, m, _offen = weg
                    auf = m >= 0
                    stellen_k = np.rint((a[auf] - a_von) / schritt).astype(np.int64)
                    geraeumt[m[auf].astype(np.int64), np.clip(stellen_k, 0, anzahl - 1)] = True
                if not folge:
                    folge = [hinein(spaeter[0])]
                    spaeter = spaeter[1:]
                    a, q, m, _offen = folge[0]
                    auf = m >= 0
                    stellen_k = np.rint((a[auf] - a_von) / schritt).astype(np.int64)
                    geraeumt[m[auf].astype(np.int64), np.clip(stellen_k, 0, anzahl - 1)] = True
                warten = spaeter
                # Wo der Fräser in dieser Lage stehen darf (nicht ins Teil) – für die Helix der
                # Einfahrt (_helix_platz).
                stehen = steht & frei & zeilen_da[:, None]
                feld = (
                    np.asarray(q_zeilen, dtype=float),
                    a_von,
                    schritt,
                    stehen,
                    zwischen,
                    None if schlichtlage else stand,
                    lage_a,
                )
                frei_ab = _frei_ab(teil_tiefst, stand_e, ebene.phi)
                for a, q, m, offen in folge:
                    beginn = len(punkte)
                    r = np.interp(a, a_stellen, lage_a)  # schräg: die Höhe folgt der Fläche
                    ueber = vorige if not schlichtlage else float(r[0]) + aufmass + vb.GLEICH
                    _einfahrt(
                        punkte, a, q, float(r[0]), ebene.phi, ueber, offen, w, sicher, r, feld,
                        frei_ab,
                    )  # fmt: skip
                    for i in _knicke(a, q, r):
                        punkte.append(
                            vb.Punkt(False, float(a[i]), float(r[i]), ebene.phi, q=float(q[i]))
                        )
                    punkte.append(vb.Punkt(True, float(a[-1]), sicher, ebene.phi, q=float(q[-1])))
                    # Die allgemeine Prüfung der Eilgänge gegen das Material, das vor dieser Fahrt
                    # steht (das Teil prüft sie am Ende für die ganze Bahn); danach ist weg, wo
                    # die Fahrt fräste.
                    stueck, mehr = _im_stand_sichern(
                        punkte[beginn:], punkte[beginn - 1], w, ebene, stand_e
                    )
                    punkte[beginn:] = stueck
                    gesichert_material += mehr
                    zeilen_gesamt += len(set(m[m >= 0].tolist()))
                    r_min = min(r_min, float(np.min(r)))
            lagen_gesamt += 1
            vorige = lage
            if not schlichtlage:
                stand = np.where(geraeumt, np.minimum(stand, lage_a[None, :]), stand)
        mehr, rest = _an_der_wand(
            punkte, zeilen_ab, w, ebene, wand_bezug, ziel, sicher, teil_tiefst, stand_e,
            echte_flaeche, andere_netze(ebene),
            w.nur_gleichlauf,
        )  # fmt: skip
        gesichert_material += mehr
        if _steht_noch(stand_e, ebene, echte_flaeche, aufmass, a_ende):
            zu_breit.append(ebene.name)
        else:
            ecken_rest = max(ecken_rest, rest)
    if flaechen_gefraest == 0:
        raise ValueError(tr("vp.fehler.nichts"))
    if zu_breit and all(p.eilgang for p in punkte):
        raise ValueError(tr("vp.fehler.passt_nicht"))
    letzter = punkte[-1]
    _eilgang(punkte, a_anfang, sicher, letzter.phi, 0.0)
    punkte, gesichert = vb.eilgaenge_sichern(punkte, teil_tiefst, ungeprueft, teil_oben)
    return Planbahn(
        punkte,
        flaechen_gefraest - len(zu_breit),
        lagen_gesamt,
        zeilen_gesamt,
        r_min if math.isfinite(r_min) else 0.0,
        hinten_frei,
        nuten_gefraest,
        bohrungen_gefraest,
        huebe,
        seiten_gebohrt,
        mantel_gefraest,
        gesichert + gesichert_material,
        ecken_rest,
        tuple(zu_breit),
    )


def _andere_gewaehlte(form_teil, flaechen, toleranz):
    """ebene → [vierachs_huelle.Netz]: the chosen faces that do not lie in the plane of `ebene`
    (none: []). The mesh the rows are checked against lacks every chosen face, but at an inner
    corner the neighbour is a wall of the finished part, chosen or not (_an_der_wand)."""
    from . import vierachs_flaechen as vf

    if form_teil is None or len(flaechen) < 2:
        return lambda ebene: []
    alle = vf.vernetze(form_teil, toleranz)

    def netze(ebene):
        andere = [
            e.name
            for e in flaechen
            if abs((e.phi - ebene.phi + 180.0) % 360.0 - 180.0) > GERADE
            or abs(e.tiefe - ebene.tiefe) > GERADE
            or abs(e.steigung - ebene.steigung) > GERADE
        ]
        ihre = np.isin(alle.flaeche, np.asarray(vf.nummern(andere), dtype=np.int64))
        if not ihre.any():
            return []
        return [vh.Netz(alle.netz.punkte, alle.netz.dreiecke[ihre], toleranz)]

    return netze


def _an_der_wand(
    punkte, ab, w, ebene, bezug, ziel, sicher, teil_tiefst, stand_e, flaeche, andere,
    nur_gleichlauf=False,
):  # fmt: skip
    """What the face still needs where it ends at a wall (VR-08): the rows (or strokes) run up to
    the wall one beside the other, so the round cutter leaves a wedge in both corners and a ridge
    between two rows. One pass along the wall over both edges of the face takes them away, level by
    level, as far as nothing of the part stands in the way – and closer to it than the rows end,
    whose places along the bar are a grid (no allowance: up to NUT_LUFT, like in a groove).

    `punkte` from `ab` on: the path over the face, down to `ziel`; `bezug`: (mesh, laengs, radial,
    form with the tolerance of the mesh, how far back the cutter may go in front of the chuck);
    `stand_e` (_Stand): the material that is left; `flaeche`: (Part.Face, the inverse of _rahmen)
    or None – then no pass: nothing says where the chosen faces beside this one are; `andere`:
    their meshes (_andere_gewaehlte); `nur_gleichlauf`: no pass, only the rest. Appends to
    `punkte`; returns (rapids changed by the check, how far the material still stands out of a
    corner (mm; 0: all clear))."""
    netz, laengs, radial, geformt, a_ende = bezug
    radius = float(w.form.radius)
    rad = math.radians(ebene.phi)
    unten = [
        (p.a, p.q)
        for p in punkte[ab:]
        if not p.eilgang and p.r <= ziel + vb.GLEICH and ebene.q_von <= p.q <= ebene.q_bis
    ]
    if not unten or abs(ebene.steigung) > GERADE or flaeche is None:
        return 0, 0.0
    gesichert, rest = 0, 0.0

    def frei_bei(a_von, anzahl, q_werte, schritt=vh.SCHRITT_A):
        """Where the cutter may stand on the face without touching the part: (places, offsets)."""
        frei = np.ones((anzahl, len(q_werte)), dtype=bool)
        for n in (netz, *andere):
            hoch = vh.je_versatz(n, laengs, radial, geformt, rad, a_von, schritt, anzahl, q_werte)
            frei &= hoch <= ziel + FLAECHE_GLEICH
        return frei

    hinten, vorne = min(a for a, _q in unten), max(a for a, _q in unten)
    for a, hinaus, a_wand in ((hinten, 1.0, ebene.a_von), (vorne, -1.0, ebene.a_bis)):
        if (a - a_wand) * hinaus < radius - vb.GLEICH:
            continue  # the cutter runs out over the end of the face: nothing is left there
        if hinaus > 0 and a_wand + radius < a_ende:
            continue  # the rows end in front of the chuck, not at the wall
        am_ende = [q for a_k, q in unten if abs(a_k - a) <= vb.GLEICH]
        if nur_gleichlauf:
            # Along the wall half of it would be conventional milling: say what is left instead.
            rest = max(rest, _ecken_rest(ebene, flaeche, a, a_wand, am_ende, radius))
            continue
        q_start = min(am_ende, key=lambda q: min(q - ebene.q_von, ebene.q_bis - q))
        if w.aufmass <= vb.GLEICH:
            # Closer to the wall, in steps of a hundredth, as far as the cutter may stand there.
            luft = min((a - a_wand) * hinaus - radius, vh.SCHRITT_A)  # the grid of the rows
            naeher = int(math.floor(luft / NUT_LUFT + 1e-6)) - 1
            if naeher > 0:
                stellen = frei_bei(
                    a if hinaus < 0 else a - naeher * NUT_LUFT, naeher + 1, am_ende, NUT_LUFT
                )
                stellen = stellen.all(axis=1)[:: 1 if hinaus < 0 else -1]
                a -= hinaus * NUT_LUFT * max(int(np.logical_and.accumulate(stellen).sum()) - 1, 0)
        # As far to both sides as the cutter may stand there.
        enden = []
        for rand in (ebene.q_von, ebene.q_bis):
            stellen = np.linspace(
                q_start, rand, max(2, int(math.ceil(abs(rand - q_start) / vh.SCHRITT_A)) + 1)
            )
            # The rows too: the outermost one lies between two of these places.
            dazu = [q for q in am_ende if min(q_start, rand) < q < max(q_start, rand)]
            stellen = np.unique(np.concatenate((stellen, dazu)))
            stellen = stellen if rand > q_start else stellen[::-1]
            frei = np.logical_and.accumulate(frei_bei(a, 1, stellen)[0])
            enden.append(float(stellen[max(int(frei.sum()) - 1, 0)]))
        rest = max(rest, _ecken_rest(ebene, flaeche, a, a_wand, enden, radius))
        # What this pass would take away – nothing: no pass.
        probe = [vb.Punkt(False, a, ziel, ebene.phi, q=q) for q in (q_start, *enden)]
        davor = stand_e.h.copy()
        stand_e.abtragen(probe, 1)
        weg = davor > stand_e.h + REST_WAND
        stand_e.h = davor
        if not weg.any():
            continue
        oben = float(davor[weg].max())
        # Down beside the wall, where a rapid may go down to the level (the rows are clear there),
        # and in the feed to the wall.
        frei_ab = _frei_ab(teil_tiefst, stand_e, ebene.phi)
        weiter = a + hinaus * np.arange(0.0, 2.0 * radius + w.sicherheit, vh.SCHRITT_A)
        weiter = weiter[weiter >= min(a, hinten)]  # nearer to the chuck than the rows: never
        frei = frei_bei(float(weiter.min()), len(weiter), [q_start])[:, 0]
        darf = np.logical_and.accumulate(frei if hinaus > 0 else frei[::-1])
        tief = frei_ab(weiter, np.full(len(weiter), q_start))
        gut = np.flatnonzero(darf & (tief <= ziel + w.sicherheit + vb.EILGANG_GENAU))
        a_hinab = float(weiter[gut[0]]) if len(gut) else a
        anzahl = max(1, int(math.ceil((oben - ziel) / w.zustellung - 1e-9)))
        beginn = len(punkte)
        _eilgang(punkte, a_hinab, sicher, ebene.phi, q_start)
        erste = oben - (oben - ziel) / anzahl
        _abwaerts(
            punkte, a_hinab, q_start, ebene.phi, min(sicher, erste + w.sicherheit), sicher, frei_ab
        )
        punkte.append(vb.Punkt(False, a_hinab, erste, ebene.phi, True, q_start))
        # Level by level from one side to the other, only as far out as material still stands above
        # the level (a round bar is narrower there), and down to the next one in the outermost row
        # of that side: it is clear, so the cutter never plunges into the wedge.
        reihen = [q for q in am_ende if enden[0] <= q <= enden[1]]
        reihen = (min(reihen), max(reihen))
        seite = 0 if q_start == reihen[0] else 1
        for lage in oben - (oben - ziel) * np.arange(1, anzahl + 1) / anzahl:
            aussen = enden
            if lage > ziel + vb.GLEICH:
                q_da = stand_e.q[(weg & (davor > lage + vb.GLEICH)).any(axis=0)]
                aussen = (
                    min(reihen[0], max(enden[0], float(q_da.min()))),
                    max(reihen[1], min(enden[1], float(q_da.max()))),
                )
            hier = punkte[-1]
            for r_hier, q in (
                (hier.r, reihen[seite]),
                (float(lage), reihen[seite]),
                (float(lage), aussen[seite]),
                (float(lage), aussen[1 - seite]),
            ):
                hinab = r_hier < hier.r and q == punkte[-1].q and a == punkte[-1].a
                neu = vb.Punkt(False, a, r_hier, ebene.phi, hinab, q)
                if (neu.a, neu.r, neu.q) != (punkte[-1].a, punkte[-1].r, punkte[-1].q):
                    punkte.append(neu)
            seite = 1 - seite
        punkte.append(vb.Punkt(True, a, sicher, ebene.phi, q=punkte[-1].q))
        stueck, mehr = _im_stand_sichern(punkte[beginn:], punkte[beginn - 1], w, ebene, stand_e)
        punkte[beginn:] = stueck
        gesichert += mehr
    return gesichert, rest


def _steht_noch(stand_e, ebene, flaeche, aufmass, a_ende):
    """Whether on more than half of the face the material still stands above it after its path
    (stand_e, _Stand) – the cutter is too wide to get down there. Behind `a_ende` the chuck is in
    the way, which is said elsewhere (hinten_frei). `flaeche`: _flaeche_im_teil(); None: False."""
    import FreeCAD

    if flaeche is None:
        return False
    form, zurueck = flaeche
    a_von = max(ebene.a_von, a_ende)
    if ebene.a_bis - a_von <= 2 * STAND_RASTER:
        return False
    mitten = (np.arange(FLAECHE_PROBEN) + 0.5) / FLAECHE_PROBEN
    da = darueber = 0
    for a in (a_von + (ebene.a_bis - a_von) * mitten).tolist():
        hoehe = float(ebene.hoehe(a))
        i = int(np.argmin(np.abs(stand_e.a - a)))
        for q in (ebene.q_von + (ebene.q_bis - ebene.q_von) * mitten).tolist():
            if not form.isInside(zurueck.multVec(FreeCAD.Vector(a, -q, hoehe)), 0.01, True):
                continue
            j = int(np.argmin(np.abs(stand_e.q - q)))
            grenze = float(ebene.hoehe(float(stand_e.a[i]))) + aufmass + REST_WAND
            da += 1
            darueber += bool(stand_e.h[i, j] > grenze + abs(ebene.steigung) * STAND_RASTER)
    return 2 * darueber > da


def _ecken_rest(ebene, flaeche, a, a_wand, q_werte, radius):
    """How far the material stands out of the corners of the face at the wall `a_wand` (mm), when
    the round cutter stood at `a` at the offsets `q_werte`; 0 where the face has no such corner
    (rounded like the cutter)."""
    import FreeCAD

    form, zurueck = flaeche
    nach_innen = math.copysign(ECKE_INNEN, a - a_wand)
    rest = 0.0
    for rand, q in ((ebene.q_von, min(q_werte)), (ebene.q_bis, max(q_werte))):
        innen = rand + math.copysign(ECKE_INNEN, q - rand)
        ort = FreeCAD.Vector(a_wand + nach_innen, -innen, ebene.tiefe)
        if form.isInside(zurueck.multVec(ort), 1e-3, True):
            # From the line it stands on: an even gap to the wall (allowance, grid) is no corner.
            rest = max(rest, math.hypot(radius, rand - q) - radius)
    return rest if rest > REST_WAND else 0.0


def _stand_im_rahmen(w, ebene, xs, ys):
    """(len(xs), len(ys)): so hoch steht das Material im Rahmen der Fläche (x = a, y = −q, z zum
    Fräser) – die Stange, oder nach dem Schruppen der Rest (w.rest): je Stelle längs der Rand der
    Strahlen (r · cos δ, −r · sin δ), dazwischen geradlinig, nie über der Stange; −inf neben ihr."""
    radius = float(w.stange_radius)
    ys = np.asarray(ys, dtype=float)
    stange = np.where(np.abs(ys) < radius, np.sqrt(np.maximum(radius**2 - ys * ys, 0.0)), -np.inf)
    hoehen = np.repeat(stange[None, :], len(xs), axis=0)
    if w.rest is None:
        return hoehen
    rest_a, rest_phi, rest_r = w.rest
    delta = np.angle(np.exp(1j * (rest_phi - math.radians(ebene.phi))))
    vorn = np.abs(delta) < math.pi / 2
    schritt = float(rest_a[1] - rest_a[0]) if len(rest_a) > 1 else 1.0
    zeilen = np.clip(
        np.rint((np.asarray(xs, dtype=float) - rest_a[0]) / schritt).astype(np.int64),
        0,
        len(rest_a) - 1,
    )
    for k, i in enumerate(zeilen.tolist()):
        r = rest_r[i, vorn]
        y_rand, z_rand = -r * np.sin(delta[vorn]), r * np.cos(delta[vorn])
        folge = np.argsort(y_rand)
        z = np.interp(ys, y_rand[folge], z_rand[folge], left=-np.inf, right=-np.inf)
        hoehen[k] = np.minimum(hoehen[k], z)
    return hoehen


def _stiche_punkte(form_teil, laengs, radial, ebene, w, aufmass, sicher, a_ende, toleranz):
    """([vierachs_bahn.Punkt], raeumen_bahn.Raeumbahn) – die Fläche `ebene` mit Stichen von der
    offenen Seite (Planwerte.weg): das 3-Achs-Räumen (Variante „stiche“) im Rahmen der Fläche
    (_rahmen), zurück mit _zurueck. Das Feld wie das der Zeilen, als Wände dazugelegt: quer an den
    Rändern der Fläche, hinten und – endet die Fläche vor der Stange – vorne, wo die Mitte der
    Zeilen endet. In einem Feld ohne offene Seite fährt das Räumen in einer Rampe im Kreis hinab
    (wie die Zeilen über die Rampe). None, wenn es dort nicht geht oder eine andere Variante wählt
    – dann fährt die Fläche Zeilen."""
    import FreeCAD
    import Part

    from . import hoehenfeld as hf
    from . import materialstand as mst
    from . import raeumen as ra
    from . import raeumen_bahn as rb
    from . import restmaterial as rm

    radius = float(w.form.radius)
    stange = float(w.stange_radius)
    lokal = form_teil.copy()
    lokal.transformShape(_rahmen(laengs, radial, ebene))
    ebenen_lokal = hf.ebenen_oben(lokal, [ebene.name])
    if not ebenen_lokal:
        return None
    y_von, y_bis = -ebene.q_bis, -ebene.q_von
    x_hinten = max(a_ende, ebene.a_von - radius - UEBERLAUF_LAENGS) - radius - aufmass
    # Vorne offen, wo die Zeilen vor der Stange enden; sonst eine Wand, wo ihre Mitte endet.
    x_wand = ebene.a_bis + radius + UEBERLAUF_LAENGS + radius + aufmass
    x_vorne = min(float(w.a_stange_vorne), x_wand)
    if x_vorne <= x_hinten + vb.GLEICH:
        return None
    weit, rand = 4 * stange + 200.0, stange + 100.0
    unten, hoch = -stange - 50.0, 2 * stange + 100.0
    links = x_hinten - weit
    waende = [
        Part.makeBox(weit, 2 * rand, hoch, FreeCAD.Vector(links, -rand, unten)),
        Part.makeBox(2 * weit, rand, hoch, FreeCAD.Vector(links, y_bis, unten)),
        Part.makeBox(2 * weit, rand, hoch, FreeCAD.Vector(links, y_von - rand, unten)),
    ]
    if x_wand < float(w.a_stange_vorne):
        waende.append(Part.makeBox(weit, 2 * rand, hoch, FreeCAD.Vector(x_wand, -rand, unten)))
    mit = Part.makeCompound([lokal, *waende])
    quader = rm.Quader(
        x_hinten, x_vorne, max(-stange, y_von), min(stange, y_bis), -stange, stange, mst.SCHRITT
    )
    quader.h = _stand_im_rahmen(w, ebene, quader.x, quader.y)
    steht = quader.h[np.isfinite(quader.h)]
    if not steht.size:
        return None
    werte = rb.Raeumwerte(
        form=w.form,
        zustellung=w.zustellung,
        zeilenabstand=min(w.zeilenabstand, ebener_radius(w.form)),
        aufmass=aufmass,
        oben=float(steht.max()),
        sicher=sicher,
        rohteil=(x_hinten, x_vorne, max(-stange, y_von), min(stange, y_bis)),
        aufmass_boden=aufmass,
        gleichlauf=bool(w.gleichlauf) == (w.weg == WEG_STICHE_GLEICHLAUF),
        variante=rb.STICHE,
        sicherheit=w.sicherheit,
        eintauchwinkel=w.eintauchwinkel,
    )
    try:
        bahn = rb.planen(
            hf.netze_je_hoehe(mit, ebenen_lokal, toleranz),
            werte,
            ebenen_lokal,
            ra.konturen_des_teils(mit),
            rb.SCHRITT,
            mst.Materialstand(quader, quader.h.copy()),
        )
    except ValueError:
        return None
    if bahn.variante != rb.STICHE:
        return None  # etwa eine Tasche („inseln“, mit Eintauchen): dann lieber die Zeilen
    return _zurueck(bahn.punkte, ebene), bahn


def _hoechste(netze, *lage):
    """How high the cutter must stand so that it touches none of `netze`: (rows, places); `lage`:
    the other arguments of vierachs_huelle.je_versatz()."""
    hoch = vh.je_versatz(netze[0], *lage).T
    for netz in netze[1:]:
        hoch = np.maximum(hoch, vh.je_versatz(netz, *lage).T)
    return hoch


def _zeilen_rechnen(bezug, q_zeilen):
    """(Hüllfläche, Hüllfläche dazwischen, von welcher Zeile, frei) für diese Zeilen einer Fläche:
    die Hüllfläche je Zeile und Stelle (−inf, wo er nichts trifft), zwischen weit
    auseinanderliegenden Zeilen auch dazwischen – der Schritt quer am Ende einer Zeile prüfte
    sonst nur die beiden Zeilen (P-2026-10-02-30) –, und wo die Stirn über das Ende der Fläche
    ragen darf. `bezug`: (Netze, laengs, radial, Form, Winkel rad, a_von, Schritt, Anzahl,
    Radius, ragt, Fläche je Stelle) aus planen()."""
    netze, laengs, radial, geformt, rad, a_von, schritt, anzahl, radius, ragt, ziel_a = bezug
    roh = _hoechste(netze, laengs, radial, geformt, rad, a_von, schritt, anzahl, q_zeilen)
    zw_q, zw_von = vb._zwischen(q_zeilen, radius)
    if len(zw_q):
        roh_zw = _hoechste(netze, laengs, radial, geformt, rad, a_von, schritt, anzahl, zw_q)
    else:
        roh_zw = np.zeros((0, anzahl))
    frei = ~ragt[None, :] | (roh <= ziel_a[None, :] + FLAECHE_GLEICH)
    return roh, roh_zw, zw_von, frei


def _enden(netz, laengs, radial, flaechen):
    """(vorne, hinten) des Teils längs: aus dem Netz, und den Flächen, falls das Netz ohne sie
    leer ist."""
    l_, _u, _v = vh.rahmen(laengs, radial)
    vorne = max(e.a_bis for e in flaechen)
    hinten = min(e.a_von for e in flaechen)
    if len(netz.punkte):
        a_teil = netz.punkte @ l_
        vorne, hinten = max(vorne, float(a_teil.max())), min(hinten, float(a_teil.min()))
    return vorne, hinten


def _material_ueber(w, ebene, radius):
    """So hoch steht über der Fläche noch Material (die Höhe der Spitze dort): die Stange –
    oder nach dem Schruppen der Rest (w.rest) über der Fläche und so weit daneben, wie der
    Fräser reicht; nie mehr als die Stange."""
    if w.rest is None:
        return float(w.stange_radius)
    rest_a, rest_phi, rest_r = w.rest
    laengs = (rest_a >= ebene.a_von - radius) & (rest_a <= ebene.a_bis + radius)
    breit = max(abs(ebene.q_von), abs(ebene.q_bis)) + radius
    weit = math.atan2(breit, ebene.hoechste)
    abstand = np.angle(np.exp(1j * (rest_phi - math.radians(ebene.phi))))
    quer = np.abs(abstand) <= weit
    if not laengs.any() or not quer.any():
        return float(w.stange_radius)
    return min(float(w.stange_radius), float(np.max(rest_r[np.ix_(laengs, quer)])))


def _oben_je_zeile(w, ebene, q_zeilen, a_stellen, radius):
    """(Zeilen, Stellen): so hoch steht längs der Werkzeugachse noch Material unter der Stirn
    einer Zeile – die Stange, oder nach dem Schruppen der Rest (w.rest): je Punkt des Rests
    seine Höhe r · cos δ und sein Versatz r · sin δ zur Fläche hin; das Höchste, was die Stirn
    (Radius) an der Stelle der Zeile überdeckt. So fahren die Lagen nicht durch Luft, die das
    Schruppen schon geräumt hat (P-2026-10-03-09: an Manuels Teil 21 Lagen über einem Rest von
    0,3 mm)."""
    q_zeilen = np.asarray(q_zeilen, dtype=float)
    if w.rest is None:
        quer = np.maximum(np.abs(q_zeilen) - radius, 0.0)
        oben = np.sqrt(np.maximum(w.stange_radius**2 - quer * quer, 0.0))
        return np.repeat(oben[:, None], len(a_stellen), axis=1)
    rest_a, rest_phi, rest_r = w.rest
    delta = np.angle(np.exp(1j * (rest_phi - math.radians(ebene.phi))))
    vorn = np.abs(delta) < math.pi / 2
    hoch = rest_r[:, vorn] * np.cos(delta[vorn])[None, :]  # (Stellen des Rests, Strahlen)
    quer = rest_r[:, vorn] * np.sin(delta[vorn])[None, :]
    je_zeile = np.full((len(q_zeilen), len(rest_a)), -math.inf)
    for m, q in enumerate(q_zeilen):
        unter = np.abs(quer - q) <= radius
        je_zeile[m] = np.max(np.where(unter, hoch, -math.inf), axis=1)
    # Längs: was die Stirn um ihren Radius vor und hinter der Stelle überdeckt – genau die
    # Stellen des Rests in diesem Abstand, nicht eine Rasterzeile mehr: Eine Zeile mehr ist
    # neben einer Wand schon die Wand, und die Lage darüber fräste dort Luft.
    schritt = float(rest_a[1] - rest_a[0]) if len(rest_a) > 1 else radius
    a_stellen = np.asarray(a_stellen, dtype=float)
    i_von = np.ceil((a_stellen - radius - rest_a[0]) / schritt - 1e-6).astype(np.int64)
    i_bis = np.floor((a_stellen + radius - rest_a[0]) / schritt + 1e-6).astype(np.int64)
    oben = np.full((len(q_zeilen), len(a_stellen)), -math.inf)
    for k, (von, bis) in enumerate(zip(i_von.tolist(), i_bis.tolist(), strict=True)):
        von, bis = max(von, 0), min(bis, len(rest_a) - 1)
        if von <= bis:
            oben[:, k] = je_zeile[:, von : bis + 1].max(axis=1)
    return np.minimum(oben, w.stange_radius)


def _zeilen_quer(ebene, rand, abstand):
    """Die Versätze der Zeilen quer: von q_von + rand bis q_bis − rand gleich weit auseinander,
    höchstens `abstand`; eine in der Mitte, wenn die Fläche dafür zu schmal ist."""
    breite = ebene.q_bis - ebene.q_von
    if breite <= 2 * rand + vb.GLEICH:
        return np.array([(ebene.q_von + ebene.q_bis) / 2])
    anzahl = int(math.ceil((breite - 2 * rand) / abstand - 1e-9)) + 1
    return np.linspace(ebene.q_von + rand, ebene.q_bis - rand, anzahl)


def _folge(fahrt, a_stellen, q_zeilen):
    """Die Punkte einer Fahrt (vierachs_bahn._fahrten mit Zeile = Zeile quer, Winkelschritt =
    Stelle längs, mit der Lücke an beiden Enden): (a, q, Zeile) – Zeile −1 auf dem Schritt quer
    zur nächsten."""
    teile = []
    for art, m, js in fahrt:
        if art == "zeile":
            k = np.asarray(js) - 1
            teile.append((a_stellen[k], np.full(len(k), q_zeilen[m]), np.full(len(k), m)))
            continue
        k = int(js) - 1
        teile.append((a_stellen[[k]], np.array([q_zeilen[m + 1]]), np.array([-1])))
    return tuple(np.concatenate([t[i] for t in teile]) for i in range(3))


def _knicke(a, q, r=None):
    """Die Punkte, die bleiben: Anfang, Ende und wo die Fahrt die Richtung längs wechselt, quer
    rückt oder (`r`, auf einer schrägen Fläche) ihre Steigung ändert – dazwischen liegt sie
    gerade."""
    n = len(a)
    if n <= 2:
        return range(n)
    da = np.diff(a)
    dq = np.diff(q)
    bleibt = np.ones(n, dtype=bool)
    bleibt[1:-1] = (
        (da[:-1] * da[1:] <= 0) | (np.abs(dq[:-1]) > vb.GLEICH) | (np.abs(dq[1:]) > vb.GLEICH)
    )
    if r is not None:
        dr = np.diff(r)
        with np.errstate(invalid="ignore", divide="ignore"):
            steigung = np.where(np.abs(da) > vb.GLEICH, dr / np.where(da == 0, 1.0, da), 0.0)
        bleibt[1:-1] |= np.abs(np.diff(steigung)) > 1e-6
    return np.flatnonzero(bleibt)


def _eilgang(punkte, a, r, phi, q):
    """Im Eilgang nach (a, r, φ, q) – eine lange Drehung in Schritten von höchstens
    HOECHSTENS_GRAD, wie vierachs_bahn._eilgang."""
    vorher = punkte[-1]
    schritte = max(1, int(math.ceil(abs(phi - vorher.phi) / vb.HOECHSTENS_GRAD - 1e-9)))
    for m in range(1, schritte + 1):
        t = m / schritte
        punkt = vb.Punkt(
            True,
            vorher.a + t * (a - vorher.a),
            vorher.r + t * (r - vorher.r),
            vorher.phi + t * (phi - vorher.phi),
            q=vorher.q + t * (q - vorher.q),
        )
        if punkt != punkte[-1]:
            punkte.append(punkt)


# mm – so fein führt _Stand das Material über einer Fläche (wie die Zeilen längs, SCHRITT_A)
STAND_RASTER = vh.SCHRITT_A
# mm – so little higher than the face still counts as "not higher" (0.005, like freiwege): in a STEP
# file with rounded numbers the edge to the next face lies up to some 1e-3 above the face, and the
# next face counted as a wall – with a cutter wider than the face its last level was missing.
FLAECHE_GLEICH = 0.005
FLAECHE_PROBEN = 12  # so many places along and across ask whether a face is left standing
REST_WAND = 0.05  # mm – so wenig an der Wand lohnt keine Fahrt (_an_der_wand)
ECKE_INNEN = 0.05  # mm – so weit innen in der Ecke fragt _ecken_rest, ob die Fläche dort ist


class _Stand:
    """Das Material über einer Fläche, im Rahmen der Fläche (a längs, q quer, die Höhe zum
    Fräser), für die Eilgänge (B-038, Zweifler 2026-11-14): je Zelle des Rasters (STAND_RASTER)
    das Höchste, was darin steht – anfangs die Stange oder der Rest nach dem Schruppen
    (_stand_im_rahmen), nach jeder Fahrt gesenkt, wo der Fräser durch ist (abtragen). Das
    Raster der Zeilen (je Zeile, was unter der Stirn steht) sah nur die Zelle unter der Spitze:
    Neben einer Wand aus Rohteil – hinter dem Ende der Zeilen vor dem Futter, eine Schulter, wo
    die Welle dünner ist als die Stange – begann die Helix 0,12 bis 0,37 mm daneben, der Eilgang
    fuhr bis 9 mm unter ihre Oberkante. Zur sicheren Seite: Eine Zelle gilt als geräumt, wenn sie
    ganz in der ebenen Stirn lag; ihr Abstand ist der ihres nächsten Punkts; die letzte Zelle
    längs endet an der Stirn der Stange, davor steht nichts."""

    def __init__(self, w, ebene, a_hinten, q_von, q_bis):
        g = STAND_RASTER
        self.w, self.phi, self.g = w, float(ebene.phi), g
        self.radius = float(w.form.radius)
        self.abstand = max(w.sicherheit - vb.EILGANG_SPIEL, 0.0)
        a_vorn = float(w.a_stange_vorne)
        anzahl_a = max(2, int(math.ceil((a_vorn - a_hinten) / g - 1e-9)) + 1)
        self.a = a_vorn - g * np.arange(anzahl_a - 1, -1, -1, dtype=float)
        anzahl_q = max(2, int(math.ceil((q_bis - q_von) / g - 1e-9)) + 1)
        self.q = q_von + g * np.arange(anzahl_q, dtype=float)
        # je Zelle das Höchste: an ihrer Mitte und ihren Rändern quer (am Rand der Stange fällt
        # sie auf einer Zelle bis 2 mm)
        self.h = np.max(
            [_stand_im_rahmen(w, ebene, self.a, -(self.q + d)) for d in (-g / 2, 0.0, g / 2)],
            axis=0,
        )
        self.a_lo = self.a - g / 2
        self.a_hi = np.minimum(self.a + g / 2, a_vorn)
        # geräumt nur, was ganz in der ebenen Stirn lag (alle vier Ecken der Zelle: Das Stück ist
        # ein Langloch, konvex). Mit der Mitte der Zelle um eine halbe Diagonale enger tauchte die
        # Nase 0,5 mm weiter draußen ein: Hinter dem Ende der Zeilen blieb eine Zelle stehen, die
        # der Fräser ganz geräumt hatte.
        self.klar = float(ebener_radius(w.form))

    def _hier(self, phi):
        return abs((float(phi) - self.phi + 180.0) % 360.0 - 180.0) <= 1e-6

    def tiefst(self, pa, pq, pphi):
        """Je Stelle (a, q, φ): so tief darf die Spitze im Eilgang hinab – den Sicherheitsabstand
        über und neben allem, was dort steht (der Fräser als Zylinder, um ihn größer wie von einer
        Kugel abgerollt); −inf, wo nichts steht oder φ nicht die Fläche ist."""
        pa = np.atleast_1d(np.asarray(pa, dtype=float))
        pq = np.atleast_1d(np.asarray(pq, dtype=float))
        pphi = np.broadcast_to(np.asarray(pphi, dtype=float), pa.shape)
        g, s, rad = self.g, self.abstand, self.radius
        weit = rad + s
        rs = float(self.w.stange_radius)
        a_vorn = float(self.a_hi[-1])
        ergebnis = np.full(len(pa), -math.inf)
        stellen = zip(pa.tolist(), pq.tolist(), pphi.tolist(), strict=True)
        for k, (a_k, q_k, phi_k) in enumerate(stellen):
            if not self._hier(phi_k) or a_k - weit >= a_vorn:
                continue
            i0 = max(int(math.floor((a_k - weit - self.a[0]) / g)), 0)
            i1 = min(int(math.ceil((a_k + weit - self.a[0]) / g)) + 1, len(self.a))
            j0 = max(int(math.floor((q_k - weit - self.q[0]) / g)), 0)
            j1 = min(int(math.ceil((q_k + weit - self.q[0]) / g)) + 1, len(self.q))
            hoch = -math.inf
            if i1 > i0 and j1 > j0:
                da = np.maximum(self.a_lo[i0:i1] - a_k, a_k - self.a_hi[i0:i1])
                da = np.maximum(da, 0.0)[:, None]
                dq = np.maximum(np.abs(self.q[j0:j1] - q_k) - g / 2, 0.0)[None, :]
                d = np.hypot(da, dq)
                h = self.h[i0:i1, j0:j1]
                nah = (d < weit) & np.isfinite(h)
                if nah.any():
                    ueber = np.sqrt(np.maximum(s * s - np.maximum(d[nah] - rad, 0.0) ** 2, 0.0))
                    hoch = float(np.max(h[nah] + ueber))
            # Reicht der Kreis über das Raster hinaus (nicht vorgesehen), steht dort die Stange.
            if a_k - weit < self.a_lo[0]:
                hoch = max(hoch, rs + s)
            for rand_von, rand_bis in (
                (q_k - weit, self.q[0] - g / 2),
                (self.q[-1] + g / 2, q_k + weit),
            ):
                if rand_von < rand_bis:
                    nahe = min(max(0.0, rand_von), rand_bis)
                    if abs(nahe) < rs:
                        hoch = max(hoch, math.sqrt(rs * rs - nahe * nahe) + s)
            ergebnis[k] = hoch
        return ergebnis

    def abtragen(self, punkte, von):
        """Senkt das Material, wo der Fräser in `punkte[von:]` (im Vorschub, auf dieser Fläche)
        durch ist: je Stück die Zellen, die ganz in seiner ebenen Stirn lagen, auf die Höhe der
        Spitze dort (senkrecht: die tiefste)."""
        g, klar = self.g, self.klar
        if klar <= 0:
            return
        for k in range(max(von, 1), len(punkte)):
            p0, p1 = punkte[k - 1], punkte[k]
            if p1.eilgang or not (self._hier(p0.phi) and self._hier(p1.phi)):
                continue
            i0 = max(int(math.floor((min(p0.a, p1.a) - klar - self.a[0]) / g)), 0)
            i1 = min(int(math.ceil((max(p0.a, p1.a) + klar - self.a[0]) / g)) + 1, len(self.a))
            j0 = max(int(math.floor((min(p0.q, p1.q) - klar - self.q[0]) / g)), 0)
            j1 = min(int(math.ceil((max(p0.q, p1.q) + klar - self.q[0]) / g)) + 1, len(self.q))
            if i1 <= i0 or j1 <= j0:
                continue
            da, dq = p1.a - p0.a, p1.q - p0.q
            laenge2 = da * da + dq * dq
            drin, hoehe = True, -math.inf
            for ga in (self.a_lo[i0:i1, None], self.a_hi[i0:i1, None]):
                for gq in (self.q[None, j0:j1] - g / 2, self.q[None, j0:j1] + g / 2):
                    if laenge2 < 1e-12:  # senkrecht: die tiefste Höhe
                        t, h_ecke = 0.0, min(p0.r, p1.r)
                    else:  # schräg: je Ecke die Höhe der Spitze an der nächsten Stelle, die höchste
                        t = np.clip(((ga - p0.a) * da + (gq - p0.q) * dq) / laenge2, 0.0, 1.0)
                        h_ecke = p0.r + t * (p1.r - p0.r)
                    abst2 = (p0.a + t * da - ga) ** 2 + (p0.q + t * dq - gq) ** 2
                    drin = drin & (abst2 <= klar * klar + 1e-9)
                    hoehe = np.maximum(hoehe, h_ecke)
            feld = self.h[i0:i1, j0:j1]
            np.minimum(feld, np.where(drin, hoehe, math.inf), out=feld)


def _frei_ab(teil_tiefst, stand_e, phi):
    """frei_ab(a, q) für die Einfahrten auf der Fläche mit dem Winkel `phi`: so tief darf ein
    Eilgang an den Stellen (a, q) hinab – den Sicherheitsabstand zum Teil mit dem Schutz
    (`teil_tiefst`) und zu allem Material, das im Umkreis Fräserradius + Sicherheitsabstand
    noch steht (`stand_e`, _Stand: auch das Rohteil hinter dem Ende der Zeilen und neben der
    Fläche)."""

    def frei_ab(pa, pq):
        pa = np.atleast_1d(np.asarray(pa, dtype=float))
        pq = np.atleast_1d(np.asarray(pq, dtype=float))
        winkel = np.full(len(pa), float(phi))
        return np.maximum(
            np.asarray(teil_tiefst(pa, pq, phi), dtype=float), stand_e.tiefst(pa, pq, winkel)
        )

    return frei_ab


def _im_stand_sichern(stueck, davor, w, ebene, stand_e=None):
    """Die allgemeine Prüfung der Eilgänge (vierachs_bahn.eilgaenge_sichern) gegen das Material
    (B-038, Zweifler 2026-11-14: auch das Rohteil, nicht nur das Teil): Die Punkte `stueck` nach
    `davor` der Reihe nach – vor jedem Eilgang ist weg, was die Vorschübe davor gefräst haben
    (_Stand.abtragen), der Eilgang hält den Sicherheitsabstand zu dem, was dann steht. `stand_e`:
    das Material über der Fläche `ebene` (_Stand, je Fahrt der Zeilen weitergeführt); ohne aus der
    Stange oder dem Rest, so weit die Punkte reichen. Gibt (Punkte, so viele Eilgänge geändert)."""
    stueck = list(stueck)
    if stand_e is None:
        auf = [p for p in stueck if abs((p.phi - ebene.phi + 180.0) % 360.0 - 180.0) <= 1e-6]
        if not auf:
            return stueck, 0
        weit = float(w.form.radius) + w.sicherheit + 1.0
        stand_e = _Stand(
            w, ebene, min(p.a for p in auf) - weit, min(p.q for p in auf) - weit,
            max(p.q for p in auf) + weit,
        )  # fmt: skip
    neu, geaendert, abgetragen, i = [davor], 0, 1, 0
    while i < len(stueck):
        if not stueck[i].eilgang:
            neu.append(stueck[i])
            i += 1
            continue
        j = i
        while j < len(stueck) and stueck[j].eilgang:
            j += 1
        stand_e.abtragen(neu, abgetragen)  # was die Vorschübe davor gefräst haben
        gesichert, mehr = vb.eilgaenge_sichern([neu[-1], *stueck[i:j]], stand_e.tiefst)
        geaendert += mehr
        abgetragen = len(neu)  # der Rest im Vorschub, den die Prüfung eingefügt hat, zählt mit
        neu.extend(gesichert[1:])
        i = j
    stand_e.abtragen(neu, abgetragen)
    return neu[1:], geaendert


def _hinaus(a, q, lage, knapp, w, feld, frei_ab):
    """Wo die Fahrt (a, q) in der Luft eintaucht: an ihrem Anfang – oder, darf der Eilgang dort
    nicht bis `knapp` hinab (`frei_ab`: ein Rand des Fräsers dicht an Teil oder Stange), so viele
    Stellen weiter hinaus (weg von der Fahrt, längs ihrer Zeile), bis er es darf, höchstens
    Fräserradius + Sicherheitsabstand und nur, wo der Fräser in dieser Lage stehen darf (`feld`
    wie bei _im_feld). Von dort fährt die Fahrt in der Lage zurück an ihren Anfang. Gibt a."""
    a0, q0 = float(a[0]), float(q[0])
    if feld is None or len(a) < 2 or abs(float(a[1]) - a0) <= vb.GLEICH:
        return a0
    if float(frei_ab([a0], [q0])[0]) <= knapp + vb.EILGANG_GENAU:
        return a0
    q_zeilen, a_von, schritt, stehen, _zwischen, _stand, lage_a = feld
    zeile = np.flatnonzero(np.abs(np.asarray(q_zeilen) - q0) <= vb.GLEICH)
    if not len(zeile):
        return a0
    m = int(zeile[0])
    aus = 1 if a0 > float(a[1]) else -1
    k0 = int(round((a0 - a_von) / schritt))
    weit = int(math.ceil((_radius(w) + w.sicherheit) / schritt - 1e-9)) + 1
    stellen = []
    for j in range(1, weit + 1):
        k = k0 + aus * j
        if not 0 <= k < stehen.shape[1] or not stehen[m, k] or lage_a[k] > lage + vb.GLEICH:
            break
        stellen.append(k)
    if not stellen:
        return a0
    kandidaten = a_von + np.asarray(stellen, dtype=float) * schritt
    gut = np.flatnonzero(frei_ab(kandidaten, np.full(len(kandidaten), q0)) <= knapp + 1e-6)
    return float(kandidaten[gut[0]]) if len(gut) else a0


def _abwaerts(punkte, a0, q0, phi, knapp, sicher, frei_ab):
    """Im Eilgang über (a0, q0) hinab bis `knapp` – oder, wo ein Eilgang dort dem Teil oder dem
    Material näher käme als den Sicherheitsabstand (`frei_ab(a, q)`: so tief darf er), nur bis
    dorthin; den Rest fährt der nächste Punkt mit dem Eintauchvorschub (B-038: neben der Schulter
    tauchte er 0,37 mm von der Wand im Eilgang ein)."""
    bis = knapp
    if frei_ab is not None and knapp < sicher:
        bis = min(sicher, max(knapp, float(frei_ab([a0], [q0])[0])))
    if bis < sicher:
        punkte.append(vb.Punkt(True, a0, bis, phi, q=q0))


def _einfahrt(
    punkte, a, q, lage, phi, oben, offen, w, sicher, r_fahrt=None, feld=None, frei_ab=None
):
    """Über den Anfang der Fahrt, im Eilgang bis knapp über `oben` (höher steht dort nichts),
    hinein: senkrecht mit dem Eintauchvorschub, wo die Zeile vor der Stange beginnt (`offen`)
    oder für eine Rampe zu kurz ist – sonst über die Rampe mit dem Eintauchwinkel längs der
    ersten Zeile, hin und her, bis sie unten ist, und auf ihr zurück zum Anfang. `r_fahrt`: die
    Höhe je Punkt der Fahrt (schräge Fläche); ohne überall `lage`. `frei_ab(a, q)`: so tief darf
    ein Eilgang dort hinab (Sicherheitsabstand zu Teil, Schutz und Material) – die Helix beginnt,
    wo er bis knapp über `oben` darf; ohne geht es bis knapp über `oben`."""
    a0, q0 = float(a[0]), float(q[0])
    knapp = min(sicher, oben + w.sicherheit)
    wechsel = np.flatnonzero(np.abs(q - q0) > vb.GLEICH)  # wo die Fahrt quer rückt
    erste = int(wechsel[0]) - 1 if len(wechsel) else len(a) - 1  # das Ende der ersten Zeile
    laenge = abs(float(a[erste]) - a0)
    # Steht über dem Anfang kaum etwas (auf der schrägen Fläche liegt der Anfang der Fahrt bis auf
    # 0,02 mm unter der Lage davor), senkrecht hinein – eine Rampe dafür fuhr hin und her.
    if offen or laenge < vb.RAMPE_MINDESTENS or lage >= oben - FLACH_HINEIN:
        tief = knapp
        if offen and frei_ab is not None:
            # In der Luft: so weit hinaus, dass der Eilgang Abstand hält (B-038: vor der Stange
            # tauchte der Fräser mit dem Rand an ihrer Stirn ein), und ganz davor im Eilgang bis
            # den Sicherheitsabstand über die Lage – im Freien schnell, statt eine Zustellung
            # und mehr im Eintauchvorschub durch die Luft.
            a0 = _hinaus(a, q, lage, knapp, w, feld, frei_ab)
            if a0 - _radius(w) - w.sicherheit >= w.a_stange_vorne - vb.EILGANG_GENAU:
                tief = min(knapp, lage + w.sicherheit)
        _eilgang(punkte, a0, sicher, phi, q0)
        _abwaerts(punkte, a0, q0, phi, tief, sicher, frei_ab)
        punkte.append(vb.Punkt(False, a0, lage, phi, True, q0))
        return
    _eilgang(punkte, a0, sicher, phi, q0)
    eben = r_fahrt is None or float(np.ptp(r_fahrt)) < vb.GLEICH  # die Fahrt auf einer Höhe
    platz = (
        _helix_platz(a, q, w, feld, oben, lage, frei_ab, knapp)
        if feld is not None and eben
        else None
    )
    if platz is not None:
        # Eine Helix in der Ebene der Fläche (längs a, quer q – Plan indexiert hat die Querachse)
        # statt der Rampe hin und her längs der ersten Zeile (Manuel, 2026-10-16: „das auch
        # wirklich alle zickzack fahrten weg sind“): neben dem Anfang, im Feld der Zeilen.
        mitte, rh, hinab = platz
        _helix(punkte, mitte, rh, (a0, q0), sicher, knapp, oben, lage, phi, w, hinab, frei_ab)
        punkte.append(vb.Punkt(False, a0, lage, phi, q=q0))  # an den Anfang der Zeile
        return
    _abwaerts(punkte, a0, q0, phi, knapp, sicher, frei_ab)
    punkte.append(vb.Punkt(False, a0, oben, phi, True, q0))  # bis ans Material
    r = np.full(len(a), lage) if r_fahrt is None else np.asarray(r_fahrt, dtype=float)
    winkel = np.full(len(a), phi)
    for stelle_a, stelle_r, _phi in vb._rampe(a, r, winkel, 0, erste, oben, w):
        punkte.append(vb.Punkt(False, stelle_a, stelle_r, phi, q=q0))


FLACH_HINEIN = 0.1  # mm – so wenig über dem Anfang: senkrecht hinein, ohne Rampe und Helix

# Der Radius der Helix, als Anteil am Fräserradius: zuerst der große, wo der keinen Platz hat
# der kleine (unter dem Fräser bleibt so oder so kein Zapfen stehen).
HELIX_ANTEILE = (0.45, 0.25)
HELIX_PUNKTE = 24  # je Umlauf
HELIX_RICHTUNGEN = 16  # so viele Mitten auf einem Kreis um den Anfang der Fahrt
# Mitten weiter längs in der Fahrt (und quer daneben), in Radien der Helix – am Anfang in einer
# Ecke des Feldes passt kein Kreis durch ihn.
HELIX_WEITER = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
# So viele passende Kreise prüft _helix_platz höchstens auf einen Anfang, an dem der Eilgang bis
# knapp über das Material darf (je einer: ein Aufruf der Hüllfläche mit HELIX_PUNKTE Stellen).
HELIX_VERSUCHE = 6


def _radius(w):
    """Der Radius des Fräsers (mm)."""
    return float(w.form.radius)


def _helix_schritte(oben, lage, rh, w):
    """So viele Schritte (je 1/HELIX_PUNKTE Umlauf) braucht die Helix mit dem Radius `rh` am
    Eintauchwinkel von `oben` bis `lage`."""
    steil = math.tan(math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL))
    bogen = rh * 2 * math.pi / HELIX_PUNKTE
    return max(1, math.ceil((oben - lage) / (steil * bogen) - 1e-9))


def _helix_beginn(mitte, rh, anfang, hinab, w):
    """(a, q), wo die Helix um `mitte` mit `hinab` Schritten hinab beginnt – so, dass sie nach
    einem Umlauf unten am Punkt des Kreises endet, der `anfang` am nächsten ist (wie _helix)."""
    drehen = -1.0 if w.gleichlauf else 1.0
    zum_anfang = math.atan2(anfang[1] - mitte[1], anfang[0] - mitte[0])
    winkel = zum_anfang + drehen * -(hinab % HELIX_PUNKTE) * 2 * math.pi / HELIX_PUNKTE
    return mitte[0] + rh * math.cos(winkel), mitte[1] + rh * math.sin(winkel)


def _helix_anfangen(mitte, rh, anfang, oben, lage, w, frei_ab, knapp):
    """So viele Schritte hinab (None: die üblichen), dass die Helix dort beginnt, wo der Eilgang
    bis `knapp` hinab darf (`frei_ab`) – False, wo er das an keiner Stelle des Kreises darf. Mehr
    Schritte als nötig drehen den Anfang weiter um den Kreis, die Helix fällt flacher (B-038: Die
    übliche begann 0,37 mm neben der Schulter, auf der anderen Seite des Kreises ist Platz)."""
    hinab = _helix_schritte(oben, lage, rh, w)
    if frei_ab is None:
        return None
    anfaenge = [_helix_beginn(mitte, rh, anfang, hinab + k, w) for k in range(HELIX_PUNKTE)]
    tief = frei_ab([p[0] for p in anfaenge], [p[1] for p in anfaenge])
    gut = np.flatnonzero(np.asarray(tief) <= knapp + vb.EILGANG_GENAU)
    if not len(gut):
        return False
    return None if int(gut[0]) == 0 else hinab + int(gut[0])


def _helix_platz(a, q, w, feld, oben, lage, frei_ab=None, knapp=None):
    """(Mitte (a, q), Radius, Schritte hinab – None: die üblichen) einer Helix für die Einfahrt
    der Fahrt (a, q) – None, wo keine Platz hat. Zuerst Kreise durch den Anfang der Fahrt (die
    Helix endet dort), dann weiter längs in der Fahrt (von dort gerade zurück zum Anfang),
    zuerst mit dem großen Radius, dann mit dem kleinen. Jeder Punkt des Kreises, sein Inneres
    und der Weg zum Anfang müssen dort liegen, wo der Fräser in dieser Lage stehen darf, nichts
    über `oben` steht und die Fläche nicht über `lage` liegt (_im_feld).
    Das Rechteck um die Zeilen reicht
    nicht: Steht im Feld ein Stift, weichen die Zeilen ihm aus, das Rechteck nicht (am Prüffall
    kam die Helix ihm auf 1,8 statt 3,6 mm nah).
    Mit `frei_ab` (so tief darf ein Eilgang hinab) die erste Helix, an deren Anfang der Eilgang
    bis `knapp` hinab darf (_helix_anfangen); hat keine das, die erste, die passt – der Eilgang
    hält dann Abstand, den Rest fährt sie mit dem Eintauchvorschub (_helix)."""
    if len(a) < 2:
        return None
    erste_passende = None
    versuche = 0  # passende Kreise, an deren Anfang der Eilgang nicht bis `knapp` darf
    a0, q0 = float(a[0]), float(q[0])
    rein = 0.0 if float(a[1]) >= a0 else math.pi  # längs in die Zeile
    winkel = np.linspace(0.0, 2 * math.pi, HELIX_PUNKTE, endpoint=False)
    innen = winkel[::3]
    richtungen = sorted(
        np.linspace(0.0, 2 * math.pi, HELIX_RICHTUNGEN, endpoint=False),
        key=lambda t: abs(math.remainder(t - rein, 2 * math.pi)),
    )
    for anteil in HELIX_ANTEILE:
        rh = anteil * _radius(w)
        if rh <= vb.GLEICH:
            continue
        kandidaten = [(a0 + rh * math.cos(t), q0 + rh * math.sin(t)) for t in richtungen]
        weiter = [
            (a0 + math.cos(rein) * k * rh, q0 + d * rh)
            for k in HELIX_WEITER
            for d in (0.0, 1.0, -1.0, 2.0, -2.0)
        ]
        kandidaten += sorted(weiter, key=lambda m: math.hypot(m[0] - a0, m[1] - q0))
        for mitte in kandidaten:
            # der Punkt des Kreises, der dem Anfang am nächsten liegt, und der Weg dorthin
            abstand = math.hypot(a0 - mitte[0], q0 - mitte[1])
            weg = np.linspace(0.0, max(abstand - rh, 0.0) / max(abstand, vb.GLEICH), 6)
            pa = np.concatenate(
                (
                    mitte[0] + rh * np.cos(winkel),
                    mitte[0] + 0.5 * rh * np.cos(innen),
                    [mitte[0]],
                    a0 + (mitte[0] - a0) * weg,
                )
            )
            pq = np.concatenate(
                (
                    mitte[1] + rh * np.sin(winkel),
                    mitte[1] + 0.5 * rh * np.sin(innen),
                    [mitte[1]],
                    q0 + (mitte[1] - q0) * weg,
                )
            )
            if _im_feld(pa, pq, feld, oben, lage):
                if frei_ab is None or knapp is None:
                    return mitte, rh, None
                hinab = _helix_anfangen(mitte, rh, (a0, q0), oben, lage, w, frei_ab, knapp)
                if hinab is not False:
                    return mitte, rh, hinab
                if erste_passende is None:
                    erste_passende = (mitte, rh, None)
                versuche += 1
                if versuche >= HELIX_VERSUCHE:
                    return erste_passende
    return erste_passende


def _im_feld(kreis_a, kreis_q, feld, oben, lage):
    """Darf der Fräser an jedem Punkt (a, q) in dieser Lage stehen? `feld`: (q der Zeilen, a der
    ersten Stelle, Schritt längs, je Zeile und Stelle ob er dort stehen darf, je Zeilenpaar und
    Stelle ob es dazwischen frei ist, je Zeile und Stelle was nach den Lagen davor noch steht –
    None: keine Helix –, je Stelle die Höhe der Lage dort) – je Punkt die beiden Zeilen quer
    daneben und die beiden Stellen längs davor und danach, dazwischen frei, nichts höher als
    `oben` und die Lage dort nicht über `lage`: Die Helix geht bis `lage` hinab; wo eine schräge
    Fläche höher liegt, schnitte sie hinein."""
    q_zeilen, a_von, schritt, stehen, zwischen, stand, lage_a = feld
    if stand is None or len(q_zeilen) == 0 or np.any(np.diff(q_zeilen) <= 0):
        return False  # nicht aufsteigend: dann lieber die Rampe
    anzahl = stehen.shape[1]
    for pa, pq in zip(kreis_a, kreis_q, strict=True):
        if not q_zeilen[0] - vb.GLEICH <= pq <= q_zeilen[-1] + vb.GLEICH:
            return False
        rechts = int(np.searchsorted(q_zeilen, pq - vb.GLEICH))
        rechts = min(rechts, len(q_zeilen) - 1)
        links = rechts if abs(q_zeilen[rechts] - pq) <= vb.GLEICH else max(rechts - 1, 0)
        k = (pa - a_von) / schritt
        for stelle in {int(math.floor(k + 1e-9)), int(math.ceil(k - 1e-9))}:
            if not 0 <= stelle < anzahl:
                return False
            if not (stehen[links, stelle] and stehen[rechts, stelle]):
                return False
            if lage_a[stelle] > lage + vb.GLEICH:
                return False
            if stand[links, stelle] > oben + vb.GLEICH or stand[rechts, stelle] > oben + vb.GLEICH:
                return False
            if links != rechts and not zwischen[links, stelle]:
                return False
    return True


def _helix(
    punkte, mitte, rh, anfang, sicher, knapp, oben, lage, phi, w, schritte=None, frei_ab=None
):
    """In der sicheren Höhe `sicher` über den Kreis um `mitte` (a, q) mit Radius `rh` (seitlich
    knapp über dem Material fuhr der Eilgang am Drehteil durchs Rohteil, das neben dem Anfang
    noch steht), bis `knapp`, bis ans Material, mit dem Eintauchwinkel im Kreis hinab bis `lage`,
    unten einmal rundum – so begonnen, dass sie dort endet, wo der Kreis dem `anfang` (a, q) der
    Fahrt am nächsten ist. `schritte`: so viele Schritte hinab statt der üblichen – der Anfang
    weiter um den Kreis, die Helix fällt gleichmäßig und flacher (_helix_anfangen); `frei_ab`: der
    Eilgang hinab nur so weit, wie er dort Abstand hält (_abwaerts)."""
    steil = math.tan(math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL))
    # Im Rahmen der Ebene ist q = −y, das Werkzeug kommt von +z: ein wachsender Winkel in (a, q)
    # dreht von oben gesehen im Uhrzeigersinn – im Gleichlauf (M3) geht es um eine Bohrung
    # gegen den Uhrzeigersinn (wie bohrung_bahn), also mit fallendem Winkel.
    drehen = -1.0 if w.gleichlauf else 1.0
    schritt = 2 * math.pi / HELIX_PUNKTE
    bogen = rh * schritt  # mm je Schritt auf dem Kreis

    zum_anfang = math.atan2(anfang[1] - mitte[1], anfang[0] - mitte[0])

    def auf_dem_kreis(winkel):
        return (
            mitte[0] + rh * math.cos(zum_anfang + winkel),
            mitte[1] + rh * math.sin(zum_anfang + winkel),
        )

    # So viele Schritte hinab, dann einmal rundum; begonnen so weit vor der Stelle am Anfang,
    # dass die Helix dort endet.
    hinab = _helix_schritte(oben, lage, rh, w) if schritte is None else int(schritte)
    fall = steil * bogen if schritte is None else (oben - lage) / hinab  # mm je Schritt
    beginn = -(hinab % HELIX_PUNKTE)
    a_k, q_k = auf_dem_kreis(drehen * beginn * schritt)
    punkte.append(vb.Punkt(True, a_k, sicher, phi, q=q_k))
    _abwaerts(punkte, a_k, q_k, phi, knapp, sicher, frei_ab)
    punkte.append(vb.Punkt(False, a_k, oben, phi, True, q_k))
    for k in range(1, hinab + HELIX_PUNKTE + 1):
        hoehe = max(lage, oben - fall * k)
        a_k, q_k = auf_dem_kreis(drehen * (beginn + k) * schritt)
        punkte.append(vb.Punkt(False, a_k, hoehe, phi, q=q_k))
