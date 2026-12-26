"""Job scope (היקף משרה) calculation module.

Job scope is contractual: it comes from the work pattern, not from the hours of a
particular calendar month (user decision 08.12.2026).

    pattern_scope(work pattern) = min(1, average weekly pattern hours ÷ 42)
    job_scope(month)            = Σ over employed days of pattern_scope(day's pattern)
                                  ÷ days in the calendar month

See docs/skills/job-scope/SKILL.md.
"""

from datetime import date, timedelta
from decimal import Decimal

from app.ssot import DailyRecord, EffectivePeriod, MonthAggregate


# Full-time week (settings.json → full_time_weekly_hours)
DEFAULT_FULL_TIME_WEEKLY_HOURS = Decimal("42")


def _hours(start, end) -> Decimal:
    """Hours between two times; overnight when end <= start."""
    diff = (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)
    if diff <= 0:
        diff += 24 * 60
    return Decimal(diff) / Decimal(60)


def _day_pattern_hours(dr: DailyRecord) -> Decimal:
    """Net pattern hours of a day (a holiday or a changed holiday eve keeps its pattern hours)."""
    if dr.holiday_name:
        return dr.holiday_pattern_hours
    if dr.holiday_eve_pattern_hours is not None:  # holiday eve changed by holiday_eve_work
        return dr.holiday_eve_pattern_hours
    gross = sum((_hours(t.start_time, t.end_time) for t in dr.shift_templates), Decimal("0"))
    breaks = sum((_hours(t.start_time, t.end_time) for t in dr.break_templates), Decimal("0"))
    return max(gross - breaks, Decimal("0"))


def _own_week_hours(ep: EffectivePeriod) -> Decimal | None:
    """Net hours of the week a weekly pattern defines; None for a cyclic / statistical pattern
    (translated to dates, with no weekly definition)."""
    per_day = ep.pattern_per_day or {}
    if not ep.pattern_default_shifts and not any(d.shifts for d in per_day.values()):
        return None
    total = Decimal("0")
    for dow in ep.pattern_work_days:
        day = per_day.get(dow)
        # A day with no shifts of its own has the default ones, as in the daily records (weaver)
        own = day if day and day.shifts else None
        shifts = own.shifts if own else ep.pattern_default_shifts
        breaks = (own.breaks or []) if own else ep.pattern_default_breaks
        net = sum((_hours(t.start_time, t.end_time) for t in shifts), Decimal("0"))
        net -= sum((_hours(t.start_time, t.end_time) for t in breaks), Decimal("0"))
        total += max(net, Decimal("0"))
    return total


def compute_pattern_scopes(
    daily_records: list[DailyRecord],
    effective_periods: list[EffectivePeriod],
    full_time_weekly_hours: Decimal = DEFAULT_FULL_TIME_WEEKLY_HOURS,
) -> dict[str, tuple[Decimal, Decimal]]:
    """Per work pattern: (average weekly pattern hours, scope = min(1, weekly ÷ full week)).

    Weekly hours: a cyclic / statistical pattern = the average of its whole cycle, however many weeks
    of it were worked (user decision 26.12.2026). A weekly pattern = the average of its whole calendar
    weeks (Sunday–Saturday); with no whole week in it, the week it defines.
    """
    pattern_of_ep = {ep.id: ep.work_pattern_id for ep in effective_periods}
    hours: dict[str, Decimal] = {}
    days: dict[str, int] = {}
    # Per pattern and calendar week (Sunday–Saturday): hours and number of days
    week_hours: dict[tuple[str, date], Decimal] = {}
    week_days: dict[tuple[str, date], int] = {}
    for dr in daily_records:
        pid = pattern_of_ep.get(dr.effective_period_id, dr.effective_period_id)
        h = _day_pattern_hours(dr)
        hours[pid] = hours.get(pid, Decimal("0")) + h
        days[pid] = days.get(pid, 0) + 1
        sunday = dr.date - timedelta(days=(dr.date.weekday() + 1) % 7)
        key = (pid, sunday)
        week_hours[key] = week_hours.get(key, Decimal("0")) + h
        week_days[key] = week_days.get(key, 0) + 1

    # Whole weeks only: a span that does not divide into weeks (e.g. one month) would
    # otherwise inflate or deflate the weekly hours (fixture: 5 × 4.2 h = 21 h → exactly 0.5).
    full_hours: dict[str, Decimal] = {}
    full_weeks: dict[str, int] = {}
    for (pid, _sunday), n in week_days.items():
        if n == 7:
            full_hours[pid] = full_hours.get(pid, Decimal("0")) + week_hours[(pid, _sunday)]
            full_weeks[pid] = full_weeks.get(pid, 0) + 1

    own_week = {ep.work_pattern_id: _own_week_hours(ep) for ep in effective_periods}
    cycle_week = {ep.work_pattern_id: ep.pattern_cycle_weekly_hours for ep in effective_periods}
    result = {}
    for pid, n in days.items():
        if cycle_week.get(pid) is not None:
            weekly = cycle_week[pid]
        elif full_weeks.get(pid):
            weekly = full_hours[pid] / Decimal(full_weeks[pid])
        elif own_week.get(pid) is not None:
            weekly = own_week[pid]
        else:
            weekly = hours[pid] / (Decimal(n) / Decimal("7")) if n else Decimal("0")
        scope = min(weekly / full_time_weekly_hours, Decimal("1")) if full_time_weekly_hours > 0 else Decimal("0")
        result[pid] = (weekly, scope)
    return result


def run_job_scope(
    month_aggregates: list[MonthAggregate],
    daily_records: list[DailyRecord],
    effective_periods: list[EffectivePeriod],
    pattern_scopes: dict[str, tuple[Decimal, Decimal]],
    full_time_weekly_hours: Decimal = DEFAULT_FULL_TIME_WEEKLY_HOURS,
) -> list[MonthAggregate]:
    """Fill job scope on every month aggregate from the pattern scopes."""
    pattern_of_ep = {ep.id: ep.work_pattern_id for ep in effective_periods}
    scope_sum: dict[tuple[int, int], Decimal] = {}
    weekly_sum: dict[tuple[int, int], Decimal] = {}
    employed: dict[tuple[int, int], int] = {}
    for dr in daily_records:
        key = (dr.date.year, dr.date.month)
        pid = pattern_of_ep.get(dr.effective_period_id, dr.effective_period_id)
        weekly, scope = pattern_scopes.get(pid, (Decimal("0"), Decimal("0")))
        scope_sum[key] = scope_sum.get(key, Decimal("0")) + scope
        weekly_sum[key] = weekly_sum.get(key, Decimal("0")) + weekly
        employed[key] = employed.get(key, 0) + 1

    for ma in month_aggregates:
        y, m = ma.month
        days_in_month = ((date(y + (m == 12), m % 12 + 1, 1)) - timedelta(days=1)).day
        n = employed.get(ma.month, 0)
        ma.full_time_weekly_hours = full_time_weekly_hours
        ma.employed_days = n
        ma.days_in_month = days_in_month
        ma.pattern_weekly_hours = weekly_sum.get(ma.month, Decimal("0")) / Decimal(n) if n else Decimal("0")
        ma.raw_scope = scope_sum.get(ma.month, Decimal("0")) / Decimal(days_in_month)
        ma.job_scope = min(ma.raw_scope, Decimal("1"))
    return month_aggregates
