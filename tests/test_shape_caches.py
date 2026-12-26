# SPDX-License-Identifier: LGPL-2.1-or-later
"""Caches that hold shapes are emptied once the last document is closed (camaddon/shape_caches.py) –
in the window and in the idle workers. Before, a large STL kept about 220 MB until FreeCAD ended.

- closing one of two documents empties nothing, closing the last one everything – but not while a
  worker is still calculating;
- a worker then has no document open and no shared data any more, and it calculates on;
- every module that remembers something per shape registers its cache: none is found afterwards that
  still holds a shape (the assistants fill far more of them: tests/gui/szenario_closed_windows.py);
- the edge passes of finishing and the faces in the kernel, both filed under the number OpenCascade
  gives a shape, hold their shape – else another part gets that number, and the passes of a lower
  part cut 3 mm into it – and are empty afterwards.
"""

import contextlib
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import FreeCAD  # noqa: E402
import Part  # noqa: E402
from PySide import QtCore  # noqa: E402

from camaddon import angestellt, kern, schlicht_rand, shape_caches  # noqa: E402
from camaddon import formteile as ft  # noqa: E402
from camaddon import nebenrechner as nr  # noqa: E402
from camaddon import vierachs_rohteil as vr  # noqa: E402

app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
shape_caches.observe()
shape_caches.observe()
assert len(shape_caches._observer) == 1
observer = shape_caches._observer[0]


def fill(document):
    """Asks for what the assistants ask for; the caches keep it."""
    shape = document.getObject("Kasten").Shape
    ft.vernetzt(shape, 0.1)
    ft.volumen(shape)
    ft.kennung(shape)
    ft.nummern(shape)
    with contextlib.suppress(ValueError):  # remembered as well
        schlicht_rand._zuege(shape, ("Face6",), 3.0, 0.0, 1.0)
    angestellt._kern_schluessel(shape)


def holds(cache, shape):
    return any(
        isinstance(x, Part.Shape) and x.isSame(shape) for value in cache.values() for x in value
    )


def filled():
    return sum(1 for cache in shape_caches._caches if cache)


documents = []
for name in ("Eins", "Zwei"):
    document = FreeCAD.newDocument(name)
    document.addObject("Part::Box", "Kasten")
    document.recompute()
    documents.append(document)
fill(documents[0])
assert vr.ist_eben(documents[0].getObject("Kasten").Shape.Faces[0])
assert filled() >= 4 and shape_caches.still_held(), "the caches are not filled – nothing to check"

by_number = [schlicht_rand._zuege_gemerkt]
if kern.bereit():
    by_number.append(angestellt._kern_teile)
for cache in by_number:
    assert cache, "a cache filed under the number of the shape is not filled – nothing to check"
    assert holds(cache, documents[0].getObject("Kasten").Shape), "the shape can go, its number stay"

nr._pool = pool = nr.Nebenrechner(anzahl=1)
kopie = pool.kopie(documents[0])
daten = pool.gemeinsam("probe", list(range(1000)))
assert pool.warten([pool.auftrag("nebenrechner", "_probe_dokument", kopie, "Kasten")])[0] > 0
assert pool.warten([pool.auftrag("nebenrechner", "_probe_offen")]) == [1]
(worker,) = pool._arbeiter

# One of two documents closed: nothing is emptied.
FreeCAD.closeDocument(documents[0].Name)
assert observer.timer.isActive(), "closing a document does not start the timer"
observer.timer.stop()
observer.look()
assert filled() >= 4 and pool._gemeinsam, "emptied although a document is still open"

# The last one closed while a worker still calculates: later.
job = pool.auftrag("nebenrechner", "_probe", 3, dauer=1.0)
FreeCAD.closeDocument(documents[1].Name)
observer.timer.stop()
observer.look()
assert filled() >= 4, "emptied in the middle of a calculation"
assert observer.timer.isActive(), "does not look again after the calculation"
observer.timer.stop()
assert pool.warten([job]) == [9]

observer.look()
assert not observer.timer.isActive()
assert not filled(), "a cache is still filled"
assert not any(by_number), "values filed under the number of a shape that is gone"
assert (
    not shape_caches.still_held()
), f"these still hold a shape and are not registered: {shape_caches.still_held()}"
assert not pool._gemeinsam and not worker.gemeinsam and not worker.dokumente
assert pool.warten([pool.auftrag("nebenrechner", "_probe_offen")]) == [0], "copy still open"
assert pool._arbeiter == [worker], "the worker did not survive"
pool.beenden()
print("OK", os.path.basename(__file__))
