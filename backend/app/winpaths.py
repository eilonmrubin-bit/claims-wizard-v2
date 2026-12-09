"""Windows folders and Explorer, for the local desktop program."""

import ctypes
import subprocess
import sys
from pathlib import Path

# Known-folder ids (they follow OneDrive redirection, unlike Path.home() / "Desktop")
FOLDERID_DESKTOP = (0xB4BFCC3A, 0xDB2C, 0x424C, (0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41))


def known_folder(folder_id: tuple, fallback: Path) -> Path:
    if sys.platform != "win32":
        return fallback
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

        d1, d2, d3, d4 = folder_id
        fid = GUID(d1, d2, d3, (ctypes.c_ubyte * 8)(*d4))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
            path = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            return path
    except Exception:
        pass
    return fallback


def desktop_dir() -> Path:
    return known_folder(FOLDERID_DESKTOP, Path.home() / "Desktop")


def show_in_explorer(path: Path) -> bool:
    """Open the file's folder with the file selected. False when not on Windows."""
    if sys.platform != "win32":
        return False
    subprocess.Popen(["explorer", f"/select,{path}"])
    return True
