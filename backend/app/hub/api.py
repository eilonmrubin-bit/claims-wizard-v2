"""/hub API: how the wizard's screens and the office's other tools reach the hub.

Same local-only guard as the rest of the server (main.is_local_request): only programs on
this computer, and only the wizard's own pages among browser pages, get an answer.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query, Request

from .. import __version__, cases, matters
from . import HUB_API_VERSION, library, shared_settings, tools
from .jsonfile import write_json
from .paths import DISCOVERY_FILE, LIBRARY_FILE, SETTINGS_FILE, TOOLS_FILE, hub_dir, hub_file

router = APIRouter(prefix="/hub", tags=["hub"])


def _summaries() -> list[tuple[str, dict]]:
    return cases.case_summaries()


def _matters() -> list[dict]:
    return matters.list_matters()


def refresh_clients() -> None:
    """Clients are few and their summaries are cached: bring them up to date before each read."""
    try:
        library.sync_clients(_summaries(), _matters())
    except Exception:  # the last known list still answers
        pass


def refresh_library_in_background() -> bool:
    return library.start_refresh(_summaries, _matters)


def info(url: str) -> dict[str, Any]:
    folder = hub_dir()
    return {
        "hub_api": HUB_API_VERSION,
        "app": "claims-wizard",
        "app_version": __version__,
        "url": url,
        "hub_dir": str(folder),
        "files": {
            "settings": str(folder / SETTINGS_FILE),
            "tools": str(folder / TOOLS_FILE),
            "library": str(folder / LIBRARY_FILE),
        },
        "cases_dir": str(Path(cases.CASES_DIR).resolve()),
    }


def write_discovery(url: str) -> None:
    """hub.json: lets another tool find the running wizard and the hub's files."""
    shared_settings.ensure_settings_file()
    data = info(url)
    data.update(pid=os.getpid(), written_at=datetime.now().isoformat(timespec="seconds"))
    write_json(hub_file(DISCOVERY_FILE), data)


def _base_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


@router.get("/info")
def get_info(request: Request) -> dict:
    return info(_base_url(request))


# ---- shared settings ---------------------------------------------------------


@router.get("/settings")
def get_settings() -> dict:
    return shared_settings.load_settings()


@router.put("/settings")
def put_settings(changes: dict = Body(...)) -> dict:
    try:
        return shared_settings.save_settings(changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---- tools -------------------------------------------------------------------


@router.get("/tools")
def get_tools() -> dict:
    return {"tools": tools.list_tools()}


@router.put("/tools")
def put_tools(body: dict = Body(...)) -> dict:
    try:
        return {"tools": tools.save_tools(body.get("tools"))}
    except tools.ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/tools/{tool_id}/open")
def open_tool(tool_id: str, request: Request, body: dict | None = Body(None)) -> dict:
    client_id = (body or {}).get("client_id")
    if client_id is not None and not (isinstance(client_id, str) and cases._CASE_ID_PATTERN.match(client_id)):
        raise HTTPException(status_code=400, detail="מזהה לקוח שגוי.")
    try:
        tools.launch_tool(tool_id, _base_url(request), client_id)
    except tools.ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"opened": tool_id}


# ---- library -----------------------------------------------------------------


@router.get("/library/status")
def library_status() -> dict:
    return library.status()


@router.post("/library/refresh")
def library_refresh() -> dict:
    return {"started": refresh_library_in_background()}


@router.get("/library/roots")
def get_roots() -> dict:
    return {"roots": library.list_roots()}


@router.put("/library/roots")
def put_roots(body: dict = Body(...)) -> dict:
    roots = body.get("roots")
    if not isinstance(roots, list):
        raise HTTPException(status_code=400, detail="רשימת התיקיות שגויה.")
    try:
        result = library.set_roots(roots)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    refresh_library_in_background()
    return {"roots": result}


