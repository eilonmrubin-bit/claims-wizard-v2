"""An answer the lawyer enters beside an open item of the questionnaire (user, 22.12.2026).

The answer fills the same form fields the questionnaire would have filled (questionnaire_import), so
there is one mapping and no second set of rules. It changes only the client in the form: the file in the
Drive folder stays as the staffer saved it. A field that was already filled by hand is never overwritten.
"""

from __future__ import annotations

import copy
from typing import Any

from .questionnaire_format import by_id, check_answers
from .questionnaire_import import build_input
from .questionnaire_inbox import InboxError
from .questionnaire_sync import _put, _snap, leaves

NOTES = ("case_metadata", "notes")
# What the form itself writes into a new client (frontend helpers.createEmptyInput): not a detail
# that somebody filled in, so an answer takes its place
FORM_DEFAULTS = {("termination_reason",): "fired", ("claim_document", "no_employment_notice"): True}


def _empty(value: Any) -> bool:
    """Nothing entered yet (the form keeps an empty number as 0)."""
    return value is not False and not value


def _implausible(question: str, value: Any) -> bool:
    """A value the import would drop (cut off while typing): it must not close the item."""
    if question == "birth_year":
        return not 1900 < value < 2100
    if question == "salary_amount":
        return value <= 0
    return by_id()[question]["type"] == "month" and not "1950" < value[:4] < "2100"


def _get(target: Any, path: tuple) -> Any:
    for k in path:
        if isinstance(k, int):
            target = target[k] if isinstance(target, list) and k < len(target) else None
        else:
            target = target.get(k) if isinstance(target, dict) else None
    return target


def _flags(built: dict[str, Any]) -> list[dict[str, Any]]:
    return (built.get("intake") or {}).get("flags") or []


def enter(client: dict[str, Any], question: str, value: Any) -> dict[str, Any]:
    """The client with the answer entered in its form fields (the client passed in is not changed)."""
    snap = _snap(client)
    if not snap:
        raise InboxError("הלקוח לא נפתח משאלון.")
    if question not in by_id():
        raise InboxError("האשף לא מכיר את השאלה הזאת, ולכן אין לה מקום בטופס.")
    if isinstance(value, str):
        value = value.strip()
    if question not in check_answers({question: value})[0]:
        raise InboxError("התשובה חסרה או אינה בסוג הנכון.")
    if _implausible(question, value):
        raise InboxError("הערך לא סביר ולא הוכנס לטופס. לבדוק ולתקן.")
    base = snap["data"]
    entered = {**base, "a": {**(base.get("a") or {}), question: copy.deepcopy(value)},
               "missing": [q for q in base.get("missing") or [] if q != question]}
    before, after = build_input(base), build_input(entered)

    updated = copy.deepcopy(client)
    for path, new in leaves(before, after, client):
        current = _get(client, path)
        if path == NOTES:                        # the notes are a list of lines: only add the new ones
            known = _get(before, NOTES).split("\n")
            lines = [line for line in new.split("\n") if line not in known]
            new = "\n".join([*([current] if current else []), *lines])
        elif path[0] == "right_toggles" and current not in (_get(before, path), new):
            continue                             # the user's own choice of rights stays
        elif not _empty(current) and current not in (_get(before, path), new, FORM_DEFAULTS.get(path)):
            raise InboxError("הפרט הזה כבר מולא בטופס ולא הוחלף. אפשר לשנות אותו בסעיף עצמו.")
        _put(updated, path, new)

    intake = updated["intake"]
    old_flags, new_flags = _flags(before), _flags(after)
    kept = [f for f in intake.get("flags") or [] if f not in old_flags or f in new_flags]
    intake["flags"] = kept + [f for f in new_flags if f not in old_flags and f not in kept]
    intake["questionnaire"] = {**snap, "data": entered,
                               "answered": {**(snap.get("answered") or {}), question: value}}
    return updated
