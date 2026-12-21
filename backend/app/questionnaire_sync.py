"""Working on a client in parallel with the staffer (user, 21.12.2026).

Three things keep the wizard and the staffer's questionnaire in step, through the Drive folder:

1. Update by ID: the client keeps the questionnaire it was made from (input.intake.questionnaire:
   the answers applied, the answers last seen, the file). When the staffer uploads a newer
   version of that questionnaire, "שאלונים חדשים" shows "יש עדכון מנסרין". The user sees only
   the answers that changed or were added, and approves each one. Only the form fields those
   answers fill are changed; anything the user typed elsewhere stays.
2. Status for the staffer: the wizard writes "סטטוס באשף.txt" in the client's Drive folder:
   when the client was taken in / updated, what is still missing, what the lawyer asked her to
   complete, and when the claim was prepared.
3. A request to complete: the user marks questions; WhatsApp opens to the staffer with the list
   (and a "#משימה:" line her questionnaire file reads), and the status file lists them too.

Nothing leaves the computer except the WhatsApp message the user sends himself.
"""

from __future__ import annotations

import base64
import copy
import json
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote

from . import cases
from .questionnaire_import import build_input, read_questionnaire
from .questionnaire_inbox import InboxError, get_path, read_file
from .questionnaire_summary import _answer, questions

STATUS_FILE = "סטטוס באשף.txt"
TASK_MARK = "#משימה:"
_KEEP = ("q", "lang", "staff", "at", "a", "missing", "handover")


def snapshot(data: dict[str, Any], file: str | None = None) -> dict[str, Any]:
    """What a client keeps of the questionnaire it was made from."""
    kept = {k: data[k] for k in _KEEP if k in data}
    snap = {"data": kept, "seen": copy.deepcopy(kept.get("a") or {})}
    if file:
        snap["file"] = file
    return snap


def _labels() -> dict[str, dict]:
    return {q["id"]: q for s in questions().get("sections", []) for q in s.get("questions", [])}


def _shown(q: dict | None, v: Any) -> str:
    if v is None:
        return "לא נענתה"
    return _answer(q, v) if q else str(v)


# ---- 1. update by ID ----

def _load(case_id: str):
    loaded = cases.load_case(case_id)
    if not loaded.success or not isinstance(loaded.input, dict):
        raise InboxError(loaded.error or "הלקוח לא נמצא.")
    return loaded


def _client(case_id: str) -> dict[str, Any]:
    return _load(case_id).input


def _snap(input_data: dict[str, Any]) -> dict[str, Any] | None:
    snap = ((input_data.get("intake") or {}).get("questionnaire"))
    return snap if isinstance(snap, dict) and isinstance(snap.get("data"), dict) else None


def has_update(input_data: dict[str, Any], data: dict[str, Any]) -> bool:
    """The questionnaire in the folder has answers the client has not seen yet."""
    snap = _snap(input_data)
    return bool(snap) and (data.get("a") or {}) != (snap.get("seen") or {})


def changes(case_id: str, file: str) -> list[dict[str, Any]]:
    """The answers that changed or were added since the client last saw the questionnaire."""
    data = read_questionnaire(read_file(file)) or {}
    snap = _snap(_client(case_id)) or {"seen": {}}
    seen, new = snap.get("seen") or {}, data.get("a") or {}
    labels = _labels()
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


