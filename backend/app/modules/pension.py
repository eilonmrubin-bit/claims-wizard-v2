"""Pension (פנסיה) calculation module.

Calculates pension contributions per calendar month.
See docs/skills/pension/SKILL.md for complete documentation.
"""

from datetime import date
from decimal import Decimal

from ..utils.ot_pay import full_ot_and_rest_monthly_pay
from ..utils.pmr_weights import compute_pmr_weights
from ..utils.regular_wage import regular_monthly
from ..utils.pension_eligibility import PensionEligibility, first_months_rate
from ..ssot import (
    PensionResult,
    PensionMonthData,
    PeriodMonthRecord,
    MonthAggregate,
    Shift,
)

# Cleaning order 2014 §9(b)(1)-(3), from 1.7.2015 (user decision 11.12.2026): employer
# pension contributions also on recreation pay (7.5%), on the pay for overtime and rest-day
# work (7.5%) and on travel allowance (5%).
CLEANING_PENSION_ADDITIONS = {
    "recreation": Decimal("0.075"),
    "ot": Decimal("0.075"),
    "travel": Decimal("0.05"),
    # §9(b)(1) lists the seniority bonus in the base (user decision 11.12.2026)
    "seniority_bonus": Decimal("0.075"),
}


# =============================================================================
# Pension Rates by Industry (from SKILL.md)
# =============================================================================

PENSION_RATES: dict[str, list[tuple[date, Decimal]]] = {
    "general": [(date(1900, 1, 1), Decimal("0.065"))],
    "agriculture": [(date(1900, 1, 1), Decimal("0.065"))],
    # New industries (11.12.2026): the general pension order (6.5%) is higher than the
    # industry orders' employer rate (metal, garages: 6%; wood: no clause) → 6.5%
    "metal": [(date(1900, 1, 1), Decimal("0.065"))],
    "wood": [(date(1900, 1, 1), Decimal("0.065"))],
    "wood_large": [(date(1900, 1, 1), Decimal("0.065"))],
    # Metal >20: industry pension order 2006 §12 = 6% employer; the general order's 6.5%
    # is higher (compared topic by topic, צגאי בר"ע 34134-03-20)
    "metal_large": [(date(1900, 1, 1), Decimal("0.065"))],
    "garages": [(date(1900, 1, 1), Decimal("0.065"))],
    "gardening": [(date(1900, 1, 1), Decimal("0.065"))],
    # Halls 2008 §55: 6% employer → the general order's 6.5% is higher
    "halls": [(date(1900, 1, 1), Decimal("0.065"))],
    "cleaning": [(date(1900, 1, 1), Decimal("0.075"))],
    "construction": [
        (date(1900, 1, 1), Decimal("0.060")),
        # the general minimum, which also binds construction (user decision 11.12.2026, kolzchut)
        (date(2018, 1, 1), Decimal("0.065")),
        (date(2018, 7, 1), Decimal("0.071")),
    ],
}


def _get_pension_rate(industry: str, month_year: int, month_month: int) -> Decimal:
    """Get pension rate for a specific month and industry.

    Uses the rate with the latest effective_date <= month_start.
    """
    month_start = date(month_year, month_month, 1)
    rates = PENSION_RATES.get(industry, PENSION_RATES["general"])
    rate = rates[0][1]
    for effective_date, r in rates:
        if effective_date <= month_start:
            rate = r
    return rate


