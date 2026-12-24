"""Program settings, the weekly code backup, updates, and the fixed values page."""

import os
import sys
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Body, HTTPException

from .. import __version__, case_folder, cases, updates
from ..preferences import load_preferences, reset_preferences, save_preferences
from ..reference import build_reference, holiday_dates
from ..request_validation import MAX_SUPPORTED_YEAR, MIN_SUPPORTED_DATE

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


@router.get("/reference")
async def reference() -> dict[str, Any]:
    """Fixed values the calculator uses, for the in-app reference page."""
    return build_reference()


@router.get("/reference/holidays")
def get_holiday_dates(from_year: int, to_year: int) -> list[dict[str, Any]]:
    """The paid holidays with their dates in these years, for marking the ones worked."""
    if not MIN_SUPPORTED_DATE.year <= from_year <= to_year <= MAX_SUPPORTED_YEAR:
        raise HTTPException(status_code=422, detail="השנים אינן תקינות.")
    return holiday_dates(from_year, to_year)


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
