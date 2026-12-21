"""Desktop launcher for Claims Wizard.

Serves the built frontend and the API from one local server and shows them in
an app window of its own (Edge/Chrome app mode, no browser UI). Closing the
window stops the server. Used as the entry point for the packaged EXE (see
build_exe.bat and .github/workflows/release.yml), built without a console window.

Also: opens a case file given on the command line (double-click on a .ashaf file),
registers that file type for the current user, merges duplicate cases on start,
restarts into a downloaded update ("--after-update"), backs up the program's code every
Saturday night (source_backup.py, "--backup" from a scheduled task), and gives the window a sharp icon.
"""

import ctypes
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import json
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from app import case_folder, case_transfer, cases, source_backup, updates
from app.main import app
from app.hub import api as hub_api
from app.preferences import load_preferences, window_args

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"
TITLE = "אשף התביעות"
APP_ID = "ClaimsWizard.App"  # the taskbar groups and pins the program's window under this ID
# Invisible direction marks (LRM, RLM, embeddings, overrides, isolates)
_BIDI_MARKS = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"))


def _plain_title(title: str) -> str:
    """A window title without the direction marks Edge wraps around a right-to-left title."""
    return title.translate(_BIDI_MARKS).strip()


def _bundle_dir() -> Path:
    """Folder holding the bundled frontend (PyInstaller temp dir when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).parent.parent / "frontend"


def _user_dir() -> Path:
    """Folder the user sees: next to the EXE when frozen."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


def _documents_dir() -> Path:
    """The user's real Documents folder (follows OneDrive redirection)."""
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        fid = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
            path = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            return path
    except Exception:
        pass
    return Path.home() / "Documents"


def _cases_dir() -> Path:
    """One fixed folder for every copy of the program, wherever the EXE sits."""
    return _documents_dir() / "אשף התביעות" / "תיקים"


def _migrate_old_cases(target: Path) -> None:
    """Copy cases from the old per-EXE folder ("תיקים" next to the EXE) into the fixed folder.

    Copy only: nothing is deleted or overwritten, so running this on every start is safe.
    """
    old = _user_dir() / "תיקים"
    if not old.is_dir() or old.resolve() == target.resolve():
        return
    for case_file in old.glob("*.case"):
        dest = target / case_file.name
        if not dest.exists():
            shutil.copy2(case_file, dest)


def _profile_dir() -> Path:
    """Private browser profile, so the app window is its own process."""
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "window"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _show_error(message: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x10)


def _is_healthy() -> bool:
    try:
        with urllib.request.urlopen(f"{URL}/health", timeout=1) as resp:
            return resp.status == 200
    except OSError:
        return False


def _port_in_use() -> bool:
    """Check by binding, not connecting: on Windows a connect to a closed local port
    takes ~2 seconds to be refused, while a bind attempt answers immediately."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", PORT))
        except OSError:
            return True
    return False


def _find_app_browser() -> str | None:
    """Edge ships with Windows 10/11; Chrome is a fallback."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return shutil.which("msedge") or shutil.which("chrome")


def _window_open() -> bool:
    """The browser holds its profile lockfile exclusively while any window is open.

    The launched browser process may hand off to another one and exit at once,
    so the lockfile is a more reliable signal than the process handle.
    """
    lockfile = _profile_dir() / "lockfile"
    if not lockfile.exists():
        return False
    try:
        with open(lockfile, "a"):
            return False
    except OSError:
        return True


def _open_window(url: str = URL) -> bool:
    """Open the app window. Returns False if it fell back to a normal browser tab."""
    browser = _find_app_browser()
    if not browser:
        webbrowser.open(url)
        return False
    subprocess.Popen([
        browser,
        f"--app={url}",
        f"--user-data-dir={_profile_dir()}",
        "--no-first-run",
        "--no-default-browser-check",
        *window_args(load_preferences()),
    ])
    return True


class _Guid(ctypes.Structure):
    _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16), ("d4", ctypes.c_ubyte * 8)]


def _guid(text: str) -> _Guid:
    h = text.replace("-", "")
    return _Guid(int(h[0:8], 16), int(h[8:12], 16), int(h[12:16], 16), (ctypes.c_ubyte * 8)(*bytes.fromhex(h[16:])))


class _PropertyKey(ctypes.Structure):
    _fields_ = [("fmtid", _Guid), ("pid", ctypes.c_uint32)]