def _leaves(old: Any, new: Any, path: tuple = ()) -> list[tuple[tuple, Any]]:
    """Paths whose value differs between two built inputs (lists are compared whole)."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = []
        for k in set(old) | set(new):
            if old.get(k) != new.get(k):
                out += _leaves(old.get(k), new.get(k), path + (k,))
        return out
    return [(path, new)]


def _put(target: dict, path: tuple, value: Any) -> None:
    for k in path[:-1]:
        if not isinstance(target.get(k), dict):
            target[k] = {}
        target = target[k]
    if value is None:
        target.pop(path[-1], None)
    else:
        target[path[-1]] = copy.deepcopy(value)


def apply(case_id: str, file: str, accept: list[str]) -> dict[str, Any]:
    """Apply the approved answers to the client; the rest are marked seen and left as they are."""
    text = read_file(file)
    data = read_questionnaire(text)
    if data is None:
        raise InboxError("הקובץ אינו שאלון.")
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
             "handover": data.get("handover")}
    before_input, after_input = build_input(base), build_input(after)
    updated = copy.deepcopy(current)
    for path, value in _leaves({k: v for k, v in before_input.items() if k != "intake"},
                               {k: v for k, v in after_input.items() if k != "intake"}):
        _put(updated, path, value)
    intake = updated.setdefault("intake", {})
    known = {f.get("text") for f in intake.get("flags") or []}
    intake["flags"] = (intake.get("flags") or []) + [
        f for f in (after_input.get("intake") or {}).get("flags") or [] if f.get("text") not in known]
    new_snap = snapshot(after, snap.get("file") or file)
    new_snap["seen"] = copy.deepcopy(new)
    for key in ("asked", "asked_at", "imported_at"):
        if key in snap:
            new_snap[key] = snap[key]
    new_snap["updated_at"] = date.today().isoformat()
    intake["questionnaire"] = new_snap
    saved = cases.save_case(case_id, updated, cache={"input_hash": cases.STALE_HASH, "ssot": None}, guard=True)
    if not saved.success:
        raise InboxError(saved.error or "השמירה נכשלה.")
    write_status(updated)
    return {"applied": len(accept), "case_id": case_id}


# ---- 2. status file in the client's Drive folder ----

def _folder(snap: dict[str, Any]) -> Path | None:
    root, rel = get_path(), snap.get("file")
    if not root or not isinstance(rel, str):
        return None
    folder = (Path(root) / rel).resolve().parent
    root_path = Path(root).resolve()
    return folder if folder == root_path or root_path in folder.parents else None


def _he_date(iso: Any) -> str:
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d.%m.%Y")
    except ValueError:
        return ""


def status_text(input_data: dict[str, Any]) -> str:
    snap = _snap(input_data) or {}
    labels = _labels()
    names = lambda ids: "; ".join((labels.get(i) or {}).get("he", i) for i in ids)  # noqa: E731
    person = (input_data.get("personal_details") or {})
    lines = [f"סטטוס באשף התביעות: {' '.join(str(person.get(k) or '') for k in ('first_name', 'last_name')).strip()}"]
    if snap.get("imported_at"):
        lines.append(f"נקלט לאשף: {_he_date(snap['imported_at'])}")
    if snap.get("updated_at"):
        lines.append(f"עודכן מהשאלון: {_he_date(snap['updated_at'])}")
    missing = (snap.get("data") or {}).get("missing") or []
    if missing:
        lines.append(f"חסר בשאלון: {names(missing)}")
    if snap.get("asked"):
        lines.append(f"חנוך מבקש להשלים ({_he_date(snap.get('asked_at'))}): {names(snap['asked'])}")
        if snap.get("note"):
            lines.append(f"הערה: {snap['note']}")
    asleep = _asleep(snap.get("file"))
    if asleep:
        lines.append(f"מורדם באשף מ-{_he_date(asleep.get('at'))}" + (f": {asleep['reason']}" if asleep.get("reason") else ""))
    if snap.get("claim_at"):
        lines.append(f"כתב תביעה הוכן: {_he_date(snap['claim_at'])}")
    return "\n".join(lines) + "\n"


def _asleep(file: Any) -> dict | None:
    from .questionnaire_waiting import _sleeping
    entry = _sleeping().get(file) if isinstance(file, str) else None
    return entry if isinstance(entry, dict) else None


def write_folder_status(file: str, name: str) -> bool:
    """Status file for a questionnaire not taken in yet (only the sleep line)."""
    folder = _folder({"file": file})
    asleep = _asleep(file)
    if folder is None or not folder.is_dir():
        return False
    lines = [f"סטטוס באשף התביעות: {name}", "עוד לא נקלט לאשף."]
    if asleep:
        lines.append(f"מורדם באשף מ-{_he_date(asleep.get('at'))}" + (f": {asleep['reason']}" if asleep.get("reason") else ""))
    try:
        (folder / STATUS_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return True
    except OSError:
        return False


def write_status(input_data: dict[str, Any]) -> bool:
    """Write (replace) the status file next to the client's questionnaire; False when not possible."""
    snap = _snap(input_data)
    folder = _folder(snap) if snap else None
    if folder is None or not folder.is_dir():
        return False
    try:
        (folder / STATUS_FILE).write_text(status_text(input_data), encoding="utf-8")
        return True
    except OSError:
        return False


