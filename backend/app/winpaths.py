"""Windows folders and Explorer, for the local desktop program."""

import ctypes
import json
import os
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


class FileInUse(Exception):
    """The file must be replaced but Word/Excel holds it open."""


def _exports_index_file() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "exports.json"


def _read_index() -> dict:
    try:
        data = json.loads(_exports_index_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_index(index: dict) -> None:
    try:
        f = _exports_index_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass  # next time the file is made again, nothing worse


def save_export(content: bytes, file_name: str, fingerprint: str, folder: Path,
                owner: str | None = None) -> tuple[Path, str]:
    """Put an export in folder, reusing the file already there when nothing changed.

    fingerprint identifies what the file was made from (case data + program version). Answers
    (path, status): "existing" when the file of this name was made from the same data (kept as is,
    with any edits the user made in it), "replaced" when it was made from other data, "created"
    when there was none. Raises FileInUse when it must be replaced but is open in Word/Excel.

    owner names the client and the kind of file ("<case id>|claim"). A client keeps one file of
    each kind (user, 11.12.2026): when its new file has another name (a name was filled or
    changed), the previous one is deleted. A previous file that is open stays.
    """
    folder.mkdir(parents=True, exist_ok=True)
    index = _read_index()
    owners = index.get(_OWNERS) if isinstance(index.get(_OWNERS), dict) else {}
    path = folder / file_name
    if owner:
        # Safeguard (user, 11.12.2026): a file that belongs to another client is never opened or
        # overwritten for this one. Two clients with the same names get the client's internal
        # number in the file name instead.
        case_id = owner.split("|", 1)[0]
        if any(o != owner and str(p).lower() == str(path).lower() for o, p in owners.items()):
            path = folder / f"{Path(file_name).stem} ({case_id[:8]}){Path(file_name).suffix}"
    key = str(path).lower()
    if path.is_file() and index.get(key) == fingerprint:
        status = "existing"
    else:
        status = "replaced" if path.exists() else "created"
        tmp = folder / f"~{os.getpid()}-{path.name}.tmp"
        tmp.write_bytes(content)
        try:
            os.replace(tmp, path)
        except PermissionError:
            tmp.unlink(missing_ok=True)
            raise FileInUse(path.name)
        index[key] = fingerprint
    if owner:
        prev = owners.get(owner)
        if prev and str(prev).lower() != key:
            try:
                Path(prev).unlink(missing_ok=True)
                index.pop(str(prev).lower(), None)
            except OSError:
                pass  # open in Word/Excel: it stays
        # The new name now belongs to this client only
        for o, p in list(owners.items()):
            if o != owner and str(p).lower() == key:
                del owners[o]
        owners[owner] = str(path)
        index[_OWNERS] = owners
    _write_index(index)
    return path, status


_OWNERS = "__owners__"   # exports index: owner ("<case id>|<kind>") -> path of its file


def save_and_open(content: bytes, file_name: str, fingerprint: str, owner: str | None = None) -> tuple[Path, str] | None:
    """Save an exported file in the exports folder (see save_export) and open it in Word/Excel.

    Written by this process, the file carries no "downloaded from the internet" mark, so Office
    opens it for editing (no Protected View). None when not on Windows.
    """
    if sys.platform != "win32":
        return None
    path, status = save_export(content, file_name, fingerprint, exports_dir(), owner)
    os.startfile(path)  # type: ignore[attr-defined]
    return path, status


def show_in_explorer(path: Path) -> bool:
    """Open the file's folder with the file selected, in front of the program, at a moderate size
    in the middle of the screen. False when not on Windows."""
    if sys.platform != "win32":
        return False
    try:
        before = set(_explorer_windows())
        app_hwnd = ctypes.windll.user32.GetForegroundWindow()  # the program's window (the click was there)
    except Exception:
        before, app_hwnd = set(), 0
    # One command line, the path in its own quotes: a list argument would be quoted whole
    # ("/select,C:\\...") when the path has spaces, and Explorer then opens Documents with an error
    subprocess.Popen(f'explorer /select,"{path}"')
    threading.Thread(target=_place_explorer, args=(before, path.parent.name, app_hwnd), daemon=True).start()
    return True


def _explorer_windows() -> list[int]:
    """Visible Explorer folder windows, front to back."""
    from ctypes import wintypes
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    found: list[int] = []

    def visit(hwnd, _):
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value == "CabinetWClass" and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(visit), 0)
    return found


def _window_title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, 512)  # type: ignore[attr-defined]
    return buf.value


