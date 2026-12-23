"""The wording file of "עורך הנוסחים" (claim-export/SKILL.md): where it is kept, and what is accepted.

wording.json lies beside office.json: in the shared clients folder's ".office" when the office works on
one, so one load serves every computer, and a copy in this computer's hub folder for when the shared
folder can't be reached. No file = the program's own wording. It holds words and looks only."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .export.claim_design import DEFAULTS, LINES, SIZES
from .export.claim_rewording import fields, fixed_numbers, is_law, words
from .hub.jsonfile import read_json, write_json
from .hub.paths import hub_file
from .hub.shared_settings import SHARED_SUBDIR

FILE = "wording.json"
KIND = "claims-wizard-wording"
FORMAT = 1
MAX_TEXT = 4000
MAX_ITEMS = 2000

_lock = threading.Lock()


class BadWording(ValueError):
    """Not a wording file at all (message for the user)."""


def _text(v: Any) -> str:
    return " ".join(v.split()) if isinstance(v, str) and len(v) <= MAX_TEXT else ""


def _agree(old: str, new: str) -> str | None:
    """Why the new wording may not replace the old one; None = it may."""
    if sorted(fields(old)) != sorted(fields(new)):
        return "חסר בו נתון של התיק, או שנוסף נתון שלא היה"
    if fixed_numbers(old) != fixed_numbers(new):
        return "השתנה בו מספר קבוע (סעיף חוק, שיעור או שעות)"
    return None


def _marks(raw: Any, length: int) -> list[list[int]]:
    out = []
    for m in raw if isinstance(raw, list) else []:
        if isinstance(m, list) and len(m) == 3 and all(type(x) is int for x in m) \
                and 0 <= m[0] < m[1] <= length and 0 <= m[2] <= 3:
            out.append(m)
    return out


def _design(raw: Any) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    kinds = {}
    for k, d in (raw.get("kinds") or {}).items() if isinstance(raw.get("kinds"), dict) else ():
        if k in DEFAULTS and isinstance(d, dict):
            kinds[k] = {"s": d["s"] if d.get("s") in SIZES else DEFAULTS[k]["s"],
                        "b": d.get("b") is True, "u": d.get("u") is True}
    lines = str(raw.get("lines") or "")
    return {"kinds": kinds, "lines": lines if lines in LINES else "1.5", "note": _text(raw.get("note"))}


def clean(raw: Any) -> tuple[dict, list[dict]]:
    """The accepted wording, and what was refused: [{text, reason}]."""
    if not isinstance(raw, dict) or raw.get("kind") != KIND:
        raise BadWording("הקובץ אינו קובץ נוסחים. יש לבחור את הקובץ שהורד מעורך הנוסחים.")
    if raw.get("format") != FORMAT:
        raise BadWording("קובץ הנוסחים נוצר בגרסה אחרת של עורך הנוסחים. יש לעדכן את אשף התביעות.")
    refused: list[dict] = []
    out: dict[str, Any] = {"kind": KIND, "format": FORMAT, "sentences": [], "phrases": [], "emphasis": []}
    for s in (raw.get("sentences") or [])[:MAX_ITEMS] if isinstance(raw.get("sentences"), list) else []:
        old, new = (_text(s.get("old")), _text(s.get("new"))) if isinstance(s, dict) else ("", "")
        if not old or not new:
            continue
        why = _agree(old, new)
        if why:
            refused.append({"text": new[:160], "reason": why})
            continue
        chapter = [c for c in map(_text, s.get("chapter") or []) if c] if isinstance(s.get("chapter"), list) else []
        out["sentences"].append({"old": old, "new": new, "law": s.get("law") is True or is_law(old), "chapter": chapter,
                                 "marks": _marks(s.get("marks"), len(new.split()))})
    for r in (raw.get("phrases") or [])[:MAX_ITEMS] if isinstance(raw.get("phrases"), list) else []:
        f, t = (_text(r.get("f")), _text(r.get("t"))) if isinstance(r, dict) else ("", "")
        if len(words(f)) < 2 or f == t:
            continue
        why = _agree(f, t)
        if why:
            refused.append({"text": f"{f} ← {t}"[:160], "reason": why})
            continue
        out["phrases"].append({"f": f, "t": t})
    for e in (raw.get("emphasis") or [])[:MAX_ITEMS] if isinstance(raw.get("emphasis"), list) else []:
        p = _text(e.get("p")) if isinstance(e, dict) else ""
        if len(words(p)) >= 2 and e.get("v") in (0, 1, 2, 3):
            out["emphasis"].append({"p": p, "v": e["v"]})
    out["design"] = _design(raw.get("design"))
    return out, refused


# ---------------------------------------------------------------------- the file
def _shared_path() -> Path | None:
    from . import case_folder, cases
    return Path(cases.CASES_DIR) / SHARED_SUBDIR / FILE if case_folder.is_shared() else None


def load() -> dict | None:
    """The wording in use, or None = the program's own."""
    from . import case_folder
    shared, local = _shared_path(), hub_file(FILE)
    data = None
    if shared is not None and case_folder.reachable():
        data = read_json(shared)
        try:
            if data is None and not shared.exists():
                local.unlink(missing_ok=True)  # removed from another computer
            elif data is not None and data != read_json(local):
                write_json(local, data)
        except OSError:
            pass
    else:
        data = read_json(local)
    if data is None:
        return None
    try:
        return clean(data)[0] | {"loaded_at": _text(data.get("loaded_at"))}
    except BadWording:
        return None


def save(raw: Any) -> tuple[dict, list[dict]]:
    from . import case_folder
    data, refused = clean(raw)
    data["loaded_at"] = datetime.now().isoformat(timespec="minutes")
    with _lock:
        shared = _shared_path()
        if shared is not None:
            case_folder.check_reachable()
            write_json(shared, data)
        write_json(hub_file(FILE), data)
    return data, refused


def remove() -> None:
    """Back to the program's own wording."""
    from . import case_folder
    with _lock:
        shared = _shared_path()
        if shared is not None:
            case_folder.check_reachable()
            shared.unlink(missing_ok=True)
        hub_file(FILE).unlink(missing_ok=True)


def stamp(data: dict | None) -> str:
    """What the exported file is made from: another wording = another file."""
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest() if data else ""
