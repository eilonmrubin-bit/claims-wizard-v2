"""Bugs found on 25.12.2026 by an independent recalculation of random cases (vacation/SKILL.md
§Week Type, §Seniority Basis; seniority-bonus/SKILL.md §In the base of other rights)."""

import io
import zipfile
from datetime import date
from decimal import Decimal as D

import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.modules.vacation_weeks import _five_day_share, employed_patterns, week_types
from app.ssot import EmploymentPeriod, WorkPattern
from tests.qa_cases import REGRESSION_CASES
from tests.test_claim_consistency import _calc
from tests.test_claim_export import _text


def _named(name: str) -> dict:
    return next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"].endswith(name))


def _pattern(start: date, end: date, days: list[int]) -> WorkPattern:
    return WorkPattern(id="w", start=start, end=end, work_days=days)


def test_the_weeks_of_a_break_inside_a_pattern_are_not_counted():
    """2013: 1.1-1.3 and 30.5-31.12; the six-day pattern runs on to 10.4, over the break."""
    year = _calc(_named("a break inside a pattern, 5 and 6 work days, general"))["rights_results"]["vacation"]["years"][1]
    # whole weeks whose Sunday is in 2013: 7 of six days (6.1-17.2) and 31 of five (2.6-29.12)
    assert float(year["five_day_share"]) == pytest.approx(31 / 38)
    patterns = [_pattern(date(2013, 1, 1), date(2013, 12, 31), [0, 1, 2, 3, 4, 5])]
    periods = [EmploymentPeriod(id="a", start=date(2013, 1, 1), end=date(2013, 2, 28)),
               EmploymentPeriod(id="b", start=date(2013, 6, 2), end=date(2013, 12, 31))]
    cut = employed_patterns(patterns, periods)
    assert [(p.start, p.end) for p in cut] == [(p.start, p.end) for p in periods]
    sundays = [s for s, _ in week_types(date(2013, 1, 1), date(2013, 12, 31), cut)]
    assert not [s for s in sundays if date(2013, 3, 3) <= s < date(2013, 6, 2)]


def test_the_week_cut_by_the_start_is_a_week_of_the_year():
    patterns = [_pattern(date(2016, 2, 17), date(2016, 12, 31), [0, 1, 2, 3, 4, 5])]
    assert week_types(date(2016, 2, 17), date(2016, 12, 31), patterns)[0] == (date(2016, 2, 14), "six_day")
    january = [_pattern(date(2016, 1, 1), date(2016, 12, 31), [0, 1, 2, 3, 4, 5])]
    assert week_types(date(2016, 1, 1), date(2016, 12, 31), january)[0][0] == date(2016, 1, 3)  # 27.12 is of 2015


def test_a_week_belongs_to_the_year_of_its_sunday():
    patterns = [_pattern(date(2015, 3, 29), date(2015, 12, 26), [0, 1, 2, 3, 4, 5]),
                _pattern(date(2015, 12, 27), date(2016, 6, 30), [0, 1, 2, 3, 4])]
    assert _five_day_share(date(2015, 3, 29), date(2015, 12, 31), patterns) == D(1) / D(40)


@pytest.mark.parametrize("industry,second,third", [("general", 1, 2), ("gardening", 1, 2)])
def test_a_first_month_without_a_work_day_is_not_seniority(industry, second, third):
    """Employed from Saturday 31.8.2019: the months worked before 2020 are four, not five."""
    years = _calc(_named(f"the employment begins on a Saturday, the 31st, {industry}"))["rights_results"]["vacation"]["years"]
    assert [y["seniority_years"] for y in years[:2]] == [second, third]


def test_new_year_eve_start_does_not_add_a_seniority_year():
    case = _named("the employment begins on a Saturday, the 31st, general")
    case = {**case, "employment_periods": [{"id": "ep0", "start": "2022-12-31", "end": "2025-06-30"}],
            "work_patterns": [{**case["work_patterns"][0], "start": "2022-12-31"}],
            "salary_tiers": [{**case["salary_tiers"][0], "start": "2022-12-31"}]}
    years = _calc(case)["rights_results"]["vacation"]["years"]
    assert [(y["year"], y["seniority_years"]) for y in years] == [(2022, 1), (2023, 1), (2024, 2), (2025, 3)]


