"""Removal of the weekly code backup (user, 22.12.2026: "לבטל").

Versions 0.20.x registered a Windows scheduled task that started the program with "--backup"
every Saturday night to download a copy of the code. That feature is gone. This module only
cleans up after it:
- the program started with "--backup" (an old task that is still registered) exits at once;
- on start, the old task is deleted, once per computer (a marker file remembers it).
Backup copies already saved in the user's folder are left as they are: they are the user's files.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable

BACKUP_ARG = "--backup"
TASK_NAME = "אשף התביעות - גיבוי קוד התוכנה"
MARKER = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "backup_task_removed"


def remove_scheduled_task(run: Callable = subprocess.run) -> bool:
    """Delete the old weekly task. True when it is gone (deleted now, before, or never there)."""
    if MARKER.exists():
        return True
    if sys.platform != "win32" and run is subprocess.run:
        return False
    try:
        run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return False
    # A missing task makes schtasks fail as well: either way there is no task now
    try:
        MARKER.parent.mkdir(parents=True, exist_ok=True)
        MARKER.write_text("1", encoding="utf-8")
    except OSError:
        pass
    return True


def on_start() -> None:
    """In the background, so the window never waits for it."""
    threading.Thread(target=remove_scheduled_task, daemon=True, name="backup-removal").start()
