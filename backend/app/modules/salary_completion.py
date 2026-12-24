"""Salary completion (השלמת שכר מינימום).

See docs/skills/salary-completion/SKILL.md.
"""

from decimal import Decimal

from app.ssot import (
    PeriodMonthRecord,
    SalaryCompletionMonthDetail,
    SalaryCompletionResult,
    Shift,
)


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
) -> SalaryCompletionResult:
    """Minimum-wage gap × the hours the wage paid for, per PMR.

    Args:
        period_month_records: Records after salary conversion
        shifts: Shifts priced by overtime stage 8. The hours it marked unpaid_base (global
            pay) are claimed there in full at the minimum-based hourly wage, gap included.
        right_enabled: The claim's toggle
        base_treated_as_paid: The alternative calculation with the premium only: no hour is
            claimed in full, so the gap is due on every hour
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
        hours = pmr.total_regular_hours + pmr.total_ot_hours - unpaid_hours
        claim = hourly_gap * hours
        result.monthly_breakdown.append(SalaryCompletionMonthDetail(
            month=pmr.month,
            effective_period_id=pmr.effective_period_id,
            minimum_gap=pmr.minimum_gap,
            hourly_gap=hourly_gap,
            hours=hours,
            unpaid_hours=unpaid_hours,
            claim_amount=claim,
        ))
        result.grand_total += claim

    result.entitled = result.grand_total > 0
    return result
