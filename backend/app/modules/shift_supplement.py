"""Shift supplement of a metal plant with more than 20 workers (order 1979 §5).

See docs/skills/industry-bonuses/SKILL.md §5. The supplement is part of the regular wage, so an overtime
hour carries it at 125% / 150%. Overtime itself is claimed apart, at the wage without the supplement, so
no hour is counted twice. Limitation is applied later, month by month.
"""

from datetime import datetime, time, timedelta
from decimal import Decimal

from app.ssot import IndustryAllowanceMonthDetail, IndustryAllowanceResult, PeriodMonthRecord, Shift
from app.utils.regular_wage import regular_hourly

from .overtime.net_hours import net_hours_between

ZERO = Decimal("0")
SECOND, NIGHT = "second_shift", "night_shift"
# The order's clock ranges (order 1973 §2): start, end (after midnight: the next day)
DAY_RANGE, SECOND_RANGE, NIGHT_RANGE = (6, 17), (14, 22), (22, 30)
NIGHT_MIN_HOURS = Decimal("2")  # order 1973 §9, note
TIER1_HOURS = Decimal("2")  # overtime skill: the first two overtime hours of a shift
OVERTIME_RATES = (Decimal("1"), Decimal("1.25"), Decimal("1.5"))


def _hours_in(shift: Shift, hours: tuple[int, int]) -> Decimal:
    """The shift's working hours (without breaks) inside a daily clock range."""
    total, day = ZERO, shift.start.date() - timedelta(days=1)
    while day <= shift.end.date():
        midnight = datetime.combine(day, time(0))
        total += net_hours_between([shift], midnight + timedelta(hours=hours[0]), midnight + timedelta(hours=hours[1]))
        day += timedelta(days=1)
    return total


def shift_kind(shift: Shift) -> str | None:
    """Night: two hours or more in 22:00–06:00. Second: more hours in 14:00–22:00 than in the day range."""
    if shift.start is None or shift.end is None:
        return None
    if _hours_in(shift, NIGHT_RANGE) >= NIGHT_MIN_HOURS:
        return NIGHT
    return SECOND if _hours_in(shift, SECOND_RANGE) > _hours_in(shift, DAY_RANGE) else None


def supplement_hours(shift: Shift, rule: dict) -> Decimal:
    """The supplement in hours of the regular wage: the rate on a full shift (an overtime hour counts
    125% / 150%), the order's fixed time on a shortened one, nothing on a shorter one."""
    hours = shift.net_hours or ZERO
    if hours >= Decimal(str(rule["full_shift_hours"])):
        # The first two overtime hours count 125% in the weekly rest too: there stage 7.5 books them with the
        # 150% hours only for the price of the overtime (metal: 200% for every hour of rest)
        regular = shift.non_rest_regular_hours + shift.rest_window_regular_hours
        overtime = hours - regular
        tiers = (regular, min(overtime, TIER1_HOURS), max(overtime - TIER1_HOURS, ZERO))
        return Decimal(str(rule["rate"])) * sum((h * r for h, r in zip(tiers, OVERTIME_RATES)), ZERO)
    if hours >= Decimal(str(rule["short_shift_hours"])):
        return Decimal(int(rule["short_shift_minutes"])) / 60
    return ZERO


def compute_shift_supplement(
    industry: str,
    config: dict | None,
    shift_work: bool,
    shifts: list[Shift],
    period_month_records: list[PeriodMonthRecord],
    right_enabled: bool = True,
) -> IndustryAllowanceResult:
    """config: settings shift_supplement_config of the industry. shift_work: the form's switch."""
    result = IndustryAllowanceResult(right_id="shift_supplement", industry=industry)
    if not config or not shift_work or not right_enabled:
        return result
    result.source = config.get("source", "")
    wages = {(r.effective_period_id, tuple(r.month)): regular_hourly(r) for r in period_month_records}
    rows: dict[tuple, IndustryAllowanceMonthDetail] = {}
    for shift in shifts:
        kind = shift_kind(shift) if shift.assigned_day is not None else None
        wage = wages.get((shift.effective_period_id, shift.month))
        extra = supplement_hours(shift, config[kind]) if kind and wage else ZERO
        if extra <= 0:
            continue
        row = rows.setdefault((shift.month, shift.effective_period_id, kind), IndustryAllowanceMonthDetail(
            month=shift.month, effective_period_id=shift.effective_period_id, basis=kind, rate=wage))
        row.shifts += 1
        row.shift_hours += shift.net_hours
        row.base += extra
    for key in sorted(rows):
        row = rows[key]
        row.claim_amount = row.base * row.rate
        result.monthly_breakdown.append(row)
        result.grand_total += row.claim_amount
    result.entitled = result.grand_total > 0
    return result
