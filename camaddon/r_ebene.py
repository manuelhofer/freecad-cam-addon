# SPDX-License-Identifier: LGPL-2.1-or-later
"""Does a drilling cycle rapid into the stock?

The control rapids down to the plane R of a cycle (G81–G85) before it feeds. If the stock grew after
the operation was created and R stayed a fixed number, that rapid ends in solid material. New
operations tie R to the stock (bohren.setze_r); this finds the others – also those of FreeCAD.

R below the top of the stock can be intended: a hole on the floor of a milled pocket. So only a hole
counts above which material really stands higher than R at that moment (materialstand).
"""

from . import bohren as bh
from . import materialstand as mst
from .job_operationen import operationen_von
from .sprache import tr

CYCLES = ("G73", "G74", "G81", "G82", "G83", "G84", "G85", "G88", "G89")
TOLERANCE = 0.05  # mm


def holes(op):
    """[(x, y, R)] of the drilling cycles of `op` – empty if it turns a rotary axis: then the
    stock from above says nothing about its holes."""
    x = y = r = None
    found = []
    for command in op.Path.Commands:
        p = command.Parameters
        if any(p.get(axis) for axis in "ABC"):
            return []
        x, y = p.get("X", x), p.get("Y", y)
        if command.Name in CYCLES:
            r = p.get("R", r)
            if None not in (x, y, r):
                found.append((x, y, r))
    return found


def in_stock(job, op):
    """(R, height of the material) of the hole where R lies deepest in the stock – None if every
    rapid ends in the air."""
    if not getattr(op, "Active", True) or bh.name_r(op) is None:
        return None
    try:
        top = float(job.Stock.Shape.BoundBox.ZMax)
    except Exception:  # noqa: BLE001 – no stock, nothing to say
        return None
    low = [hole for hole in holes(op) if hole[2] < top - TOLERANCE]
    if not low:
        return None
    stand = mst.fuer(job, vor=op)
    radius = float(op.ToolController.Tool.Diameter) / 2.0
    worst = None
    for x, y, r in low:
        height = stand.hoechste_bei(x, y, radius)
        if height > r + TOLERANCE and (worst is None or height - r > worst[1] - worst[0]):
            worst = (r, height)
    return worst


def text(op, found):
    """What the user reads."""
    from . import einheiten

    r, height = (einheiten.text(value, einheiten.LAENGE) for value in found)
    return tr("re.fehler", operation=op.Label, r=r, oben=height)


def lift(op):
    """Ties R to the stock again."""
    if not any(name == "StartDepth" for name, _expression in op.ExpressionEngine):
        op.setExpression("StartDepth", "OpStockZMax")
    bh.setze_r(op)


def problems(job):
    """[(operation, (R, height))] of the job."""
    found = ((op, in_stock(job, op)) for op in operationen_von(job))
    return [(op, value) for op, value in found if value]