class _PropVariant(ctypes.Structure):
    # vt, 3 reserved words, then the value (a pointer for strings), padded to 16/24 bytes
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("pointer", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


class _WindowIcons:
    """Give the program's windows their icon at the exact size Windows draws it.

    Edge draws an app window's title-bar icon by resizing the page icon (favicon) itself,
    which blurs the pixel logo at 125%/150% display scale. Here each window gets the
    icon file's own image for its display scale, loaded by Windows, and the taskbar button
    takes the EXE's icon (see _taskbar_properties).
    Re-applied while the program runs, in case Edge sets its own icon again.
    """

    WM_GETICON, WM_SETICON = 0x007F, 0x0080
    ICON_SMALL, ICON_BIG = 0, 1
    SM_CXICON, SM_CXSMICON = 11, 49
    IMAGE_ICON, LR_LOADFROMFILE = 1, 0x0010

    def __init__(self, icon_file: Path) -> None:
        self.icon_file = str(icon_file)
        self.cache: dict[int, int] = {}
        self.disabled = sys.platform != "win32" or not icon_file.is_file()
        if self.disabled:
            return
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.SendMessageW.restype = wintypes.LPARAM
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self.user32 = user32
        self.shell32 = ctypes.windll.shell32
        self.shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        self.IID_IPropertyStore = _guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
        self.APP_USER_MODEL = _guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")
        self.marked: set[int] = set()
        # PKEY_AppUserModel_ID (5) first: a new ID makes the taskbar rebuild the button and
        # read the relaunch properties, RelaunchIconResource (3), RelaunchCommand (2) and
        # RelaunchDisplayNameResource (4). Only for the EXE: its path outlives this run.
        exe = sys.executable
        self.relaunch = (
            [(5, APP_ID), (3, f"{exe},0"), (2, f'"{exe}"'), (4, TITLE)] if getattr(sys, "frozen", False) else []
        )
        self.enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(self._visit)

    def _taskbar_properties(self, hwnd: int) -> None:
        """Taskbar button: Edge marks the window with a small icon file of its own and with
        itself as the command a pinned button runs. Point both at this program instead, so
        the taskbar draws the EXE's own icon at its size and a pinned button opens the program.
        """
        if not self.relaunch:
            return
        if hwnd in self.marked and not self._edge_changed(hwnd):
            return
        store = self._property_store(hwnd)
        if not store:
            return
        try:
            for pid, value in self.relaunch:
                self._set_string(store, pid, value)
            self._commit(store)
            self.marked.add(hwnd)
        finally:
            self._release(store)

    def _edge_changed(self, hwnd: int) -> bool:
        store = self._property_store(hwnd)
        if not store:
            return False
        try:
            return any(self._get_string(store, pid) != value for pid, value in self.relaunch[:2])
        finally:
            self._release(store)

    # --- IPropertyStore through its vtable (no COM package in the EXE) ---
    # IUnknown: 0 QueryInterface, 1 AddRef, 2 Release; then 3 GetCount, 4 GetAt,
    # 5 GetValue, 6 SetValue, 7 Commit
    def _method(self, store: int, index: int, *argtypes):
        vtable = ctypes.cast(ctypes.c_void_p(store), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtable[index])

    def _property_store(self, hwnd: int) -> int:
        store = ctypes.c_void_p()
        hr = self.shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(self.IID_IPropertyStore), ctypes.byref(store))
        return store.value if hr == 0 and store.value else 0

    def _release(self, store: int) -> None:
        self._method(store, 2)(store)

    def _commit(self, store: int) -> None:
        self._method(store, 7)(store)

    def _key(self, pid: int):
        return _PropertyKey(self.APP_USER_MODEL, pid)

    def _set_string(self, store: int, pid: int, value: str) -> None:
        var = _PropVariant()
        var.vt = 31  # VT_LPWSTR; SetValue copies the string
        text = ctypes.create_unicode_buffer(value)
        var.pointer = ctypes.cast(text, ctypes.c_void_p)
        key = self._key(pid)
        self._method(store, 6, ctypes.POINTER(_PropertyKey), ctypes.POINTER(_PropVariant))(
            store, ctypes.byref(key), ctypes.byref(var)
        )

    def _get_string(self, store: int, pid: int) -> str | None:
        var = _PropVariant()
        key = self._key(pid)
        hr = self._method(store, 5, ctypes.POINTER(_PropertyKey), ctypes.POINTER(_PropVariant))(
            store, ctypes.byref(key), ctypes.byref(var)
        )
        if hr != 0:
            return None
        try:
            return ctypes.wstring_at(var.pointer) if var.vt == 31 and var.pointer else None
        finally:
            ctypes.windll.ole32.PropVariantClear(ctypes.byref(var))

    def _icon(self, size: int) -> int:
        if size not in self.cache:
            self.cache[size] = self.user32.LoadImageW(
                None, self.icon_file, self.IMAGE_ICON, size, size, self.LR_LOADFROMFILE
            ) or 0
        return self.cache[size]

    def _size(self, metric: int, hwnd: int) -> int:
        try:
            dpi = self.user32.GetDpiForWindow(hwnd) or 96
            return self.user32.GetSystemMetricsForDpi(metric, dpi)
        except AttributeError:  # Windows older than 10 (1607)
            return self.user32.GetSystemMetrics(metric)

    def _visit(self, hwnd: int, _lparam: int) -> bool:
        try:
            if not self.user32.IsWindowVisible(hwnd):
                return True
            buf = ctypes.create_unicode_buffer(256)
            self.user32.GetClassNameW(hwnd, buf, 256)
            if buf.value != "Chrome_WidgetWin_1":
                return True
            self.user32.GetWindowTextW(hwnd, buf, 256)
            # Every page title ends with the program's name (useCaseSession.tsx); Edge's
            # own browser windows end with "Microsoft Edge". Edge wraps a right-to-left
            # title in invisible direction marks, so those are removed before comparing.
            if not _plain_title(buf.value).endswith(TITLE):
                return True
            self._taskbar_properties(hwnd)
            for kind, metric in ((self.ICON_SMALL, self.SM_CXSMICON), (self.ICON_BIG, self.SM_CXICON)):
                icon = self._icon(self._size(metric, hwnd))
                if icon and self.user32.SendMessageW(hwnd, self.WM_GETICON, kind, 0) != icon:
                    self.user32.SendMessageW(hwnd, self.WM_SETICON, kind, icon)
        except Exception:
            pass  # the window keeps Edge's icon
        return True

    def apply(self) -> None:
        if self.disabled:
            return
        try:
            self.user32.EnumWindows(self.enum_proc, 0)
        except Exception:
            self.disabled = True


