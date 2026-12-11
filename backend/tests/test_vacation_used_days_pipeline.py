"""Integration: optional used-vacation-days deduction through the full pipeline.

vacation/SKILL.md §Used Days.
"""

from datetime import date, time
from decimal import Decimal

from app.pipeline import run_full_pipeline
from app.ssot import (
    SSOTInput, PersonalDetails, EmploymentPeriod, WorkPattern, SalaryTier,
    TimeRange, SalaryType, NetOrGross, RestDay, District, SeniorityInput,
    SeniorityMethod, Duration,
)


def _input(right_specific_inputs: dict) -> SSOTInput:
    start, end = date(2021, 1, 1), date(2023, 12, 31)
    return SSOTInput(
        personal_details=PersonalDetails(birth_year=1980),
        employment_periods=[EmploymentPeriod(id="ep1", start=start, end=end, duration=Duration())],
        work_patterns=[WorkPattern(
            id="wp1", start=start, end=end, duration=Duration(),
            work_days=[0, 1, 2, 3, 4],
            default_shifts=[TimeRange(start_time=time(8, 0), end_time=time(16, 0))],
        )],
        salary_tiers=[SalaryTier(
            id="st1", start=start, end=end, duration=Duration(),
            amount=Decimal("10000"), type=SalaryType.MONTHLY, net_or_gross=NetOrGross.GROSS,
        )],
        rest_day=RestDay.SATURDAY,
        district=District.TEL_AVIV,
        industry="general",
        filing_date=date(2025, 1, 1),
        seniority_input=SeniorityInput(method=SeniorityMethod.PRIOR_PLUS_PATTERN, prior_months=0),
        right_specific_inputs=right_specific_inputs,
    )


def _run(right_specific_inputs):
    res = run_full_pipeline(_input(right_specific_inputs))
    assert res.success, res.errors
    return res.ssot.rights_results.vacation, res.ssot.limitation_results.per_right["vacation"]


def test_used_days_reduce_claimable_amount_end_to_end():
    vac0, lim0 = _run({})
    assert vac0.deduct_used_days is False
    assert lim0.full_amount == vac0.grand_total_value

    # Employment ended 31.12.2023: the window starts 01.01.2020 (minus the freeze), so the
    # whole employment is claimable. Default order deducts from the oldest claimable year.
    vac, lim = _run({"vacation": {"deduct_used_days": True, "used_days_total": "5"}})
    y2021 = next(y for y in vac.years if y.year == 2021)
    assert y2021.claimable_fraction == 1
    assert vac.used_days_order == "claim_period_only"
    assert y2021.used_days_applied == Decimal("5")
    assert vac.grand_total_used_days == Decimal("5")
    assert lim.full_amount == vac.grand_total_net_value
    # Equal up to Decimal context precision (28 significant digits)
    assert abs(lim.claimable_amount - (lim0.claimable_amount - vac.grand_total_used_value)) < Decimal("1e-20")
    assert vac.claimable_total_days == vac0.claimable_total_days - Decimal("5")


def test_used_days_ignored_when_toggle_off():
    vac, lim = _run({"vacation": {"deduct_used_days": False, "used_days_total": 5}})
    assert vac.deduct_used_days is False
    assert lim.full_amount == vac.grand_total_value
