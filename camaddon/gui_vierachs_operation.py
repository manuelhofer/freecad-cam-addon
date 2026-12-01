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
    """Eine Operation des Assistenten „Bearbeitung (Fräsen)“ (gui_bearbeitung.ist_bearbeitung –
    eine Liste für beide, damit keine neue Strategie beim 4-Achs-Assistenten landet: so ging es
    „Dichtnut hobeln“ bis 0.437)."""
    from . import gui_bearbeitung

    return gui_bearbeitung.ist_bearbeitung(objekt)


def bearbeiten(objekt):
    """Öffnet den Assistenten, der zu dieser Operation gehört, zum Ändern. Geht das nicht, steht
    der Grund im Ausgabefenster und in einer Meldung – nie ein Fehler zurück an FreeCAD: Dessen
    Baum versucht dann sein eigenes „setEdit“, und das stürzte an Manuels FreeCAD 26.3 ab
    („setEdit: Access violation“, 2026-12-01)."""
    try:
        _bearbeiten(objekt)
    except Exception as fehler:  # noqa: BLE001 – siehe oben
        import traceback

        import FreeCAD

        FreeCAD.Console.PrintError(
            f"CAM-Addon: {getattr(objekt, 'Label', '?')} ändern: {fehler}\n{traceback.format_exc()}"
        )
        try:
            import FreeCADGui
            from PySide import QtGui

            from .sprache import tr

            QtGui.QMessageBox.warning(
                FreeCADGui.getMainWindow(),
                tr("vo.bearbeiten"),
                tr("vo.bearbeiten_fehler", name=getattr(objekt, "Label", "?"), fehler=str(fehler)),
            )
        except Exception:  # noqa: BLE001 – ohne Oberfläche: nur das Ausgabefenster
            pass


def _bearbeiten(objekt):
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

    def setEdit(self, ansicht, modus=0):
        """FreeCADs „Bearbeiten“ (etwa aus dem Menü): unser Assistent – gleich nach diesem Aufruf,
        nicht darin. False: FreeCAD selbst bearbeitet nichts (sein eigenes Fenster für eine
        CAM-Operation kennt diese nicht). Andere Arten (Transformieren): FreeCAD."""
        if modus != 0:
            return None
        from . import uhren

        objekt = ansicht.Object
        uhren.gleich(lambda: bearbeiten(objekt))
        return False

    def unsetEdit(self, _ansicht, modus=0):
        return None if modus != 0 else True

    def setupContextMenu(self, ansicht, menue):
        from PySide import QtGui

        from .sprache import tr

        aktion = QtGui.QAction(tr("vo.bearbeiten"), menue)
        aktion.triggered.connect(lambda _an=False: bearbeiten(ansicht.Object))
        menue.addAction(aktion)

    def onDelete(self, _ansicht, _unterelemente):
        return True
