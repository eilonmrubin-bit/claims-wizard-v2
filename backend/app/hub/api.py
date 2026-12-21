"""/hub API: how the wizard's screens and the office's other tools reach the hub.

Same local-only guard as the rest of the server (main.is_local_request), and on top of it the
hub's protection layer (access.py): only the wizard's own screens and registered tools that
send their key get an answer; each tool reads only what its permissions allow; every tool
request is written to the access log.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request

from .. import __version__, cases, matters
from . import HUB_API_VERSION, access, defendants, lawpalace, library, shared_settings, tools
from .jsonfile import write_json
from .paths import DISCOVERY_FILE, LIBRARY_FILE, SETTINGS_FILE, TOOLS_FILE, hub_dir, hub_file

router = APIRouter(prefix="/hub", tags=["hub"])


def _caller(request: Request) -> tuple[str, list[str]]:
    try:
        return access.identify(request.headers, tools.list_tools())
    except access.AccessDenied as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message)


def _require(permission: str | None):
    """None = any registered tool (shared settings); "wizard" = the wizard's own screens only."""
    def check(request: Request) -> str:
        caller, perms = _caller(request)
        if caller == access.WIZARD:
            return caller
        if permission == access.WIZARD or (permission and permission not in perms):
            access.log(caller, request.url.path.removeprefix("/hub/"), allowed=False)
            raise HTTPException(status_code=403, detail="לכלי הזה אין הרשאה לפעולה הזאת.")
        return caller
    return check


ANY_TOOL = Depends(_require(None))
WIZARD_ONLY = Depends(_require(access.WIZARD))
CLIENTS = Depends(_require("clients"))
LIBRARY = Depends(_require("library"))


def _log(caller: str, action: str, **kw) -> None:
    if caller != access.WIZARD:  # the wizard's own screens are the user himself
        access.log(caller, action, **kw)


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


def _lawpalace_labels() -> list[dict]:
    """The names of the היכל המשפט folders (local, read only). Its documents folder joins the
    library the first time it is found."""
    library.add_lawpalace_root(lawpalace.docs_folder())
    return lawpalace.folder_labels()


def refresh_library_in_background() -> bool:
    return library.start_refresh(_summaries, _matters, _lawpalace_labels)


