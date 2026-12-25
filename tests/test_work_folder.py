# SPDX-License-Identifier: LGPL-2.1-or-later
"""The folder of the workers' document copies (camaddon/work_folder.py) and what is deleted when.

- It lies in FreeCAD's cache folder on the disk, not in /tmp (memory on many Linux systems), and is
  gone after beenden().
- Closing a document deletes its copies – one that a job still names only once the job is done.
- sweep() removes what a killed process left behind, and nothing else: not the folder of a process
  that lives, nor one without a lock file, nor anything with another name or behind a link.
"""

import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import FreeCAD  # noqa: E402

from camaddon import nebenrechner as nr  # noqa: E402
from camaddon import work_folder  # noqa: E402

ADDON = str(pathlib.Path(__file__).resolve().parents[1])
cache = work_folder.cache_folder()
assert cache and os.path.isdir(cache), cache


def document(name):
    doc = FreeCAD.newDocument(name)
    doc.addObject("Part::Box", "Kasten")
    doc.recompute()
    return doc


# --- Copies on the disk, deleted with their document -----------------------------------------------
pool = nr.Nebenrechner(anzahl=1)
eins, zwei = document("Eins"), document("Zwei")
kopie, andere = pool.kopie(eins), pool.kopie(zwei)
assert os.path.realpath(kopie.pfad).startswith(os.path.realpath(cache)), kopie.pfad
assert pool.warten([pool.auftrag("nebenrechner", "_probe_dokument", kopie, "Kasten")])[0] > 0
wartet = pool.auftrag("nebenrechner", "_probe_dokument", kopie, "Kasten", dauer=0.5)
frisch = pool.kopie(eins)
assert frisch.pfad != kopie.pfad
FreeCAD.closeDocument(eins.Name)
assert not os.path.exists(frisch.pfad), "the copy of a closed document stays"
assert os.path.exists(kopie.pfad), "deleted although a job still needs it"
assert os.path.exists(andere.pfad), "the copy of another document was deleted"
assert pool.warten([wartet])[0] > 0
pool.give_memory_back()
assert not os.path.exists(kopie.pfad), "stays after its job is done"
# The next document of the same name: a path never means two documents.
eins = document("Eins")
assert pool.kopie(eins).pfad not in (kopie.pfad, frisch.pfad)
FreeCAD.closeDocument(eins.Name)
FreeCAD.closeDocument(zwei.Name)
assert not os.path.exists(andere.pfad)

# --- What a dead process leaves behind -----------------------------------------------------------
base = tempfile.mkdtemp(prefix="sweep-", dir=cache)
skript = os.path.join(base, "hold.py")
pathlib.Path(skript).write_text(
    f"""
import os, sys, time
sys.path.insert(0, {ADDON!r})
from camaddon import work_folder
work_folder.cache_folder = lambda: {base!r}
folder = work_folder.create()
os.makedirs(os.path.join(folder, "kopien"))
open(os.path.join(folder, "kopien", "Teil-1.FCStd"), "w").write("x" * 1000)
open(os.path.join({base!r}, "ready.txt"), "w").write(folder)
time.sleep(60)
""",
    encoding="utf-8",
)
prozess = subprocess.Popen(  # noqa: S603
    [nr.freecadcmd_pfad(), skript], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
ready = os.path.join(base, "ready.txt")
ende = time.monotonic() + 60
while time.monotonic() < ende and not (os.path.exists(ready) and os.path.getsize(ready)):
    time.sleep(0.1)
folder = pathlib.Path(ready).read_text()
assert os.path.dirname(folder) == base, folder

without_lock = os.path.join(base, work_folder.PREFIX + "alt")
foreign = os.path.join(base, "FreeCAD_Doc_1")
for other in (without_lock, foreign):
    os.makedirs(os.path.join(other, "kopien"))
pathlib.Path(foreign, work_folder.LOCK).write_text("")
if sys.platform != "win32":
    os.symlink(foreign, os.path.join(base, work_folder.PREFIX + "link"))

assert work_folder.sweep(base) == [], "swept the folder of a living process"
assert os.path.isfile(os.path.join(folder, "kopien", "Teil-1.FCStd"))
prozess.kill() if sys.platform == "win32" else prozess.send_signal(signal.SIGKILL)
prozess.wait()
assert os.path.isdir(folder), "nothing left behind – nothing to check"
assert work_folder.sweep(base) == [folder], "the folder of a dead process stays"
assert not os.path.exists(folder)
assert os.path.isdir(without_lock) and os.path.isfile(os.path.join(foreign, work_folder.LOCK))

# Our own, held by this very process, is never swept.
mine = pool._ordner
assert work_folder.sweep() == [] or os.path.isdir(mine)
assert os.path.isdir(mine) and os.path.isfile(os.path.join(mine, work_folder.LOCK))
pool.beenden()
assert not os.path.exists(mine), "the folder stays after the end of the pool"

# Without a cache folder to write to: the temporary folder, as before.
echt = work_folder.cache_folder
work_folder.cache_folder = lambda: None
try:
    temp = work_folder.create()
finally:
    work_folder.cache_folder = echt
assert os.path.dirname(temp) == tempfile.gettempdir() and os.path.isdir(temp)
work_folder.release(temp)
assert not os.path.exists(temp)

shutil.rmtree(base)
print("OK", os.path.basename(__file__))
