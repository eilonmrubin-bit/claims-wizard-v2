"""API for the case folder choice (this computer / shared network folder) and edit locks."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import case_folder, case_locks, case_sync, case_versions, cases

router = APIRouter()


class CasesFolderRequest(BaseModel):
    """None/empty path = this computer's own folder."""
    path: str | None = None
    copy_existing: bool = True


def folder_unavailable_handler(_request, exc: case_folder.FolderUnavailable) -> JSONResponse:
    """The shared folder can't be reached: a 503 with a sentence the user can act on."""
    return JSONResponse(status_code=503, content={"detail": str(exc), "folder_unavailable": True})


@router.get("/cases/folder")
def get_cases_folder() -> dict[str, Any]:
    return case_folder.status()


@router.post("/cases/folder")
def post_cases_folder(request: CasesFolderRequest) -> dict[str, Any]:
    try:
        return case_folder.choose(request.path, request.copy_existing)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


def lock_state(case_id: str) -> dict[str, Any]:
    """Take or renew the edit lock; read_only + a message when another computer holds it."""
    try:
        other = case_locks.acquire(case_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="מזהה לקוח לא תקין.")
    except OSError:
        return {"read_only": False, "message": None}  # no lock possible: the save check still guards
    if other:
        return {"read_only": True, "message": cases.locked_message(other), "computer": other["computer"]}
    return {"read_only": False, "message": None}


@router.post("/cases/{case_id}/lock")
def post_case_lock(case_id: str) -> dict[str, Any]:
    return lock_state(case_id)


@router.post("/cases/{case_id}/unlock")
def post_case_unlock(case_id: str) -> dict[str, bool]:
    try:
        case_locks.release(case_id)
    except (ValueError, OSError):
        pass
    return {"released": True}


class ComputerNameRequest(BaseModel):
    """None/empty = the computer's Windows name."""
    name: str | None = None


@router.get("/cases/computer-name")
def get_computer_name() -> dict[str, str]:
    return case_locks.name_settings()


@router.put("/cases/computer-name")
def put_computer_name(request: ComputerNameRequest) -> dict[str, str]:
    try:
        return case_locks.set_computer_name(request.name)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except OSError:
        raise HTTPException(status_code=503, detail="שמירת שם המחשב נכשלה.")


@router.get("/cases/versions")
def get_case_versions() -> dict[str, Any]:
    """Clients kept in two versions after a sync, with the computer each was written on."""
    return {"groups": case_versions.list_groups(cases.CASES_DIR) if case_folder.reachable() else []}


# ---- sync from a laptop to the office folder, upload only (case_sync) -------------------


class MainSystemRequest(BaseModel):
    path: str | None = None


class SyncApplyRequest(BaseModel):
    choices: dict[str, str] = {}


def _sync(fn, *args):
    try:
        return fn(*args)
    except case_sync.SyncError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except OSError as e:
        raise HTTPException(status_code=503, detail=f"הסנכרון נכשל: {e}")


@router.get("/cases/sync")
def get_sync_settings() -> dict[str, Any]:
    return case_sync.settings()


@router.put("/cases/sync")
def put_sync_settings(request: MainSystemRequest) -> dict[str, Any]:
    return _sync(case_sync.set_main, request.path)


@router.get("/cases/sync/status")
def get_sync_status() -> dict[str, Any]:
    return case_sync.status()


@router.post("/cases/sync/preview")
def post_sync_preview() -> dict[str, Any]:
    return _sync(case_sync.preview)


@router.post("/cases/sync/apply")
def post_sync_apply(request: SyncApplyRequest) -> dict[str, Any]:
    return _sync(case_sync.apply, request.choices)
