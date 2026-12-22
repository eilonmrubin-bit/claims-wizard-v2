"""Where the questionnaire of an open client stands (user, 22.12.2026): the status panel in "קליטה".

Read only: the newest answers are read from the client's questionnaire in the Drive folder; when the
file is not there, from the copy kept in the client. Nothing is written and nothing is sent: the
completion requests to the staffer are made by the questionnaire project, from the same rules.

- asleep   = the staffer put the questionnaire to sleep
- handover = passed on to the lawyer to complete
- waiting  = something in `items` is still open
- complete = nothing is open
An item goes away by itself once its answer arrives, or, for the red flags, once the form has the
detail. See docs/skills/intake-questionnaire.
"""

from __future__ import annotations

from typing import Any

from .questionnaire_format import by_id, check_answers
from .questionnaire_import import build_input
from .questionnaire_inbox import InboxError, _digits, _name_key, read_data
from .questionnaire_sync import _client, _snap, has_update
from .questionnaire_waiting import state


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


# the question behind each red flag of the import
_FLAG_QUESTION = {"employer_id": "employer_id", "employment_period": "start_month"}


def _filled_in_form(kind: str | None, client: dict[str, Any]) -> bool:
    """A red flag the lawyer already settled in the form."""
    if kind == "employer_id":
        return bool(str((client.get("defendant_details") or {}).get("id_number") or "").strip())
    if kind == "employment_period":
        periods = client.get("employment_periods") or []
        return bool(periods) and all(p.get("start") and p.get("end") for p in periods)
    return False


def _open_items(data: dict[str, Any], client: dict[str, Any]) -> list[dict[str, Any]]:
    answers = data["a"]
    items = []
    for f in (build_input(data).get("intake") or {}).get("flags") or []:
        if f.get("severity") == "red" and not _filled_in_form(f.get("type"), client):
            items.append({"kind": "blocking", "question": _FLAG_QUESTION.get(f.get("type")), "text": f["text"]})
    for qid in data.get("missing") or []:
        if isinstance(qid, str) and answers.get(qid) in (None, "", []):
            items.append({"kind": "missing", "question": qid, "text": (by_id().get(qid) or {}).get("he", qid)})
    for qid, value in answers.items():
        items += [{"kind": "bad_answer", "question": qid, "text": p} for p in check_answers({qid: value})[1]]
    return items


def status(case_id: str) -> dict[str, Any]:
    """{state, waiting_days, stale, asleep, update, filled_at, from_folder, items: [{kind, question, text}]}.
    `question` = the question id, from which the screen links to the form section."""
    client = _client(case_id)
    snap = _snap(client)
    if not snap:
        raise InboxError("הלקוח לא נפתח משאלון.")
    data, from_folder = _newest(snap)
    waiting = state(data, 0)
    items = _open_items(data, client)
    asleep = waiting["asleep"]
    name = ("asleep" if asleep is not None else "handover" if data.get("handover") else
            "waiting" if items else "complete")
    has_date = isinstance(data.get("at"), str)
    return {
        "state": name,
        "waiting_days": waiting["waiting_days"] if has_date else None,
        "stale": name in ("waiting", "handover") and has_date and waiting["stale"],
        "asleep": asleep,
        "update": from_folder and has_update(client, data),
        "filled_at": data["at"] if has_date else None,
        "from_folder": from_folder,
        "items": items,
    }
