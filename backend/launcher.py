"""Desktop launcher for Claims Wizard.

Serves the built frontend and the API from one local server and shows them in
an app window of its own (Edge/Chrome app mode, no browser UI). Closing the
window stops the server. Used as the entry point for the packaged EXE (see
build_exe.bat and .github/workflows/release.yml), built without a console window.

Also: opens a case file given on the command line (double-click on a .ashaf file),
registers that file type for the current user, merges duplicate cases on start, and
restarts into a downloaded update ("--after-update").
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

from app import case_transfer, cases, updates
from app.main import app
from app.preferences import load_preferences, window_args

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"
TITLE = "אשף התביעות"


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


def _register_file_type() -> None:
    """Double-click on a shared case (.ashaf) opens it in this program. Per user, no admin."""
    if not getattr(sys, "frozen", False):
        return
    try:
        import winreg

        exe = sys.executable
        prog_id = "ClaimsWizard.Case"
        entries = {
            rf"Software\Classes\{case_transfer.SHARE_EXTENSION}": prog_id,
            rf"Software\Classes\{prog_id}": "תיק של אשף התביעות",
            rf"Software\Classes\{prog_id}\DefaultIcon": f'"{exe}",0',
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
        if changed:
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


def _stage_in_running_program(content: str) -> str | None:
    body = json.dumps({"content": content}).encode("utf-8")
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
    subprocess.Popen([str(program), "--after-update"], close_fds=True)
    _restart.set()


def main() -> None:
    after_update = "--after-update" in sys.argv
    case_file = _case_file_arg()
    content = _read_case_file(case_file) if case_file else None
    if case_file and content is None:
        _show_error("לא הצלחתי לקרוא את קובץ התיק.")

    if after_update:
        # The previous version is shutting down; wait for it to free the port
        _wait_for_free_port(30)

    if _port_in_use():
        if _is_healthy():
            # Already running: show another window (with the opened case, if any)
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
    cases.CASES_DIR = _cases_dir()
    cases.ensure_cases_dir()
    try:
        _migrate_old_cases(cases.CASES_DIR)
    except OSError:
        pass  # the old cases stay where they were; the program still opens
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

    if after_update and _window_open():
        pass  # the window from before the update is still open and reloads itself
    elif not _open_window(_url_for_import(case_transfer.stage_import(content) if content else None)):
        # No app-mode browser: keep serving until the process is killed
        thread.join()
        return

    # Wait for the window to appear, then for the user to close it (or for an update)
    for _ in range(300):
        if _window_open() or _restart.is_set():
            break
        time.sleep(0.1)
    while _window_open() and not _restart.is_set():
        time.sleep(0.5)

    server.should_exit = True
    thread.join(timeout=5)


if __name__ == "__main__":
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    main()
