"""The parts of a questionnaire that change over time → rows of the client form.

hours_periods / salary_periods / work_breaks are tables of whole months (the format:
docs/skills/intake-questionnaire/SKILL.md; checked in questionnaire_format.py). The lodging answers
give one lodging period for each employment period. Nothing here guesses: what cannot be placed is
reported by the caller as a flag.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

# home every week / two weeks / month → (pattern_type, cycle_weeks, days in the unit)
_LODGING_UNITS = {"weekly": ("weekly", 1, 7), "biweekly": ("weekly", 2, 14), "monthly": ("monthly", 1, 31)}


def first_day(month: str) -> date:
    return date(int(month[:4]), int(month[5:7]), 1)


def last_day(month: str) -> date:
    year, m = int(month[:4]), int(month[5:7])
    return date(year, m, calendar.monthrange(year, m)[1])


def split_employment(start: date, end: date, breaks: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The employment without the whole months in which there was no work."""
    parts, cursor = [], start
    for b in breaks:
        b_start, b_end = first_day(b["from"]), last_day(b["to"])
        if b_end < cursor or b_start > end:
            continue
        if b_start > cursor:
            parts.append((cursor, b_start - timedelta(days=1)))
        cursor = b_end + timedelta(days=1)
    if cursor <= end:
        parts.append((cursor, end))
    return [{"id": f"ep{n}", "start": s.isoformat(), "end": e.isoformat()} for n, (s, e) in enumerate(parts, 1)]


def spans(rows: list[dict[str, Any]], start: date, end: date) -> tuple[list[tuple[dict[str, Any], str, str]], int]:
    """([(row, start, end)] inside the employment, how many rows are entirely outside it)."""
    inside = []
    for row in rows:
        s, e = max(first_day(row["from"]), start), min(last_day(row["to"]), end)
        if s <= e:
            inside.append((row, s.isoformat(), e.isoformat()))
    return inside, len(rows) - len(inside)


def hours_answers(row: dict[str, Any]) -> dict[str, Any]:
    """A row of the hours table as the answers of the single weekly pattern."""
    return {
        "work_days": row["days"], "start_time": row["start"], "end_time": row["end"],
        "break_minutes": row.get("break_minutes"),
        "friday_different": bool(row.get("friday_start")),
        "friday_start": row.get("friday_start"), "friday_end": row.get("friday_end"),
        "friday_break_minutes": row.get("friday_break_minutes"),
    }


def lodging_input(frequency: Any, nights: float | None, periods: list[dict[str, str]]) -> dict[str, Any] | None:
    """One stay of `nights` nights each time until he went home; None when the answers do not fit."""
    if frequency not in _LODGING_UNITS or not nights or nights != int(nights):
        return None
    pattern_type, weeks, days = _LODGING_UNITS[frequency]
    if not 1 <= nights <= days or not periods:
        return None
    return {"periods": [{
        "id": f"lp{n}", "start": p["start"], "end": p["end"],
        "snap_to": "employment_period", "snap_ref_id": p["id"],
        "pattern_type": pattern_type, "cycle_weeks": weeks,
        "visit_groups": [{"id": f"vg{n}", "nights_per_visit": int(nights), "count": 1}],
    } for n, p in enumerate(periods, 1)]}