@router.get("/search")
def search(q: str = Query("", max_length=200), kind: str | None = Query(None),
           limit: int = Query(50, ge=1, le=200)) -> dict:
    """kind: None (clients + documents, names and text), "clients", "documents", or "folders"
    (folder names only, one result per case folder, never document text)."""
    if kind not in (None, "clients", "documents", "folders"):
        raise HTTPException(status_code=400, detail="kind must be clients, documents or folders")
    refresh_clients()
    if kind == "folders":
        results = library.search(q, limit=limit, kind="clients") + library.search_folders(q, limit=limit)
    else:
        results = library.search(q, limit=limit, kind=kind)
    return {"query": q, "results": results,
            "marks": [library.SNIPPET_OPEN, library.SNIPPET_CLOSE]}


@router.get("/industries")
def get_industries() -> dict:
    """Industries that can be searched, with the words that point to each."""
    return {"industries": [{"id": k, "name": v["name"], "terms": v["terms"]}
                           for k, v in library.industry_terms().items()]}


@router.get("/search/industry")
def search_by_industry(industry: str = Query(..., max_length=40), limit: int = Query(50, ge=1, le=200)) -> dict:
    refresh_clients()
    try:
        return {"industry": industry, "results": library.search_industry(industry, limit=limit)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/clients")
def get_clients() -> dict:
    refresh_clients()
    return {"clients": library.list_clients()}


@router.get("/clients/{case_id}")
def get_client(case_id: str) -> dict:
    """A client's saved input (the SSOT input as saved by the wizard) and its documents."""
    result = cases.load_case(case_id)
    if not result.success:
        raise HTTPException(status_code=404, detail=result.error or "הלקוח לא נמצא.")
    names = cases.case_display_names(result.input or {})
    return {
        "case_id": case_id,
        "case_name": names[0],
        "worker_name": names[1],
        "defendant_name": names[2],
        "last_modified": result.last_modified,
        "input": result.input,
        "documents": library.client_documents(case_id),
    }


@router.post("/folders/open")
def open_folder(body: dict = Body(...)) -> dict:
    """Open a folder in File Explorer. Only folders under the library's chosen folders."""
    path = body.get("path")
    if not isinstance(path, str) or not library.is_known_folder(path):
        raise HTTPException(status_code=404, detail="התיקייה לא נמצאה במאגר.")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="פתיחת תיקיות זמינה רק ב-Windows.")
    os.startfile(path)  # type: ignore[attr-defined]
    return {"opened": path}


@router.post("/documents/open")
def open_document(body: dict = Body(...)) -> dict:
    """Open a document in its own program. Only files the library listed can be opened."""
    path = body.get("path")
    if not isinstance(path, str) or not library.is_known_document(path):
        raise HTTPException(status_code=404, detail="המסמך לא נמצא במאגר.")
    if not Path(path).is_file():
        raise HTTPException(status_code=404, detail="הקובץ כבר לא נמצא במקומו.")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="פתיחת מסמכים זמינה רק ב-Windows.")
    os.startfile(path)  # type: ignore[attr-defined]
    return {"opened": path}


# ---- Windows pickers (choose a folder for the library / a program for the shelf) ----

_PICK_FOLDER = (
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$d = New-Object System.Windows.Forms.FolderBrowserDialog;"
    "$d.Description = 'בחירת תיקייה למאגר';"
    "$d.ShowNewFolderButton = $false;"
    "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
    "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }"
)
_PICK_PROGRAM = (
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$d = New-Object System.Windows.Forms.OpenFileDialog;"
    "$d.Title = 'בחירת תוכנה';"
    "$d.Filter = 'תוכנות|*.exe;*.bat;*.cmd;*.py;*.lnk';"
    "$d.DereferenceLinks = $false;"
    "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
    "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.FileName) }"
)


@router.post("/pick")
def pick(body: dict = Body(...)) -> dict:
    """Show the Windows folder / file dialog and return the chosen path (None when cancelled)."""
    kind = body.get("kind")
    if kind not in ("folder", "program"):
        raise HTTPException(status_code=400, detail="kind must be folder or program")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="בחירה מתיבת דו-שיח זמינה רק ב-Windows.")
    import subprocess

    script = "[Console]::OutputEncoding = [Text.Encoding]::UTF8;" + (_PICK_FOLDER if kind == "folder" else _PICK_PROGRAM)
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(status_code=500, detail="פתיחת תיבת הבחירה נכשלה.")
    path = out.stdout.decode("utf-8", errors="replace").strip()
    return {"path": path or None}
