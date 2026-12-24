"""The decisions of 24.12.2026 on the conflicts checked in Nevo
(docs/legal-review/reports/2026-12-24-nevo-conflicts.md): the figures, by hand."""

import copy
from datetime import date
from decimal import Decimal as D
from functools import lru_cache

import pytest

from app.export.claim_docx import build_claim_docx_checked
from tests.qa_cases import REGRESSION_CASES
from tests.test_claim_consistency import _calc, _paras


@lru_cache(maxsize=None)
def ssot(name: str) -> dict:
    return _calc(next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"] == name))


@lru_cache(maxsize=None)
def claim(name: str) -> str:
    return "\n".join(_paras(build_claim_docx_checked(ssot(name))[0]))


def rights(name: str, key: str) -> dict:
    return ssot(name)["rights_results"][key]


def test_a_short_employment_after_a_long_break_keeps_the_order_contributions():
    sv = rights("two employments, short second", "severance")
    short = sv["short_period_contributions"]
    # the waiting period is counted once, from the first day at the employer: all eight months, at 6%
    paid = {tuple(m["month"]): D(m["amount"]) for m in short["base_monthly_detail"]}
    assert sorted(paid) == [(2023, m) for m in range(3, 11)]
    assert sum(paid.values()) == sum(D(m["salary_used"]) * D(m["job_scope"]) * D("0.06") for m in short["base_monthly_detail"])
    assert float(sv["claim_before_deductions"]) == pytest.approx(sv["full_severance"]["grand_total"] + short["grand_total"])


@pytest.mark.parametrize("name", ["a short break", "short second, resigned"])
def test_no_separate_contributions_when_the_employments_are_counted_together(name):
    assert rights(f"two employments, {name}", "severance")["short_period_contributions"] is None


def test_the_notice_counts_the_last_employment_only():
    # eight months: 6 days + 2 × 2.5 = 11 days, not a month's wage as for the 38 months in all
    items = ssot("two employments, short second")["presentation"]["claim_items"]
    whole = ssot("two employments, a short break")["presentation"]["claim_items"]
    assert D(items["notice_days"]) == 11
    assert D(items["amounts"]["prior_notice"]) < D(whole["amounts"]["prior_notice"])


def test_contributions_only_carry_no_wage_delay():
    assert "הלנת פיצויי" not in claim("two employments, short second, resigned")


@pytest.mark.parametrize("industry", ["metal", "garages", "agriculture", "gardening"])
def test_first_months_follow_the_general_order_rate(industry):
    rate = {}
    for m in rights(f"first months in 2016, {industry}", "pension")["months"]:
        base = D(m["salary_monthly"]) * D(m["job_scope"])
        if base and D(m["base_value"]):
            rate[tuple(m["month"])] = round(D(m["base_value"]) / base, 6)
    assert rate[(2016, 6)] == D("0.06")
    assert rate[(2016, 7)] == rate[(2016, 9)] == D("0.0625")
    assert rate[(2017, 1)] == D("0.065")


@pytest.mark.parametrize("rest,weekday", [("saturday", 5), ("friday", 4), ("sunday", 6)])
def test_a_seven_day_worker_is_paid_for_a_holiday_on_the_own_rest_day(rest, weekday):
    days = [h for y in rights(f"seven days, rest day {rest}", "holidays")["per_year"] for h in y["holidays"]]
    on_rest = [h for h in days if date.fromisoformat(h["gregorian_date"]).weekday() == weekday
               and h["employed_on_date"] and not h["before_seniority"]]
    assert on_rest and not any(h["excluded"] for h in on_rest)


def test_a_six_day_worker_is_not_paid_for_a_holiday_on_the_rest_day():
    days = [h for y in rights("six days, rest day friday", "holidays")["per_year"] for h in y["holidays"]]
    assert all(h["excluded"] for h in days if date.fromisoformat(h["gregorian_date"]).weekday() == 4)


def test_a_part_of_a_lodging_month_counts_the_trips_made():
    months = {tuple(m["month"]): m["travel_days"] for m in
              rights("lodging in a part of a month, two weeks", "travel")["monthly_breakdown"]}
    march = {x["assigned_day"] for x in ssot("lodging in a part of a month, two weeks")["shifts"]
             if x["assigned_day"].startswith("2022-03")}
    inside = [d for d in march if "2022-03-06" <= d <= "2022-03-19"]
    # two departures and two returns in the two weeks, and every other work day from home
    assert months[(2022, 3)] == 4 + len(march) - len(inside)


def test_a_wholly_barred_employment_has_no_zero_months_sentence():
    assert "כ-0 חודשים" not in claim("wholly time-barred")


def test_the_monthly_worker_claims_the_deduction_back():
    assert "להשבת הניכוי בגין ימי החג" in claim("monthly wage cut for absences")


def test_the_break_and_the_wage_type_both_decide_the_notice():
    # hourly (section 4): eight months since the break = 8 days, not the 21 days and more of all the work
    case = copy.deepcopy(next(c for c in REGRESSION_CASES
                              if c["case_metadata"]["case_name"] == "two employments, short second"))
    case["salary_tiers"] = [{**t, "type": "hourly", "amount": "45", "net_or_gross": "gross"} for t in case["salary_tiers"]]
    items = _calc(case)["presentation"]["claim_items"]
    assert items["notice_monthly_paid"] is False and D(items["notice_days"]) == 8
