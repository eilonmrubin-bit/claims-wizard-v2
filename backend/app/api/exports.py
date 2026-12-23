"""The Word and Excel files: the statement of claim (כתב תביעה) and the calculation appendix."""

import hashlib
import json
import logging
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response

from .. import __version__, cases, drive_clients, winpaths, wording_store
from ..calc_fingerprint import calc_stamp, input_key
from ..pipeline import run_full_pipeline
from ..required_inputs import missing_required
from ..ssot_io.read_input import read_ssot_input
from ..ssot_io.serialize import serialize_calculation_result
from ..wording_store import stamp
from .wording import in_office_wording

router = APIRouter()
logger = logging.getLogger(__name__)

# app.export is imported inside the endpoints: it loads openpyxl, and the window should open first


def _export_fingerprint(payload: dict, file_name: str) -> str:
    """What an export is made from: the request data, the file type and the program version.

    The same case data gives the same fingerprint, so the file made earlier can be reopened as is.
    """
    # case_id is part of it: a file made for one client is never reused for another
    data = {k: v for k, v in payload.items() if k not in ("open", "file_name")}
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(f"{__version__}|{Path(file_name).suffix.lower()}|{text}".encode("utf-8")).hexdigest()


def _deliver_export(content: bytes, media_type: str, payload: Any, headers: dict[str, str] | None = None,
                    kind: str = "file"):
    """Answer an exported file.

    With {"open": true, "file_name": ...} on the Windows program: the file goes to
    Documents\\אשף התביעות and opens in Word/Excel, answering {"opened": true, "path", "file_name",
    "status"}. status "existing": the file made earlier from the same data is opened as is (edits
    made in it stay); "replaced": the data changed and the old file was
    replaced; "created": a new file. When it must be replaced but is open in Word/Excel: 409.
    Otherwise (or off Windows) the file itself is answered, and the browser downloads it.
    """
    if isinstance(payload, dict) and payload.get("open"):
        raw = str(payload.get("file_name") or "").strip()
        name = "".join(c for c in raw if c >= " " and c not in '\\/:*?"<>|').strip()[:150]
        # Only Word/Excel files: the file is opened with its program, so the name must not make
        # it something Windows would run (.bat, .exe ...)
        if name and Path(name).suffix.lower() in (".docx", ".xlsx"):
            fingerprint = _export_fingerprint(payload, name)
            program = "Excel" if name.lower().endswith(".xlsx") else "Word"
            # One file of each kind per client: a new one deletes the previous (winpaths.save_export)
            case_id = "".join(c for c in str(payload.get("case_id") or "") if c.isalnum() or c == "-")
            owner = f"{case_id}|{kind}" if case_id else None
            try:
                saved = winpaths.save_and_open(content, name, fingerprint, owner)
            except winpaths.FileInUse:
                raise HTTPException(
                    status_code=409,
                    detail=f"הנתונים השתנו מאז שהקובץ נוצר, אבל הוא פתוח ב-{program} ולכן אי אפשר להחליף אותו. "
                    f"יש לסגור אותו ב-{program} וללחוץ שוב על הכפתור.",
                )
            except OSError:
                saved = None
            if saved is not None:
                path, status = saved
                return JSONResponse(
                    {"opened": True, "path": str(path), "file_name": path.name, "status": status},
                    headers=headers,
                )
    return Response(content=content, media_type=media_type, headers=headers)


def _saved_export(name: str) -> Path | None:
    """A file in Documents\\אשף התביעות saved by an export, by its bare name."""
    if sys.platform != "win32" or not name or Path(name).name != name:
        return None
    path = winpaths.exports_dir() / name
    return path if path.is_file() else None


@router.get("/export/saved")
def export_saved_endpoint(name: str) -> dict:
    """Whether an exported file of this name is in the exports folder (the "הצג בתיקייה" button)."""
    return {"exists": _saved_export(name) is not None}


@router.post("/export/show")
def export_show_endpoint(payload: dict[str, Any] = Body(...)) -> dict:
    """Open the exports folder in Explorer with the file selected."""
    path = _saved_export(str(payload.get("file_name") or ""))
    if path is None:
        raise HTTPException(status_code=404, detail="הקובץ לא נמצא בתיקייה.")
    return {"shown": winpaths.show_in_explorer(path)}