def compute_pension(
    period_month_records: list[PeriodMonthRecord],
    month_aggregates: list[MonthAggregate],
    industry: str,
    right_toggles: dict | None = None,
    shifts: list[Shift] | None = None,
    recreation_annual_by_month: dict[tuple[int, int], Decimal] | None = None,
    travel_by_month: dict[tuple[int, int], Decimal] | None = None,
    seniority_bonus_by_month: dict[tuple[int, int], Decimal] | None = None,
    eligibility: PensionEligibility | None = None,
) -> PensionResult:
    """Compute pension entitlement.

    For each calendar month:
        pension_month = salary_monthly × pension_rate × job_scope

    Args:
        period_month_records: Monthly records with salary_monthly
        month_aggregates: Monthly aggregates with job_scope
        industry: Industry identifier
        right_toggles: Toggle settings (check pension.enabled)
        shifts, recreation_annual_by_month, travel_by_month: cleaning only, the bases of
            the §9(b) additions (OT/rest-day pay, annual recreation, travel due)
        eligibility: waiting period / age / first-months rate (SKILL §Waiting Period, §Age);
            None = every employed day entitled at the table rate

    Returns:
        PensionResult with monthly breakdown and grand total
    """
    # Check if pension is enabled
    if right_toggles and right_toggles.get("pension", {}).get("enabled") is False:
        return PensionResult(entitled=False, industry=industry)

    # Build lookup for month_aggregates
    ma_by_month: dict[tuple[int, int], MonthAggregate] = {
        ma.month: ma for ma in month_aggregates
    }

    # Aggregate per month: each PMR's full-time salary weighted by its share of
    # the month's hours (a month with a mid-month change holds several PMRs)
    weights = compute_pmr_weights(period_month_records, month_aggregates)
    months_data: dict[tuple[int, int], Decimal] = {}
    for pmr in period_month_records:
        m = pmr.month
        if m not in months_data:
            months_data[m] = Decimal("0")
        weight = weights[(pmr.effective_period_id, m)]
        # with the order's seniority bonus and family allowance (SKILL §Salary Basis); the cleaning
        # order's own addition covers the seniority bonus below
        months_data[m] += (pmr.salary_monthly if industry == "cleaning" else regular_monthly(pmr)) * weight

    result_months = []
    grand_total = Decimal("0")

    for m in sorted(months_data.keys()):
        year, month = m
        salary = months_data[m]
        ma = ma_by_month.get(m)
        job_scope = ma.job_scope if ma else Decimal("1")
        rate = _get_pension_rate(industry, year, month)
        frac = eligibility.fraction(m) if eligibility else Decimal("1")
        low = eligibility.low_rate_share(m) if eligibility else Decimal("0")
        if frac <= 0:
            continue
        # the entitled share of the month at the table rate, its first-months part at the lower rate (before 2017)
        insured = salary * job_scope
        cap = eligibility.cap(m, insured) if eligibility is not None else None
        if cap:
            insured = cap.ceiling * cap.share  # general order: up to the average wage in the economy
        base_value = insured * (rate * (frac - low) + first_months_rate(m) * low)
        md = PensionMonthData(
            month=m,
            month_start=date(year, month, 1),
            salary_monthly=salary,
            job_scope=job_scope,
            pension_rate=rate,
            base_value=base_value,
            eligible_fraction=frac,
            first_months_share=low,
            wage_ceiling=cap.ceiling if cap else None,
            wage_ceiling_share=cap.share if cap else Decimal("1"),
            wage_ceiling_days=cap.days if cap else 0,
        )
        if industry == "cleaning":
            add = CLEANING_PENSION_ADDITIONS
            if recreation_annual_by_month:
                md.recreation_base = recreation_annual_by_month.get(m, Decimal("0")) / Decimal("12") * job_scope
                md.recreation_addition = md.recreation_base * add["recreation"]
            if shifts:
                md.ot_base = full_ot_and_rest_monthly_pay(shifts, m) * job_scope
                md.ot_addition = md.ot_base * add["ot"]
            if travel_by_month:
                md.travel_base = travel_by_month.get(m, Decimal("0"))
                md.travel_addition = md.travel_base * add["travel"]
            if seniority_bonus_by_month:
                md.seniority_bonus_base = seniority_bonus_by_month.get(m, Decimal("0"))
                md.seniority_bonus_addition = md.seniority_bonus_base * add["seniority_bonus"]
        if frac < 1:
            md.recreation_addition *= frac
            md.ot_addition *= frac
            md.travel_addition *= frac
            md.seniority_bonus_addition *= frac
        md.month_value = (base_value + md.recreation_addition + md.ot_addition + md.travel_addition
                          + md.seniority_bonus_addition)
        grand_total += md.month_value
        result_months.append(md)

    return PensionResult(
        entitled=True,
        industry=industry,
        months=result_months,
        grand_total_value=grand_total,
        insured_at_start=eligibility.insured_at_start if eligibility else False,
        waiting_end=eligibility.waiting_end if eligibility else None,
        restarts_after_long_break=eligibility.restarts_after_long_break if eligibility else [],
        age_from=eligibility.age_from if eligibility else None,
        first_months_end=eligibility.first_months_end if eligibility else None,
    )