def info(url: str) -> dict[str, Any]:
    folder = hub_dir()
    return {
        "hub_api": HUB_API_VERSION,
        "app": "claims-wizard",
        "app_version": __version__,
        "url": url,
        "hub_dir": str(folder),
        "files": {
            # In the shared clients folder when the office uses one (all computers, same settings)
            "settings": str(shared_settings.settings_path()),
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
def get_settings(caller: str = ANY_TOOL) -> dict:
    _log(caller, "settings")
    return shared_settings.load_settings()


@router.put("/settings")
def put_settings(changes: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
    try:
        return shared_settings.save_settings(changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---- tools -------------------------------------------------------------------


@router.get("/tools")
def get_tools(_: str = WIZARD_ONLY) -> dict:
    return {"tools": tools.list_tools()}


@router.put("/tools")
def put_tools(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
    try:
        return {"tools": tools.save_tools(body.get("tools"))}
    except tools.ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/tools/{tool_id}/open")
def open_tool(tool_id: str, request: Request, body: dict | None = Body(None), _: str = WIZARD_ONLY) -> dict:
    client_id = (body or {}).get("client_id")
    if client_id is not None and not (isinstance(client_id, str) and cases._CASE_ID_PATTERN.match(client_id)):
        raise HTTPException(status_code=400, detail="מזהה לקוח שגוי.")
    try:
        tools.launch_tool(tool_id, _base_url(request), client_id)
    except tools.ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    access.log(tool_id, "opened", client_id=client_id)
    return {"opened": tool_id}


@router.post("/office-tools/{tool_id}/open")
def open_office_tool(tool_id: str, _: str = WIZARD_ONLY) -> dict:
    """Open one of the office's Claude tools (office_tools.py) in the default browser."""
    from . import office_tools
    try:
        office_tools.open_office_tool(tool_id)
    except office_tools.UnknownTool:
        raise HTTPException(status_code=404, detail="הכלי לא נמצא.")
    return {"opened": tool_id}


# ---- library -----------------------------------------------------------------


@router.get("/access-log")
def get_access_log(limit: int = Query(200, ge=1, le=1000), _: str = WIZARD_ONLY) -> dict:
    """What the registered tools read and when (newest first). No content, no search texts."""
    return {"entries": access.read_log(limit)}


@router.get("/library/status")
def library_status(_: str = LIBRARY) -> dict:
    return library.status()


@router.post("/library/refresh")
def library_refresh(_: str = WIZARD_ONLY) -> dict:
    return {"started": refresh_library_in_background()}


@router.get("/library/roots")
def get_roots(_: str = WIZARD_ONLY) -> dict:
    return {"roots": library.list_roots()}


@router.put("/library/roots")
def put_roots(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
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
           limit: int = Query(50, ge=1, le=200), caller: str = LIBRARY) -> dict:
    """kind: None (clients + documents, names and text), "clients", "documents", or "folders"
    (folder names only, one result per case folder, never document text)."""
    if kind not in (None, "clients", "documents", "folders"):
        raise HTTPException(status_code=400, detail="kind must be clients, documents or folders")
    refresh_clients()
    if kind == "folders":
        results = library.search(q, limit=limit, kind="clients") + library.search_folders(q, limit=limit)
    else:
        results = library.search(q, limit=limit, kind=kind)
    _log(caller, f"search:{kind or 'all'}", results=len(results))
    return {"query": q, "results": results,
            "marks": [library.SNIPPET_OPEN, library.SNIPPET_CLOSE]}


@router.get("/defendants")
def suggest_defendants(q: str = Query("", max_length=120), exclude: str | None = Query(None, max_length=100),
                       _: str = WIZARD_ONLY) -> dict:
    """The defendant typed in the form, found in saved clients and earlier claims (suggestions
    only: the form applies one after the user approves it). The wizard's screens only."""
    return {"query": q, "suggestions": defendants.suggest(q, _summaries(), exclude=exclude)}


@router.get("/industries")
def get_industries(_: str = LIBRARY) -> dict:
    """Industries that can be searched, with the words that point to each."""
    return {"industries": [{"id": k, "name": v["name"], "terms": v["terms"]}
                           for k, v in library.industry_terms().items()]}


@router.get("/search/industry")
def search_by_industry(industry: str = Query(..., max_length=40), limit: int = Query(50, ge=1, le=200),
                       caller: str = LIBRARY) -> dict:
    refresh_clients()
    try:
        results = library.search_industry(industry, limit=limit)
        _log(caller, f"search:industry:{industry}", results=len(results))
        return {"industry": industry, "results": results}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/clients")
def get_clients(caller: str = CLIENTS) -> dict:
    refresh_clients()
    clients = library.list_clients()
    _log(caller, "clients", results=len(clients))
    return {"clients": clients}


@router.get("/clients/{case_id}")
def get_client(case_id: str, caller: str = CLIENTS) -> dict:
    """A client's saved input (the SSOT input as saved by the wizard) and its documents."""
    result = cases.load_case(case_id)
    if not result.success:
        raise HTTPException(status_code=404, detail=result.error or "הלקוח לא נמצא.")
    names = cases.case_display_names(result.input or {})
    _log(caller, "client", client_id=case_id)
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
def open_folder(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
    """Open a folder in File Explorer. Only folders under the library's chosen folders."""
    path = body.get("path")
    if not isinstance(path, str) or not library.is_known_folder(path):
        raise HTTPException(status_code=404, detail="התיקייה לא נמצאה במאגר.")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="פתיחת תיקיות זמינה רק ב-Windows.")
    os.startfile(path)  # type: ignore[attr-defined]
    return {"opened": path}


@router.post("/documents/open")
def open_document(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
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


# ---- היכל המשפט ---------------------------------------------------------------


@router.get("/lawpalace")
def get_lawpalace(_: str = WIZARD_ONLY) -> dict:
    path = lawpalace.get_path()
    return {"path": path, "exists": Path(path).is_dir()}


@router.put("/lawpalace")
def put_lawpalace(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
    try:
        path = lawpalace.set_path(body.get("path"))
    except lawpalace.LawPalaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"path": path, "exists": Path(path).is_dir()}


@router.post("/lawpalace/check")
def check_lawpalace(_: str = WIZARD_ONLY) -> dict:
    """Structure check: table and column names and counts only, saved as a text file on the desktop."""
    try:
        data = lawpalace.structure_check()
    except lawpalace.LawPalaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # unexpected (driver, PowerShell): say so, keep the app running
        raise HTTPException(status_code=500, detail=f"הבדיקה נכשלה: {exc}")
    report = lawpalace.write_report(data)
    if sys.platform == "win32":
        os.startfile(str(report))  # type: ignore[attr-defined]
    tables = sum(len(db.get("tables") or []) for db in data["databases"])
    return {"report": str(report), "databases": len(data["databases"]), "tables": tables,
            "doc_folders": data["doc_folders"]}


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
def pick(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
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
