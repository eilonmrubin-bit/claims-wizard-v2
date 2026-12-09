"""Windows folders and Explorer, for the local desktop program."""

import ctypes
import subprocess
import threading
import time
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
    # Explorer opens behind the program's window (this background process may not give it the
    # foreground): find its window and bring it to the front
    threading.Thread(target=_raise_explorer, args=(path.parent.name,), daemon=True).start()
    return True


def _raise_explorer(folder_title: str) -> None:
    """Put the frontmost Explorer window titled folder_title in front (waits up to 5 s for it)."""
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def find() -> int | None:
            found: list[int] = []

            def visit(hwnd, _):
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls, 64)
                if cls.value == "CabinetWClass" and user32.IsWindowVisible(hwnd):
                    title = ctypes.create_unicode_buffer(512)
                    user32.GetWindowTextW(hwnd, title, 512)
                    if title.value.strip() == folder_title:
                        found.append(hwnd)
                        return False  # windows are listed front to back: the first is the newest
                return True

            user32.EnumWindows(enum_proc(visit), 0)
            return found[0] if found else None

        for _ in range(25):
            hwnd = find()
            if hwnd:
                break
            time.sleep(0.2)
        else:
            return
        time.sleep(0.2)  # let Explorer finish activating
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        # A background process may not take the foreground; sharing the input queue of the
        # foreground window's thread (the program's window) lets it
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        fg_thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
        own_thread = kernel32.GetCurrentThreadId()
        attached = bool(fg_thread) and fg_thread != own_thread and user32.AttachThreadInput(own_thread, fg_thread, True)
        try:
            user32.BringWindowToTop(hwnd)
            ok = user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(own_thread, fg_thread, False)
        if not ok:
            # Last resort: a key event also allows it (a bare Alt press and release)
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, 0x0002, 0)
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass  # the folder is open anyway, only not in front
