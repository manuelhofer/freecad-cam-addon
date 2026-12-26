# SPDX-License-Identifier: LGPL-2.1-or-later
"""The caches that hold shapes, emptied once no document is open in the window any more.

Many modules remember what they worked out for a shape, so that an assistant does not calculate the
same thing at every click. Each cache is limited in number, but not in size, and none of them knows
the document its shapes come from: after closing a large part (an STL with 68,242 faces) they kept
about 220 MB until FreeCAD ended.

A module registers its cache right where it defines it: `shape_caches.register(_CACHE)` – anything
with `clear()` that is never bound to a new object. Register a cache whose entries hold a shape, its
mesh or its material. One whose key is the `hashCode` or `id` of a shape must hold that shape as well:
once the shape is gone, that number may belong to another one, which would get its values.
"""

_caches = []


def register(*caches):
    _caches.extend(caches)


def clear():
    """Empties every registered cache. What is needed again is calculated again."""
    for cache in _caches:
        cache.clear()


# --- Once the last document is closed ---------------------------------------------------------

AFTER_CLOSING_MS = 1000  # opening another part closes and opens in one go: nothing to do then
_observer = []


def _document_open():
    """Is a document open that somebody sees? The add-on opens the file of a machine out of sight to
    calculate with it, and leaves it open (maschinenzugang): that one has no window."""
    import FreeCAD

    names = list(FreeCAD.listDocuments())
    if not FreeCAD.GuiUp:
        return bool(names)
    import FreeCADGui

    return any(FreeCADGui.getDocument(name).mdiViewsOfType("Gui::MDIView") for name in names)


class _Observer:
    """Document observer: a document was closed – look a moment later whether it was the last."""

    def __init__(self):
        from PySide import QtCore

        from . import uhren

        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(AFTER_CLOSING_MS)
        self.timer.timeout.connect(uhren.aus_der_schleife(self.timer, self.look))

    def slotDeletedDocument(self, _document):  # noqa: N802 – the name FreeCAD calls
        self.timer.start()

    def look(self):
        from . import nebenrechner as nr

        if _document_open():
            return
        pool = nr._pool
        if pool is not None and pool.offen():
            self.timer.start()  # something is still being calculated with the shapes
            return
        clear()
        if pool is not None:
            pool.forget_documents()
        nr.speicher_zurueckgeben(immer=True)


def observe():
    """Registers the observer once (gui_start.starten)."""
    if not _observer:
        import FreeCAD

        _observer.append(_Observer())
        FreeCAD.addDocumentObserver(_observer[0])


# --- For the tests -----------------------------------------------------------------------------


def still_held():
    """The module-level containers of the add-on that hold a shape – after clear() none may be left:
    each would be a cache that nobody registered."""
    import sys

    import Part

    def holds(value, depth=0):
        if isinstance(value, Part.Shape):
            return True
        if depth < 5 and isinstance(value, dict):
            return any(holds(x, depth + 1) for item in value.items() for x in item)
        if depth < 5 and isinstance(value, (list, tuple, set)):
            return any(holds(x, depth + 1) for x in value)
        return False

    return sorted(
        f"{name}.{key}"
        for name, module in list(sys.modules.items())
        if name.startswith("camaddon.") and module is not None
        for key, value in vars(module).items()
        if isinstance(value, (dict, list, tuple, set)) and holds(value)
    )
