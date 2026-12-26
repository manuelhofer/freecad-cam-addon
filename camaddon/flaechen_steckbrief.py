# SPDX-License-Identifier: LGPL-2.1-or-later
"""Finds a chosen face again after the part was changed.

Operations remember their faces by number (“Face7”). A new fillet or hole renumbers them, and the
same name then means another face – the wrong pocket would be milled. So each operation also stores a
description of its faces: kind and position of the surface, its box, the surfaces of its neighbours,
and the other faces of the old part that could be mistaken for it. With that a face is recognised in
the changed part, or it is reported as lost. It is never guessed:

  same     the surface and its box are unchanged
  resized  the same surface, overlapping the old box – a wall of a pocket that became deeper –, no
           second candidate, and every other face of that surface is still there as well: if a row
           of equal pockets is shifted by more than their width, each floor comes to rest on the
           place of its neighbour, and the one at the end has none left. The same for a hole of
           which a twin moved: with another depth it could be that twin
  moved    the same kind and direction with most of its neighbours unchanged – the floor of that
           pocket – and no second candidate; holes that moved are matched as a set, as long as all of
           them belong to the operation

Faces that already existed beside the chosen one are never candidates: if the chosen face was
deleted, its twin must not take its place. Runs without the user interface.
"""

from collections import OrderedDict

LINEAR = 1e-4  # mm – positions this close are the same
ANGULAR = 1e-6  # components of a direction
BOX = 1e-3  # mm – boxes this close are the same (curved faces: OpenCascade's own tolerance)
ROUND = ("Cylinder", "Cone", "Sphere", "Toroid")  # direction and radius say a lot by themselves
RIVALS_AT_MOST = 200  # beyond that a moved face (or one on the same surface) is not looked for

_REMEMBERED = OrderedDict()  # hashCode -> (shape, _Part)
_REMEMBERED_AT_MOST = 6


# --- Describing ---------------------------------------------------------------------------------


