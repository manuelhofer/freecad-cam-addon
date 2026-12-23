# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Operationen eines Jobs in der Reihenfolge, in der sie laufen – auch die in Untergruppen.

Seit dem Wochen-Build vom 23.12.2026 (FreeCAD-PR 32224) lassen sich Operationen im Job in Gruppen
sortieren. `job.Operations.Group` nennt dann nur die oberste Ebene: Wer dort liest, übersieht jede
Operation in einer Gruppe – im Materialstand, in der Kollisionsprüfung, im Programm. Deshalb liest
das Addon die Operationen nur noch hier."""


def _ist_gruppe(objekt):
    """Eine Gruppe hat Kinder, aber keine eigene Bahn (alte Sammel-Operationen haben beides)."""
    return hasattr(objekt, "Group") and not hasattr(objekt, "Path")


def _flach(gruppe):
    for objekt in getattr(gruppe, "Group", None) or []:
        if _ist_gruppe(objekt):
            yield from _flach(objekt)
        else:
            yield objekt


def operationen_von(job):
    """Alle Operationen des Jobs als neue Liste; leer ohne Job oder ohne Operationen."""
    return list(_flach(getattr(job, "Operations", None)))


def verschiebe_neben(job, operation, ziel, dahinter):
    """Setzt `operation` direkt vor oder hinter `ziel` – in dessen Gruppe, falls es in einer liegt."""
    von, nach = _gruppe_mit(job.Operations, operation), _gruppe_mit(job.Operations, ziel)
    if von is None or nach is None:
        return
    # Erst herausnehmen, dann einsetzen: Ein Objekt liegt nie in zwei Gruppen zugleich
    rest = [o for o in von.Group if o != operation]
    if von != nach:
        von.Group = rest
        rest = list(nach.Group)
    rest.insert(rest.index(ziel) + bool(dahinter), operation)
    nach.Group = rest


def _gruppe_mit(gruppe, operation):
    """Die Gruppe, in der `operation` unmittelbar liegt, sonst None."""
    kinder = list(gruppe.Group)
    if operation in kinder:
        return gruppe
    treffer = (_gruppe_mit(o, operation) for o in kinder if _ist_gruppe(o))
    return next((g for g in treffer if g is not None), None)


def job_von(operation):
    """Der Job, zu dem `operation` gehört – sie kann in Untergruppen stecken –, sonst None."""
    offen, gesehen = list(getattr(operation, "InList", None) or []), []
    while offen:
        oben = offen.pop(0)
        if any(oben is g for g in gesehen):
            continue
        gesehen.append(oben)
        if operation in operationen_von(oben):
            return oben
        if hasattr(oben, "Group"):
            offen.extend(getattr(oben, "InList", None) or [])
    return None
