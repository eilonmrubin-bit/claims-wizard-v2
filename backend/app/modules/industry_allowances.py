"""Industry allowances by an extension order: annual grant, meal money, family allowance.

See docs/skills/industry-bonuses/SKILL.md (approved by the user 11.12.2026). One generic
computation, configured per right and industry in settings.json:

- "annual_grant_config":  {"per_work_day": 4.0, "monthly_divisor": 24}
    daily / hourly / per-shift worker: per_work_day × work days of the month;
    monthly worker: monthly wage ÷ monthly_divisor (half a salary a year).
- "meal_money_config":    {"per_work_day": 4.0}  → per_work_day × work days.
- "family_allowance_config": {"not_working": {"monthly": 29.0, "daily": 1.16}, "working": {...}}
    by the spouse status input; monthly worker (or no "daily" figure): monthly × job scope,
    other workers: daily × work days.

Amounts are nominal (no indexation). Monthly result, one detail per PMR.
"""

from decimal import Decimal

from app.ssot import (
    IndustryAllowanceMonthDetail,
    IndustryAllowanceResult,
    MonthAggregate,
    PeriodMonthRecord,
    SalaryType,
)
from app.utils.pmr_weights import compute_pmr_weights


def compute_industry_allowance(
    right_id: str,
    industry: str,
    config: dict | None,
    period_month_records: list[PeriodMonthRecord],
    month_aggregates: list[MonthAggregate],
    spouse_status: str | None = None,
    right_enabled: bool = True,
    keep_idle_months: bool = False,
) -> IndustryAllowanceResult:
    """Monthly allowance due (0 when the industry has no such allowance). keep_idle_months: also keep
    a month without work (claim 0), whose full-month value is part of the regular wage."""
    result = IndustryAllowanceResult(right_id=right_id, industry=industry)
    if not right_enabled or not config:
        return result
    result.source = config.get("source", "")
    amounts = config
    if right_id == "family_allowance":
        amounts = config.get(spouse_status or "") or {}
        if not amounts:
            return result
        result.spouse_status = spouse_status or ""
    scope = {ma.month: ma.job_scope for ma in month_aggregates}
    weights = compute_pmr_weights(period_month_records, month_aggregates)

    for pmr in sorted(period_month_records, key=lambda p: (p.month, p.effective_period_id)):
        weight = weights[(pmr.effective_period_id, pmr.month)]
        job_scope = scope.get(pmr.month, Decimal("1"))
        monthly_worker = pmr.salary_input_type == SalaryType.MONTHLY
        if right_id == "annual_grant" and monthly_worker and amounts.get("monthly_divisor"):
            basis = "monthly_wage"
            base = (pmr.salary_monthly or Decimal("0")) * job_scope * weight
            rate = Decimal("1") / Decimal(str(amounts["monthly_divisor"]))
        elif right_id == "family_allowance" and (monthly_worker or amounts.get("daily") is None):
            basis = "job_scope"
            base = job_scope * weight
            rate = Decimal(str(amounts["monthly"]))
        else:
            basis = "work_days"
            base = Decimal(pmr.work_days_count)
            per_day = amounts.get("daily") if right_id == "family_allowance" else amounts.get("per_work_day")
            rate = Decimal(str(per_day or 0))
        claim = base * rate
        if claim <= 0 and not (keep_idle_months and rate > 0):
            continue
        result.monthly_breakdown.append(IndustryAllowanceMonthDetail(
            month=pmr.month,
            effective_period_id=pmr.effective_period_id,
            basis=basis,
            base=base,
            rate=rate,
            claim_amount=claim,
        ))
        result.grand_total += claim

    result.entitled = result.grand_total > 0
    return result
