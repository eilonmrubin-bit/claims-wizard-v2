"""Hours of a work pattern's days: averages, the hours a day's pay covers, the legal full day.

See docs/skills/salary-conversion/SKILL.md §Step 3.
"""

from datetime import date, time, timedelta
from decimal import Decimal

from app.ssot import EffectivePeriod


def _time_diff_hours(start: time, end: time) -> Decimal:
    """Hours between two times. Handles overnight (end < start)."""
    start_min = start.hour * 60 + start.minute
    end_min = end.hour * 60 + end.minute
    diff = end_min - start_min
    if diff <= 0:
        diff += 24 * 60  # overnight
    return Decimal(diff) / Decimal(60)


# Last effective period averaged and its result. The average is constant per EP and is
# asked for once per month: for a cyclic pattern over years that walked every day of the
# period ~130 times. The EP object itself is kept, so its identity cannot be reused.
_avg_cache: tuple[EffectivePeriod, tuple[Decimal, Decimal]] | None = None


def _compute_pattern_avg_hours(ep: EffectivePeriod) -> tuple[Decimal, Decimal]:
    """Compute avg hours per day and per shift from the EP's weekly pattern.

    Returns (avg_hours_per_day, avg_hours_per_shift).
    Both are constant for the entire EP.
    """
    global _avg_cache
    if _avg_cache is not None and _avg_cache[0] is ep:
        return _avg_cache[1]
    result = _pattern_avg_hours(ep)
    _avg_cache = (ep, result)
    return result


def _pattern_avg_hours(ep: EffectivePeriod) -> tuple[Decimal, Decimal]:
    total_hours = Decimal("0")
    total_shifts = 0

    # Cyclic and statistical patterns are translated into per-date overrides with no weekly
    # definition (pattern-translator). Their average is over all pattern days that have shifts;
    # otherwise the daily salary came out 0 (and with it vacation and holiday pay).
    has_weekly_definition = bool(ep.pattern_default_shifts) or any(
        d.shifts for d in (ep.pattern_per_day or {}).values()
    )
    if not has_weekly_definition and ep.pattern_daily_overrides:
        work_days_count = 0
        for day_data in ep.pattern_daily_overrides.values():
            if not day_data.shifts:
                continue
            work_days_count += 1
            for shift in day_data.shifts:
                total_hours += _time_diff_hours(shift.start_time, shift.end_time)
                total_shifts += 1
            for brk in day_data.breaks or []:
                total_hours -= _time_diff_hours(brk.start_time, brk.end_time)
        avg_per_day = total_hours / Decimal(work_days_count) if work_days_count > 0 else Decimal("0")
        avg_per_shift = total_hours / Decimal(total_shifts) if total_shifts > 0 else Decimal("0")
        return avg_per_day, avg_per_shift

    for day in ep.pattern_work_days:
        # Priority: per_day > default
        if ep.pattern_per_day and day in ep.pattern_per_day:
            day_data = ep.pattern_per_day[day]
            shifts = day_data.shifts
            breaks = day_data.breaks or []
        else:
            shifts = ep.pattern_default_shifts
            breaks = ep.pattern_default_breaks

        # Sum gross shift hours
        day_gross = Decimal("0")
        for shift in shifts:
            gross = _time_diff_hours(shift.start_time, shift.end_time)
            day_gross += gross
            total_shifts += 1

        # Subtract breaks
        day_breaks = Decimal("0")
        for brk in breaks:
            day_breaks += _time_diff_hours(brk.start_time, brk.end_time)

        total_hours += day_gross - day_breaks

    work_days_count = len(ep.pattern_work_days)
    avg_per_day = total_hours / Decimal(work_days_count) if work_days_count > 0 else Decimal("0")
    avg_per_shift = total_hours / Decimal(total_shifts) if total_shifts > 0 else Decimal("0")

    return avg_per_day, avg_per_shift


def compute_pattern_paid_hours(
    ep: EffectivePeriod,
    full_day_5: Decimal,
    full_day_6: Decimal,
) -> tuple[Decimal, Decimal, Decimal] | None:
    """Hours a daily or per-shift wage pays for (user decision 09.12.2026).

    A daily (or per-shift) wage pays for a legal full day at most: 8.4 hours in a
    5-day week, 8 hours in a 6-day week. A shorter day is paid for its own hours.
    Applies to a fixed weekly pattern only; cyclic/statistical patterns return None
    (their hourly rate stays day pay ÷ average hours).

    Returns (paid_hours_per_day, paid_hours_per_shift, full_day_hours) or None.
    """
    has_weekly_definition = bool(ep.pattern_default_shifts) or any(
        d.shifts for d in (ep.pattern_per_day or {}).values()
    )
    if not has_weekly_definition or not ep.pattern_work_days:
        return None
    full_day = full_day_6 if len(ep.pattern_work_days) > 5 else full_day_5
    paid_total = Decimal("0")
    total_shifts = 0
    for day in ep.pattern_work_days:
        if ep.pattern_per_day and day in ep.pattern_per_day:
            shifts = ep.pattern_per_day[day].shifts
            breaks = ep.pattern_per_day[day].breaks or []
        else:
            shifts = ep.pattern_default_shifts
            breaks = ep.pattern_default_breaks
        day_net = sum((_time_diff_hours(sh.start_time, sh.end_time) for sh in shifts), Decimal("0"))
        day_net -= sum((_time_diff_hours(b.start_time, b.end_time) for b in breaks), Decimal("0"))
        paid_total += min(day_net, full_day)
        total_shifts += len(shifts)
    if total_shifts == 0:
        return None
    return (
        paid_total / Decimal(len(ep.pattern_work_days)),
        paid_total / Decimal(total_shifts),
        full_day,
    )


