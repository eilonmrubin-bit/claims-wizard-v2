"""Printing the final claim with the exhibits it cites, as one unit (export/print_bundle.py)."""

import base64
import binascii
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import Response

from .. import winpaths
from ..calc_fingerprint import input_key
from . import exports

router = APIRouter()

CHANGED = ("נתוני הלקוח השתנו מאז שהופק כתב התביעה, או שהוא הופק בגרסה קודמת של התוכנה. "
           "יש לוודא שהסכומים שבנספחים תואמים לכתב התביעה.")
OPEN_IN_WORD = "כתב התביעה פתוח בוורד. יודפס הקובץ כפי שנשמר לאחרונה, ולכן יש לשמור אותו לפני ההדפסה."


def _open_in_word(path: Path) -> bool:
    """Word keeps a "~$" file beside a document that is open for editing."""
    return any((path.parent / n).exists() for n in (f"~${path.name}", f"~${path.name[2:]}"))


def _sources(payload: dict[str, Any]) -> tuple[Path, bytes, bytes | None, list, list[str]]:
    """The claim's saved file, the appendix that belongs to it, its exhibits, and what to warn of."""
    from ..export.excel_appendix import build_appendix
    from ..export.print_bundle import BundleError, exhibits

    ssot = exports._export_ssot(payload)
    path = exports._saved_export(str(payload.get("file_name") or ""))
    if path is None or path.suffix.lower() != ".docx":
        raise HTTPException(status_code=404, detail="כתב התביעה לא נמצא בתיקייה מסמכים › אשף התביעות. יש להפיק אותו קודם.")
    now = input_key(ssot["input"])
    made = winpaths.made_from(path)
    saved = winpaths.owned_export(str(payload.get("case_id") or ""), "appendix")
    try:
        claim = path.read_bytes()
        # The appendix as the office saved it, when it was made from the claim's own data;
        # otherwise it is built now (the saved Excel file is not touched)
        if saved and made and winpaths.made_from(saved) == made:
            appendix, problems = saved.read_bytes(), []
        else:
            appendix, problems = build_appendix(ssot)
    except OSError:
        raise HTTPException(status_code=409, detail="אי אפשר לקרוא את הקבצים. יש לסגור אותם בוורד ובאקסל ולנסות שוב.")
    exports._refuse_mismatch("print", ssot, problems)
    try:
        items = exhibits(claim, appendix, ssot)
    except BundleError as e:
        raise HTTPException(status_code=400, detail=str(e))
    warnings = [CHANGED] if made is None or made != now else []
    if _open_in_word(path):
        warnings.append(OPEN_IN_WORD)
    return path, claim, appendix, items, warnings


@router.post("/export/print/plan")
def print_plan_endpoint(payload: dict[str, Any] = Body(...)) -> dict:
    """What will be printed. Body: {ssot, case_id, file_name (the claim's file)}."""
    path, _, _, items, warnings = _sources(payload)
    return {
        "file_name": path.name,
        "saved_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes"),
        "exhibits": [{"letter": e.letter, "title": e.title, "from_appendix": e.sheet is not None} for e in items],
        "warnings": warnings,
    }


@router.post("/export/print")
def print_claim_endpoint(payload: dict[str, Any] = Body(...)):
    """The claim and its exhibits in one PDF. Body: as the plan, with duplex,
    letters (the exhibits to print; without it, all of them) and files: {letter: [{name, data (base64)}]}."""
    from ..export import office_pdf
    from ..export.print_bundle import Attached, Bundle, BundleError, build_pdf

    path, claim, appendix, items, _ = _sources(payload)
    if isinstance(chosen := payload.get("letters"), list):
        items = [e for e in items if e.letter in chosen]
    try:
        files = {str(letter): [Attached(str(f["name"]), base64.b64decode(f["data"], validate=True)) for f in group]
                 for letter, group in (payload.get("files") or {}).items()}
    except (AttributeError, KeyError, TypeError, binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="אחד הקבצים שצורפו לא נקרא. יש לצרף אותו שוב.")
    try:
        pdf = build_pdf(Bundle(claim, appendix, items, files, bool(payload.get("duplex"))), office_pdf.convert)
    except BundleError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return Response(content=pdf, media_type="application/pdf")