def _numbers(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def _straight(direction):
    """An axis has no sign: the first component that is not zero is made positive."""
    for value in direction:
        if abs(value) > 1e-7:
            return [-c for c in direction] if value < 0 else direction
    return direction


def _foot(point, direction):
    """The point of the line closest to the origin."""
    t = sum(p * d for p, d in zip(point, direction, strict=True))
    return [p - t * d for p, d in zip(point, direction, strict=True)]


def _outward(face):
    """+1 or −1: which side of its surface the face shows to the outside (hole or pin)."""
    return 1.0 if face.Orientation == "Forward" else -1.0


def _surface(face):
    """(kind, direction numbers, position numbers): `kind` and direction stay when the face is
    moved, the position does not."""
    surface = face.Surface
    kind = type(surface).__name__
    if kind == "Plane":
        side = _outward(face)
        normal = [side * c for c in _numbers(surface.Axis)]
        distance = sum(n * p for n, p in zip(normal, _numbers(surface.Position), strict=True))
        return kind, normal, [distance]
    if kind == "Cylinder":
        axis = _straight(_numbers(surface.Axis))
        return (
            kind,
            [*axis, float(surface.Radius), _outward(face)],
            _foot(_numbers(surface.Center), axis),
        )
    if kind == "Cone":
        axis = _straight(_numbers(surface.Axis))
        return kind, [*axis, abs(float(surface.SemiAngle)), _outward(face)], _numbers(surface.Apex)
    if kind == "Sphere":
        return kind, [float(surface.Radius), _outward(face)], _numbers(surface.Center)
    if kind == "Toroid":
        axis = _straight(_numbers(surface.Axis))
        sizes = [float(surface.MajorRadius), float(surface.MinorRadius), _outward(face)]
        return kind, [*axis, *sizes], _numbers(surface.Center)
    return kind, [], _box(face)  # a free-form face: only recognised where it was


def _curve(edge):
    curve = edge.Curve
    kind = type(curve).__name__
    if kind in ("Line", "LineSegment"):
        direction = _straight(_numbers(edge.tangentAt(edge.FirstParameter)))
        return "Line", direction, _foot(_numbers(edge.Vertexes[0].Point), direction)
    if kind == "Circle":
        axis = _straight(_numbers(curve.Axis))
        return kind, [*axis, float(curve.Radius)], _numbers(curve.Center)
    return kind, [], _box(edge)


def _box(element):
    b = element.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


class _Part:
    """The faces and edges of a shape, described when they are asked for."""

    def __init__(self, shape):
        self.elements = {"Face": shape.Faces, "Edge": shape.Edges}
        self._surfaces = {}
        self._boxes = {}
        self._neighbours = None

    def names(self, sort):
        return [f"{sort}{i + 1}" for i in range(len(self.elements[sort]))]

    def element(self, name):
        sort, number = name[:4], name[4:]
        if sort not in self.elements or not number.isdigit():
            return None
        number = int(number) - 1
        return self.elements[sort][number] if 0 <= number < len(self.elements[sort]) else None

    def surface(self, name):
        if name not in self._surfaces:
            element = self.element(name)
            self._surfaces[name] = _surface(element) if name[:4] == "Face" else _curve(element)
        return self._surfaces[name]

    def box(self, name):
        if name not in self._boxes:
            self._boxes[name] = _box(self.element(name))
        return self._boxes[name]

    def neighbours(self, name):
        """The names of the faces that share an edge with it."""
        if self._neighbours is None:
            by_edge = {}
            own = []
            for i, face in enumerate(self.elements["Face"]):
                codes = [edge.hashCode() for edge in face.Edges]
                own.append(codes)
                for code in codes:
                    by_edge.setdefault(code, []).append(i)
            self._neighbours = [
                sorted({f"Face{j + 1}" for code in codes for j in by_edge[code] if j != i})
                for i, codes in enumerate(own)
            ]
        if name[:4] == "Face":
            return self._neighbours[int(name[4:]) - 1]
        code = self.element(name).hashCode()
        return [
            f"Face{i + 1}"
            for i, face in enumerate(self.elements["Face"])
            if any(edge.hashCode() == code for edge in face.Edges)
        ]


def _part(shape):
    code = shape.hashCode()
    entry = _REMEMBERED.get(code)
    if entry is None or not entry[0].isSame(shape):
        entry = (shape, _Part(shape))
        _REMEMBERED[code] = entry
        while len(_REMEMBERED) > _REMEMBERED_AT_MOST:
            _REMEMBERED.popitem(last=False)
    _REMEMBERED.move_to_end(code)
    return entry[1]


def box(shape, name):
    """[x, y, z from, x, y, z to] of a face or edge."""
    return _part(shape).box(name)


def supported(shape):
    """Can faces be described? Not on a body made from an STL: each triangle is a face, and a
    changed STL is another file."""
    from . import stl_teil

    try:
        return stl_teil.daten(shape) is None
    except Exception:  # noqa: BLE001 – then it is none
        return True


def describe(shape, names):
    """{name: description} of the faces (and edges) `names` – ready for JSON. Unknown names are
    left out."""
    part = _part(shape)
    result = {}
    for name in names:
        if name in result or part.element(name) is None:
            continue
        kind, size, place = part.surface(name)
        around = [part.surface(n) for n in part.neighbours(name)]
        on_surface, elsewhere = [], []
        for other in part.names(name[:4]):
            surface = part.surface(other)
            if other == name or not _same_kind(surface, (kind, size, place)):
                continue
            near = _near(part, other, around)
            if _same_place(surface, (kind, size, place)):
                on_surface.append([*surface[1:], part.box(other), near])
            elif near:
                elsewhere.append([*surface[1:], part.box(other), near])
        result[name] = {
            "kind": kind,
            "size": size,
            "place": place,
            "box": part.box(name),
            "around": [list(s) for s in around],
            "on_surface": on_surface if len(on_surface) <= RIVALS_AT_MOST else None,
            "elsewhere": elsewhere if len(elsewhere) <= RIVALS_AT_MOST else None,
        }
    return result


# --- Comparing ----------------------------------------------------------------------------------


def _close(a, b, tolerance):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b, strict=True))


def _same_kind(a, b):
    """The same kind of surface with the same direction and size?"""
    return a[0] == b[0] and _close(a[1], b[1], LINEAR if a[0] != "Plane" else ANGULAR)


def _same_place(a, b):
    return _close(a[2], b[2], LINEAR)


def _overlap(a, b):
    """Do two boxes overlap – more than touch, in every direction in which both extend?"""
    extends = False
    for k in range(3):
        common = min(a[k + 3], b[k + 3]) - max(a[k], b[k])
        if min(a[k + 3] - a[k], b[k + 3] - b[k]) > BOX:
            if common <= BOX:
                return False
            extends = True
        elif common < -BOX:
            return False
    return extends


def _near(part, name, around):
    """Does `name` have most of the surfaces `around` as neighbours – the round ones half of them?"""
    if not around:
        return False
    now = [part.surface(n) for n in part.neighbours(name)]
    shared = sum(any(_same_kind(s, n) and _same_place(s, n) for n in now) for s in around)
    if part.surface(name)[0] in ROUND:
        return 2 * shared >= len(around)
    return 2 * shared > len(around)


