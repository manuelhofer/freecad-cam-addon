# SPDX-License-Identifier: LGPL-2.1-or-later
"""Is the roughing missing before a finishing operation?

3D finishing, pencil and deburring cut whatever is in their way. If the roughing before them is
deleted, paused or made shallower, they are recalculated (gui_materialstand) and no longer rapid
into the stock – but they still feed the finishing tool through solid material. This says so.

Measured is the depth of cut under the tool axis: stock height (materialstand) minus the tool tip,
along the feed moves. Walls do not count: next to a wall the axis stands a tool radius away, and on
a slope the finished surface lies below the tip. What an ordinary roughing leaves (allowance, the
steps between its levels) stays far below the limit.
"""

import math

import numpy as np

from .sprache import tr

PROPERTY = "SchruppenFehlt"  # mm still standing in front of the tool; 0: fine
AT_LEAST = 5.0  # mm – below this depth of cut nothing is said, however small the tool
SHARE = 0.25  # of the feed length must be that deep – a single corner is normal
SHARE_CORNERS = 0.5  # pencil: it runs in the corners a bigger tool could not reach
SAMPLE = 2.0  # mm – long straight moves are sampled at this distance


def depth(stand, points, diameter, share=SHARE):
    """How much material (mm) stands in front of a finishing tool with `diameter` along `points`
    ([bahn.Punkt]) – 0.0 if it is not significantly too much, or if the stock is unknown."""
    if stand is None or len(points) < 2:
        return 0.0
    xyz = np.array([(p.x, p.y, p.z) for p in points], dtype=float)
    feed = np.array([not p.eilgang for p in points[1:]])
    a, b = xyz[:-1][feed], xyz[1:][feed]
    length = np.hypot(b[:, 0] - a[:, 0], b[:, 1] - a[:, 1])
    moving = length > 1e-6  # straight down is not cutting sideways
    a, b, length = a[moving], b[moving], length[moving]
    if not len(a):
        return 0.0
    count = np.maximum(1, np.ceil(length / SAMPLE).astype(int))
    index = np.repeat(np.arange(len(a)), count)
    step = np.arange(len(index)) - np.repeat(np.cumsum(count) - count, count) + 1
    p = a[index] + (b[index] - a[index]) * (step / count[index])[:, None]
    weight = length[index] / count[index]
    q = stand.quader
    i = np.rint((p[:, 0] - q.x[0]) / (q.x[1] - q.x[0])).astype(int)
    j = np.rint((p[:, 1] - q.y[0]) / (q.y[1] - q.y[0])).astype(int)
    inside = (i >= 0) & (i < len(q.x)) & (j >= 0) & (j < len(q.y))
    cut = np.zeros(len(p))
    height = q.h[i[inside], j[inside]]
    cut[inside] = np.where(np.isfinite(height), height - p[inside, 2], 0.0)
    deep = cut > max(AT_LEAST, float(diameter))
    if weight[deep].sum() < share * weight.sum():
        return 0.0
    return round(float(cut.max()), 1)


def check(op, stand, points, diameter, share=SHARE):
    """Remembers depth() in the operation and reports it. Returns it."""
    value = depth(stand, points, diameter, share)
    if PROPERTY not in op.PropertiesList:
        op.addProperty("App::PropertyFloat", PROPERTY, "Fräsen", tr("sf.eigenschaft"))
        op.setEditorMode(PROPERTY, 2)
    if not math.isclose(getattr(op, PROPERTY), value, abs_tol=1e-9):
        setattr(op, PROPERTY, value)
    if value:
        import FreeCAD

        FreeCAD.Console.PrintWarning(text(op) + "\n")
    return value


def missing(op):
    """The material (mm) in front of `op` that a roughing should have removed – 0.0: fine."""
    return float(getattr(op, PROPERTY, 0.0) or 0.0) if getattr(op, "Active", True) else 0.0


def text(op):
    """The sentence for the user."""
    from . import einheiten

    return tr("sf.fehlt", operation=op.Label, tiefe=einheiten.text(missing(op), einheiten.LAENGE))
