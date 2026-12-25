"""Work weeks of the vacation year: which days are worked by the pattern active on each date, and how
many of the weeks have five work days (docs/skills/vacation/SKILL.md)."""

from dataclasses import replace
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


def employed_patterns(work_patterns: list[WorkPattern], employment_periods: list) -> list[WorkPattern]:
    """The patterns cut to the employment: one that runs over a break is split around it."""
    out = []
    for wp in work_patterns:
        if not (wp.start and wp.end):
            continue
        for ep in employment_periods:
            start, end = max(wp.start, ep.start), min(wp.end, ep.end)
            if start <= end:
                out.append(wp if (start, end) == (wp.start, wp.end) else replace(wp, start=start, end=end))
    return out


def in_patterns(sunday: date, work_patterns: list[WorkPattern]) -> bool:
    """A day of the week is inside a pattern. A week of a break in the employment is not, and it is
    neither a five-day nor a six-day week."""
    return any(_get_pattern_for_date(sunday + timedelta(days=k), work_patterns) for k in range(7))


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


def week_types(year_start: date, year_end: date, work_patterns: list[WorkPattern]) -> list[tuple[date, str]]:
    """(Sunday, "six_day" / "five_day") of the year part's weeks in which the worker was employed.
    A week cut by the start, a break or the end of the employment goes by most of the year's whole
    weeks (user decision 25.12.2026, "רובו ככולו"); as many of each = a six-day week."""
    sunday = year_start + timedelta(days=(6 - year_start.weekday()) % 7)
    before = sunday - timedelta(days=7)
    if (sunday > year_start and before.year == year_start.year
            and not _get_pattern_for_date(year_start - timedelta(days=1), work_patterns)):
        sunday = before  # the week in which the employment began, cut by its start
    weeks: list[tuple[date, str, bool]] = []
    while sunday <= year_end:
        if in_patterns(sunday, work_patterns):
            whole = all(_get_pattern_for_date(sunday + timedelta(days=k), work_patterns) for k in range(7))
            weeks.append((sunday, "six_day" if _week_work_days(sunday, work_patterns) > 5 else "five_day", whole))
        sunday += timedelta(days=7)
    kinds = [kind for _, kind, whole in weeks if whole]
    usual = ("six_day" if 2 * kinds.count("six_day") >= len(kinds) else "five_day") if kinds else None
    return [(day, kind if whole or usual is None else usual) for day, kind, whole in weeks]


def _five_day_share(year_start: date, year_end: date, work_patterns: list[WorkPattern]) -> Decimal:
    """Share of the year part's weeks with exactly 5 work days (§Partial Year, five-day week).
    Only weeks wholly inside the patterns count: a cut week at the edge of the employment is not
    a shorter work week. A part with no such week is judged by the weeks it touches."""
    sunday = year_start - timedelta(days=(year_start.weekday() + 1) % 7)
    touched, whole = [], []
    while sunday <= year_end:
        days = [sunday + timedelta(days=k) for k in range(7)]
        n = _week_work_days(sunday, work_patterns)
        if in_patterns(sunday, work_patterns):
            touched.append(n)
        if days[0] >= year_start and all(  # a week belongs to the year of its Sunday
                _get_pattern_for_date(x, work_patterns) for x in days):
            whole.append(n)
        sunday += timedelta(days=7)
    counts = whole or touched
    return Decimal(sum(1 for n in counts if n == 5)) / Decimal(len(counts)) if counts else Decimal("0")
