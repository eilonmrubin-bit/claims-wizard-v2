"""Program settings, the weekly code backup, updates, and the fixed values page."""

import os
import subprocess
import sys
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Body, HTTPException

from .. import __version__, case_folder, cases, source_backup, updates
from ..preferences import load_preferences, reset_preferences, save_preferences
from ..reference import build_reference

router = APIRouter()


@router.get("/preferences")
def get_preferences() -> dict:
    """Program preferences (look, behaviour, window)."""
    return load_preferences()


@router.put("/preferences")
def put_preferences(changes: dict[str, Any] = Body(...)) -> dict:
    try:
        return save_preferences(changes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/preferences/reset")
def post_preferences_reset() -> dict:
    return reset_preferences()


@router.get("/preferences/info")
def get_preferences_info() -> dict:
    """Read-only facts shown in the settings dialog."""
    return {
        "app_version": __version__,
        "cases_dir": str(cases.CASES_DIR),
        "cases_dir_shared": case_folder.is_shared(),
        "can_open_folder": sys.platform == "win32",
    }


@router.post("/preferences/open-cases-folder")
def post_open_cases_folder() -> dict:
    """Open the case folder in Windows Explorer (local desktop app only)."""
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="האפשרות זמינה רק בתוכנה המותקנת ב-Windows.")
    cases.ensure_cases_dir()
    os.startfile(cases.CASES_DIR)  # type: ignore[attr-defined]
    return {"opened": True}


# ---------------------------------------------------------------------------
# Weekly backup of the program's code and skills (see source_backup.py)
# ---------------------------------------------------------------------------

@router.get("/source-backup")
def get_source_backup() -> dict:
    return source_backup.status()


@router.post("/source-backup/run")
def post_source_backup_run() -> dict:
    try:
        return source_backup.run_backup()
    except source_backup.BackupError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.put("/source-backup/folder")
def put_source_backup_folder(body: dict = Body(...)) -> dict:
    try:
        return source_backup.set_folder(body.get("path"))
    except source_backup.BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


_PICK_BACKUP_FOLDER = (
    "[Console]::OutputEncoding = [Text.Encoding]::UTF8;"
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$d = New-Object System.Windows.Forms.FolderBrowserDialog;"
    "$d.Description = 'בחירת תיקייה לגיבוי קוד התוכנה';"
    "$d.ShowNewFolderButton = $true;"
    "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
    "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }"
)


@router.post("/source-backup/pick-folder")
def post_source_backup_pick_folder() -> dict:
    """Show the Windows folder dialog; save and return the chosen folder (unchanged when cancelled)."""
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="בחירה מתיבת דו-שיח זמינה רק ב-Windows.")
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PICK_BACKUP_FOLDER],
            capture_output=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(status_code=500, detail="פתיחת תיבת הבחירה נכשלה.")
    path = out.stdout.decode("utf-8", errors="replace").strip()
    if not path:
        return source_backup.status()
    try:
        return source_backup.set_folder(path)
    except source_backup.BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/source-backup/open-folder")
def post_source_backup_open_folder() -> dict:
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="האפשרות זמינה רק בתוכנה המותקנת ב-Windows.")
    folder = source_backup.backup_folder()
    if folder == source_backup.default_folder():
        folder.mkdir(parents=True, exist_ok=True)
    if not folder.is_dir():
        raise HTTPException(status_code=404, detail="תיקיית הגיבוי לא נמצאה.")
    os.startfile(str(folder))  # type: ignore[attr-defined]
    return {"opened": True}


@router.get("/reference")
async def reference() -> dict[str, Any]:
    """Fixed values the calculator uses, for the in-app reference page."""
    return build_reference()


@router.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint (the window also reads the version after an update)."""
    return {"status": "ok", "version": __version__}


@router.get("/update/check")
def update_check_endpoint() -> dict:
    return asdict(updates.check_for_update())


@router.post("/update/apply")
def update_apply_endpoint(background: BackgroundTasks) -> dict:
    """Download the new version, then swap and restart once this answer was sent."""
    if updates.restart_hook is None:
        raise HTTPException(status_code=501, detail="העדכון האוטומטי זמין רק בתוכנה המותקנת.")
    info = updates.check_for_update()
    if not info.available:
        raise HTTPException(status_code=409, detail="אין גרסה חדשה להתקנה.")
    try:
        downloaded = updates.download_update(info)
    except ValueError as e:
        raise HTTPException(status_code=502, detail=f"העדכון נכשל ({e}). אפשר לנסות שוב מאוחר יותר.")
    except OSError:
        raise HTTPException(
            status_code=502,
            detail="העדכון נכשל, כי אין חיבור לאינטרנט או שאין הרשאה לכתוב בתיקייה של התוכנה.",
        )
    background.add_task(updates.restart_hook, downloaded)
    return {"started": True, "version": info.latest}
