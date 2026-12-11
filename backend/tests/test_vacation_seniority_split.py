"""Vacation: seniority is counted in calendar years, never split inside a year
(law §1 + §3(a); Nevo; user decision 11.12.2026, vacation/SKILL.md §Seniority by Calendar Years).

Started 01.09.2016 (general, 5-day week): 2016 is the first year, so 2022 is the seventh year
for all of it (15 days), even though 72 months are completed only at the end of August 2022.
"""
from fastapi.testclient import TestClient

from app.main import app
from app.modules.vacation import _calendar_year_index, _seniority_starts
from datetime import date
from tests.test_api import create_valid_input

client = TestClient(app)


def _vacation(start="2016-09-01", end="2023-12-31"):
    data = create_valid_input()
    for k in ("employment_periods", "work_patterns", "salary_tiers"):
        data[k][0]["start"], data[k][0]["end"] = start, end
    data["filing_date"] = "2024-01-15"
    r = client.post("/calculate", json=data)
    assert r.status_code == 200
    return r.json()["ssot"]["rights_results"]["vacation"]


def test_whole_year_by_calendar_year_count():
    years = {y["year"]: y for y in _vacation()["years"]}
    assert years[2016]["seniority_years"] == 1
    assert years[2022]["seniority_years"] == 7
    assert not years[2022]["seniority_parts"]
    assert years[2022]["weighted_base_days"] == 15
    assert all(not y["seniority_parts"] for y in years.values())


def test_started_on_january_first_same_count():
    years = {y["year"]: y for y in _vacation(start="2016-01-01")["years"]}
    assert years[2016]["seniority_years"] == 1 and years[2022]["seniority_years"] == 7


def test_calendar_year_index():
    # Nevo example: started 1.6.2020 → 55 months before 2025 → sixth year
    assert _calendar_year_index(55) == 6
    assert _calendar_year_index(0) == 1
    assert _calendar_year_index(1) == 2
    assert _calendar_year_index(60) == 6


def test_starts_only_at_reset():
    months = [(2022, m) for m in range(1, 13)]
    assert _seniority_starts(date(2022, 1, 1), date(2022, 12, 31), months, 64, 64, None, False) == [
        (date(2022, 1, 1), 7, 7)]
    starts = _seniority_starts(date(2022, 1, 1), date(2022, 12, 31), months, 66, 64, date(2022, 7, 1), False)
    assert starts == [(date(2022, 1, 1), 7, 7), (date(2022, 7, 1), 1, 1)]
