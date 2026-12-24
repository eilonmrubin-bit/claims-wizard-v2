"""Work weeks of the vacation year: which days are worked by the pattern active on each date, and how
many of the weeks have five work days (docs/skills/vacation/SKILL.md)."""

from datetime import date, timedelta
from decimal import Decimal

from ..ssot import WorkPattern


def _is_override_pattern(wp: WorkPattern) -> bool:
    """A cyclic/statistical pattern after translation: per-date overrides, no weekly definition."""
    return bool(wp.daily_overrides) and not wp.default_shifts and not any(
        d.shifts for d in (wp.per_day or {}).values()
    )


def _is_pattern_work_date(wp: WorkPattern, d: date) -> bool:
    """Is d a work day of the pattern? Override patterns: by date; weekly: by day of week."""
    if _is_override_pattern(wp):
        day = wp.daily_overrides.get(d)
        return bool(day and day.shifts)
    return (d.weekday() + 1) % 7 in wp.work_days


def _override_work_day_density(wp: WorkPattern) -> Decimal:
    """Share of the pattern's calendar days that are work days (to extrapolate outside its span)."""
    span = (wp.end - wp.start).days + 1 if wp.start and wp.end else 0
    if span <= 0:
        return Decimal("0")
    n = sum(1 for day in wp.daily_overrides.values() if day.shifts)
    return Decimal(n) / Decimal(span)


def _get_pattern_for_date(
    d: date,
    work_patterns: list[WorkPattern],
) -> WorkPattern | None:
    """Find the work pattern active on a given date."""
    for wp in work_patterns:
        if wp.start and wp.end and wp.start <= d <= wp.end:
            return wp
    return None


def _week_work_days(sunday: date, work_patterns: list[WorkPattern]) -> int:
    """Distinct work days in the calendar week (Sunday-Saturday): each day by the pattern active on
    it, so a week in which the pattern changes is not the union of both. A day outside every
    pattern (before the employment or after it) follows the week's own pattern."""
    indices: set[int] = set()
    outside: list[int] = []
    nearest: WorkPattern | None = None
    for offset in range(7):
        day = sunday + timedelta(days=offset)
        pattern = _get_pattern_for_date(day, work_patterns)
        if pattern and _is_override_pattern(pattern):
            # cyclic/statistical: the days actually worked in this week
            if _is_pattern_work_date(pattern, day):
                indices.add((day.weekday() + 1) % 7)
        elif pattern:
            index = (day.weekday() + 1) % 7
            if index in pattern.work_days:
                indices.add(index)
            nearest = pattern
        else:
            outside.append((day.weekday() + 1) % 7)
    if nearest is not None:
        indices.update(x for x in outside if x in nearest.work_days)
    return len(indices)


def _five_day_share(year_start: date, year_end: date, work_patterns: list[WorkPattern]) -> Decimal:
    """Share of the year part's weeks with exactly 5 work days (§Partial Year, five-day week).
    Only weeks wholly inside the patterns count: a cut week at the edge of the employment is not
    a shorter work week. A part with no such week is judged by the weeks it touches."""
    sunday = year_start - timedelta(days=(year_start.weekday() + 1) % 7)
    touched, whole = [], []
    while sunday <= year_end:
        days = [sunday + timedelta(days=k) for k in range(7)]
        n = _week_work_days(sunday, work_patterns)
        touched.append(n)
        if days[0] >= year_start and days[6] <= year_end and all(
                _get_pattern_for_date(x, work_patterns) for x in days):
            whole.append(n)
        sunday += timedelta(days=7)
    counts = whole or touched
    return Decimal(sum(1 for n in counts if n == 5)) / Decimal(len(counts)) if counts else Decimal("0")