@router.get("/export/drive")
def export_drive_endpoint() -> dict:
    """Whether the client folders in Drive are on this computer (the "שמור בדרייב" button)."""
    return {"available": drive_clients.root() is not None}


@router.post("/export/drive")
def export_drive_save_endpoint(payload: dict[str, Any] = Body(...)) -> dict:
    """Copy an exported file to the client's folder in Drive (drive_clients.py)."""
    path = _saved_export(str(payload.get("file_name") or ""))
    if path is None:
        raise HTTPException(status_code=404, detail="הקובץ לא נמצא בתיקייה מסמכים › אשף התביעות. יש להפיק אותו קודם.")
    case_id = str(payload.get("case_id") or "")
    loaded = cases.load_case(case_id) if case_id else None
    if loaded is None or not loaded.success:
        raise HTTPException(status_code=400, detail="כדי לשמור בדרייב צריך לשמור קודם את הלקוח.")
    try:
        return drive_clients.save(path, case_id, loaded.input or {})
    except drive_clients.DriveError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except OSError:
        raise HTTPException(status_code=500, detail="השמירה בדרייב נכשלה. יש לבדוק ש-Google Drive פועל.")


INTERNAL_EXPORT_ERROR = (
    "תקלה פנימית: מספר במסמך אינו תואם את החישוב, ולכן המסמך לא הופק. "
    "זו תקלה בתוכנה ולא בנתונים שהוזנו. נא לדווח עליה, והפרטים נשמרו ביומן התוכנה (log.txt).")


def _refuse_mismatch(kind: str, ssot: dict, problems: list) -> None:
    """A document that does not agree with the calculation is a bug in the program: it is not
    produced (user, 21.12.2026). The details go to the log (log.txt in the Windows program)."""
    if not problems:
        return
    case = ((ssot.get("input") or {}).get("case_metadata") or {}).get("case_id") or ""
    msg = f"[export {kind}] {len(problems)} mismatch(es) with the calculation, case {case}, version {__version__}:"
    logger.error(msg)
    print(msg, *[f"  - {p}" for p in problems], sep="\n", file=sys.stderr, flush=True)
    raise HTTPException(status_code=500, detail=INTERNAL_EXPORT_ERROR)


def _export_ssot(payload: dict[str, Any], alternative: bool = False) -> dict[str, Any]:
    """The SSOT an export is built from. The screen sends the results it shows; when they were
    calculated by another version of the calculation (a case saved before an update, a window
    left open), they are calculated again here from their own input, so a court document never
    holds numbers the current calculation would not give (architecture review, 21.12.2026)."""
    ssot = payload.get("ssot") if isinstance(payload, dict) else None
    if not isinstance(ssot, dict) or not ssot.get("claim_summary") or not ssot.get("input"):
        raise HTTPException(status_code=400, detail="אין תוצאות חישוב לייצוא. יש לחשב קודם.")
    if bool(ssot["input"].get("alternative")) != alternative:
        raise HTTPException(status_code=400, detail="התחשיב החלופי מיוצא לאקסל בלבד." if not alternative
                            else "לא נבחר תחשיב חלופי.")
    # Before the stamp: results that were calculated without a required value are not exported either
    missing = missing_required(ssot["input"])
    if missing:
        raise HTTPException(status_code=400, detail="המסמך לא הופק. " + " ".join(e["message"] for e in missing))
    # The same calculation and the same input: the results stand. Otherwise (another version
    # of the calculation, or a form part the screen replaced that the calculation reads, such
    # as the permit deduction) they are calculated again from the input as it is now.
    if ssot.get("calc_stamp") == calc_stamp() and ssot.get("input_key") \
            and ssot.get("input_key") == input_key(ssot["input"]):
        return ssot
    try:
        result = run_full_pipeline(read_ssot_input(ssot["input"]))
    except Exception:
        result = None
    if result is None or not result.success:
        raise HTTPException(status_code=400, detail="התוצאות שעל המסך חושבו בגרסה קודמת של התוכנה. "
                                                    "יש ללחוץ \"חשב\" ולהפיק שוב.")
    fresh = json.loads(json.dumps(serialize_calculation_result(result.ssot), ensure_ascii=False,
                                  default=jsonable_encoder))
    fresh |= {"calc_stamp": calc_stamp(), "input_key": input_key(fresh["input"])}
    payload["ssot"] = fresh
    return fresh


