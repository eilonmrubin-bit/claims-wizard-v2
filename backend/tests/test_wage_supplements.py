"""The order's seniority bonus and family allowance in the regular wage of overtime, severance and
pension (seniority-bonus/SKILL.md §In the base of other rights, user decision 25.12.2026)."""

import io
from decimal import Decimal as D

import openpyxl
import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.export.excel_appendix import build_appendix
from app.modules.seniority_bonus import compute_seniority_bonus
from app.ssot import PeriodMonthRecord
from app.utils.regular_wage import regular_hourly, regular_monthly
from tests.qa_cases import _supplements_case
from tests.test_claim_consistency import _calc, _paras
from tests.test_seniority_bonus import CLEANING, _inputs


def _docs(ssot: dict) -> tuple[str, str]:
    data, problems = build_claim_docx_checked(ssot)
    excel, more = build_appendix(ssot)
    assert problems == [] and more == []
    cells = [str(c.value) for ws in openpyxl.load_workbook(io.BytesIO(excel)) for row in ws.iter_rows()
             for c in row if c.value is not None]
    return "\n".join(_paras(data)), "\n".join(cells)


def test_regular_wage():
    pmr = PeriodMonthRecord(effective_period_id="e", month=(2024, 1), salary_hourly=D("50"), salary_monthly=D("9100"),
                            salary_month_hours=D("182"), seniority_supplement=D("153"), family_supplement=D("29"))
    assert regular_monthly(pmr) == D("9282") and regular_hourly(pmr) == D("51")


@pytest.mark.parametrize("config,salary,months,value", [
    (CLEANING, "7280", 24, D("0.35") * 182),
    ({"unit": "percent", "per_year": True, "amount": 0.005, "max_years": 30}, "9100", 72, D("273")),
    ({"unit": "month_fixed", "per_year": True, "amount": 17.5, "max_years": 13, "by_job_scope": True}, "7000", 72, D("105")),
])
def test_full_month_value_ignores_the_job_scope(config, salary, months, value):
    result = compute_seniority_bonus("x", config, *_inputs([months], salary=D(salary), scope=D("0.5")))
    assert result.monthly_breakdown[0].full_month_value == value


def test_agriculture_wage_of_each_right():
    ssot = _calc(_supplements_case("agriculture", "monthly", 7000))
    rights = ssot["rights_results"]
    info = rights["severance"]["last_salary_info"]
    assert float(info["last_salary"]) == 7134  # 7,000 + 6 years × 17.50 + 29
    assert float(rights["pension"]["months"][-1]["salary_monthly"]) == 7134
    last = ssot["period_month_records"][-1]
    rate = [float(x["hourly_wage"]) for s in ssot["shifts"][-1:] for x in s["pricing_breakdown"]][0]
    assert rate == pytest.approx(float(last["salary_hourly"]) + 134 / 182)
    claim, excel = _docs(ssot)
    assert "7,134.00 ₪ (שכר של 7,000.00 ₪, תוספת ותק של 105.00 ₪ ותוספת משפחה של 29.00 ₪, למשרה מלאה)" in claim
    assert claim.count("מהשכר שלפיו יש לחשב את גמול השעות הנוספות") == 1
    assert "תוספת ותק 105.00 ₪ + תוספת משפחה 29.00 ₪" in excel


def test_the_wage_holds_the_bonus_also_when_it_is_not_claimed():
    on = _calc(_supplements_case("metal", "hourly", 50))
    off = _calc({**_supplements_case("metal", "hourly", 50), "right_toggles": {"seniority_bonus": {"enabled": False}}})
    for right in ("severance", "pension"):
        a, b = (next(x["full_amount"] for x in s["claim_summary"]["per_right"] if x["right_id"] == right) for s in (on, off))
        assert a == b


def test_cleaning_pension_counts_the_bonus_once():
    claim, excel = _docs(_calc(_supplements_case("cleaning", "hourly", 40)))
    assert "את ההפרשות לפנסיה." not in claim.split("מהשכר שלפיו יש לחשב")[1].split("\n")[0]
    assert "7.5% מתוספת הוותק" in excel


def test_general_industry_and_a_covering_garage_wage_have_none():
    for ssot in (_calc(_supplements_case("general", "monthly", 7000)), _calc(_supplements_case("garages", "hourly", 45))):
        claim, _ = _docs(ssot)
        assert "מהשכר שלפיו יש לחשב" not in claim and "₪, למשרה מלאה)" not in claim


def test_the_rule_is_cited_only_where_it_applies():
    """No order supplements in a general claim: פיסנקו is not in its sources (found 25.12.2026)."""
    from tests.test_limitation_payment_date import _case, _sheets
    assert "249/09" not in "\n".join(_sheets(_case("2023-12-20")).values())
    assert "249/09" in "\n".join(_sheets(_case("2023-12-20", "agriculture")).values())
