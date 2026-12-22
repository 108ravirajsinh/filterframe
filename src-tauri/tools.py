"""Locate bundled helper binaries (ffmpeg, ffprobe).

Lookup order:
  1. Next to the running program. When frozen by PyInstaller this is the
     folder that holds sidecar.exe, which is where Tauri puts bundled
     binaries. When run as plain `python sidecar.py` it is this folder.
  2. The system PATH (dev machines with FFmpeg installed).
"""
import os
import shutil
import sys


def _app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def find_tool(name):
    exe_name = name + ('.exe' if os.name == 'nt' else '')

    local = os.path.join(_app_dir(), exe_name)
    if os.path.isfile(local):
        return local

    on_path = shutil.which(name)
    if on_path:
        return on_path

    raise FileNotFoundError(
        f'{name} was not found. FilterFrame needs {exe_name} next to the '
        f'app, or installed and on PATH.'
    )