@router.post("/export/excel")
def export_excel_endpoint(payload: dict[str, Any] = Body(...)):
    """Build the Excel appendix from a computed SSOT (as returned by /calculate).

    Body: {"ssot": {...}}. Answers the xlsx file; a sheet whose total does not match
    claim_summary refuses the export (_refuse_mismatch).
    """
    from ..export.excel_appendix import build_appendix

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        content, problems = build_appendix(ssot)
    except Exception as e:  # malformed SSOT: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את הנספח: {e}")
    _refuse_mismatch("excel", ssot, problems)
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload,
        {},
        kind="appendix",
    )


@router.post("/export/excel/detailed")
def export_detailed_endpoint(payload: dict[str, Any] = Body(...)):
    """The detailed Excel for the affidavits stage (פירוט חישובים): as the appendix, with
    overtime shift by shift. Same totals; a separate file per client (kind "detailed")."""
    from ..export.excel_appendix import build_appendix

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        content, problems = build_appendix(ssot, kind="detailed")
    except Exception as e:  # malformed SSOT: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את הקובץ: {e}")
    _refuse_mismatch("excel", ssot, problems)
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload,
        {},
        kind="detailed",
    )


@router.post("/export/excel/alternatives")
def export_alternatives_endpoint(payload: dict[str, Any] = Body(...)):
    """Excel of the alternative calculation (results side panel, user 13.12.2026): the same
    sheets as the appendix, built from the SSOT computed with SSOTInput.alternative."""
    from ..export.excel_appendix import build_appendix

    ssot = _export_ssot(payload, alternative=True)
    try:
        content, problems = build_appendix(ssot, kind="alternative")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את הקובץ: {e}")
    _refuse_mismatch("excel", ssot, problems)
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload,
        {},
        kind="alternatives",
    )


@router.post("/defendant/detect")
def detect_defendant_endpoint(payload: dict[str, Any] = Body(...)):
    """What the claim will call a defendant whose type was not chosen by hand: a company, a man,
    a woman, a person of unknown gender ("person") or unknown (None). Body: {name, id_number}."""
    from ..export.defendant_type import detect

    name, id_number = payload.get("name"), payload.get("id_number")
    found = detect(name if isinstance(name, str) else None, id_number if isinstance(id_number, str) else None)
    return {"kind": found.kind, "basis": found.basis}


# =============================================================================
# Export: statement of claim (כתב תביעה) in Word
# =============================================================================


@router.post("/export/claim")
def export_claim_endpoint(payload: dict[str, Any] = Body(...)):
    """Fill the office's statement-of-claim template from a computed SSOT.

    Body: {"ssot": {...}} as returned by /calculate. Answers the docx file.
    """
    from ..export.claim_docx import build_claim_docx_checked

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        content, problems = build_claim_docx_checked(ssot)
    except Exception as e:  # malformed SSOT: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את כתב התביעה: {e}")
    _refuse_mismatch("claim", ssot, problems)
    # the manager's wording, last: the document was already checked against the calculation
    content, wording, note = in_office_wording(content, ssot)
    payload["wording"] = stamp(wording)  # another wording = another file (_export_fingerprint)
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        payload,
        {"X-Wording": note} if note else {},
        kind="claim",
    )


@router.post("/export/affidavit")
def export_affidavit_endpoint(payload: dict[str, Any] = Body(...)):
    """The plaintiff's affidavit (docs/skills/affidavit): {"ssot": {...}, "options": {document,
    verification, signed_on, language, in_israel, lawyer}}. Answers the docx file."""
    from ..export.affidavit_docx import build_affidavit_in_wording, parse_options
    from ..hub.shared_settings import load_settings

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        opts = parse_options(payload.get("options"), ssot, load_settings()["office"])
        wording = wording_store.load()
        content, problems, left = build_affidavit_in_wording(ssot, opts, wording)
    except Exception as e:  # malformed SSOT or choices: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את התצהיר: {e}")
    _refuse_mismatch("affidavit", ssot, problems)
    # one wording in both documents; what can't be said in the first person is left yellow
    payload["wording"] = stamp(wording if left is not None else None)
    note = "not-applied" if left is None else f"affidavit-{left}" if left else ""
    return _deliver_export(
        content, "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        payload, {"X-Wording": note} if note else {}, kind=f"affidavit-{opts.document}")