_case_icon_updated = False


def _install_case_icon() -> Path | None:
    """Copy the case-file icon to %LOCALAPPDATA%\\ClaimsWizard (updated when a new version brings a new one)."""
    global _case_icon_updated
    source = _bundle_dir() / "dist" / "case.ico"
    target = _profile_dir().parent / "case.ico"
    try:
        data = source.read_bytes()
        if not target.is_file() or target.read_bytes() != data:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            _case_icon_updated = True
        return target
    except OSError:
        return None


def _find_app_window() -> int:
    """The program's window: Edge's window class with a title that ends with the program name."""
    if sys.platform != "win32":
        return 0
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[int] = []

    def visit(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        if buf.value != "Chrome_WidgetWin_1":
            return True
        user32.GetWindowTextW(hwnd, buf, 256)
        if _plain_title(buf.value).endswith(TITLE):
            found.append(hwnd)
            return False
        return True

    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(visit)
    user32.EnumWindows(proc, 0)
    return found[0] if found else 0


def _bring_window_to_front() -> bool:
    """Restore the program's window if minimised and put it in front. False if there is none."""
    try:
        hwnd = _find_app_window()
        if not hwnd:
            return False
        user32 = ctypes.windll.user32
        SW_RESTORE = 9
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        # Started from Explorer (the foreground program), this launch may take the foreground
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def _register_file_type() -> None:
    """Double-click on a shared case (.ashaf) opens it in this program. Per user, no admin."""
    if not getattr(sys, "frozen", False):
        return
    try:
        import winreg

        exe = sys.executable
        prog_id = "ClaimsWizard.Case"
        # The case file's own icon (a document with the hat). The EXE's bundled files vanish when it
        # exits, so the icon is copied next to the preferences; without it, the program's icon.
        case_icon = _install_case_icon()
        entries = {
            rf"Software\Classes\{case_transfer.SHARE_EXTENSION}": prog_id,
            rf"Software\Classes\{prog_id}": "תיק של אשף התביעות",
            rf"Software\Classes\{prog_id}\DefaultIcon": f'"{case_icon}",0' if case_icon else f'"{exe}",0',
            rf"Software\Classes\{prog_id}\shell\open\command": f'"{exe}" "%1"',
        }
        changed = False
        for key_path, value in entries.items():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                try:
                    current = winreg.QueryValueEx(key, "")[0]
                except OSError:
                    current = None
                if current != value:
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, value)
                    changed = True
        if changed or _case_icon_updated:
            # SHCNE_ASSOCCHANGED: let Explorer pick up the new icon and command
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass  # double-click won't work, but the program does


