# Ein kleines Rundgewinde wie Manuels Probeteil (W-043): Welle Ø 40 × 30 längs Z, darin eine
# Wendel mit Steigung 5, deren Profil (radial × längs) wie seins ist – 4 breit, 3 tief, Grund ein
# Halbkreis R 2 (Mitte 1 mm unter dem Mantel), darüber 0,5 mm gerade Wand, die Oberkanten mit R 0,5
# gerundet (oben 5 breit = die Steigung). Wie bei ihm eine PartDesign-Subtraktive-Wendel um Z, das
# Profil 2 mm über der Stirn (Z 30) beginnend, abwärts bis unter Z 0 (die Abstechseite). Manuels
# Datei (Ø 110 × 100) kommt nicht ins Repo – an ihrer Kopie wird nur gemessen.
import math

import FreeCAD
import Part

V = FreeCAD.Vector
RADIUS = 20.0
LAENGE = 30.0
STEIGUNG = 5.0


def rundgewinde(doc, links=False, gaenge_hoehe=None, name="Gewinde"):
    """Der Körper mit dem Rundgewinde (PartDesign::Body). `links`: linksgängig."""
    import Sketcher  # noqa: F401 – lädt die Skizzen

    body = doc.addObject("PartDesign::Body", name)
    ursprung = {f.Role: f for f in body.Origin.OriginFeatures}

    def skizze(name_, ebene):
        sk = body.newObject("Sketcher::SketchObject", name_)
        if "AttachmentSupport" in sk.PropertiesList:
            sk.AttachmentSupport = [(ursprung[ebene], "")]
        else:
            sk.Support = [(ursprung[ebene], "")]
        sk.MapMode = "FlatFace"
        return sk

    welle = skizze("SkizzeWelle", "XY_Plane")
    welle.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), RADIUS))
    pad = body.newObject("PartDesign::Pad", "Welle")
    pad.Profile = welle
    pad.Length = LAENGE
    # Das Profil auf der XZ-Ebene (Skizze x = X, y = Z), wie Manuels: am Mantel x = −R, von
    # Z = L + 2 bis L + 7.
    r, z0 = -RADIUS, LAENGE + 2.0
    pi = math.pi
    profil = skizze("SkizzeProfil", "XZ_Plane")
    profil.addGeometry(Part.LineSegment(V(r, z0 + 5, 0), V(r, z0, 0)))
    profil.addGeometry(
        Part.ArcOfCircle(Part.Circle(V(r + 0.5, z0, 0), V(0, 0, 1), 0.5), pi / 2, pi)
    )
    profil.addGeometry(Part.LineSegment(V(r + 0.5, z0 + 0.5, 0), V(r + 1, z0 + 0.5, 0)))
    profil.addGeometry(
        Part.ArcOfCircle(Part.Circle(V(r + 1, z0 + 2.5, 0), V(0, 0, 1), 2.0), -0.5 * pi, 0.5 * pi)
    )
    profil.addGeometry(Part.LineSegment(V(r + 1, z0 + 4.5, 0), V(r + 0.5, z0 + 4.5, 0)))
    profil.addGeometry(
        Part.ArcOfCircle(Part.Circle(V(r + 0.5, z0 + 5, 0), V(0, 0, 1), 0.5), pi, 1.5 * pi)
    )
    nut = body.newObject("PartDesign::SubtractiveHelix", "Wendel")
    nut.Profile = (profil, [""])
    nut.ReferenceAxis = (profil, ["V_Axis"])
    nut.Mode = 0  # Steigung, Höhe, Winkel
    nut.Pitch = STEIGUNG
    nut.Height = gaenge_hoehe or (LAENGE + 10.0)
    nut.Angle = 0
    nut.Reversed = True
    nut.LeftHanded = bool(links)
    doc.recompute()
    return body


def ringnuten(doc, name="Ringnuten"):
    """Dieselbe Welle mit vier runden Ringnuten (je 5 mm auseinander) – keine Wendel."""
    welle = Part.makeCylinder(RADIUS, LAENGE, V(0, 0, 0), V(0, 0, 1))
    for z in (7.5, 12.5, 17.5, 22.5):
        welle = welle.cut(Part.makeTorus(RADIUS - 1.0, 2.0, V(0, 0, z), V(0, 0, 1)))
    teil = doc.addObject("Part::Feature", name)
    teil.Shape = welle
    doc.recompute()
    return teil


def stirn_von(teil):
    """Die Stirnfläche (Z = LAENGE, Normale +Z) als „FaceN“."""
    from camaddon import vierachs_rohteil as vr

    return next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if vr.ist_eben(f)
        and (vr.aussennormale(f) - V(0, 0, 1)).Length < 1e-2
        and f.CenterOfMass.z > LAENGE - 1e-3
    )
