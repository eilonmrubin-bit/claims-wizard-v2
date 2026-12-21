"""Which questionnaires are ready to prepare, which wait too long, and which are put to sleep.

User's request (21.12.2026): the wizard signals a questionnaire that is ready for preparing a
claim and recommends the order (by the date the questionnaire was completed); it warns about
incomplete questionnaires that wait for a long time; and a questionnaire (or a client taken in
from it) that lacks data, e.g. the defendant's identity, can be put to sleep until the client
brings what is missing.

- ready  = no unanswered required question, not handed over for completion, and no red flag
           from the import (employer without ID number, missing dates).
- stale  = not ready, not asleep, and completed (last saved) STALE_DAYS days ago or more.
- asleep = put to sleep in the wizard (hub file questionnaire_sleep.json, kept per computer
           like the folder setting) or by the staffer in her questionnaire file (payload
           "sleep"). A questionnaire wakes by itself when its answers change, so a completed
           file is never missed.
See docs/skills/intake-questionnaire ("מוכן להכנה, ממתין, מורדם").
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from typing import Any

from .hub.jsonfile import read_json, write_json
from .hub.paths import hub_file

SLEEP_FILE = "questionnaire_sleep.json"
STALE_DAYS = 7
MAX_REASON = 300


def answers_key(data: dict[str, Any]) -> str:
    """A fingerprint of the answers (a change wakes a sleeping questionnaire)."""
    text = json.dumps(data.get("a") or {}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _sleeping() -> dict[str, dict]:
    data = read_json(hub_file(SLEEP_FILE))
    items = data.get("items") if isinstance(data, dict) else None
    return items if isinstance(items, dict) else {}


def _store(items: dict[str, dict]) -> None:
    write_json(hub_file(SLEEP_FILE), {"format": 1, "items": items})


def sleep(file: str, data: dict[str, Any], reason: Any) -> dict[str, Any]:
    text = " ".join(str(reason or "").split())[:MAX_REASON]
    entry = {"at": date.today().isoformat(), "reason": text, "answers": answers_key(data)}
    items = _sleeping()
    items[file] = entry
    _store(items)
    return entry


def wake(file: str) -> None:
    items = _sleeping()
    if items.pop(file, None) is not None:
        _store(items)


def sleep_of(file: str, data: dict[str, Any]) -> dict[str, Any] | None:
    """{at, reason, by} while asleep; None when awake (or woken by new answers)."""
    entry = _sleeping().get(file)
    if isinstance(entry, dict):
        if entry.get("answers") == answers_key(data):
            return {"at": entry.get("at"), "reason": entry.get("reason") or "", "by": "wizard"}
        return None
    staff = data.get("sleep")
    if isinstance(staff, dict):
        return {"at": str(staff.get("at") or "")[:10], "reason": str(staff.get("reason") or "")[:MAX_REASON],
                "by": "staff"}
    return None


def woke(file: str, data: dict[str, Any]) -> bool:
    """Put to sleep in the wizard, and the answers changed since."""
    entry = _sleeping().get(file)
    return isinstance(entry, dict) and entry.get("answers") != answers_key(data)


def _days_since(iso: Any, fallback: float, today: date) -> int:
    try:
        when = datetime.fromisoformat(str(iso).replace("Z", "+00:00")).date()
    except ValueError:
        when = datetime.fromtimestamp(fallback, tz=timezone.utc).date()
    return max(0, (today - when).days)


def blocking(data: dict[str, Any]) -> list[str]:
    """The red flags the import would raise (they block preparing the claim)."""
    from .questionnaire_import import build_input
    try:
        flags = (build_input(data).get("intake") or {}).get("flags") or []
    except Exception:  # a broken answer must not hide the questionnaire
        return []
    return [f["text"] for f in flags if f.get("severity") == "red"]


def state(file: str, data: dict[str, Any], modified: float, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    red = blocking(data)
    missing = len(data.get("missing") or [])
    asleep = sleep_of(file, data)
    ready = not missing and not data.get("handover") and not red
    days = _days_since(data.get("at"), modified, today)
    return {
        "ready": ready,
        "blocking": red,
        "waiting_days": days,
        "stale": not ready and asleep is None and days >= STALE_DAYS,
        "asleep": asleep,
        "woke": woke(file, data),
    }
