"""Salary completion (השלמת שכר מינימום).

See docs/skills/salary-completion/SKILL.md.
"""

from decimal import Decimal

from app.ssot import (
    PeriodMonthRecord,
    SalaryCompletionMonthDetail,
    SalaryCompletionResult,
)


def compute_salary_completion(
    period_month_records: list[PeriodMonthRecord],
    right_enabled: bool = True,
) -> SalaryCompletionResult:
    """Minimum-wage gap × all hours worked (regular + OT), per PMR."""
    result = SalaryCompletionResult()
    if not right_enabled:
        return result

    for pmr in period_month_records:
        if not pmr.minimum_applied or pmr.minimum_gap <= 0 or pmr.effective_amount <= 0:
            continue
        hourly_gap = pmr.salary_hourly * pmr.minimum_gap / pmr.effective_amount
        hours = pmr.total_regular_hours + pmr.total_ot_hours
        claim = hourly_gap * hours
        result.monthly_breakdown.append(SalaryCompletionMonthDetail(
            month=pmr.month,
            effective_period_id=pmr.effective_period_id,
            minimum_gap=pmr.minimum_gap,
            hourly_gap=hourly_gap,
            hours=hours,
            claim_amount=claim,
        ))
        result.grand_total += claim

    result.entitled = result.grand_total > 0
    return result