def find(shape, descriptions):
    """({old name: new name}, [lost names]) of the described faces in `shape`."""
    part = _part(shape)
    found, lost = {}, []
    moved = {}  # old name -> candidates further away
    own = {tuple(old["box"]) for old in descriptions.values()}
    for name, old in descriptions.items():
        surface = (old["kind"], old["size"], old["place"])
        alike = [
            n
            for n in (_with_first(part, name) if part.element(name) else part.names(name[:4]))
            if _same_kind(part.surface(n), surface)
        ]
        here = [n for n in alike if _same_place(part.surface(n), surface)]
        same = next((n for n in here if _close(part.box(n), old["box"], BOX)), None)
        if same is not None:
            found[name] = same
            continue
        on_surface, elsewhere = old["on_surface"], old["elsewhere"]
        resized = [n for n in here if _overlap(part.box(n), old["box"])]
        if on_surface is not None:
            resized = [n for n in resized if not _taken(part, n, on_surface)]
            if (
                len(resized) == 1
                and _all_there(part, here, on_surface, resized[0])
                and not _twin_moved(part, old, alike, here, own)
            ):
                found[name] = resized[0]
                continue
        lost.append(name)
        if resized or on_surface is None or elsewhere is None:
            continue
        near = [r for r in on_surface + elsewhere if r[3]]
        candidates, gone = _further_away(part, old, alike, here, near)
        if not any(_like_a_twin(part, n, old, near, own) for n in candidates):
            moved[name] = (candidates, gone)
    _match_sets(descriptions, moved, found, lost)
    # Two old faces must not end on the same new one.
    news = list(found.values())
    for name in [n for n in found if news.count(found[n]) > 1]:
        del found[name]
        lost.append(name)
    return found, lost


def _further_away(part, old, alike, here, near):
    """(faces at a new place that could be the old one, the twins `near` that vanished as well: the
    new faces could be theirs)."""
    gone = [
        r
        for r in near
        if not any(_is_rival(part, n, r) and _overlap(part.box(n), r[2]) for n in alike)
    ]
    candidates = [
        n
        for n in alike
        if n not in here
        and _near(part, n, old["around"])
        and not any(_is_rival(part, n, r) and _overlap(part.box(n), r[2]) for r in near)
    ]
    return candidates, gone


def _twin_moved(part, old, alike, here, own):
    """Did a twin that does not belong to the operation (`own`: the boxes of its faces) vanish
    while a new one appeared elsewhere? Then either could have come to rest here."""
    twins = [r for r in old["elsewhere"] or () if r[3] and tuple(r[2]) not in own]
    return bool(twins) and all(_further_away(part, old, alike, here, twins))


def _like_a_twin(part, name, old, twins, own):
    """Is `name` not as long as the old face, but just as long as a twin that does not belong to
    the operation? Then it is that one, or nobody knows."""

    def extent(b):
        return [b[k + 3] - b[k] for k in range(3)]

    size = extent(part.box(name))
    return not _close(size, extent(old["box"]), BOX) and any(
        _close(size, extent(r[2]), BOX) for r in twins if tuple(r[2]) not in own
    )


def _taken(part, name, rivals):
    """Is `name` one of these other faces of the old part, unchanged?"""
    return any(_close(part.box(name), r[2], BOX) for r in rivals)


def _all_there(part, here, rivals, claimed):
    """Is there a face of its own, besides `claimed`, for every other old face of this surface?
    `here`: the faces on the surface now."""
    free = [n for n in here if n != claimed and not _taken(part, n, rivals)]
    choices = [
        [n for n in free if _overlap(part.box(n), r[2])]
        for r in rivals
        if not any(_close(part.box(n), r[2], BOX) for n in here)
    ]
    owner = {}  # new face -> index of the old one

    def place(k, seen):
        for n in choices[k]:
            if n not in seen:
                seen.add(n)
                if n not in owner or place(owner[n], seen):
                    owner[n] = k
                    return True
        return False

    return all(place(k, set()) for k in range(len(choices)))


def _is_rival(part, name, rival):
    """Does the face `name` lie on the surface of `rival` (same size and place)?"""
    kind, size, place = part.surface(name)
    tolerance = LINEAR if kind != "Plane" else ANGULAR
    return _close(size, rival[0], tolerance) and _close(place, rival[1], LINEAR)


def _with_first(part, name):
    """All names of its sort, the old name first: usually it still is that one."""
    return [name, *(n for n in part.names(name[:4]) if n != name)]


def _match_sets(descriptions, moved, found, lost):
    """Moved faces: as many new candidates as faces that vanished, and all of those belong to this
    operation – then the set is certain, whichever is which."""
    groups = {}
    for name, (candidates, gone) in moved.items():
        own = [descriptions[n] for n in moved if n != name]
        if all(any(_close(r[2], o["box"], BOX) for o in own) for r in gone):
            groups.setdefault(tuple(sorted(candidates)), []).append((name, len(gone) + 1))
    for candidates, members in groups.items():
        names = [name for name, _count in members]
        others = {n for other in groups if other != candidates for n in other}
        if (
            len(candidates) == len(names)
            and all(count == len(names) for _name, count in members)
            and not others & set(candidates)
            and not set(candidates) & set(found.values())
        ):
            for name, new in zip(names, candidates, strict=True):
                found[name] = new
                lost.remove(name)
