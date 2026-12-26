"""Salary completion (השלמת שכר מינימום).

See docs/skills/salary-completion/SKILL.md.
"""

from datetime import date
from decimal import Decimal

from app.modules.pattern_hours import pattern_full_day
from app.ssot import (
    EffectivePeriod,
    PatternHoliday,
    PeriodMonthRecord,
    SalaryCompletionMonthDetail,
    SalaryCompletionResult,
    SalaryType,
    Shift,
)

Key = tuple[str, tuple[int, int]]  # (effective_period_id, month)


def paid_holiday_hours(
    holidays: list[PatternHoliday],
    effective_periods: list[EffectivePeriod],
    full_day_5: Decimal,
    full_day_6: Decimal,
    youth_full_day: Decimal | None = None,
    adult_from: date | None = None,
) -> dict[Key, Decimal]:
    """Hours of the holidays that a monthly wage paid for (user, 25.12.2026): the pattern's hours of the
    day, up to a legal full day. None when the employer deducted absences from the wage."""
    full_day = {ep.id: pattern_full_day(ep, full_day_5, full_day_6) for ep in effective_periods
                if ep.salary_type == SalaryType.MONTHLY and not ep.salary_absence_deduction}
    hours: dict[Key, Decimal] = {}
    for h in holidays:
        if h.date is None or h.effective_period_id not in full_day:
            continue
        top = full_day[h.effective_period_id]
        if youth_full_day and adult_from and h.date < adult_from:
            top = min(top, youth_full_day)
        key = (h.effective_period_id, (h.date.year, h.date.month))
        hours[key] = hours.get(key, Decimal("0")) + min(h.pattern_hours, top)
    return hours


def _unpaid_hours(shifts: list[Shift]) -> dict[tuple[str, tuple[int, int]], Decimal]:
    """Hours per (effective period × month) that overtime claims in full (base + premium)."""
    hours: dict[tuple[str, tuple[int, int]], Decimal] = {}
    for shift in shifts:
        if shift.assigned_day is None:
            continue
        key = (shift.effective_period_id, shift.month)
        for row in shift.pricing_breakdown or []:
            if row.unpaid_base:
                hours[key] = hours.get(key, Decimal("0")) + row.hours
    return hours


def compute_salary_completion(
    period_month_records: list[PeriodMonthRecord],
    shifts: list[Shift],
    right_enabled: bool = True,
    base_treated_as_paid: bool = False,
    holiday_hours: dict[Key, Decimal] | None = None,
) -> SalaryCompletionResult:
    """Minimum-wage gap × the hours the wage paid for, per PMR.

    Args:
        period_month_records: Records after salary conversion
        shifts: Shifts priced by overtime stage 8. The hours it marked unpaid_base (global
            pay) are claimed there in full at the minimum-based hourly wage, gap included.
        right_enabled: The claim's toggle
        base_treated_as_paid: The alternative calculation with the premium only: no hour is
            claimed in full, so the gap is due on every hour
        holiday_hours: paid_holiday_hours: the gap is due on them too
    """
    result = SalaryCompletionResult()
    if not right_enabled:
        return result

    unpaid = {} if base_treated_as_paid else _unpaid_hours(shifts)
    for pmr in period_month_records:
        if not pmr.minimum_applied or pmr.minimum_gap <= 0 or pmr.effective_amount <= 0:
            continue
        hourly_gap = pmr.salary_hourly * pmr.minimum_gap / pmr.effective_amount
        unpaid_hours = unpaid.get((pmr.effective_period_id, pmr.month), Decimal("0"))
        of_holidays = (holiday_hours or {}).get((pmr.effective_period_id, pmr.month), Decimal("0"))
        hours = pmr.total_regular_hours + pmr.total_ot_hours - unpaid_hours + of_holidays
        claim = hourly_gap * hours
        result.monthly_breakdown.append(SalaryCompletionMonthDetail(
            month=pmr.month,
            effective_period_id=pmr.effective_period_id,
            minimum_gap=pmr.minimum_gap,
            hourly_gap=hourly_gap,
            hours=hours,
            unpaid_hours=unpaid_hours,
            holiday_hours=of_holidays,
            claim_amount=claim,
        ))
        result.grand_total += claim

    result.entitled = result.grand_total > 0
    return result
