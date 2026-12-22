"""Which questionnaires are ready to prepare, and which wait too long (user, 21.12.2026).

- ready  = every answer is in the format, no unanswered required question, not handed over for completion, not put to sleep by the
           staffer in the questionnaire ("sleep" in the file), and no red flag from the import
           (employer without ID number, missing dates).
- stale  = not ready, not asleep, and last saved STALE_DAYS days ago or more.
See docs/skills/intake-questionnaire.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from .questionnaire_format import check_answers

STALE_DAYS = 7


def _asleep(data: dict[str, Any]) -> str | None:
    """Why the staffer put the questionnaire to sleep; None when it is awake."""
    sleep = data.get("sleep")
    return str(sleep.get("reason") or "")[:300] if isinstance(sleep, dict) else None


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


def state(data: dict[str, Any], modified: float, today: date | None = None) -> dict[str, Any]:
    red = blocking(data)
    asleep = _asleep(data)
    bad = check_answers(data["a"])[1]
    ready = not bad and not data.get("missing") and not data.get("handover") and asleep is None and not red
    days = _days_since(data.get("at"), modified, today or date.today())
    return {
        "ready": ready,
        "blocking": red,
        "bad_answers": bad,
        "waiting_days": days,
        "stale": not ready and asleep is None and days >= STALE_DAYS,
        "asleep": asleep,
    }
