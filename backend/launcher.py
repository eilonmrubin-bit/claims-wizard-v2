"""Desktop launcher for Claims Wizard.

Serves the built frontend and the API from one local server and opens the
browser. Used as the entry point for the packaged EXE (see build_exe.bat).
"""

import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from app import cases
from app.main import app

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"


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


def _already_running() -> bool:
    try:
        with urllib.request.urlopen(f"{URL}/health", timeout=1) as resp:
            return resp.status == 200
    except OSError:
        return False


def _port_free() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", PORT)) != 0


def main() -> None:
    if _already_running():
        webbrowser.open(URL)
        return
    if not _port_free():
        print(f"Port {PORT} is in use by another program.")
        input("Press Enter to exit...")
        return

    # Saved cases live next to the EXE so they survive restarts and can be copied
    cases.CASES_DIR = _user_dir() / "תיקים"
    cases.ensure_cases_dir()

    app.mount("/", StaticFiles(directory=_bundle_dir() / "dist", html=True), name="frontend")

    print("Claims Wizard is running at", URL)
    print("Keep this window open while using the program. Close it to exit.")
    threading.Timer(1.5, lambda: webbrowser.open(URL)).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
