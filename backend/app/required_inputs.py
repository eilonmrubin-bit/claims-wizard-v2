"""Data without which nothing is calculated and no document is produced (PIPELINE.md §נתוני חובה).

The user, 22.12.2026: a missing birth year used to be calculated silently, as an adult under 55.
One check for every way into the calculation: the form, a saved client that opens, the clients
list, and the recalculation before an export. A field is added here only with the skill.
"""

from __future__ import annotations

from typing import Any


_AXES = (
    ("employment_periods", "לא הוזנה תקופת העסקה"),
    ("work_patterns", "לא הוזן דפוס עבודה"),
    ("salary_tiers", "לא הוזנה מדרגת שכר"),
)


def _missing(message: str, **details: Any) -> dict[str, Any]:
    return {"type": "missing_field", "message": message, "details": details}


def _has_birth_year(data: dict[str, Any]) -> bool:
    details = data.get("personal_details")
    try:
        return int((details or {}).get("birth_year") or 0) > 0
    except (AttributeError, TypeError, ValueError):
        return False


def _week_has_hours(week: Any) -> bool:
    """A weekly pattern (or one week of a cycle) with at least one work day that has a shift."""
    if not isinstance(week, dict):
        return False
    per_day = week.get("per_day") if isinstance(week.get("per_day"), dict) else {}
    for day in week.get("work_days") or []:
        own = per_day.get(str(day), per_day.get(day))
        shifts = own.get("shifts") if isinstance(own, dict) else week.get("default_shifts")
        if shifts:
            return True
    return False


def _pattern_has_hours(pattern: dict[str, Any], source: dict[str, Any] | None) -> bool:
    kind = (source or {}).get("type") or pattern.get("pattern_type") or "weekly_simple"
    if kind == "statistical" and source:
        return True  # the pattern translator refuses a day type without hours
    if kind == "cyclic" and source:
        return any(_week_has_hours(w) for w in (source.get("level_b_data") or {}).get("cycle") or [])
    return _week_has_hours(pattern)


def missing_required(data: dict[str, Any]) -> list[dict[str, Any]]:
    """What is missing, as Hebrew errors that lead to the form section (empty = nothing is)."""
    errors = []
    if not _has_birth_year(data):
        errors.append(_missing("יש להזין שנת לידה. חלק מהזכויות תלויות בגיל העובד."))
    # The pipeline checks these too; here they join the list, so it is complete at once
    for axis, message in _AXES:
        if not data.get(axis):
            errors.append({"type": "missing_axis", "message": message, "details": {"axis": axis}})
    sources = {s.get("id"): s for s in data.get("pattern_sources") or [] if isinstance(s, dict)}
    patterns = data.get("work_patterns")
    for index, pattern in enumerate(patterns if isinstance(patterns, list) else [], start=1):
        if isinstance(pattern, dict) and not _pattern_has_hours(pattern, sources.get(pattern.get("id"))):
            errors.append(_missing(f"יש להזין ימי עבודה ושעות בדפוס עבודה {index}.",
                                   axis="work_patterns", item_index=index))
    return errors
