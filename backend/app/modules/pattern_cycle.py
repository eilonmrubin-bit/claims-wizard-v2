"""What a cyclic / statistical pattern says as a cycle, whatever dates it was used on
(pattern-translator/SKILL.md §SSOT Integration)."""

from decimal import Decimal

from ..ssot import TimeRange, WorkPattern


def _span_hours(r: TimeRange) -> Decimal:
    """Hours of a shift or a break; overnight when end <= start."""
    minutes = (r.end_time.hour * 60 + r.end_time.minute) - (r.start_time.hour * 60 + r.start_time.minute)
    return Decimal(minutes + (1440 if minutes <= 0 else 0)) / Decimal(60)


def cycle_facts(cycle: list[WorkPattern]) -> tuple[bool | None, Decimal | None]:
    """What the cycle itself says, whatever dates it was used on (user decisions 26.12.2026):

    - is it a six-day week: the type most of its worked weeks have, > 5 work days = six; a tie = six
      (salary-conversion/SKILL.md);
    - its average net weekly hours, the weeks off included (job-scope/SKILL.md).
    """
    six = five = 0
    total = Decimal("0")
    for week in cycle:
        worked = 0
        for dow in set(week.work_days):
            day = (week.per_day or {}).get(dow)
            shifts = day.shifts if day else week.default_shifts
            breaks = (day.breaks if day else week.default_breaks) or []
            if not shifts:
                continue
            worked += 1
            net = sum((_span_hours(t) for t in shifts), Decimal("0"))
            total += max(net - sum((_span_hours(t) for t in breaks), Decimal("0")), Decimal("0"))
        if worked > 5:
            six += 1
        elif worked:
            five += 1
    if not six and not five:
        return None, None
    return six >= five, total / Decimal(len(cycle))
