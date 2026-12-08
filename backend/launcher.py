"""Desktop launcher for Claims Wizard.

Serves the built frontend and the API from one local server and shows them in
an app window of its own (Edge/Chrome app mode, no browser UI). Closing the
window stops the server. Used as the entry point for the packaged EXE (see
build_exe.bat), which is built without a console window.
"""

import ctypes
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from app import cases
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


def _open_window() -> bool:
    """Open the app window. Returns False if it fell back to a normal browser tab."""
    browser = _find_app_browser()
    if not browser:
        webbrowser.open(URL)
        return False
    subprocess.Popen([
        browser,
        f"--app={URL}",
        f"--user-data-dir={_profile_dir()}",
        "--no-first-run",
        "--no-default-browser-check",
        *window_args(load_preferences()),
    ])
    return True


def main() -> None:
    if _port_in_use():
        if _is_healthy():
            # Already running: just show another window
            _open_window()
        else:
            _show_error(f"פורט {PORT} תפוס על ידי תוכנה אחרת. סגור אותה ונסה שוב.")
        return

    # Saved cases live next to the EXE so they survive restarts and can be copied
    cases.CASES_DIR = _user_dir() / "תיקים"
    cases.ensure_cases_dir()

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

    if not _open_window():
        # No app-mode browser: keep serving until the process is killed
        thread.join()
        return

    # Wait for the window to appear, then for the user to close it
    for _ in range(300):
        if _window_open():
            break
        time.sleep(0.1)
    while _window_open():
        time.sleep(1)

    server.should_exit = True
    thread.join(timeout=5)


if __name__ == "__main__":
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    main()
