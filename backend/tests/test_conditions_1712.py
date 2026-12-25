"""Conditions decided by the user 16-17.12.2026 (audit of the calc skills against the laws,
the orders and Nevo): vacation by the Annual Leave Law, holidays on a non-work day,
agriculture/gardening recreation, and dismissal after 11 months."""

from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest

from app.pipeline import run_full_pipeline
from app.ssot import ClaimDocumentInput
from tests.qa_cases import _period_case
from tests.test_claim_consistency import _calc
from tests.test_golden_rules import amounts, near, run

THREE_DAYS = [0, 1, 2]  # Sun–Tue


def test_vacation_full_year_under_200_days_is_proportional():
    # 2024 whole year, Sun–Tue: 158 work days < 200 → 12 × 158/200 = 9.48 → 9 whole days
    s = run(date(2023, 1, 1), date(2024, 12, 31), days=THREE_DAYS, filing=date(2025, 6, 1))
    y = next(y for y in s.rights_results.vacation.years if y.year == 2024)
    assert y.partial_fraction == D(158) / D(200) and y.entitled_days == 9


def _y2024(**kw):
    s = run(date(2023, 1, 1), kw.pop("end", date(2024, 12, 31)), filing=date(2025, 6, 1), **kw)
    return next(y for y in s.rights_results.vacation.years if y.year == 2024)


def test_vacation_thresholds_by_the_work_week():
    """A five-day week takes a sixth off 200 / 240 (user, 22.12.2026); six days and a shorter
    week keep them; nothing is rounded."""
    end = date(2024, 6, 30)
    six, five, four = [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4], [0, 1, 2, 3]
    assert [_y2024(days=x, end=end).full_year_threshold for x in (six, five, four)] == [240, 200, 240]
    assert _y2024(days=six).full_year_threshold == 200
    assert _y2024(days=four).full_year_threshold == 200
    assert _y2024(days=five).full_year_threshold == D(200) * 5 / 6


def test_vacation_threshold_of_a_mixed_year_is_weighted_by_weeks():
    from app.modules.vacation import _full_year_threshold
    assert _full_year_threshold(True, D("0.5")) == D(200) * D("5.5") / 6
    assert _full_year_threshold(False, D(0)) == 240


def test_vacation_full_year_200_days_or_more_is_full():
    s = run(date(2023, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1))
    y = next(y for y in s.rights_results.vacation.years if y.year == 2024)
    assert y.partial_fraction is None and y.entitled_days == 12


def test_vacation_redeemed_at_the_wage_on_termination():
    # monthly 10,000 in 2023, 12,000 in 2024: every year's days at 2024's daily salary
    sal = [(date(2023, 1, 1), date(2023, 12, 31), 10000, "monthly"),
           (date(2024, 1, 1), date(2024, 12, 31), 12000, "monthly")]
    s = run(date(2023, 1, 1), date(2024, 12, 31), salaries=sal, filing=date(2025, 6, 1))
    vals = {y.year: y.avg_daily_salary for y in s.rights_results.vacation.years}
    assert vals[2023] == vals[2024] and vals[2024] > 0
    last = [p for p in s.period_month_records if p.month == (2024, 12)][0]
    assert near(vals[2024], last.salary_daily)


def test_holiday_on_a_fixed_day_off_not_paid():
    # Sun–Tue worker, 2024: of the 7 Sun–Thu holidays only those on Sun–Tue are paid
    s = run(date(2024, 1, 1), date(2024, 12, 31), days=THREE_DAYS, filing=date(2025, 6, 1))
    hs = [h for y in s.rights_results.holidays.per_year for h in y.holidays]
    paid = [h for h in hs if h.entitled]
    assert paid and all(h.gregorian_date.weekday() in (6, 0, 1) for h in paid)
    assert any(h.exclude_reason == "חג שחל ביום שאינו יום עבודה לפי הדפוס" for h in hs)


def test_agriculture_holiday_on_a_day_off_still_paid():
    s = run(date(2024, 1, 1), date(2024, 12, 31), days=THREE_DAYS, filing=date(2025, 6, 1),
            industry="agriculture")
    hs = [h for y in s.rights_results.holidays.per_year for h in y.holidays]
    assert not any(h.exclude_reason == "חג שחל ביום שאינו יום עבודה לפי הדפוס" for h in hs)


def test_agriculture_recreation_temporary_months_then_no_waiting_year():
    # 10 months: months 1–6 at 3% of the wage, months 7–10 = 4/12 of year 1's days
    s = run(date(2024, 1, 1), date(2024, 10, 31), amount=10000, stype="monthly",
            filing=date(2025, 6, 1), industry="agriculture")
    rc = s.rights_results.recreation
    assert rc.entitled and len(rc.temp_pay_months) == 6
    assert near(rc.temp_pay_total, D(10000) * D("0.03") * 6)
    y1 = rc.years[0]
    assert y1.year_start == date(2024, 7, 1) and y1.partial_fraction == D(4) / D(12)


def test_agriculture_recreation_four_months_only_temporary_pay():
    s = run(date(2024, 1, 1), date(2024, 4, 30), amount=10000, stype="monthly",
            filing=date(2025, 6, 1), industry="agriculture")
    rc = s.rights_results.recreation
    assert rc.entitled and not rc.years and near(rc.grand_total_value, 1200)


