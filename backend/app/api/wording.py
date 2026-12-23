"""The wording of the statement of claim: load the file of "עורך הנוסחים", see it, go back to the program's own."""

import logging
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from .. import case_folder, wording_store
from ..export.claim_rewording import gender_of, outdated, reword

router = APIRouter()
logger = logging.getLogger(__name__)


def _status(data: dict | None, refused: list[dict] | None = None) -> dict:
    sentences = data["sentences"] if data else []
    return {
        "loaded": data is not None,
        "loaded_at": data.get("loaded_at") if data else None,
        "sentences": sum(1 for s in sentences if not s["law"]),
        "phrases": len(data["phrases"]) if data else 0,
        "law": sum(1 for s in sentences if s["law"]),
        "refused": refused or [],
        "outdated": outdated(data) if data else [],
    }


@router.get("/wording")
def get_wording() -> dict:
    return _status(wording_store.load())


@router.post("/wording")
def post_wording(payload: Any = Body(...)) -> dict:
    try:
        data, refused = wording_store.save(payload)
    except wording_store.BadWording as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except case_folder.FolderUnavailable:
        raise  # answered with its own message
    except OSError:
        raise HTTPException(status_code=500, detail="הנוסחים לא נשמרו. יש לבדוק שתיקיית המשרד זמינה ולנסות שוב.")
    return _status(data, refused)


@router.delete("/wording")
def delete_wording() -> dict:
    try:
        wording_store.remove()
    except case_folder.FolderUnavailable:
        raise  # answered with its own message
    except OSError:
        raise HTTPException(status_code=500, detail="הנוסחים לא הוסרו. יש לבדוק שתיקיית המשרד זמינה ולנסות שוב.")
    return _status(None)


def in_office_wording(content: bytes, ssot: dict) -> tuple[bytes, dict | None, str]:
    """The checked claim in the manager's wording: (file, the wording used, X-Wording for the screen).
    Whatever goes wrong here, the claim is delivered in the program's own wording."""
    data = wording_store.load()
    if data is None:
        return content, None, ""
    try:
        return reword(content, data, gender_of(ssot.get("input") or {}))[0], data, "outdated" if outdated(data) else ""
    except Exception:
        logger.exception("the office's wording was not applied")
        return content, None, "not-applied"
