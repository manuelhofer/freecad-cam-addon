# SPDX-License-Identifier: LGPL-2.1-or-later
"""The base class of all operations of the add-on: FreeCAD's ObjectOp that knows which part it was
calculated from (modellstand) and never calculates with faces that are no longer the chosen ones."""

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import modellstand as ms
from .job_operationen import job_von
from .modellstand import choose as choose_faces  # noqa: F401 – for the operations


class Operation(PathOp.ObjectOp):
    def execute(self, obj):
        job = job_von(obj) if obj.Active else None
        if job is None or not getattr(job, "Model", None) or not job.Model.Group:
            return super().execute(obj)
        if not ms.follow(obj, job):
            FreeCAD.Console.PrintWarning(ms.text(obj) + "\n")
            obj.Path = Path.Path("(faces not found)")
            return None
        self.commandlist = None  # super().execute() sets it when it really calculates
        result = super().execute(obj)
        if self.commandlist:
            ms.remember(obj, job)
        return result

    def opOnChanged(self, obj, prop):
        ms.chosen(obj, prop)
