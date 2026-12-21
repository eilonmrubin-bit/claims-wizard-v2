"""/hub API: the wizard's own screens reach the shared settings, the library and search.

Same local-only guard as the rest of the server (main.is_local_request), and on top of it
access.py: only the wizard's own screens get an answer. No other program reads the wizard's
clients or library (user, 21.12.2026).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request

from .. import cases, matters
from . import access, defendants, lawpalace, library, shared_settings

router = APIRouter(prefix="/hub", tags=["hub"])


def _wizard_only(request: Request) -> str:
    try:
        return access.identify(request.headers)
    except access.AccessDenied as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message)


WIZARD_ONLY = Depends(_wizard_only)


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


# ---- shared settings ---------------------------------------------------------


@router.get("/settings")
def get_settings(_: str = WIZARD_ONLY) -> dict:
    return shared_settings.load_settings()


@router.put("/settings")
def put_settings(changes: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
    try:
        return shared_settings.save_settings(changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---- office tools (the affidavit editor link) -------------------------------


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


@router.get("/library/status")
def library_status(_: str = WIZARD_ONLY) -> dict:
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
           limit: int = Query(50, ge=1, le=200), _: str = WIZARD_ONLY) -> dict:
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


@router.get("/defendants")
def suggest_defendants(q: str = Query("", max_length=120), exclude: str | None = Query(None, max_length=100),
                       _: str = WIZARD_ONLY) -> dict:
    """The defendant typed in the form, found in saved clients and earlier claims (suggestions
    only: the form applies one after the user approves it). The wizard's screens only."""
    return {"query": q, "suggestions": defendants.suggest(q, _summaries(), exclude=exclude)}


@router.get("/industries")
def get_industries(_: str = WIZARD_ONLY) -> dict:
    """Industries that can be searched, with the words that point to each."""
    return {"industries": [{"id": k, "name": v["name"], "terms": v["terms"]}
                           for k, v in library.industry_terms().items()]}


@router.get("/search/industry")
def search_by_industry(industry: str = Query(..., max_length=40), limit: int = Query(50, ge=1, le=200),
                       _: str = WIZARD_ONLY) -> dict:
    refresh_clients()
    try:
        results = library.search_industry(industry, limit=limit)
        return {"industry": industry, "results": results}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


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


# ---- Windows folder picker (a folder for the library) -------------------------

_PICK_FOLDER = (
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$d = New-Object System.Windows.Forms.FolderBrowserDialog;"
    "$d.Description = 'בחירת תיקייה למאגר';"
    "$d.ShowNewFolderButton = $false;"
    "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
    "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }"
)
@router.post("/pick")
def pick(body: dict = Body(...), _: str = WIZARD_ONLY) -> dict:
    """Show the Windows folder dialog and return the chosen path (None when cancelled)."""
    kind = body.get("kind")
    if kind != "folder":
        raise HTTPException(status_code=400, detail="kind must be folder")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="בחירה מתיבת דו-שיח זמינה רק ב-Windows.")
    import subprocess

    script = "[Console]::OutputEncoding = [Text.Encoding]::UTF8;" + _PICK_FOLDER
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(status_code=500, detail="פתיחת תיבת הבחירה נכשלה.")
    path = out.stdout.decode("utf-8", errors="replace").strip()
    return {"path": path or None}
