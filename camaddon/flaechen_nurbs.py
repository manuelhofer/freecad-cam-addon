# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Flächen eines Teils als NURBS-Daten für den Rechenkern (Rechnung 29, Fußpunkt).

OpenCascade bleibt der Geometriekern: Er wandelt jede Fläche in eine B-Spline-Fläche
(`Face.toNurbs()`), und hier werden nur ihre Zahlen ausgelesen – Grade, Knoten, Pole, Gewichte und
das Parameter-Rechteck. Der Kern wertet diese Flächen aus (nächster Punkt), er schneidet und erkennt
nichts. Was sich nicht sauber auslesen lässt (periodisch und nicht auflösbar, entartet), bleibt
None: Fragen an so eine Fläche beantwortet der Kern nicht, sie gehen an OpenCascade.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Nurbs:
    """Eine (rationale) B-Spline-Fläche: S(u, v) = Σ N_i,p(u) N_j,q(v) w_ij P_ij / Σ N N w."""

    grad_u: int
    grad_v: int
    knoten_u: np.ndarray  # ausgeschrieben, Länge pole_u + grad_u + 1
    knoten_v: np.ndarray
    pole: np.ndarray  # (pole_u, pole_v, 3)
    gewichte: np.ndarray  # (pole_u, pole_v)
    bereich: tuple  # (u0, u1, v0, v1) der Fläche im Parameterraum


def flaeche(face):
    """Die Fläche `face` (Part.Face) als Nurbs, oder None, wenn sie sich nicht auslesen lässt."""
    try:
        nurbs = face.toNurbs().Faces
        if len(nurbs) != 1:
            return None
        nface = nurbs[0]
        b = nface.Surface.copy()
        if b.isUPeriodic():
            b.setUNotPeriodic()
        if b.isVPeriodic():
            b.setVNotPeriodic()
        if b.isUPeriodic() or b.isVPeriodic():
            return None
        pole = np.array([[(p.x, p.y, p.z) for p in reihe] for reihe in b.getPoles()], dtype=float)
        gewichte = np.array(b.getWeights(), dtype=float)
        knoten_u = np.array(b.UKnotSequence, dtype=float)
        knoten_v = np.array(b.VKnotSequence, dtype=float)
        grad_u, grad_v = int(b.UDegree), int(b.VDegree)
        bereich = tuple(float(x) for x in nface.ParameterRange)
    except Exception:  # eine Fläche, die OpenCascade nicht umwandelt: der Kern lässt sie aus
        return None
    nu, nv = pole.shape[0], pole.shape[1]
    if (
        pole.shape != (nu, nv, 3)
        or gewichte.shape != (nu, nv)
        or len(knoten_u) != nu + grad_u + 1
        or len(knoten_v) != nv + grad_v + 1
        or not np.isfinite(pole).all()
        or not np.isfinite(knoten_u).all()
        or not np.isfinite(knoten_v).all()
        or not (gewichte > 0).all()
        or np.any(np.diff(knoten_u) < 0)
        or np.any(np.diff(knoten_v) < 0)
        or not (bereich[0] < bereich[1] and bereich[2] < bereich[3])
    ):
        return None
    return Nurbs(grad_u, grad_v, knoten_u, knoten_v, pole, gewichte, bereich)


def flaechen(form):
    """[Nurbs oder None] je Fläche von `form`, in der Reihenfolge von `form.Faces` – dieselben
    Nummern wie `vierachs_flaechen.FlaechenNetz.flaeche`."""
    return [flaeche(f) for f in form.Faces]


@dataclass(frozen=True)
class Kurve:
    """Eine (rationale) B-Spline-Kurve: die Kurve einer Kante des Teils."""

    grad: int
    knoten: np.ndarray  # ausgeschrieben, Länge pole + grad + 1
    pole: np.ndarray  # (pole, 3)
    gewichte: np.ndarray  # (pole,)
    bereich: tuple  # (t0, t1) der Kante auf der Kurve


def kante(edge):
    """Die Kante `edge` (Part.Edge) als Kurve, oder None, wenn sie sich nicht auslesen lässt
    (ohne Länge – am Pol einer Kugel –, periodisch und nicht auflösbar)."""
    try:
        if edge.Length < 1e-9:
            return None
        kanten = edge.toNurbs().Edges
        if len(kanten) != 1:
            return None
        b = kanten[0].Curve.copy()
        if b.isPeriodic():
            b.setNotPeriodic()
        if b.isPeriodic():
            return None
        pole = np.array([(p.x, p.y, p.z) for p in b.getPoles()], dtype=float)
        gewichte = np.array(b.getWeights(), dtype=float)
        knoten = np.array(b.KnotSequence, dtype=float)
        grad = int(b.Degree)
        bereich = tuple(float(x) for x in kanten[0].ParameterRange)
    except Exception:  # eine Kante, die OpenCascade nicht umwandelt: der Kern lässt sie aus
        return None
    n = len(pole)
    if (
        pole.shape != (n, 3)
        or gewichte.shape != (n,)
        or len(knoten) != n + grad + 1
        or not np.isfinite(pole).all()
        or not np.isfinite(knoten).all()
        or not (gewichte > 0).all()
        or np.any(np.diff(knoten) < 0)
        or not bereich[0] < bereich[1]
    ):
        return None
    return Kurve(grad, knoten, pole, gewichte, bereich)


def kanten(form):
    """[Kurve] – die Kanten von `form`, die sich auslesen lassen (jede einmal)."""
    return [k for k in (kante(e) for e in form.Edges) if k is not None]
