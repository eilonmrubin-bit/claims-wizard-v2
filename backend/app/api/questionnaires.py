"""לקוח חדש: the intake questionnaires in the office Drive folder, synced to this computer."""

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from .. import cases, questionnaire_answer, questionnaire_inbox, questionnaire_status, questionnaire_summary, questionnaire_sync
from ..questionnaire_import import proposed_details
from ..questionnaire_inbox import InboxError

router = APIRouter()


@router.get("/questionnaires/inbox")
def questionnaire_inbox_endpoint() -> dict:
    """Questionnaires in the synced Drive folder, each marked new or already a client."""
    return questionnaire_inbox.scan()


@router.put("/questionnaires/inbox")
def questionnaire_inbox_path_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    try:
        questionnaire_inbox.set_path(body.get("path"))
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return questionnaire_inbox.scan()


@router.get("/questionnaires/inbox/summary")
def questionnaire_inbox_summary_endpoint(file: str) -> dict:
    """The answers of one questionnaire in the folder, in Hebrew (for whoever prepares the claim)."""
    try:
        data = questionnaire_inbox.read_data(file)
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return questionnaire_summary.summary(data)


def _synced_client(file: str) -> str:
    """The saved client a questionnaire file belongs to (by ID number, else name)."""
    answers = questionnaire_inbox.read_data(file).get("a") or {}
    found = questionnaire_inbox._match(questionnaire_inbox._digits(answers.get("id_number")),
                                       questionnaire_inbox._name_key(answers.get("full_name")),
                                       questionnaire_inbox._saved())
    if not found:
        raise InboxError("לא נמצא לקוח שנקלט מהשאלון הזה.")
    return found[0]


@router.get("/questionnaires/inbox/changes")
def questionnaire_changes_endpoint(file: str) -> dict:
    """What changed in the questionnaire since its client last saw it (update from the staffer)."""
    try:
        case_id = _synced_client(file)
        return {"case_id": case_id, "changes": questionnaire_sync.changes(case_id, file)}
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/questionnaires/inbox/update")
def questionnaire_update_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Apply the approved answers of a newer questionnaire to its client."""
    accept = body.get("accept") if isinstance(body.get("accept"), list) else []
    try:
        case_id = _synced_client(str(body.get("file") or ""))
        return questionnaire_sync.apply(case_id, str(body.get("file")), [str(a) for a in accept])
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/questionnaires/preview")
def questionnaire_preview_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Before opening a client from a questionnaire in the folder ({file}): the proposed name, ID
    and defendant, and the saved client with the same ID number (if any)."""
    try:
        data = questionnaire_inbox.read_data(str(body.get("file") or ""))
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    details = proposed_details(data)
    found = questionnaire_inbox._match(questionnaire_inbox._digits(details["id_number"]),
                                       details["full_name"], questionnaire_inbox._saved())
    return {"details": details, "existing_case_id": found[0] if found else None}


@router.get("/questionnaires/case-summary")
def questionnaire_case_summary_endpoint(case_id: str) -> dict:
    """The questionnaire a client was made from, in Hebrew (the panel beside the form)."""
    loaded = cases.load_case(case_id)
    if not loaded.success:
        raise HTTPException(status_code=404, detail="הלקוח לא נמצא.")
    snap = ((loaded.input or {}).get("intake") or {}).get("questionnaire")
    if not isinstance(snap, dict) or not isinstance(snap.get("data"), dict):
        raise HTTPException(status_code=404, detail="הלקוח לא נפתח משאלון.")
    return questionnaire_summary.summary(snap["data"])


@router.post("/questionnaires/case-status")
def questionnaire_case_status_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """{input}: where the client's questionnaire stands and what is still open ("שאלון קליטה")."""
    try:
        return questionnaire_status.status(body.get("input") or {})
    except InboxError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/questionnaires/case-answer")
def questionnaire_case_answer_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """{input, question, value} → {input} with the answer entered in the form (nothing is saved here)."""
    try:
        return {"input": questionnaire_answer.enter(
            body.get("input") or {}, str(body.get("question") or ""), body.get("value"))}
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
