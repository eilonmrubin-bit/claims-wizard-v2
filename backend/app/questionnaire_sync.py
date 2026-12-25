"""Updates from the staffer to a client already taken in (user, 21.12.2026).

The client keeps the questionnaire it was made from (input.intake.questionnaire: the answers
applied, the answers last seen, the file). When a newer version of that questionnaire is saved in
the Drive folder, "לקוח חדש" shows "יש עדכון מנסרין". The user sees only the answers that changed
or were added, and approves each one. Only the form fields those answers fill are changed; anything
the user typed elsewhere stays. The wizard only reads the folder.
"""

from __future__ import annotations

import copy
from datetime import date
from typing import Any

from . import cases
from .questionnaire_format import by_id
from .questionnaire_import import build_input
from .questionnaire_inbox import InboxError, read_data
from .questionnaire_summary import _answer

_KEEP = ("q", "lang", "staff", "at", "a", "missing", "handover", "sleep")


def snapshot(data: dict[str, Any], file: str | None = None) -> dict[str, Any]:
    """What a client keeps of the questionnaire it was made from."""
    kept = {k: data[k] for k in _KEEP if k in data}
    snap = {"data": kept, "seen": copy.deepcopy(kept.get("a") or {})}
    if file:
        snap["file"] = file
    return snap


def _shown(q: dict | None, v: Any) -> str:
    if v is None:
        return "לא נענתה"
    return _answer(q, v) if q else str(v)


def _client(case_id: str) -> dict[str, Any]:
    loaded = cases.load_case(case_id)
    if not loaded.success or not isinstance(loaded.input, dict):
        raise InboxError(loaded.error or "הלקוח לא נמצא.")
    return loaded.input


def _snap(input_data: dict[str, Any]) -> dict[str, Any] | None:
    snap = ((input_data.get("intake") or {}).get("questionnaire"))
    return snap if isinstance(snap, dict) and isinstance(snap.get("data"), dict) else None


def has_update(input_data: dict[str, Any], data: dict[str, Any]) -> bool:
    """The questionnaire in the folder has answers the client has not seen yet."""
    snap = _snap(input_data)
    return bool(snap) and (data.get("a") or {}) != (snap.get("seen") or {})


def changes(case_id: str, file: str) -> list[dict[str, Any]]:
    """The answers that changed or were added since the client last saw the questionnaire."""
    data = read_data(file)
    snap = _snap(_client(case_id)) or {"seen": {}}
    seen, new = snap.get("seen") or {}, data.get("a") or {}
    labels = by_id()
    out = []
    order = [q for q in labels] + [k for k in {**seen, **new} if k not in labels]
    for qid in order:
        if qid in new or qid in seen:
            if new.get(qid) != seen.get(qid):
                q = labels.get(qid)
                out.append({"id": qid, "q": (q or {}).get("he", qid),
                            "old": _shown(q, seen.get(qid)), "new": _shown(q, new.get(qid)),
                            "added": qid not in seen})
    return out


def _rows(*lists: Any) -> bool:
    """The same rows in each list (salary tiers, patterns): as many, with the same ids."""
    if not all(isinstance(x, list) and x and all(isinstance(r, dict) and r.get("id") for r in x) for x in lists):
        return False
    ids = [[r["id"] for r in x] for x in lists]
    return all(i == ids[0] for i in ids)


def _leaves(old: Any, new: Any, client: Any, path: tuple = ()) -> list[tuple[tuple, Any]]:
    """Paths whose value differs between two built inputs. A row of a list is compared field by field
    when the client still has the same rows, so that what the lawyer added to it stays (a global wage,
    a break, another amount of the claim); otherwise the list is replaced whole."""
    if (isinstance(old, dict) or isinstance(new, dict)) and all(x is None or isinstance(x, dict) for x in (old, new)):
        old, new, client = old or {}, new or {}, client if isinstance(client, dict) else {}
        return [leaf for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)
                for leaf in _leaves(old.get(k), new.get(k), client.get(k), path + (k,))]
    if _rows(old, new, client):
        return [leaf for i, (o, n, c) in enumerate(zip(old, new, client)) if o != n
                for leaf in _leaves(o, n, c, path + (i,))]
    return [(path, new)]


def leaves(before: dict, after: dict, client: dict) -> list[tuple[tuple, Any]]:
    """The form fields that a changed questionnaire changes (its own copy in the client aside)."""
    return _leaves({k: v for k, v in before.items() if k != "intake"},
                   {k: v for k, v in after.items() if k != "intake"}, client)


def _put(target: dict, path: tuple, value: Any) -> None:
    if path == ("worked_on_holidays",):          # a new answer replaces the holidays marked one by one
        target.pop("worked_holidays", None)
        target.pop("worked_holiday_exceptions", None)
    for k in path[:-1]:
        if isinstance(k, int):                   # a row both sides have (_rows)
            target = target[k]
            continue
        if not isinstance(target.get(k), (dict, list)):
            target[k] = {}
        target = target[k]
    if value is None:
        target.pop(path[-1], None)
    else:
        target[path[-1]] = copy.deepcopy(value)


def apply(case_id: str, file: str, accept: list[str]) -> dict[str, Any]:
    """Apply the approved answers to the client; the rest are marked seen and left as they are."""
    data = read_data(file)
    current = _client(case_id)
    snap = _snap(current)
    if not snap:
        raise InboxError("הלקוח לא נקלט משאלון, ולכן אין למה להשוות.")
    base = snap["data"]
    new = data.get("a") or {}
    merged = copy.deepcopy(base.get("a") or {})
    for qid in accept:
        if qid in new:
            merged[qid] = copy.deepcopy(new[qid])
        else:
            merged.pop(qid, None)
    after = {**base, "a": merged, "missing": data.get("missing") or [], "at": data.get("at"),
             "handover": data.get("handover"), "sleep": data.get("sleep")}
    before_input, after_input = build_input(base), build_input(after)
    updated = copy.deepcopy(current)
    for path, value in leaves(before_input, after_input, current):
        _put(updated, path, value)
    intake = updated.setdefault("intake", {})
    known = {f.get("text") for f in intake.get("flags") or []}
    intake["flags"] = (intake.get("flags") or []) + [
        f for f in (after_input.get("intake") or {}).get("flags") or [] if f.get("text") not in known]
    new_snap = snapshot(after, snap.get("file") or file)
    new_snap["seen"] = copy.deepcopy(new)
    answered = {q: v for q, v in (snap.get("answered") or {}).items() if q not in accept}
    if answered:                                 # entered by the lawyer (questionnaire_answer.py)
        new_snap["answered"] = answered
    if "imported_at" in snap:
        new_snap["imported_at"] = snap["imported_at"]
    new_snap["updated_at"] = date.today().isoformat()
    intake["questionnaire"] = new_snap
    saved = cases.save_case(case_id, updated, cache={"input_hash": cases.STALE_HASH, "ssot": None}, guard=True)
    if not saved.success:
        raise InboxError(saved.error or "השמירה נכשלה.")
    return {"applied": len(accept), "case_id": case_id}
