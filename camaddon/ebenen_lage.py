# SPDX-License-Identifier: LGPL-2.1-or-later
"""Where the work offset must lie for tilted planes without a swivel cycle.

Without a swivel cycle (Fanuc, Haas, Mazak, LinuxCNC, Mach as preset) the program carries X, Y, Z
already calculated for the turned part. That calculation contains the distance between the work offset
and the rotary axes of the table: clamp 1 mm higher than calculated and a face at 90° sits 1.4 mm off,
while everything from above is still right. At a swivel head the tool length is in it instead. So the
program head and the setup sheet say what was calculated with, and “Write program” asks for the work
offset if nobody has entered it.

Runs without the user interface.
"""

from dataclasses import dataclass, field

import FreeCAD
import numpy

from .sprache import tr

GRAD = 90.0  # degrees: how far each rotary axis is turned to find where it lies
GERADE = 1e-6  # so close to 0 a direction counts as square to the axis


@dataclass
class Lage:
    """What the points of a plane were calculated with: the work offset seen from the workpiece
    holder (“Check on the machine”), and from every rotary axis of the table that the planes turn –
    {"A": {"Y": 0.0, "Z": 140.0}} –, both with the rotary axes at 0; `kopf`: a rotary axis turns the
    tool, then `laenge` (spindle nose to tip) counts too."""

    nullpunkt: tuple
    achsen: dict = field(default_factory=dict)
    kopf: bool = False
    laenge: float = 0.0


def lage(maschine, rund):
    """The Lage for the rotary axes `rund` ({"A": degrees, …}) on `maschine` (schwenken.Maschine) –
    None if no axis turns. Read from the same mapping that calculates the points: a table axis
    leaves the points on it where they are, a head axis shifts all by the same amount."""
    from . import reichweite as rw

    ergebnis = Lage(
        tuple(float(w) for w in maschine.nullpunkt),
        laenge=float(rw._einspannung(maschine.laenge).laenge),
    )
    gedreht = [b for b, w in sorted(rund.items()) if abs(w) > 1e-6]
    for buchstabe in gedreht:
        abbildung = maschine.abbildung(dict.fromkeys(rund, 0.0) | {buchstabe: GRAD})
        if abbildung is None:
            return None
        fest = numpy.eye(3) - numpy.array(abbildung.a, dtype=float)
        if abs(fest).max() < GERADE:
            ergebnis.kopf = True
            continue
        # The point of the axis nearest to the work offset; from there the offset lies the other way.
        punkt = numpy.linalg.lstsq(fest, numpy.array(abbildung.b, dtype=float), rcond=1e-6)[0]
        richtung = numpy.linalg.svd(fest)[2][-1]
        ergebnis.achsen[buchstabe] = {
            a: -float(p) + 0.0
            for a, p, r in zip("XYZ", punkt, richtung, strict=True)
            if abs(abs(r) - 1.0) > GERADE
        }
    return ergebnis if gedreht else None


def zusammen(lagen):
    """(Lage or None, {tool number: length}) of all planes of a program – from [(tool number, Lage or
    None)]. The table axes are the same for every tool."""
    gesamt, laengen = None, {}
    for nummer, eine in lagen:
        if eine is None:
            continue
        if gesamt is None:
            gesamt = Lage(eine.nullpunkt)
        gesamt.achsen.update(eine.achsen)
        gesamt.kopf = gesamt.kopf or eine.kopf
        if eine.kopf and nummer:
            laengen[nummer] = eine.laenge
    return gesamt, laengen


def saetze(lagen, register, zahl):
    """The lines for the head of the program and the setup sheet – one per axis, short enough to be
    read at the control; [] if nothing depends on it.
    `lagen` as for zusammen(), `zahl(mm)` writes a length."""
    gesamt, laengen = zusammen(lagen)
    if gesamt is None:
        return []

    def woerter(werte):
        return " ".join(f"{a} {zahl(w)}" for a, w in werte.items())

    ergebnis = []
    if gesamt.achsen:
        ergebnis.append(tr("el.lage", register=register or "G54"))
        for b, werte in sorted(gesamt.achsen.items()):
            ergebnis.append("  " + tr("el.achse", achse=b, werte=woerter(werte)))
        von = woerter(dict(zip("XYZ", gesamt.nullpunkt, strict=True)))
        ergebnis.append(tr("el.eintragen", werte=von))
    if laengen:
        liste = ", ".join(f"T{n} {zahl(mm)}" for n, mm in sorted(laengen.items()))
        ergebnis.append(tr("el.laengen", liste=liste))
    return ergebnis


def der_abschnitte(abschnitte):
    """[(tool number, Lage)] of the planes in a program (postprozessor.Abschnitt)."""
    return [
        (a.werkzeug, getattr(a.schwenkung, "lage", None))
        for a in abschnitte
        if a.schwenkung is not None and a.befehle
    ]


def des_jobs(job, steuerung):
    """The lines of saetze() for the setup sheet of `job` – [] with a swivel cycle, without a
    machine or without planes. A machine opened only for this is closed again, and the same document
    is active as before: otherwise the next command would act on the invisible one."""
    from . import einheiten
    from . import reichweite as rw

    if steuerung.schwenkzyklus and steuerung.schwenken:
        return []
    aktiv, offen = FreeCAD.ActiveDocument, set(FreeCAD.listDocuments())
    try:
        lagen = _lagen(job)
    finally:
        for name in set(FreeCAD.listDocuments()) - offen:
            if name in FreeCAD.listDocuments():
                FreeCAD.closeDocument(name)
        if aktiv is not None and FreeCAD.ActiveDocument is not aktiv:
            FreeCAD.setActiveDocument(aktiv.Name)
    register = str((getattr(rw.grundjob_von(job), "Fixtures", None) or ["G54"])[0])
    return saetze(lagen, register, lambda mm: einheiten.text(mm, einheiten.LAENGE, 3))


def _lagen(job):
    """[(tool number, Lage)] of the planes of `job`, on its machine (opened invisibly if it is not
    open)."""
    from . import maschinenzugang as mz
    from . import reichweite as rw
    from . import schwenken as sw

    lagen, maschinen = [], {}
    for op, ebene in rw.operationen_mit_ebene(job):
        if ebene is None or not op.Path.Commands:
            continue
        nummer = int(getattr(getattr(op, "ToolController", None), "ToolNumber", 0) or 0)
        if nummer not in maschinen:
            maschinen[nummer] = mz._maschine(ebene, op)
        maschine = maschinen[nummer]
        if not maschine:
            continue
        rund = sw.passende_rundachsen(maschine, sw.ebene_von(ebene), sw.rundachsen_von(ebene))
        if rund:
            lagen.append((nummer, lage(maschine, rund)))
    return lagen


def hinweis(job, abschnitte, steuerung):
    """The sentence for “Write program” if the planes hang on a work offset nobody has entered:
    neither a clamping device set up on the table nor the work offset – "" otherwise."""
    from . import reichweite as rw
    from . import spannmittel as sm

    if steuerung.schwenkzyklus and steuerung.schwenken:
        return ""
    gesamt, _laengen = zusammen(der_abschnitte(abschnitte))
    if gesamt is None or not gesamt.achsen:
        return ""
    if sm.aufspannung(job) is not None or rw.eingetragener_nullpunkt(job):
        return ""
    return tr("el.hinweis")
