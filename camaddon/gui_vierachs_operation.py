# SPDX-License-Identifier: LGPL-2.1-or-later
"""Anzeige der Operationen des Addons (Spezifikation W-003, Abschnitt 10, Stufe V3c):
Symbol im Baum, die Bahn zeichnet FreeCAD selbst. Doppelklick oder „Bearbeiten“ im
Kontextmenü öffnet den Assistenten mit ihren Werten (Manuel, 2026-09-29: „komme ich nicht
mehr in die maske rein … muss irgendwie gelöst werden das man im nachhinein noch sachen
ändern kann“) – „4-Achs-Bearbeitung“ für die Rundum-Operationen, „Bearbeitung (Fräsen)“ für
„Planfräsen“ und „Kontur“ (W-006 S3c, S3e).

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben.
"""

from . import symbol


def _ist_eben(objekt):
    """Eine Operation im Quader (Planfräsen, Räumen, Nut, Bohrung fräsen, Kontur, Fase, Entgraten,
    Gewinde fräsen, 3D-Schruppen, 3D-Schlichten, Bleistift) – ihr Assistent ist „Bearbeitung
    (Fräsen)“."""
    from . import bleistift as bst
    from . import bohrung as bo
    from . import entgraten as eg
    from . import entgraten3d as e3op
    from . import fase as fa
    from . import flanke as fl
    from . import gewindefraesen as gf
    from . import kontur as ko
    from . import nut as nu
    from . import planfraesen as pf
    from . import raeumen as ra
    from . import ringnut as rn
    from . import schlichten3d as s3op
    from . import schraege_bohrung as sbop
    from . import schruppen3d as r3op

    return (
        pf.ist_planfraesen(objekt)
        or ko.ist_kontur(objekt)
        or ra.ist_raeumen(objekt)
        or nu.ist_nut(objekt)
        or s3op.ist_schlichten3d(objekt)
        or fl.ist_flanke(objekt)
        or r3op.ist_schruppen3d(objekt)
        or bst.ist_bleistift(objekt)
        or bo.ist_bohrungsfraesen(objekt)
        or rn.ist_ringnut(objekt)
        or sbop.ist_schraege_bohrung(objekt)
        or eg.ist_entgraten(objekt)
        or e3op.ist_entgraten3d(objekt)
        or fa.ist_fase_op(objekt)
        or gf.ist_gewindefraesen(objekt)
    )


def bearbeiten(objekt):
    """Öffnet den Assistenten, der zu dieser Operation gehört, zum Ändern."""
    if _ist_eben(objekt):
        from . import gui_bearbeitung

        gui_bearbeitung.bearbeiten(objekt)
    else:
        from . import gui_vierachs

        gui_vierachs.bearbeiten(objekt)


class Ansicht:
    """Proxy der Anzeige (ViewObject.Proxy)."""

    def __init__(self, ansicht):
        ansicht.Proxy = self
        self.Object = ansicht.Object

    def attach(self, ansicht):
        self.Object = ansicht.Object

    def getIcon(self):
        return symbol("bearbeitung.svg" if _ist_eben(self.Object) else "vierachs.svg")

    def dumps(self):
        return None

    def loads(self, _zustand):
        return None

    def doubleClicked(self, ansicht):
        bearbeiten(ansicht.Object)
        return True

    def setupContextMenu(self, ansicht, menue):
        from PySide import QtGui

        from .sprache import tr

        aktion = QtGui.QAction(tr("vo.bearbeiten"), menue)
        aktion.triggered.connect(lambda _an=False: bearbeiten(ansicht.Object))
        menue.addAction(aktion)

    def onDelete(self, _ansicht, _unterelemente):
        return True
