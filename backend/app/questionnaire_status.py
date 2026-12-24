"""Where the questionnaire of an open client stands (user, 22.12.2026): the page "שאלון קליטה".

Read only: the newest answers are read from the client's questionnaire in the Drive folder; when the
file is not there, from the copy kept in the client. Nothing is written to the folder and nothing is
sent: the completion requests to the staffer are made by the questionnaire project, from the same rules.

- asleep   = the staffer put the questionnaire to sleep
- handover = passed on to the lawyer to complete
- waiting  = something in `items` is still open
- review   = every answer is there, and a yellow flag was not marked as handled in the form yet
- complete = nothing is open and every flag was handled (user, 24.12.2026)
An item goes away by itself once its answer arrives, is entered beside it (questionnaire_answer.py),
or its detail is filled in the form. See docs/skills/intake-questionnaire.
"""

from __future__ import annotations

from typing import Any, Callable

from .questionnaire_compare import differences
from .questionnaire_format import TABLES, by_id, check_answers
from .questionnaire_import import build_input
from .questionnaire_inbox import InboxError, _digits, _name_key, read_data
from .questionnaire_sync import _snap, has_update
from .questionnaire_waiting import STALE_DAYS, state
from .required_inputs import week_has_hours


def _same_client(data: dict[str, Any], snap: dict[str, Any]) -> bool:
    """The file is still this client's: the same ID number or name as when it was taken in."""
    new, old = data["a"], snap["data"].get("a") or {}
    ids = _digits(new.get("id_number")), _digits(old.get("id_number"))
    names = _name_key(new.get("full_name")), _name_key(old.get("full_name"))
    return (bool(ids[0]) and ids[0] == ids[1]) or (bool(names[0]) and names[0] == names[1])