# Last EP whose pattern days were listed, and the list (read-only for callers). Asked for
# once or twice per month; a cyclic pattern over years has thousands of dates.
_days_cache: tuple[EffectivePeriod, list[tuple[Decimal, int]]] | None = None


def _pattern_days(ep: EffectivePeriod) -> list[tuple[Decimal, int]]:
    """(net hours, number of shifts) of every work day of the EP's pattern, the same days
    _compute_pattern_avg_hours averages: the weekly definition, or for cyclic / statistical
    patterns the dates they were translated into. Constant per EP: listed once."""
    global _days_cache
    if _days_cache is not None and _days_cache[0] is ep:
        return _days_cache[1]
    days = _list_pattern_days(ep)
    _days_cache = (ep, days)
    return days


def _list_pattern_days(ep: EffectivePeriod) -> list[tuple[Decimal, int]]:
    out: list[tuple[Decimal, int]] = []
    has_weekly_definition = bool(ep.pattern_default_shifts) or any(
        d.shifts for d in (ep.pattern_per_day or {}).values()
    )
    if not has_weekly_definition and ep.pattern_daily_overrides:
        for day_data in ep.pattern_daily_overrides.values():
            if not day_data.shifts:
                continue
            net = sum((_time_diff_hours(sh.start_time, sh.end_time) for sh in day_data.shifts), Decimal("0"))
            net -= sum((_time_diff_hours(b.start_time, b.end_time) for b in day_data.breaks or []), Decimal("0"))
            out.append((net, len(day_data.shifts)))
        return out
    for day in ep.pattern_work_days:
        if ep.pattern_per_day and day in ep.pattern_per_day:
            shifts = ep.pattern_per_day[day].shifts
            breaks = ep.pattern_per_day[day].breaks or []
        else:
            shifts = ep.pattern_default_shifts
            breaks = ep.pattern_default_breaks
        if not shifts:
            continue
        net = sum((_time_diff_hours(sh.start_time, sh.end_time) for sh in shifts), Decimal("0"))
        net -= sum((_time_diff_hours(b.start_time, b.end_time) for b in breaks), Decimal("0"))
        out.append((net, len(shifts)))
    return out


def pattern_full_day(ep: EffectivePeriod, full_day_5: Decimal, full_day_6: Decimal) -> Decimal:
    """The legal full day of the EP's pattern (user decision 20.12.2026): 8 h when the
    pattern is a 6-day week, 8.4 h when a 5-day week (settings ot_config thresholds).

    Fixed weekly pattern: by its number of work days. Cyclic / statistical patterns: by the
    weeks (Sunday–Saturday) of the dates they were translated into, more than 5 work days =
    a 6-day week; the type held by most weeks, on a tie the 6-day week (the higher hourly).
    """
    has_weekly_definition = bool(ep.pattern_default_shifts) or any(
        d.shifts for d in (ep.pattern_per_day or {}).values()
    )
    if has_weekly_definition or not ep.pattern_daily_overrides:
        return full_day_6 if len(ep.pattern_work_days or []) > 5 else full_day_5
    per_week: dict[date, int] = {}
    for d, day_data in ep.pattern_daily_overrides.items():
        if not day_data.shifts:
            continue
        sunday = d - timedelta(days=(d.weekday() + 1) % 7)
        per_week[sunday] = per_week.get(sunday, 0) + 1
    six = sum(1 for n in per_week.values() if n > 5)
    five = len(per_week) - six
    return full_day_6 if six >= five and six > 0 else full_day_5


def compute_full_day_hours(ep: EffectivePeriod, full_day: Decimal) -> tuple[Decimal, Decimal] | None:
    """Hours a daily / per-shift wage is divided by (user decision 20.12.2026): the legal
    full day, or the longest pattern day when no day reaches it.

    Returns (day_hours, shift_hours) or None when the pattern has no work day. The shift
    hours are the day hours ÷ the number of shifts most pattern days have (on a tie the
    smallest).
    """
    days = _pattern_days(ep)
    if not days:
        return None
    day_h = min(full_day, max(net for net, _ in days))
    n_counts: dict[int, int] = {}
    for _, n in days:
        n_counts[n] = n_counts.get(n, 0) + 1
    n_top = max(n_counts.values())
    n_shifts = min(n for n, c in n_counts.items() if c == n_top)
    return day_h, (day_h / Decimal(n_shifts) if n_shifts else day_h)
