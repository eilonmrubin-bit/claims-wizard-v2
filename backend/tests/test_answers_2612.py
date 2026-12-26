"""The user's decisions of 26.12.2026 on the open questions of the Shabbat check (salary-conversion,
job-scope and holidays SKILLs). The cases themselves stay in REGRESSION_CASES."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.qa_cases import REGRESSION_CASES

CASES = {c["case_metadata"]["case_name"]: c for c in REGRESSION_CASES}


def calc(name: str) -> dict:
    r = TestClient(app).post("/calculate", json=CASES[name])
    assert r.status_code == 200, r.text
    return r.json()["ssot"]


def years(ssot: dict) -> dict:
    return {y["year"]: y for y in ssot["rights_results"]["holidays"]["per_year"]}


@pytest.mark.parametrize("name, hours", [
    ("5 and 6 days in turn, 2 weeks, general, daily", 8),
    ("5 and 6 days in turn, 2 weeks, construction, per_shift", 8),
    ("5 and 6 days in turn, 3 weeks, cleaning, daily", 8.4),  # two weeks of five and one of six
])
def test_one_length_of_day_in_every_wage_period(name, hours):
    ssot = calc(name)
    ratios = {round(float(p["salary_input_amount"]) / float(p["salary_hourly"]), 6)
              for p in ssot["period_month_records"] if float(p["salary_input_amount"]) == float(p["salary_gross_amount"])
              and not float(p.get("minimum_gap") or 0)}
    assert len({p["effective_period_id"] for p in ssot["period_month_records"]}) == 3
    assert ratios == {hours}


@pytest.mark.parametrize("name, weekly", [
    ("a week on and a week off, daily, 2 weeks", 22.5),
    ("a week on and a week off, monthly, 2 weeks", 22.5),
    ("a week on and a week off, daily, 3 weeks", 30),
])
def test_job_scope_by_the_whole_cycle(name, weekly):
    months = calc(name)["month_aggregates"]
    assert {round(float(m["pattern_weekly_hours"]), 9) for m in months} == {weekly}
    march = next(m for m in months if tuple(m["month"]) == (2024, 3))
    assert float(march["job_scope"]) == pytest.approx(weekly / 42)


@pytest.mark.parametrize("label, worked", [("not worked", False), ("all worked", True), ("Independence Day worked", True)])
def test_independence_day_on_the_first_of_may_is_one_holiday(label, worked):
    ssot = calc(f"1 May and Independence Day, {label}")
    by_year = years(ssot)
    paid = [h["name"] for h in by_year[2025]["holidays"] if h["entitled"] and h["gregorian_date"] == "2025-05-01"]
    assert paid == ["יום העצמאות"]
    may = next(h for h in by_year[2025]["holidays"] if h["name"] == "1 במאי")
    assert may["exclude_reason"] == "חל באותו יום עם יום העצמאות, ומשולם יום חג אחד"
    assert next(h for h in by_year[2024]["holidays"] if h["name"] == "1 במאי")["entitled"]
    assert any(s["assigned_day"] == "2025-05-01" for s in ssot["shifts"]) is worked


@pytest.mark.parametrize("name, given", [
    ("metal", False), ("wood_large", False), ("metal, holidays claimed", False),
    ("metal, large", True), ("garages", True), ("construction", True),
])
def test_day_of_choice_on_a_monthly_wage(name, given):
    ssot = calc(f"day of choice, monthly wage, {name}")
    assert {y["election_day_entitled"] for y in years(ssot).values()} == {given}


@pytest.mark.parametrize("industry", ["metal", "wood_large"])
def test_day_of_choice_only_in_the_years_of_a_daily_wage(industry):
    ssot = calc(f"day of choice, daily then monthly then daily, {industry}")
    by_year = years(ssot)
    entitled = {y for y, r in by_year.items() if r["election_day_entitled"]}
    assert entitled == {2016, 2017, 2018, 2019, 2022, 2023, 2024}
    # its value is a daily wage, never the monthly wage's day
    assert {round(float(by_year[y]["election_day_value"]), 2) for y in entitled} == {450.0}


@pytest.mark.parametrize("industry", ["metal", "wood_large"])
def test_day_of_choice_when_the_daily_wage_ended_before_the_claim_period(industry):
    """The year of the boundary has a day of choice, but the part inside the claim period is monthly."""
    ssot = calc(f"day of choice, daily then monthly then daily, {industry}")
    y = years(ssot)[2019]
    assert y["election_day_entitled"] and y["election_day_claimed"] is False
    right = ssot["presentation"]["rights"]["holidays"]
    assert float(right["facts"].get("election_share:2019", 0)) == 0
