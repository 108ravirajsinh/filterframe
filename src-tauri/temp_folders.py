"""Temp folders for frames and video pieces.

They hold pictures from the user's video, so none may stay behind. A normal run
deletes its own folder. If the app is closed or crashes in the middle, that never
happens, so the next start deletes what was left.
"""
import os
import shutil
import tempfile

PREFIX = 'filterframe_'
LOCK_NAME = 'in_use.lock'

_locks = {}


def make_temp_folder(kind=''):
    folder = tempfile.mkdtemp(prefix=PREFIX + kind)
    # Windows cannot rename a folder while a file in it is open. The open file
    # tells delete_leftovers() of another running copy to leave this one alone.
    _locks[folder] = open(os.path.join(folder, LOCK_NAME), 'w')
    return folder


def delete_temp_folder(folder):
    lock = _locks.pop(folder, None)
    if lock:
        lock.close()
    shutil.rmtree(folder, ignore_errors=True)


def delete_leftovers():
    """Delete folders of earlier runs that were stopped. Returns how many."""
    root = tempfile.gettempdir()
    deleted = 0
    for name in os.listdir(root):
        folder = os.path.join(root, name)
        if not name.startswith(PREFIX) or not os.path.isdir(folder):
            continue
        unused = folder if name.endswith('_old') else folder + '_old'
        try:
            os.rename(folder, unused)
        except OSError:
            continue  # still in use
        shutil.rmtree(unused, ignore_errors=True)
        deleted += 1
    return deleted
