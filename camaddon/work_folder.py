# SPDX-License-Identifier: LGPL-2.1-or-later
"""The folder in which the pool of workers keeps its document copies (nebenrechner.py).

It lies in FreeCAD's cache folder, on the disk: /tmp is memory on many Linux systems, and the copies
of a large part (24 MB each for an STL with 68,242 faces, up to three per document) stayed there.

FreeCAD can crash, and nobody tidies the cache folder. So whoever starts next removes what a dead
process left behind (sweep) – only folders of our own, and only if their process is proven dead: It
holds a lock on a file in its folder for as long as it lives; the system releases the lock when the
process ends, however that happens. The process number would prove nothing: it may belong to another
program by now, and inside Flatpak every program counts for itself. A folder without that file, or
one whose lock cannot be tried, stays.
"""

import contextlib
import os
import shutil
import sys
import tempfile

PREFIX = "camaddon-nebenrechner-"
LOCK = "in_use.lock"
_held = {}  # folder -> its open, locked file


def cache_folder():
    """FreeCAD's cache folder, or None if there is none to write to."""
    import FreeCAD

    try:
        folder = FreeCAD.getUserCachePath()
        os.makedirs(folder, exist_ok=True)
    except (AttributeError, OSError):
        return None
    return folder if os.access(folder, os.W_OK) else None


def _try_lock(file):
    """Locks the open file without waiting; OSError if another process holds it."""
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def create():
    """A new folder, held until release() – in the cache folder, else in the temporary one."""
    base = cache_folder()
    for place in (base, base, None):
        try:
            folder = tempfile.mkdtemp(prefix=PREFIX, dir=place)
        except OSError:
            continue
        if _hold(folder):
            return folder
    return tempfile.mkdtemp(prefix=PREFIX)


def _hold(folder):
    """Locks the folder. False (and it is gone) if that does not work: another process, sweeping
    just now, took it for a leftover, or the drive knows no locks."""
    path = os.path.join(folder, LOCK)
    file = None
    try:
        file = open(path, "a+b")  # noqa: SIM115 – stays open, the lock hangs on it
        _try_lock(file)
        if not os.path.exists(path):
            raise OSError("swept away")
    except OSError:
        if file is not None:
            file.close()
        shutil.rmtree(folder, ignore_errors=True)
        return False
    _held[folder] = file
    return True


def release(folder):
    """The pool has ended: its folder goes."""
    file = _held.pop(folder, None)
    if file is not None:
        file.close()  # before deleting: Windows does not delete an open file
    shutil.rmtree(folder, ignore_errors=True)


def sweep(base=None):
    """Removes the folders that dead processes left in the cache folder; returns their paths."""
    base = base or cache_folder()
    gone = []
    try:
        entries = [e for e in os.scandir(base) if e.name.startswith(PREFIX)] if base else []
    except OSError:
        return gone
    for entry in entries:
        path = os.path.join(entry.path, LOCK)
        if entry.path in _held or not entry.is_dir(follow_symlinks=False):
            continue
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, "r+b") as file:
                _try_lock(file)
                _empty(entry.path)
            # Its lock file last: if something else could not be deleted, the next one tries again.
            if os.listdir(entry.path) == [LOCK]:
                os.remove(path)
                os.rmdir(entry.path)
                gone.append(entry.path)
        except OSError:
            continue  # its process lives, or it is not ours to delete
    return gone


def _empty(folder):
    """Deletes everything in the folder but the lock file."""
    for entry in list(os.scandir(folder)):
        if entry.name == LOCK:
            continue
        if entry.is_dir(follow_symlinks=False):
            shutil.rmtree(entry.path, ignore_errors=True)
        else:
            with contextlib.suppress(OSError):
                os.remove(entry.path)


def sweep_in_background():
    """At the start of FreeCAD, without keeping the window waiting."""
    import threading

    base = cache_folder()  # FreeCAD is asked here, in the main thread
    if base is not None:
        threading.Thread(target=sweep, args=(base,), name="camaddon-sweep", daemon=True).start()
