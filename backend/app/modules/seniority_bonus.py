"""Seniority bonus (תוספת ותק) by an industry's extension order.

See docs/skills/seniority-bonus/SKILL.md. Configured per industry in settings.json
"seniority_bonus_config". Units:
- "hour": amount per work hour (regular + overtime) of the month, by tiers of years.
- "month_fixed": a fixed monthly amount × counted years (optionally × job scope).
- "percent": a share of the monthly wage (salary_monthly × job scope) × counted years.

Seniority = whole years completed at the start of the month (employer seniority since
the last reset, or industry seniority). Amounts are nominal (no indexation).
"""

from decimal import Decimal

from app.ssot import (
    MonthAggregate,
    PeriodMonthRecord,
    SeniorityBonusMonthDetail,
    SeniorityBonusResult,
    SeniorityMonthly,
)
from app.utils.pmr_weights import compute_pmr_weights


def _completed_years(entry: SeniorityMonthly | None, basis: str) -> int:
    if entry is None:
        return 0
    months = entry.total_industry_cumulative if basis == "industry" else entry.employer_seniority_cumulative
    return max(0, months) // 12


def _rate_for(config: dict, years: int) -> tuple[Decimal, int]:
    """(amount per unit, counted years) for this many completed years."""
    if config.get("per_year"):
        min_years = int(config.get("min_completed_years", 1))
        if years < min_years:
            return Decimal("0"), 0
        counted = min(years, int(config["max_years"])) if config.get("max_years") else years
        return Decimal(str(config["amount"])), counted
    # Tiers: the highest tier whose from_year (the year of work, 1-based) is reached
    amount = Decimal("0")
    for tier in config.get("tiers", []):
        if years + 1 >= int(tier["from_year"]):
            amount = Decimal(str(tier["amount"]))
    return amount, 1 if amount > 0 else 0


def compute_seniority_bonus(
    industry: str,
    config: dict | None,
    period_month_records: list[PeriodMonthRecord],
    month_aggregates: list[MonthAggregate],
    seniority_at_month_start: list[SeniorityMonthly],
    right_enabled: bool = True,
) -> SeniorityBonusResult:
    """Monthly seniority bonus due by the industry's order (0 when the industry has none)."""
    result = SeniorityBonusResult(industry=industry)
    if not right_enabled or not config:
        return result
    unit = config["unit"]
    basis = config.get("seniority_basis", "employer")
    result.unit = unit
    seniority = {s.month: s for s in seniority_at_month_start}
    scope = {ma.month: ma.job_scope for ma in month_aggregates}
    weights = compute_pmr_weights(period_month_records, month_aggregates)

    for pmr in sorted(period_month_records, key=lambda p: (p.month, p.effective_period_id)):
        years = _completed_years(seniority.get(pmr.month), basis)
        amount, counted = _rate_for(config, years)
        if amount <= 0:
            continue
        job_scope = scope.get(pmr.month, Decimal("1"))
        if unit == "hour":
            base = pmr.total_regular_hours + pmr.total_ot_hours
            claim = base * amount
        elif unit == "month_fixed":
            base = job_scope if config.get("by_job_scope", True) else Decimal("1")
            base *= weights[(pmr.effective_period_id, pmr.month)]
            claim = amount * counted * base
        elif unit == "percent":
            base = (pmr.salary_monthly or Decimal("0")) * job_scope * weights[(pmr.effective_period_id, pmr.month)]
            claim = base * amount * counted
        else:
            raise ValueError(f"unknown seniority bonus unit: {unit}")
        if claim <= 0:
            continue
        result.monthly_breakdown.append(SeniorityBonusMonthDetail(
            month=pmr.month,
            effective_period_id=pmr.effective_period_id,
            completed_years=years,
            counted_years=counted,
            rate=amount,
            base=base,
            claim_amount=claim,
        ))
        result.grand_total += claim

    result.entitled = result.grand_total > 0
    return result
