"""Windows folders and Explorer, for the local desktop program."""

import ctypes
import subprocess
import sys
from pathlib import Path

# Known-folder ids (they follow OneDrive redirection, unlike Path.home() / "Desktop")
FOLDERID_DESKTOP = (0xB4BFCC3A, 0xDB2C, 0x424C, (0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41))
FOLDERID_DOCUMENTS = (0xFDD39AD0, 0x238F, 0x46AF, (0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))

# Exported Word/Excel files go here (Documents\אשף התביעות)
EXPORTS_FOLDER_NAME = "אשף התביעות"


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


def documents_dir() -> Path:
    return known_folder(FOLDERID_DOCUMENTS, Path.home() / "Documents")


def exports_dir() -> Path:
    return documents_dir() / EXPORTS_FOLDER_NAME


def save_and_open(content: bytes, file_name: str) -> Path | None:
    """Save an exported file in the exports folder and open it in its program (Word/Excel).

    Written by this process, the file carries no "downloaded from the internet" mark, so Office
    opens it for editing (no Protected View). A same-named file is replaced; when it is open in
    Word/Excel (locked), the new one gets " (2)", " (3)"... None when not on Windows.
    """
    if sys.platform != "win32":
        return None
    folder = exports_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stem, suffix = Path(file_name).stem, Path(file_name).suffix
    path = folder / file_name
    for n in range(2, 100):
        try:
            path.write_bytes(content)
            break
        except PermissionError:
            path = folder / f"{stem} ({n}){suffix}"
    else:
        raise PermissionError(str(folder))
    import os
    os.startfile(path)  # type: ignore[attr-defined]
    return path


def show_in_explorer(path: Path) -> bool:
    """Open the file's folder with the file selected. False when not on Windows."""
    if sys.platform != "win32":
        return False
    subprocess.Popen(["explorer", f"/select,{path}"])
    return True