def claim_prepared(input_data: dict[str, Any]) -> None:
    """After a claim export: note the date in the client's status file (the saved client is not
    changed: the date lives only in the status file)."""
    snap = _snap(input_data)
    if snap:
        marked = copy.deepcopy(input_data)
        marked["intake"]["questionnaire"]["claim_at"] = date.today().isoformat()
        write_status(marked)


# ---- 3. a request to the staffer to complete answers ----

def ask_info(case_id: str) -> dict[str, Any]:
    """Every question with the client's answer, for marking what the staffer should complete;
    questions still missing (or asked before) come marked."""
    snap = _snap(_client(case_id))
    if not snap:
        raise InboxError("הלקוח לא נקלט משאלון.")
    data = snap.get("data") or {}
    answers, marked = data.get("a") or {}, set(data.get("missing") or []) | set(snap.get("asked") or [])
    sections = []
    for sec in questions().get("sections", []):
        items = [{"id": q["id"], "q": q.get("he", q["id"]), "answer": _shown(q, answers.get(q["id"])) if q["id"] in answers else "",
                  "marked": q["id"] in marked} for q in sec.get("questions", [])]
        sections.append({"title": sec.get("he", ""), "items": items})
    return {"case_id": case_id, "sections": sections, "note": snap.get("note") or ""}


def _b64(obj: Any) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj, ensure_ascii=False).encode("utf-8")).decode().rstrip("=")


def ask(case_id: str, ids: list[str], note: str, to: str) -> dict[str, Any]:
    """Record the request on the client and in the status file; the WhatsApp link to the staffer."""
    loaded = _load(case_id)
    current = loaded.input
    snap = _snap(current)
    if not snap:
        raise InboxError("הלקוח לא נקלט משאלון.")
    labels = _labels()
    ids = [i for i in ids if i in labels]
    if not ids and not note.strip():
        raise InboxError("לא סומנו שאלות להשלמה.")
    answers = (snap.get("data") or {}).get("a") or {}
    snap["asked"], snap["asked_at"], snap["note"] = ids, date.today().isoformat(), note.strip()[:500]
    saved = cases.save_case(case_id, current, cache=loaded.cache, guard=True)
    if not saved.success:
        raise InboxError(saved.error or "השמירה נכשלה.")
    write_status(current)
    name = answers.get("full_name") or ""
    lines = [f"בקשת השלמה לשאלון של {name}" + (f" (ת\"ז {answers.get('id_number')})" if answers.get("id_number") else "") + ":"]
    lines += [f"- {labels[i]['he']}" for i in ids]
    if note.strip():
        lines.append(f"הערה: {note.strip()}")
    lines.append("לפתוח את קובץ השאלון, ללחוץ \"טעינת שאלון שהלקוח מילא\", להדביק את כל ההודעה הזו ולהשלים.")
    task = {"t": 1, "name": name, "id": answers.get("id_number") or "", "ask": ids, "note": note.strip(),
            "at": date.today().isoformat(), "a": answers}
    text = "\n".join(lines) + "\n\n" + TASK_MARK + _b64(task)
    chat = f"https://wa.me/{to}?text={quote(text)}" if to else ""
    return {"text": text, "chat": chat}
