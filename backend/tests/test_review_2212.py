"""Bugs found by the independent review of 22.12.2026, each with its neighbours."""

from datetime import date, datetime, timedelta
from decimal import Decimal as D
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.overtime.stage2_assignment import calculate_hours_in_day
from app.ssot import EmploymentPeriod, Shift, ShiftSegment
from app.utils.employment_breaks import is_near_year
from app.utils.whole_days import whole_days
from tests.qa_cases import REGRESSION_CASES
from tests.test_golden_rules import near

client = TestClient(app)
CASES = {c["case_metadata"]["case_name"]: c for c in REGRESSION_CASES}


def _ssot(case: dict) -> dict:
    r = client.post("/calculate", json=case)
    assert r.status_code == 200, r.text[:300]
    return r.json()["ssot"]


def _full(ssot: dict, right: str) -> float:
    return next((float(x["full_amount"]) for x in ssot["claim_summary"]["per_right"] if x["right_id"] == right), 0.0)


# ---- whole days: a count that is exactly whole must not lose a day in the digits ----

def test_vacation_exact_whole_day():
    s = _ssot(CASES["vacation, exactly 9 days: break from 2024-02-04, week of 5"])
    year = next(y for y in s["rights_results"]["vacation"]["years"] if y["year"] == 2024)
    assert year["work_days"] == 125  # 12 × 125 ÷ 166.67 = 9 exactly
    assert (year["entitled_days"], year["year_value"]) == (9, 3780)
    assert near(D(str(_full(s, "vacation"))), 13860)


def test_whole_days_equals_exact_fractions():
    """Vacation: every base and count of work days against each threshold; a month cut by limitation:
    every count of days against each window. Compared with exact fractions."""
    for base in range(10, 29):
        for threshold in (Fraction(1000, 6), Fraction(200), Fraction(240)):
            t = D(threshold.numerator) / D(threshold.denominator)
            for days in range(1, int(threshold)):
                assert whole_days(D(base) * (D(days) / t)) == base * days // threshold, (base, days, t)
    for days in range(1, 32):
        for month in (28, 29, 30, 31):
            for inside in range(1, month):
                assert whole_days(D(days) * (D(inside) / D(month))) == days * inside // month


# ---- fired near a year ----

def _p(*spans: tuple[str, str]) -> list[EmploymentPeriod]:
    return [EmploymentPeriod(id=a, start=date.fromisoformat(a), end=date.fromisoformat(b)) for a, b in spans]


@pytest.mark.parametrize("days, near_year", [(329, False), (330, True), (359, True), (360, True),
                                             (365, True), (366, False)])
def test_near_year_edges(days, near_year):
    end = date(2023, 3, 1) + timedelta(days=days - 1)  # a whole year here = 366 days
    assert is_near_year(_p(("2023-03-01", end.isoformat()))) is near_year


def test_near_year_is_the_last_continuous_employment():
    assert is_near_year(_p(("2021-01-01", "2022-12-31"), ("2023-09-01", "2024-08-10")))
    assert not is_near_year(_p(("2022-01-01", "2022-05-31"), ("2023-02-01", "2023-08-15")))
    assert is_near_year(_p(("2023-01-01", "2023-06-30"), ("2023-08-01", "2024-01-10")))  # a break counts for nothing


def test_recreation_does_not_vanish_just_before_a_year():
    paid = [_full(_ssot(CASES[f"fired near a year: {end}"]), "recreation")
            for end in ("2024-01-24", "2024-01-25", "2024-02-22", "2024-02-24", "2024-02-28", "2024-02-29")]
    assert paid[0] < paid[1] and paid[1:] == sorted(paid[1:]) and min(paid[1:]) > 1500


# ---- monthly lodging that ends in the middle of a week ----

def test_monthly_lodging_ending_mid_week_keeps_the_commute_days():
    s = _ssot(CASES["monthly lodging 2024-01-01 to 2024-01-30"])
    days = {tuple(m["month"]): m["travel_days"] for m in s["rights_results"]["travel"]["monthly_breakdown"]}
    worked = {tuple(m["month"]): m["total_work_days"] for m in s["month_aggregates"]}
    for month in ((2024, 2), (2024, 3), (2024, 4)):
        assert days[month] == worked[month]


# ---- a right that is not claimed is still in the pension base (cleaning §9(b)) ----

def test_cleaning_pension_does_not_depend_on_what_is_claimed():
    pension = {off: _full(_ssot(CASES[f"cleaning, {off} not claimed"]), "pension")
               for off in ("travel", "seniority_bonus", "recreation", "overtime")}
    assert len(set(pension.values())) == 1, pension
    s = _ssot(CASES["cleaning, travel not claimed"])
    assert _full(s, "travel") == 0 and not s["rights_results"]["travel"]["monthly_breakdown"]


# ---- the day of a shift is where most of its NET hours are ----

def test_hours_in_day_without_breaks():
    d = datetime(2024, 1, 1, 20)
    shift = Shift(id="s", date=d.date(), start=d, end=d + timedelta(hours=9),
                  breaks=[ShiftSegment(start=datetime(2024, 1, 2, 1), end=datetime(2024, 1, 2, 3))])
    assert calculate_hours_in_day(shift, date(2024, 1, 1)) == 4
    assert calculate_hours_in_day(shift, date(2024, 1, 2)) == 3