def _case_file_arg() -> Path | None:
    for arg in sys.argv[1:]:
        if not arg.startswith("--") and Path(arg).is_file():
            return Path(arg)
    return None


def _read_case_file(path: Path) -> str | None:
    try:
        if path.stat().st_size > case_transfer.MAX_IMPORT_BYTES:
            return None
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def _url_for_import(token: str | None) -> str:
    return f"{URL}/?import={urllib.parse.quote(token)}" if token else URL


def _stage_in_running_program(content: str, open_in_window: bool = False) -> str | None:
    body = json.dumps({"content": content, "open_in_window": open_in_window}).encode("utf-8")
    req = urllib.request.Request(
        f"{URL}/cases/stage-import", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8")).get("token")
    except OSError:
        return None


def _wait_for_free_port(seconds: float) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if not _port_in_use():
            return True
        time.sleep(0.2)
    return False


_restart = threading.Event()


def _independent_env() -> dict[str, str]:
    """Environment for starting the program as a separate instance.

    A one-file EXE started from another one inherits its _PYI_* / _MEIPASS2 variables and
    reuses the parent's unpacked folder, which the parent deletes when it exits: the new
    program then answers every page with "Internal Server Error" (0.12.1 → 0.13.0 update).
    PYINSTALLER_RESET_ENVIRONMENT=1 makes it unpack its own copy.
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI_") and k != "_MEIPASS2"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def _restart_into(downloaded: Path) -> None:
    """Called by /update/apply: swap in the new program, start it, and stop this one.

    The new program takes over the open window (it reloads itself once the new server
    answers), so the user never sees the window close.
    """
    program = updates.program_path()
    try:
        updates.swap_program(downloaded, program)
    except OSError:
        return  # the old program stays; the window shows that nothing happened
    subprocess.Popen([str(program), "--after-update", "--fresh"], close_fds=True, env=_independent_env())
    _restart.set()


def _opt_out_of_power_throttling() -> None:
    """Ask Windows to run the calculation at full speed.

    The program's server has no window of its own (the window is Edge's), so Windows 11 may
    treat it as a background process and run it on the slow efficiency cores (EcoQoS):
    measured on a user's PC, the same calculation took 3 s or 12-16 s. Best effort."""
    if sys.platform != "win32":
        return

    class _PowerThrottlingState(ctypes.Structure):
        _fields_ = [("Version", ctypes.c_ulong), ("ControlMask", ctypes.c_ulong), ("StateMask", ctypes.c_ulong)]

    PROCESS_POWER_THROTTLING_CURRENT_VERSION = 1
    PROCESS_POWER_THROTTLING_EXECUTION_SPEED = 0x1
    ProcessPowerThrottling = 4  # PROCESS_INFORMATION_CLASS
    try:
        # Control the setting, state off = never throttle execution speed
        state = _PowerThrottlingState(PROCESS_POWER_THROTTLING_CURRENT_VERSION, PROCESS_POWER_THROTTLING_EXECUTION_SPEED, 0)
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel32.SetProcessInformation.restype = wintypes.BOOL
        kernel32.SetProcessInformation(
            kernel32.GetCurrentProcess(), ProcessPowerThrottling, ctypes.byref(state), ctypes.sizeof(state)
        )
    except Exception:
        pass