@pytest.mark.parametrize("name,supplement", [("cleaning, daily, fired", D("0.46") * 182), ("cleaning, monthly, fired", D("0.46") * 182),
                                             ("agriculture, daily, fired", D("17.5") * 7)])
def test_the_last_wage_keeps_the_supplement_when_the_last_month_has_no_work(name, supplement):
    ssot = _calc(_named(f"the employment ends on a Saturday, the 1st, {name}"))
    used = ssot["rights_results"]["severance"]["last_salary_info"]["pmrs_used"][0]
    assert used["month"] == [2020, 8] and float(used["seniority_supplement"]) == pytest.approx(float(supplement))
    rows = ssot["rights_results"]["seniority_bonus"]["monthly_breakdown"]
    assert [2020, 8] not in [r["month"] for r in rows if not float(r["claim_amount"])]  # nothing is claimed for it


def test_the_family_allowance_too():
    case = _named("the employment ends on a Saturday, the 1st, agriculture, daily, fired")
    case = {**case, "right_specific_inputs": {"family_allowance": {"spouse_status": "not_working"}}}
    used = _calc(case)["rights_results"]["severance"]["last_salary_info"]["pmrs_used"][0]
    assert float(used["family_supplement"]) == pytest.approx(1.16 * 182 / 8.4)


def test_monthly_worker_claims_the_election_day_only():
    """Construction, monthly wage: the holidays are inside the wage (in metal such a worker has no
    election day since 26.12.2026). The claim counted those that fell on the rest day ("18 ימי חג") and then listed seven election days."""
    s = _calc({
        "personal_details": {"first_name": "אחמד", "last_name": "דוגמא", "birth_year": 1985},
        "defendant_details": {"name": "חברת דוגמא בע\"מ", "id_number": "510000000"},
        "employment_periods": [{"id": "a", "start": "2022-01-01", "end": "2024-12-31"}],
        "work_patterns": [{"id": "p", "start": "2022-01-01", "end": "2024-12-31", "pattern_type": "weekly_simple",
                           "work_days": [0, 1, 2, 3, 4], "default_shifts": [{"start_time": "07:00", "end_time": "16:00"}],
                           "default_breaks": []}],
        "salary_tiers": [{"id": "t", "start": "2022-01-01", "end": "2024-12-31", "amount": "9000", "type": "monthly",
                          "net_or_gross": "gross"}],
        "rest_day": "saturday", "district": "tel_aviv", "industry": "construction", "filing_date": "2025-06-01",
        "claim_document": {"plaintiff_gender": "male"}})
    hd = s["rights_results"]["holidays"]
    dated = [h for y in hd["per_year"] for h in y["holidays"] if h["employed_on_date"]]
    assert all(h["in_monthly_wage"] for h in dated)
    data, problems = build_claim_docx_checked(s)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        text = _text(z.read("word/document.xml").decode("utf-8"))
    assert problems == []
    assert "ותביעתו ברכיב זה היא בגין יום הבחירה בלבד" in text
    assert "ל-3 ימי חג." in text and "זכאי הוא ל-3 ימי בחירה, ואלה הם" in text
    assert "אשר לא חלו" not in text and "חגים בהם לא עבד לפני" not in text


def test_a_year_from_29_february_counts_its_months_from_its_own_first_day():
    """Work from 29.2.2016 to 27.4.2018: the third year begins on 28.2.2018 and holds two whole months."""
    from tests.qa_cases import _period_case
    from tests.test_claim_consistency import _calc
    years = _calc(_period_case("2016-02-29", "2018-04-27", name="from 29 February"))["rights_results"]["recreation"]["years"]
    assert abs(years[2]["partial_fraction"] - 2 / 12) < 1e-9