def _find_explorer(before: set[int], folder_title: str) -> int | None:
    """The Explorer window that opened: a new one, else one already showing the folder.

    The title is not compared exactly: Windows 11 adds " - File Explorer" (in the Windows language)
    and with tabs it can name another tab.
    """
    windows = _explorer_windows()
    new = [h for h in windows if h not in before]
    if new:
        return new[0]
    for h in windows:
        if folder_title in _window_title(h):
            return h
    return None


def _target_rect(app_hwnd: int, hwnd: int) -> tuple[int, int, int, int]:
    """A moderate window (about 1000 x 640 at 100% scaling, at most 70% of the screen), centred on
    the program's screen, in physical pixels: the program stays visible around it."""
    from ctypes import wintypes
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    user32.MonitorFromWindow.restype = wintypes.HMONITOR  # a 64-bit handle, not an int
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
    monitor = user32.MonitorFromWindow(app_hwnd or hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    user32.GetMonitorInfoW(monitor, ctypes.byref(info))
    work = info.rcWork
    ww, wh = work.right - work.left, work.bottom - work.top
    try:
        scale = (user32.GetDpiForWindow(hwnd) or 96) / 96
    except Exception:
        scale = 1.0
    w = min(int(1000 * scale), int(ww * 0.7))
    h = min(int(640 * scale), int(wh * 0.7))
    return work.left + (ww - w) // 2, work.top + (wh - h) // 2, w, h


def _place_explorer(before: set[int], folder_title: str, app_hwnd: int) -> None:
    """Wait for the Explorer window (up to 6 s), size it, centre it and put it in front."""
    try:
        from ctypes import wintypes
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        # Physical pixels on every screen (the program's process may run DPI-unaware at 125%)
        try:
            user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
        except Exception:
            pass
        hwnd = None
        for i in range(30):
            time.sleep(0.2)
            new = [h for h in _explorer_windows() if h not in before]
            hwnd = new[0] if new else (_find_explorer(before, folder_title) if i >= 8 else None)
            if hwnd:
                break
        if not hwnd:
            print("explorer: window not found", file=sys.stderr)
            return

        # Handles as HWND: a plain -1 goes as a 32-bit int, which 64-bit Windows refuses as an
        # invalid handle (error 1400), and the window then keeps its size (seen on the user's PC)
        SW_RESTORE, HWND_TOPMOST, HWND_NOTOPMOST = 9, wintypes.HWND(-1), wintypes.HWND(-2)
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW, SWP_NOACTIVATE = 0x2, 0x1, 0x40, 0x10

        def place() -> None:
            if user32.IsIconic(hwnd) or user32.IsZoomed(hwnd):
                user32.ShowWindow(hwnd, SW_RESTORE)
            x, y, w, h = _target_rect(app_hwnd, hwnd)
            # Topmost and back: always allowed, and puts it above the program even when Windows
            # refuses to hand it the keyboard focus
            if not user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y, w, h, SWP_SHOWWINDOW | SWP_NOACTIVATE):
                print(f"explorer: SetWindowPos failed ({kernel32.GetLastError()})", file=sys.stderr)
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

        def activate() -> bool:
            if user32.GetForegroundWindow() == hwnd:
                return True
            fg_thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
            own_thread = kernel32.GetCurrentThreadId()
            attached = bool(fg_thread) and fg_thread != own_thread and user32.AttachThreadInput(own_thread, fg_thread, True)
            try:
                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)
            finally:
                if attached:
                    user32.AttachThreadInput(own_thread, fg_thread, False)
            if user32.GetForegroundWindow() != hwnd:
                user32.SwitchToThisWindow(hwnd, True)
            return user32.GetForegroundWindow() == hwnd

        time.sleep(0.15)  # Explorer applies its remembered size as the window opens
        place()
        activate()
        # Explorer can still restore its remembered (maximized) size a moment later: check again
        for _ in range(10):
            time.sleep(0.25)
            x, y, w, h = _target_rect(app_hwnd, hwnd)
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if user32.IsZoomed(hwnd) or abs(r.right - r.left - w) > 8 or abs(r.bottom - r.top - h) > 8:
                place()
            if user32.GetForegroundWindow() != hwnd:
                activate()
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        print(f"explorer: {_window_title(hwnd)!r} at {r.left},{r.top} {r.right - r.left}x{r.bottom - r.top}"
              f" target {_target_rect(app_hwnd, hwnd)} front={user32.GetForegroundWindow() == hwnd}",
              file=sys.stderr)
    except Exception as e:
        print(f"explorer: {e!r}", file=sys.stderr)  # the folder is open anyway, only not placed