@pytest.mark.parametrize("spans, temp, years", [
    # a break of three months is not counted: Jan, Feb and Jun-Sep are the six months, October on is permanent
    ([("2023-01-01", "2023-02-28"), ("2023-06-01", "2023-12-31")], [1, 2, 6, 7, 8, 9], [(date(2023, 10, 1), 3)]),
    # a break inside the permanent part changes nothing
    ([("2023-01-01", "2023-08-31"), ("2023-11-01", "2023-12-31")], [1, 2, 3, 4, 5, 6], [(date(2023, 7, 1), 4)]),
    # after more than six months the worker is temporary again, also when the first employment gave no days
    ([("2022-01-01", "2022-04-30"), ("2023-01-01", "2023-08-31")], [1, 2, 3, 4, 1, 2, 3, 4, 5, 6], [(date(2023, 7, 1), 2)]),
])
def test_agriculture_temporary_months_follow_the_definition_of_a_break(spans, temp, years):
    """User, 25.12.2026: seniority/SKILL.md, Break Between Employment Periods. No worked month is left out."""
    case = _period_case(spans[0][0], spans[-1][1], industry="agriculture", wage=9100, wage_type="monthly", birth_year=1985, name="agri break")
    case["employment_periods"] = [{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]
    rc = _calc(case)["rights_results"]["recreation"]
    assert [m["month"][1] for m in rc["temp_pay_months"]] == temp
    assert all(near(D(str(m["amount"])), 273) for m in rc["temp_pay_months"])
    assert [(date.fromisoformat(y["year_start"]), round(float(y["partial_fraction"]) * 12)) for y in rc["years"]] == years


NEAR = dict(start=date(2024, 1, 1), end=date(2024, 11, 30), amount=10000, stype="monthly",
            filing=date(2025, 6, 1))


def test_fired_after_eleven_months_recreation_by_default():
    s = run(**NEAR, term="fired")
    rc = s.rights_results.recreation
    assert rc.entitled and rc.near_year_presumption
    # a whole first year, not 11/12 (user, 25.12.2026)
    y = rc.years[0]
    assert not y.is_partial and y.partial_fraction is None and rc.grand_total_days == 5 * y.avg_scope
    assert y.year_end == date(2024, 11, 30) and near(rc.grand_total_value, 5 * 418)


def test_fired_after_eleven_months_with_notice_in_kind_is_partial():
    s = run_full_pipeline(replace(run(**NEAR, term="fired").input, claim_document=ClaimDocumentInput(no_prior_notice=False))).ssot
    assert s.rights_results.recreation.years[0].partial_fraction == D(11) / D(12)


@pytest.mark.parametrize("industry", ["cleaning", "agriculture"])
def test_no_waiting_period_keeps_the_partial_year(industry):
    assert run(**NEAR, term="fired", industry=industry).rights_results.recreation.years[0].is_partial


def test_a_later_partial_year_is_not_completed():
    s = run(**{**NEAR, "end": date(2025, 11, 30), "filing": date(2026, 6, 1)}, term="fired")
    years = s.rights_results.recreation.years
    assert [y.is_partial for y in years] == [False, True] and years[1].partial_fraction == D(11) / D(12)


def test_near_year_recreation_toggle_off():
    s = run(**NEAR, term="fired", rsi={"near_year_dismissal": {"recreation": False}})
    assert not s.rights_results.recreation.entitled


def test_resigned_after_eleven_months_no_recreation():
    assert not run(**NEAR, term="resigned").rights_results.recreation.entitled


@pytest.mark.parametrize("spans, threshold", [
    ([("2022-06-01", "2023-04-30"), ("2023-08-01", "2024-06-30")], 200),  # three months: unpaid leave
    ([("2022-06-01", "2022-11-30"), ("2023-03-01", "2024-06-30")], 200),  # also over 1 January
    ([("2022-06-01", "2023-03-31"), ("2023-11-01", "2024-06-30")], 240),  # seven months ended the relationship
    ([("2022-06-01", "2022-11-30"), ("2023-07-01", "2024-06-30")], 240),
])
def test_vacation_threshold_of_a_year_with_a_break(spans, threshold):
    """Annual Leave Law §3(ב)-(ג): did the relationship exist all year (25.12.2026)."""
    case = _period_case(spans[0][0], spans[-1][1], birth_year=1985)
    case["employment_periods"] = [{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]
    case["work_patterns"][0]["work_days"] = [0, 1, 2, 3, 4, 5]
    year = next(y for y in _calc(case)["rights_results"]["vacation"]["years"] if y["year"] == 2023)
    assert float(year["full_year_threshold"]) == threshold


def test_two_percent_of_a_temporary_worker_carries_wage_delay():
    """A payment for holidays is wage (Wage Protection Law §1), also as a share of the wage."""
    case = _period_case("2025-03-01", "2025-07-31", industry="agriculture", birth_year=1985, filing_date="2026-01-15")
    ssot = _calc(case)
    assert not any(h["entitled"] for y in ssot["rights_results"]["holidays"]["per_year"] for h in y["holidays"])
    assert ssot["limitation_results"]["wage_delay"]["per_right"].get("holidays") == "wage"
