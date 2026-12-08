"""Tests for salary completion (docs/skills/salary-completion/SKILL.md)."""
from decimal import Decimal

from app.modules.salary_completion import compute_salary_completion
from app.ssot import PeriodMonthRecord, SalaryType


def _pmr(month, gross, minimum, reg, ot, typ=SalaryType.HOURLY, hourly=None):
    applied = gross < minimum
    eff = minimum if applied else gross
    return PeriodMonthRecord(
        effective_period_id="ep1", month=month, salary_input_type=typ,
        salary_gross_amount=gross, minimum_applied=applied,
        minimum_gap=(minimum - gross) if applied else Decimal("0"), effective_amount=eff,
        salary_hourly=hourly if hourly is not None else eff,
        total_regular_hours=reg, total_ot_hours=ot,
    )


def test_gap_on_all_hours_including_ot():
    """30 ₪/h vs 35 minimum, 180 regular + 10 OT → 5 × 190."""
    r = compute_salary_completion([_pmr((2024, 1), Decimal("30"), Decimal("35"), Decimal("180"), Decimal("10"))])
    assert r.entitled
    assert r.grand_total == Decimal("950")
    assert r.monthly_breakdown[0].hourly_gap == Decimal("5")


def test_monthly_input_gap_converted_to_hourly():
    """Monthly 5,460 vs 6,370 minimum: hourly gap = 910 / 182 = 5."""
    eff = Decimal("6370")
    p = _pmr((2024, 1), Decimal("5460"), eff, Decimal("182"), Decimal("0"),
             typ=SalaryType.MONTHLY, hourly=eff / Decimal("182"))
    r = compute_salary_completion([p])
    assert r.grand_total == Decimal("910")


def test_no_gap_and_toggle():
    above = _pmr((2024, 1), Decimal("40"), Decimal("35"), Decimal("100"), Decimal("0"))
    assert compute_salary_completion([above]).entitled is False
    below = _pmr((2024, 1), Decimal("30"), Decimal("35"), Decimal("100"), Decimal("0"))
    assert compute_salary_completion([below], right_enabled=False).grand_total == Decimal("0")