def main() -> None:
    if source_backup.BACKUP_ARG in sys.argv:
        # Started by the weekly scheduled task: back up the code, no window, no server
        source_backup.run_scheduled()
        return
    _opt_out_of_power_throttling()
    after_update = "--after-update" in sys.argv
    case_file = _case_file_arg()
    content = _read_case_file(case_file) if case_file else None
    if case_file and content is None:
        _show_error("לא הצלחתי לקרוא את קובץ התיק.")

    if after_update and getattr(sys, "frozen", False) and "--fresh" not in sys.argv:
        # Started by an older version (≤0.13.0) that passed on its own unpacked folder, which it
        # deletes on exit. Start again as an independent copy, which unpacks its own.
        subprocess.Popen([str(updates.program_path()), "--after-update", "--fresh"],
                         close_fds=True, env=_independent_env())
        return

    if after_update:
        # The previous version is shutting down; wait for it to free the port
        _wait_for_free_port(30)

    if _port_in_use():
        if _is_healthy():
            # Already running: one program, one window. Bring that window to the front and let it
            # open the case file, if any. Only when it has no window, open one.
            if _window_open() and _bring_window_to_front():
                if content:
                    _stage_in_running_program(content, open_in_window=True)
            else:
                token = _stage_in_running_program(content) if content else None
                _open_window(_url_for_import(token))
        else:
            _show_error(f"פורט {PORT} תפוס על ידי תוכנה אחרת. סגור אותה ונסה שוב.")
        return

    if getattr(sys, "frozen", False):
        updates.remove_leftovers(updates.program_path())
        updates.restart_hook = _restart_into
    _register_file_type()

    # Saved cases live in one fixed folder (Documents\אשף התביעות\תיקים), so moving or
    # copying the EXE never "loses" them; cases from the old folder next to the EXE are copied in
    # The settings may point to a shared folder on the office network instead (case_folder)
    case_folder.DEFAULT_DIR = _cases_dir()
    case_folder.DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        _migrate_old_cases(case_folder.DEFAULT_DIR)
    except OSError:
        pass  # the old cases stay where they were; the program still opens
    case_folder.apply()
    try:
        case_transfer.merge_duplicates()
    except OSError:
        pass

    app.mount("/", StaticFiles(directory=_bundle_dir() / "dist", html=True), name="frontend")

    # No console in the packaged EXE, so uvicorn must not touch stdout/stderr
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_config=None))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    else:
        _show_error("לא הצלחתי להפעיל את התוכנה.")
        return

    # The hub: tell other office tools where the wizard runs, then bring the library up to date
    try:
        hub_api.write_discovery(URL)
        hub_api.refresh_library_in_background()
    except Exception:
        pass  # the program works without the hub; other tools then find no hub.json

    # Every Saturday at 22:00 (a Windows scheduled task): a copy of the program's code and
    # skills in a folder on this computer; a missed week is made up now
    source_backup.on_start(updates.program_path() if getattr(sys, "frozen", False) else None)

    if after_update and _window_open():
        pass  # the window from before the update is still open and reloads itself
    elif not _open_window(_url_for_import(case_transfer.stage_import(content) if content else None)):
        # No app-mode browser: keep serving until the process is killed
        thread.join()
        return

    # Wait for the window to appear, then for the user to close it (or for an update)
    icons = _WindowIcons(_bundle_dir() / "dist" / "favicon.ico")
    for _ in range(300):
        if _window_open() or _restart.is_set():
            break
        time.sleep(0.1)
    while _window_open() and not _restart.is_set():
        icons.apply()
        time.sleep(0.5)

    server.should_exit = True
    thread.join(timeout=5)


def _log_file():
    """The windowed EXE has no console: errors go to %LOCALAPPDATA%\\ClaimsWizard\\log.txt
    (started afresh on each run, so it never grows). devnull if that folder can't be written."""
    try:
        folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard"
        folder.mkdir(parents=True, exist_ok=True)
        name = ("log-update.txt" if "--after-update" in sys.argv
                else "log-backup.txt" if "--backup" in sys.argv else "log.txt")
        return open(folder / name, "w", encoding="utf-8", buffering=1)
    except OSError:
        return open(os.devnull, "w")


if __name__ == "__main__":
    if sys.stdout is None or sys.stderr is None:
        log = _log_file()
        if sys.stdout is None:
            sys.stdout = log
        if sys.stderr is None:
            sys.stderr = log
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise
    finally:
        sys.stderr.flush()
    # Leave at once: a thread still waiting on the network must not keep the old
    # program alive after an update (it held the old version's unpacked folder)
    os._exit(0)
