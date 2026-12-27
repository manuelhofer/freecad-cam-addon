# SPDX-License-Identifier: LGPL-2.1-or-later
"""The way from one operation to the next – one set of rules for the program (postprozessor) and for
“Check on the machine” (abfahren), so that the check drives what the machine will drive.

Manuel, 2026-12-27: „Übergänge … verketten … das muss perfektioniert werden … generell auch
Werkzeugwechsel, Wege usw., dass da nichts kaputt geht“.

The rules at a mill, tool along Z:

- Never sideways below the higher of the two heights: the one where the last operation ended and the
  one where the next begins. Up first, then across, then down (`travel_height`).
- Coming from the tool change point at the top: across first, then down (`across_then_down`) – no
  matter whether the tool was changed there or the part was measured.
- A longer tool that is put in where the spindle stands hangs lower by the difference: up by that
  much before the change.
- A tool change point without Z is not driven to: that would be sideways at working height.
- An operation without a word for the rotary axis is made for angle 0 (`rotary_zero`).

Commands are (name, {address: value}). Runs without FreeCAD.
"""

from itertools import islice

RAPID = ("G0", "G00")
FEED = ("G1", "G01")
ARC = ("G2", "G02", "G3", "G03")
CYCLES = ("G73", "G74", "G81", "G82", "G83", "G84", "G85", "G86", "G87", "G88", "G89")
ROTARY = ("A", "B", "C")
# What may stand between the first moves without changing what they mean (G91, G92 … would).
_HARMLESS = ("G17", "G21", "G40", "G49", "G54", "G80", "G90", "G94", "G98", "G99")


def drives_to_change_point(control, new_tool):
    """Does the program drive to the tool change point before an operation? With a new tool, and
    where every operation behind its label is a complete entry (GRBL and “labels off”: not)."""
    return bool(
        control.wechselpunkt and (new_tool or (control.marken and control.einstieg_je_marke))
    )


def _entry(commands):
    """(index of the first command with X or Y, [indices of the G0 with only Z before it]) – or
    None: the path does not begin with such rapids."""
    lead = []
    for i, (name, words) in enumerate(commands):
        g = name.upper()
        if g not in RAPID + FEED + ARC + CYCLES:
            if g.startswith(("(", "M")) or g in _HARMLESS:
                continue
            return None
        if g in ARC:
            return None
        axes = set(words) & {"X", "Y", "Z", *ROTARY}
        if axes & {"X", "Y"}:
            return i, lead
        if g not in RAPID or axes - {"Z"}:
            return None
        if axes:
            lead.append(i)
    return None


def begins_across(commands):
    """Does the path begin such that it can come from above its first point (`across_then_down`)?"""
    return _entry(commands) is not None


def z_first(commands):
    """[(Z, rapid?)] – a path that begins with a feed in Z only, before any X/Y: The program leaves it
    as it is, so these moves happen where the operation before ended. Empty: another beginning."""
    if _entry(commands) is not None:
        return []
    moves = []
    for name, words in commands:
        g = name.upper()
        if g not in RAPID + FEED + ARC + CYCLES:
            if g.startswith(("(", "M")) or g in _HARMLESS:
                continue
            return []
        axes = set(words) & {"X", "Y", "Z", *ROTARY}
        if axes & {"X", "Y"}:
            return moves
        if g not in RAPID + FEED or axes - {"Z"}:
            return []
        if axes:
            moves.append((float(words["Z"]), g in RAPID))
    return []


def entry_height(commands):
    """The height at which the path comes to its first point: the last “G0 Z” before X/Y, else the Z
    of that rapid itself; None: it says none."""
    entry = _entry(commands)
    if entry is None:
        return None
    first, lead = entry
    if lead:
        return float(commands[lead[-1]][1]["Z"])
    name, words = commands[first]
    return float(words["Z"]) if name.upper() in RAPID and "Z" in words else None


def travel_height(before, after, longer=0.0):
    """The height for the way across: the higher of the end before and the beginning after, plus
    what the new tool is longer. None without a known height before."""
    if before is None:
        return None
    return max(before, before if after is None else after) + max(longer, 0.0)


