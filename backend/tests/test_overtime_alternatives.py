"""Overtime alternative calculations (overtime-calculation/SKILL.md §Alternative Calculations).

Case: 7–11.01.2024, Sun–Thu 08:00–18:00 (10 h), global monthly 9,100 ₪ → 50 ₪/h (9,100 ÷ 182).
50 hours in the month: 42 paid by the salary, 8 overtime hours (1.6 a day, tier 1).
Legal (user 09.12.2026): 8 × 125% × 50 = 500.
"""

from datetime import date
from decimal import Decimal as D

import pytest

from app.ssot import OvertimeAlternativeInput
from tests.test_golden_rules import run, amounts, near


def _alt(basis="legal", scope="legal", cap=None, i=1):
    return OvertimeAlternativeInput(
        id=f"a{i}", name=f"חלופה {i}", hourly_basis=basis, claim_scope=scope,
        monthly_ot_cap=D(str(cap)) if cap is not None else None,
    )


def _case(alts, glob=True):
    return run(date(2024, 1, 7), date(2024, 1, 13), shift=("08:00", "18:00"), amount=9100,
               stype="monthly", filing=date(2025, 1, 1), glob=glob, alts=alts)


@pytest.mark.parametrize("alt, expected", [
    # Salary spread over all 50 hours worked: 9,100/182 × 42/50 = 42/h → 8 × 125% × 42
    (_alt(basis="actual_hours"), 420),
    # Premium only: 8 × 25% × 50
    (_alt(scope="premium_only"), 100),
    # Both: 8 × 25% × 42
    (_alt(basis="actual_hours", scope="premium_only"), 84),
    # Amendment 24 cap entered lower (4 h a month): 4 × 125% × 50
    (_alt(cap=4), 250),
    # Cap + actual hours: the pay is spread over the 46 counted hours → 4 × 125% × 50 × 42/46
    (_alt(basis="actual_hours", cap=4), D(4) * D("1.25") * D(50) * D(42) / D(46)),
    # Cap above the month's overtime changes nothing
    (_alt(cap=60), 500),
])
def test_alternative_amounts(alt, expected):
    s = _case([alt])
    (res,) = s.overtime_alternatives
    assert near(res.total_claim, expected)
    assert near(res.after_limitation, expected)


def test_legal_claim_and_summary_untouched():
    """Alternatives never change the legal overtime or the claim summary."""
    base = _case([])
    s = _case([_alt(scope="premium_only"), _alt(cap=4, i=2)])
    assert amounts(s) == amounts(base)
    assert s.claim_summary.total_after_deductions == base.claim_summary.total_after_deductions
    assert near(amounts(s)["overtime"][1], 500)
    first, second = s.overtime_alternatives
    total = base.claim_summary.total_after_deductions
    assert near(first.claim_total_with_alternative, total - 500 + 100)
    assert near(second.ot_hours_total, 8) and near(second.ot_hours_counted, 4)


def test_actual_hours_without_global_pay_is_the_legal_rate():
    """Pay not marked global has no unpaid hours: its hourly rate already is per hour worked."""
    s = _case([_alt(basis="actual_hours")], glob=False)
    assert near(s.overtime_alternatives[0].total_claim, 100)


def test_cap_never_above_60():
    s = _case([_alt(cap=500)])
    assert s.overtime_alternatives[0].monthly_ot_cap == D(60)


def test_cap_is_per_calendar_month_and_proportional():
    """Two weeks in one month, 16 overtime hours, cap 4 → every overtime hour counts at 4/16."""
    s = run(date(2024, 1, 7), date(2024, 1, 20), shift=("08:00", "18:00"), amount=9100,
            stype="monthly", filing=date(2025, 1, 1), glob=True, alts=[_alt(cap=4)])
    (res,) = s.overtime_alternatives
    assert near(res.ot_hours_total, 16)
    assert near(res.total_claim, D(4) * D("1.25") * D(50))


def test_api_alternatives_reach_the_calculation():
    """Integration: the form's JSON → /calculate → overtime_alternatives in the result."""
    from tests.test_golden_rules import _api_case, SUN_THU
    wp = {"id": "wp1", "start": "2024-01-01", "end": "2024-12-31", "work_days": SUN_THU,
          "default_shifts": [{"start_time": "08:00:00", "end_time": "18:00:00"}], "default_breaks": []}
    s = _api_case(work_patterns=[wp], overtime_alternatives=[
        {"id": "a1", "name": "חלופה 1", "hourly_basis": "legal", "claim_scope": "premium_only",
         "monthly_ot_cap": None}])
    (res,) = s["overtime_alternatives"]
    assert res["name"] == "חלופה 1"
    # Hourly pay (not global): premium only = the legal amount
    ot = next(r for r in s["claim_summary"]["per_right"] if r["right_id"] == "overtime")
    assert near(res["total_claim"], ot["full_amount"])


def test_overtime_already_paid_is_offset():
    """Overtime paid (deductions_input.overtime = 150) is offset from the alternative too."""
    s = run(date(2024, 1, 7), date(2024, 1, 13), shift=("08:00", "18:00"), amount=9100, stype="monthly",
            filing=date(2025, 1, 1), glob=True, ded={"overtime": 150},
            alts=[_alt(scope="premium_only"), _alt(cap=4, i=2)])
    low, high = s.overtime_alternatives
    assert near(low.after_deductions, 0)       # 100 − 150 → 0
    assert near(high.after_deductions, 100)    # 250 − 150
    total = s.claim_summary.total_after_deductions  # legal overtime after deduction = 350
    assert near(high.claim_total_with_alternative, total - 350 + 100)
