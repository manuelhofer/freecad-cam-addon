# SPDX-License-Identifier: LGPL-2.1-or-later
"""A fingerprint of a shape that survives saving, reopening and recomputing.

OpenCascade's hashCode only holds within one process, and a checksum of rounded coordinates flips
when a coordinate sits exactly on a rounding border (1/64 inch = 0.396875 mm at five decimals) and
the file stores it one bit differently. So this fingerprint is a handful of numbers that change
smoothly with the shape and are compared with a tolerance: counts, volume, area and sums of sines
over all corner points in fixed directions. A moved hole changes them even though volume, area and
bounding box stay the same; noise in the last digits does not.

Runs without the user interface.
"""

import hashlib
from collections import OrderedDict

import numpy as np

# Fixed wave vectors (rad/mm) and phases: no two corners of an ordinary part cancel out in all.
_WAVES = np.random.RandomState(1226).normal(0.0, 0.45, (12, 3))
_PHASES = np.linspace(0.3, 5.9, 12)

_REMEMBERED = OrderedDict()  # hashCode -> (shape, kept so that its hashCode stays its own, numbers)
REMEMBERED_AT_MOST = 16


def signature(shape):
    """[faces, edges, corners, volume, area, 12 sums] of a Part.Shape, once per shape. None for an
    empty shape."""
    if shape is None or shape.isNull():
        return None
    code = shape.hashCode()
    entry = _REMEMBERED.get(code)
    if entry is not None and entry[0].isSame(shape):
        _REMEMBERED.move_to_end(code)
        return entry[1]
    numbers = _calculate(shape)
    _REMEMBERED[code] = (shape, numbers)
    while len(_REMEMBERED) > REMEMBERED_AT_MOST:
        _REMEMBERED.popitem(last=False)
    return numbers


def _calculate(shape):
    from . import stl_teil

    try:
        mesh = stl_teil.netz_fuer(shape)
    except Exception:  # noqa: BLE001 – then OpenCascade does it
        mesh = None
    if mesh is not None and len(
        mesh[1]
    ):  # a body made from an STL: 68,000 faces, 30 ms instead of s
        corners, triangles = mesh[0], mesh[1]
        a, b, c = (corners[triangles[:, k]] for k in range(3))
        cross = np.cross(b - a, c - a)
        volume = float(np.einsum("ij,ij->i", a, cross).sum() / 6.0)
        area = float(np.linalg.norm(cross, axis=1).sum() / 2.0)
        faces, edges = len(triangles), len(triangles) * 3 // 2
    else:
        corners = np.array([(v.X, v.Y, v.Z) for v in shape.Vertexes], dtype=float).reshape(-1, 3)
        volume, area = float(shape.Volume), float(shape.Area)
        faces, edges = shape.countElement("Face"), shape.countElement("Edge")
    sums = np.zeros(len(_PHASES))
    for start in range(0, len(corners), 20000):
        sums += np.sin(corners[start : start + 20000] @ _WAVES.T + _PHASES).sum(axis=0)
    return [faces, edges, len(corners), volume, area, *(float(s) for s in sums)]


def same(a, b):
    """Do two signatures belong to the same shape – up to noise in the last digits?"""
    if a is None or b is None or len(a) != len(b):
        return a is None and b is None
    if [round(x) for x in a[:3]] != [round(x) for x in b[:3]]:
        return False
    for x, y in zip(a[3:5], b[3:5], strict=True):
        if abs(x - y) > 1e-3 + 1e-7 * max(abs(x), abs(y)):
            return False
    allowed = 1e-5 + 1e-6 * float(a[2]) ** 0.5
    return all(abs(x - y) <= allowed for x, y in zip(a[5:], b[5:], strict=True))


def key(shape):
    """The signature as a short text, for dictionaries. The sums are not round numbers, so none
    sits on a rounding border."""
    numbers = signature(shape)
    if numbers is None:
        return ""
    text = " ".join(str(round(x)) for x in numbers[:3])
    text += " " + " ".join(f"{x + 0.0:.3f}" for x in numbers[5:])
    return hashlib.blake2b(text.encode(), digest_size=8).hexdigest()