def _newest(snap: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """(the questionnaire, whether it was read from the folder)."""
    try:
        data = read_data(str(snap.get("file") or ""))
        if _same_client(data, snap):
            return data, True
    except InboxError:
        pass
    return snap["data"], False


def _has(client: dict[str, Any], section: str, field: str) -> bool:
    return bool(str((client.get(section) or {}).get(field) or "").strip())


def _all(client: dict[str, Any], section: str, *fields: str) -> bool:
    rows = client.get(section) or []
    return bool(rows) and all(r.get(f) for r in rows for f in fields)


def _hours_entered(client: dict[str, Any]) -> bool:
    """Every work pattern of the form has hours (a cyclic or statistical one is entered only by hand)."""
    rows = client.get("work_patterns") or []
    return bool(rows) and all(r.get("pattern_type") in ("cyclic", "statistical") or week_has_hours(r) for r in rows)


def _breaks_seen_to(client: dict[str, Any]) -> bool:
    """The employment was split, or the user marked the flag about the break as handled."""
    flags = (client.get("intake") or {}).get("flags") or []
    return len(client.get("employment_periods") or []) > 1 or any(
        isinstance(f, dict) and f.get("type") == "work_breaks" and f.get("handled") is True for f in flags)


def open_flags(client: dict[str, Any]) -> int:
    """Yellow flags the user has not marked as handled (`handled` in intake.flags)."""
    flags = (client.get("intake") or {}).get("flags") or []
    return sum(1 for f in flags if isinstance(f, dict) and f.get("severity") == "yellow" and f.get("handled") is not True)


# Questions whose detail can be seen in the form. Only fields that are empty until someone fills
# them: a field with a default value (industry, gender) can't tell whether it was filled.
_IN_FORM: dict[str, Callable[[dict[str, Any]], bool]] = {
    "full_name": lambda c: _has(c, "personal_details", "first_name"),
    "birth_year": lambda c: _has(c, "personal_details", "birth_year"),
    "id_number": lambda c: _has(c, "personal_details", "id_number"),
    "employer_name": lambda c: _has(c, "defendant_details", "name"),
    "employer_id": lambda c: _has(c, "defendant_details", "id_number"),
    "employer_address": lambda c: _has(c, "defendant_details", "address"),
    "start_month": lambda c: _all(c, "employment_periods", "start"),
    "end_month": lambda c: _all(c, "employment_periods", "end"),
    "work_days": lambda c: _all(c, "work_patterns"),
    "start_time": lambda c: _all(c, "work_patterns"),
    "end_time": lambda c: _all(c, "work_patterns"),
    "hours_periods": _hours_entered,
    "salary_periods": lambda c: _all(c, "salary_tiers", "type", "amount"),
    "work_breaks": _breaks_seen_to,
    "salary_type": lambda c: _all(c, "salary_tiers", "type", "amount"),
    "salary_amount": lambda c: _all(c, "salary_tiers", "amount"),
    "travel_cost": lambda c: _has(c, "claim_document", "home_travel_cost"),
}


def _in_form(qid: str, client: dict[str, Any]) -> bool:
    return qid in _IN_FORM and _IN_FORM[qid](client)


def _answer_input(qid: str) -> dict[str, Any] | None:
    """What to show for entering the answer; None for a question the wizard does not know, and
    for a table, which is entered in the form itself."""
    q = by_id().get(qid)
    return {"type": q["type"], "options": q.get("options") or []} if q and q["type"] not in TABLES else None


def _open_items(data: dict[str, Any], client: dict[str, Any]) -> list[dict[str, Any]]:
    answers = data["a"]
    good, _ = check_answers(answers)
    found: dict[str, dict[str, Any]] = {}

    def add(kind: str, qid: str, text: str) -> None:
        if qid not in found and not _in_form(qid, client):
            found[qid] = {"kind": kind, "question": qid, "text": text, "input": _answer_input(qid)}

    def label(qid: str) -> str:
        return (by_id().get(qid) or {}).get("he", qid)

    for f in (build_input(data).get("intake") or {}).get("flags") or []:
        if f.get("severity") != "red":
            continue
        if f.get("type") == "employment_period":
            dates = ("start_month", "end_month")
            for qid in [d for d in dates if d not in good] or dates:    # both given but in the wrong order
                add("blocking", qid, label(qid))
        else:
            add("blocking", str(f.get("type")), (by_id().get(f.get("type")) or {}).get("he") or f["text"])
    for qid in data.get("missing") or []:
        if isinstance(qid, str) and answers.get(qid) in (None, "", []):
            add("missing", qid, label(qid))
    for qid, value in answers.items():
        for problem in check_answers({qid: value})[1]:
            add("bad_answer", qid, problem)
    return list(found.values())


def status(client: dict[str, Any]) -> dict[str, Any]:
    """The client as it is in the form → {state, waiting_days, stale, asleep, update, filled_at,
    from_folder, items: [{kind, question, text, input: {type, options} | null}], open_flags,
    differences: [{label, questionnaire, form, section}]}."""
    snap = _snap(client)
    if not snap:
        raise InboxError("הלקוח לא נפתח משאלון.")
    newest, from_folder = _newest(snap)
    # answers the lawyer entered here win over the file, which only the staffer changes
    data = {**newest, "a": {**newest["a"], **(snap.get("answered") or {})}}
    waiting = state(data, 0)
    items = _open_items(data, client)
    asleep = waiting["asleep"]
    flags = open_flags(client)
    taken_in = {**snap["data"], "a": {**(snap["data"].get("a") or {}), **(snap.get("answered") or {})}}
    name = ("asleep" if asleep is not None else "handover" if data.get("handover") else
            "waiting" if items else "review" if flags else "complete")
    has_date = isinstance(data.get("at"), str)
    return {
        "state": name,
        "waiting_days": waiting["waiting_days"] if has_date else None,
        "stale": name in ("waiting", "handover") and has_date and waiting["waiting_days"] >= STALE_DAYS,
        "asleep": asleep,
        "update": from_folder and has_update(client, newest),
        "filled_at": data["at"] if has_date else None,
        "from_folder": from_folder,
        "items": items,
        "open_flags": flags,
        "differences": differences(client, build_input(taken_in)),
    }