def across_then_down(commands, top=True):
    """The path, coming from above: X and Y first (with `top`, Z surely at the top of its travel,
    the rotary axis too), then Z down; without `top` the rotary axis turns last, on the safe height
    of the path. Everything else keeps its order; a path that does not begin with rapids to its
    first point stays as it is."""
    entry = _entry(commands)
    if entry is None:
        return commands
    first, lead = entry
    name, words = commands[first]
    rapid = name.upper() in RAPID
    if rapid and not lead and "Z" not in words:
        return commands
    across = {a: w for a, w in words.items() if a in ("X", "Y")}
    if rapid and top:
        across |= {a: w for a, w in words.items() if a in ROTARY}
    start = lead[0] if lead else first
    between = [c for k, c in enumerate(commands[start:first], start) if k not in lead]
    down = [commands[lead[-1]]] if lead else []
    if rapid:
        rest = {a: w for a, w in words.items() if a not in across}
        if top and "Z" in rest:
            down = []  # it goes down in one go
        down += [(name, rest)] if set(rest) - {"F"} else []
    else:
        down.append(commands[first])  # a feed move or a cycle: unchanged, from above its point
    return [*commands[:start], ("G0", across), *between, *down, *commands[first + 1 :]]


def up_then_across(commands):
    """The path, coming from below its entry height: a first rapid in X, Y and Z at once goes up
    first. “G0 Z”, then “G0 X Y” is already in that order; of several “G0 Z” (Waterline: up, down
    and up again) the last one stays."""
    entry = _entry(commands)
    if entry is None:
        return commands
    first, lead = entry
    if lead:
        return [c for i, c in enumerate(commands) if i not in lead[:-1]]
    name, words = commands[first]
    if name.upper() not in RAPID or "Z" not in words:
        return commands
    return [*commands[:first], (name, {"Z": words["Z"]}), *commands[first:]]


def across_then_in(commands):
    """The path at a lathe, X outside at the tool change point: “G0 X”, then “G0 X Z …” becomes all
    the other axes first, then X in – otherwise X goes in where Z still stands, beside the chuck.
    X and Z in one first rapid: the same, not obliquely in."""
    moves = [i for i, (name, _w) in enumerate(commands) if name.upper() in RAPID + FEED + ARC]
    if moves:
        name, words = commands[moves[0]]
        if name.upper() in RAPID and {"X", "Z"} <= set(words):
            along = {a: w for a, w in words.items() if a != "X"}
            split = [(name, along), (name, {"X": words["X"]})]
            return [*commands[: moves[0]], *split, *commands[moves[0] + 1 :]]
    if len(moves) < 2:
        return commands
    i, j = moves[:2]
    (name_i, words_i), (name_j, words_j) = commands[i], commands[j]
    if name_i.upper() not in RAPID or name_j.upper() not in RAPID:
        return commands
    if "X" not in words_i or not set(words_i) <= {"X", "F"} or "Z" not in words_j:
        return commands
    along = {a: w for a, w in words_j.items() if a not in ("X", "F")}
    into = [(name_i, dict(words_i))]
    if "X" in words_j and words_j["X"] != words_i["X"]:
        into.append((name_j, {"X": words_j["X"]}))
    return [*commands[:i], (name_j, along), *commands[i + 1 : j], *into, *commands[j + 1 :]]


def rotary_zero(angles, turn_height, z, top):
    """How the rotary axes turn to `angles` ({letter: target}) before the path, as (index, [the
    moves to put in there]): before anything else – at the top right away; otherwise up to
    `turn_height` first (safe for the part turning under the tool; no way across while the part is
    still turned), `z`: where Z stands now (None: unknown). Not put in here: A path with a word for
    the rotary axis gets no arcs fitted (bogenfit), and this one is a 3-axis path."""
    turn = ("G0", dict(angles))
    if top or turn_height is None or (z is not None and z >= turn_height - 1e-6):
        return 0, [turn]
    return 0, [("G0", {"Z": turn_height}), turn]


def put_in(commands, index, moves):
    """`commands` (also a generator) with `moves` before the command at `index`."""
    commands = iter(commands)
    yield from islice(commands, index)
    yield from moves
    yield from commands
