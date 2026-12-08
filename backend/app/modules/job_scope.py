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
    """Net pattern hours of a day (a holiday keeps its pattern hours)."""
    if dr.holiday_name:
        return dr.holiday_pattern_hours
    gross = sum((_hours(t.start_time, t.end_time) for t in dr.shift_templates), Decimal("0"))
    breaks = sum((_hours(t.start_time, t.end_time) for t in dr.break_templates), Decimal("0"))
    return max(gross - breaks, Decimal("0"))


def compute_pattern_scopes(
    daily_records: list[DailyRecord],
    effective_periods: list[EffectivePeriod],
    full_time_weekly_hours: Decimal = DEFAULT_FULL_TIME_WEEKLY_HOURS,
) -> dict[str, tuple[Decimal, Decimal]]:
    """Per work pattern: (average weekly pattern hours, scope = min(1, weekly ÷ full week)).

    Weekly hours = all pattern hours of the pattern's days ÷ (its calendar days ÷ 7), so cyclic
    and statistical patterns are averaged over their whole span.
    """
    pattern_of_ep = {ep.id: ep.work_pattern_id for ep in effective_periods}
    hours: dict[str, Decimal] = {}
    days: dict[str, int] = {}
    for dr in daily_records:
        pid = pattern_of_ep.get(dr.effective_period_id, dr.effective_period_id)
        hours[pid] = hours.get(pid, Decimal("0")) + _day_pattern_hours(dr)
        days[pid] = days.get(pid, 0) + 1
    result = {}
    for pid, n in days.items():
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
