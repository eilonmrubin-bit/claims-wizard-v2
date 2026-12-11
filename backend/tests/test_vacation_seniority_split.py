"""Vacation: a calendar year is split where the seniority rises (user decision 11.12.2026).

vacation/SKILL.md §Seniority Change Within a Year. Started 01.09.2016 (general, 5-day week):
at 01.01.2022 the worker has 64 months → seniority 6 (14 days); after August 2022 he has 72
months → seniority 7 (15 days) from 01.09.2022. The year 2022 takes 14 days for Jan–Aug and 15
for Sep–Dec, weighted by the work days of each part.
"""
from fastapi.testclient import TestClient

from app.main import app
from app.modules.vacation import _seniority_starts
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


def test_year_split_at_seniority_rise():
    y = next(y for y in _vacation()["years"] if y["year"] == 2022)
    parts = y["seniority_parts"]
    assert [(p["part_start"], p["part_end"], p["seniority_years"]) for p in parts] == [
        ("2022-01-01", "2022-08-31", 6), ("2022-09-01", "2022-12-31", 7)]
    assert [p["weighted_base_days"] for p in parts] == [14, 15]
    wd = [p["work_days"] for p in parts]
    expected = (14 * wd[0] + 15 * wd[1]) / sum(wd)
    assert abs(y["weighted_base_days"] - expected) < 1e-9
    assert abs(sum(p["entitled_days"] for p in parts) - y["entitled_days"]) < 1e-9


def test_no_split_when_started_on_january_first():
    years = _vacation(start="2016-01-01")["years"]
    assert all(not y["seniority_parts"] for y in years)


def test_starts_only_where_seniority_changes():
    months = [(2022, m) for m in range(1, 13)]
    # 64 months before the year: rises after the 8th month
    assert _seniority_starts(date(2022, 1, 1), date(2022, 12, 31), months, 64, 64, None, False) == [
        (date(2022, 1, 1), 6, 6), (date(2022, 9, 1), 7, 7)]
    # industry seniority (prior months) rises in another month than employer seniority
    starts = _seniority_starts(date(2022, 1, 1), date(2022, 12, 31), months, 66, 64, None, True)
    assert [s[0] for s in starts] == [date(2022, 1, 1), date(2022, 7, 1), date(2022, 9, 1)]
