"""Layer 8: the components the calculation does not compute, and the minimum-wage table
(presentation/SKILL.md, step 8)."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.presentation_claim_items import claim_items, payslip_months
from app.modules.presentation_minwage import minimum_wage_rows
from app.modules.salary_conversion import get_minimum_wage
from app.ssot import EmploymentPeriod, PeriodMonthRecord, RightsResults, SSOTInput, TotalEmployment


def _items(months="5.4", salary="6000", reason="fired", end=date(2024, 5, 31), **cd):
    inp = SSOTInput()
    inp.termination_reason = reason
    inp.employment_periods = [EmploymentPeriod(id="p", start=date(2024, 1, 1), end=end)]
    for k, v in cd.items():
        setattr(inp.claim_document, k, v)
    te = TotalEmployment()
    te.worked_duration.months_decimal = D(months)
    pmr = PeriodMonthRecord(month=(2024, 5))
    pmr.salary_monthly = D(salary)
    return claim_items(inp, te, RightsResults(), [pmr])


def test_short_employment_notice_by_the_law_days():
    ci = _items()
    assert ci.notice_days == 5
    assert ci.notice_daily == D(6000) / 182 * D("8.4")
    assert ci.amounts["prior_notice"] == 5 * ci.notice_daily
    assert ci.amounts["unlawful_dismissal"] == 5000


def test_a_year_or_more_is_a_month():
    ci = _items(months="12")
    assert ci.notice_days is None and ci.amounts["prior_notice"] == 6000


def test_a_typed_notice_stays():
    ci = _items(manual_items={"prior_notice": D(1234)})
    assert ci.amounts["prior_notice"] == 1234 and ci.notice_days is None and "prior_notice" in ci.typed


@pytest.mark.parametrize("reason", ["resigned", "resigned_as_fired", "other_stop"])
def test_only_a_dismissal_carries_them(reason):
    ci = _items(reason=reason, manual_items={"prior_notice": D(1), "unlawful_dismissal": D(1)})
    assert "prior_notice" not in ci.amounts and "unlawful_dismissal" not in ci.amounts


def test_facts_decide_section_26_and_the_notice_law():
    assert not {"section_26", "notice_law"} & set(_items(manual_items={"section_26": D(9), "notice_law": D(9)}).amounts)
    on = _items(payslips="none", no_employment_notice=True)
    assert on.amounts["section_26"] == 5000 and on.amounts["notice_law"] == 15000 and on.notice_law_full
    over = _items(payslips="fictitious", contract_hebrew_only=True,
                  manual_items={"section_26": D(99999999), "notice_law": D(99999)})
    assert over.amounts["section_26"] == 5000 * payslip_months([EmploymentPeriod(
        id="p", start=date(2024, 1, 1), end=date(2024, 5, 31))]) == 25000
    assert over.amounts["notice_law"] == 15000
    assert not _items(no_employment_notice=True, manual_items={"notice_law": D(7500)}).notice_law_full


def _pmr(y, m, applied=True, **kw):
    r = PeriodMonthRecord(month=(y, m))
    r.minimum_applied, r.minimum_wage_type = applied, "hourly"
    for k, v in kw.items():
        setattr(r, k, v)
    return r


def test_minimum_rows_join_months_and_break_on_a_gap():
    rows = minimum_wage_rows([_pmr(2024, 5), _pmr(2024, 6), _pmr(2024, 6), _pmr(2024, 7, applied=False),
                              _pmr(2024, 8), _pmr(2019, 1)], date(2020, 3, 5))
    assert [(r.first, r.last, r.months) for r in rows] == [((2024, 5), (2024, 6), 2), ((2024, 8), (2024, 8), 1)]
    assert rows[0].value == get_minimum_wage(date(2024, 5, 1), "hourly") and rows[0].source == "national"


def test_minimum_rows_by_source():
    rows = minimum_wage_rows([
        _pmr(2024, 5, minimum_source="tariff", tariff_monthly=D(7280), tariff_grade=3),
        _pmr(2024, 6, minimum_source="youth", minimum_youth_factor=D("0.75")),
        _pmr(2024, 7, minimum_source="cleaning", industry_min_monthly=D(6000), industry_min_hourly=D(33))], None)
    assert [(r.source, r.grade) for r in rows] == [("tariff", 3), ("youth", None), ("cleaning", None)]
    assert rows[0].value == 40 and rows[2].value == 33
    assert rows[1].value == get_minimum_wage(date(2024, 6, 1), "monthly") * D("0.75") / 173


def test_youth_table_names_the_minimum_wage_law():
    from tests.qa_cases import REGRESSION_CASES
    from tests.test_claim_export import _export, _paragraphs, client
    case = next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"] == "youth below the minimum, hourly")
    ssot = client.post("/calculate", json=case).json()["ssot"]
    assert {r["source"] for r in ssot["presentation"]["minimum_wages"]} >= {"youth"}
    text = "\n".join(_paragraphs(_export(ssot)))
    assert "youth" not in text and "שכר תעריפי" not in text
