"""Saved clients (cases), matters that group them, and sending / receiving a client file."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .. import case_folder_api, case_transfer, matters, questionnaire_inbox, winpaths
from ..cases import delete_case, list_cases, load_case, save_case, search_cases

router = APIRouter()


class CaseSaveRequest(BaseModel):
    """Request for /cases/save endpoint."""
    case_id: str = Field(..., description="Unique case identifier (UUID)")
    input: dict[str, Any] = Field(..., description="SSOT input data")
    cache: dict[str, Any] | None = Field(None, description="Optional cached computation results")
    matter_id: str | None = Field(None, description="New client created inside a matter: put it there")
    # last_modified of the file as the window loaded / last saved it (shared folder: no overwriting)
    base_modified: str | None = Field(None, description="Last save time the window knows of")


class MatterRequest(BaseModel):
    """Create / rename a matter (תיק)."""
    name: str = ""
    client_ids: list[str] = Field(default_factory=list)


class CaseSaveResponse(BaseModel):
    """Response for /cases/save endpoint."""
    success: bool
    saved_at: str | None = None
    error: str | None = None
    # Refused so as not to overwrite another computer's work (shared folder)
    conflict: bool = False


class CaseLoadRequest(BaseModel):
    """Request for /cases/load endpoint."""
    case_id: str = Field(..., description="Case identifier to load")


class CaseLoadResponse(BaseModel):
    """Response for /cases/load endpoint."""
    success: bool
    input: dict[str, Any] | None = None
    cache: dict[str, Any] | None = None
    needs_recalculation: bool = True
    error: str | None = None
    version_warning: str | None = None
    last_modified: str | None = None
    version_changed: bool = False
    results_outdated: bool = False
    # Another computer has the client open (shared folder): opened for viewing only
    read_only: bool = False
    read_only_message: str | None = None


class CaseListItem(BaseModel):
    """Single case item in list response."""
    case_id: str
    case_name: str
    worker_name: str | None = None
    defendant_name: str | None = None
    last_modified: str
    created_at: str
    has_results: bool


class CaseListResponse(BaseModel):
    """Response for /cases/list endpoint."""
    cases: list[CaseListItem]


class CaseDeleteResponse(BaseModel):
    """Response for DELETE /cases/{case_id}."""
    success: bool
    error: str | None = None


class CaseImportRequest(BaseModel):
    """A received case: its file content, or the token of a file opened by double-click."""
    content: str | None = None
    token: str | None = None
    mode: str = Field(default="ask", pattern="^(ask|replace|copy)$")
    # a client opened from a questionnaire: the questionnaire's file in the Drive folder (the only
    # way a questionnaire is taken in); the content is read from the folder, not from the request
    questionnaire_file: str | None = None
    # client details the user confirmed (questionnaire only): first_name, last_name, id_number,
    # defendant_name, defendant_id
    details: dict[str, str] | None = None


class CaseStageRequest(BaseModel):
    content: str
    # True: the open window should open it (second launch of the program on a case file)
    open_in_window: bool = False


@router.post("/cases/save", response_model=CaseSaveResponse)
async def save_case_endpoint(request: CaseSaveRequest) -> CaseSaveResponse:
    """Save a case to disk.

    Saves the input data and optional cache (computed results).
    If cache is provided with valid input_hash, loading will skip recalculation.
    """
    result = save_case(
        case_id=request.case_id,
        input_data=request.input,
        cache=request.cache,
        base_modified=request.base_modified,
        guard=True,
    )
    if result.success and request.matter_id:
        try:
            matters.add_client(request.matter_id, request.case_id)
        except KeyError:
            pass  # the matter was removed meanwhile: the client stays on its own
    return CaseSaveResponse(
        success=result.success,
        saved_at=result.saved_at if result.success else None,
        error=result.error,
        conflict=result.conflict,
    )


@router.post("/cases/load", response_model=CaseLoadResponse)
async def load_case_endpoint(request: CaseLoadRequest) -> CaseLoadResponse:
    """Load a case from disk.

    Returns input data and optionally cached results.
    If needs_recalculation is True, the frontend should trigger /calculate.
    """
    result = load_case(request.case_id)
    lock = case_folder_api.lock_state(request.case_id) if result.success else {}
    return CaseLoadResponse(
        read_only=bool(lock.get("read_only")),
        read_only_message=lock.get("message"),
        success=result.success,
        input=result.input,
        cache=result.cache,
        needs_recalculation=result.needs_recalculation,
        error=result.error,
        version_warning=result.version_warning,
        last_modified=result.last_modified,
        version_changed=result.version_changed,
        results_outdated=result.results_outdated,
    )


@router.get("/cases/list", response_model=CaseListResponse)
async def list_cases_endpoint() -> CaseListResponse:
    """List all cases with metadata.

    Returns cases sorted by last_modified (newest first).
    """
    cases = list_cases()
    return CaseListResponse(
        cases=[
            CaseListItem(
                case_id=c.case_id,
                case_name=c.case_name,
                worker_name=c.worker_name,
                defendant_name=c.defendant_name,
                last_modified=c.last_modified,
                created_at=c.created_at,
                has_results=c.has_results,
            )
            for c in cases
        ]
    )


@router.delete("/cases/{case_id}", response_model=CaseDeleteResponse)
async def delete_case_endpoint(case_id: str) -> CaseDeleteResponse:
    """Delete a case.

    Permanently removes the case file from disk.
    """
    success = delete_case(case_id)
    if success:
        matters.remove_client(case_id)
        return CaseDeleteResponse(success=True)
    else:
        return CaseDeleteResponse(success=False, error=f"Case not found: {case_id}")


# ---- Matters (תיקים): groups of clients ----------------------------------------


def _matter_or_404(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(status_code=404, detail="התיק לא נמצא.")


@router.get("/matters")
async def list_matters_endpoint() -> dict[str, Any]:
    return {"matters": matters.list_matters()}


@router.post("/matters")
async def create_matter_endpoint(request: MatterRequest) -> dict[str, Any]:
    return matters.create_matter(request.name, request.client_ids)


@router.put("/matters/{matter_id}")
async def rename_matter_endpoint(matter_id: str, request: MatterRequest) -> dict[str, Any]:
    _matter_or_404(matters.rename_matter, matter_id, request.name)
    return {"success": True}


@router.delete("/matters/{matter_id}")
async def delete_matter_endpoint(matter_id: str) -> dict[str, Any]:
    _matter_or_404(matters.delete_matter, matter_id)
    return {"success": True}


@router.post("/matters/{matter_id}/clients/{case_id}")
async def add_matter_client_endpoint(matter_id: str, case_id: str) -> dict[str, Any]:
    _matter_or_404(matters.add_client, matter_id, case_id)
    return {"success": True}


@router.delete("/matters/clients/{case_id}")
async def remove_matter_client_endpoint(case_id: str) -> dict[str, Any]:
    matters.remove_client(case_id)
    return {"success": True}


@router.get("/matters/{matter_id}/new-client")
async def new_client_endpoint(matter_id: str) -> dict[str, Any]:
    """Starting data for a new client in the matter (its defendants, industry, district)."""
    return {"input": _matter_or_404(matters.new_client_input, matter_id)}


@router.get("/cases/search", response_model=CaseListResponse)
async def search_cases_endpoint(
    q: str = Query(..., min_length=1, description="Search query")
) -> CaseListResponse:
    """Search cases by name, worker name, or defendant name.

    Returns matching cases sorted by last_modified.
    """
    cases = search_cases(q)
    return CaseListResponse(
        cases=[
            CaseListItem(
                case_id=c.case_id,
                case_name=c.case_name,
                worker_name=c.worker_name,
                defendant_name=c.defendant_name,
                last_modified=c.last_modified,
                created_at=c.created_at,
                has_results=c.has_results,
            )
            for c in cases
        ]
    )


# ---- Sharing and importing cases (see case_transfer.py) ------------------------


@router.post("/cases/{case_id}/share")
def share_case_endpoint(case_id: str) -> dict:
    """Save the case as one file on the desktop and show it in Explorer."""
    try:
        path = case_transfer.export_case(case_id, winpaths.desktop_dir())
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="הלקוח לא נמצא. יש לשמור אותו ולנסות שוב.")
    except OSError:
        raise HTTPException(status_code=500, detail="לא ניתן היה לשמור את הקובץ על שולחן העבודה.")
    shown = winpaths.show_in_explorer(path)
    return {"success": True, "path": str(path), "file_name": path.name, "shown": shown}


@router.post("/cases/import")
def import_case_endpoint(request: CaseImportRequest) -> dict:
    """Add a received case. Answers with a status (see case_transfer.ImportResult)."""
    content = request.content
    if request.questionnaire_file:
        try:
            content = questionnaire_inbox.read_file(request.questionnaire_file)
        except questionnaire_inbox.InboxError as exc:
            return asdict(case_transfer.ImportResult("invalid", message=str(exc)))
    if request.token:
        content = case_transfer.staged_content(request.token)
    if content is None:
        return asdict(case_transfer.ImportResult("invalid", message="הקובץ לא נמצא. יש לפתוח אותו שוב."))
    try:
        result = case_transfer.import_case(content, request.mode, request.questionnaire_file, request.details)
    except OSError:
        return asdict(case_transfer.ImportResult("invalid", message="לא ניתן היה לשמור את התיק בתיקיית התיקים."))
    if request.token and result.status != "conflict":
        case_transfer.drop_staged(request.token)
    return asdict(result)


@router.post("/cases/stage-import")
def stage_import_endpoint(request: CaseStageRequest) -> dict:
    """Used by the launcher when a case file is double-clicked while the program runs."""
    token = case_transfer.stage_import(request.content)
    if request.open_in_window:
        case_transfer.request_open(token)
    return {"token": token}


@router.get("/cases/pending-open")
def pending_open_endpoint() -> dict:
    """Case files the launcher handed to the open window (each token is returned once)."""
    return {"tokens": case_transfer.take_pending_open()}
