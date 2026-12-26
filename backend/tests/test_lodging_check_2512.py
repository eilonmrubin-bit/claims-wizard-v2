"""Lodging days found wrong on 25.12.2026 by an independent recalculation of random lodging patterns
(travel/SKILL.md Step 5b, meal-allowance/SKILL.md §5)."""

import pytest

from tests.test_claim_consistency import _calc


def _case(start: str, end: str, days: list[int], shift: tuple[str, str], lodging: list[tuple], holidays=True) -> dict:
    """lodging: (start, end, "weekly" | "monthly", cycle weeks, [(nights per visit, visits)])."""
    return {
        "case_metadata": {"case_name": "QA lodging 25.12.2026"},
        "personal_details": {"first_name": "אחמד", "last_name": "דוגמא", "birth_year": 1985},
        "defendant_details": {"name": "חברת דוגמא"},
        "employment_periods": [{"id": "e", "start": start, "end": end}],
        "work_patterns": [{"id": "p", "start": start, "end": end, "pattern_type": "weekly_simple", "work_days": days,
                           "default_shifts": [{"start_time": shift[0], "end_time": shift[1]}], "default_breaks": []}],
        "salary_tiers": [{"id": "t", "start": start, "end": end, "amount": "60", "type": "hourly", "net_or_gross": "gross"}],
        "rest_day": "saturday", "district": "tel_aviv", "industry": "construction", "filing_date": "2026-06-01",
        "worked_on_holidays": holidays, "travel_distance_km": 60,
        "claim_document": {"lodging_place": "sites", "lodging_demand": "employer"},
        "lodging_input": {"periods": [
            {"id": f"l{i}", "start": a, "end": b, "pattern_type": kind, "cycle_weeks": weeks,
             "visit_groups": [{"id": f"g{k}", "nights_per_visit": n, "count": c} for k, (n, c) in enumerate(visits)]}
            for i, (a, b, kind, weeks, visits) in enumerate(lodging)]},
    }


def _days(case: dict, year: int, month: int) -> int:
    months = _calc(case)["rights_results"]["travel"]["monthly_breakdown"]
    return next(m["travel_days"] for m in months if tuple(m["month"]) == (year, month))


NIGHT, DAY = ("19:00", "06:00"), ("07:00", "16:00")


def test_the_last_night_shift_is_inside_the_monthly_lodging():
    """The last shift began on 5.4, the last day of the work and of the lodging, and is counted on 6.4:
    out on 1.4 and home on 6.4, no third trip."""
    case = _case("2021-09-23", "2022-04-05", [0, 2, 3, 4, 5], NIGHT, [("2021-12-18", "2022-04-05", "monthly", 1, [(10, 1)])],
                 holidays=False)
    assert _days(case, 2022, 4) == 2


def test_a_week_shared_with_monthly_lodging_is_covered_in_part():
    """Monthly lodging to 22.6, weekly from 23.6 (two visits of two nights). Of the week of 20.6 the weekly
    lodging holds 23, 24 and 26.6: one visit, not the whole week's two."""
    case = _case("2021-02-12", "2021-10-21", [0, 1, 2, 3, 4, 6], DAY, [
        ("2021-02-12", "2021-06-22", "monthly", 1, [(14, 1), (10, 3)]),
        ("2021-06-23", "2021-10-21", "weekly", 1, [(2, 2)])], holidays=False)
    assert _days(case, 2021, 6) == 9  # 4 + 2 (23 and 26.6) + 3 (27, 29 and 30.6)


def test_a_month_with_a_single_work_day_is_one_trip():
    """Mondays only. In September 2021 all of them but 13.9 are holidays: out or back, not both."""
    case = _case("2021-03-11", "2021-10-09", [1], DAY, [("2021-05-20", "2021-09-30", "monthly", 1, [(4, 1)])], holidays=False)
    assert _days(case, 2021, 9) == 1


def test_a_week_touched_on_a_free_day_does_not_open_the_cycle():
    """Three-week cycles from Saturday 4.4.2020, a free day: the first cycle begins on Sunday 5.4."""
    case = _case("2020-03-18", "2020-08-31", [0, 2, 3, 4, 5], DAY, [("2020-04-04", "2020-06-29", "weekly", 3, [(4, 1)])])
    late = {**case, "lodging_input": {"periods": [{**case["lodging_input"]["periods"][0], "start": "2020-04-05"}]}}
    months = [(2020, m) for m in (4, 5, 6)]
    assert [_days(case, *m) for m in months] == [_days(late, *m) for m in months]


@pytest.mark.parametrize("holidays,nights", [(False, 7), (True, 9)])
def test_a_week_whose_only_work_day_was_a_holiday_has_no_night(holidays, nights):
    """One night shift a week, on Tuesday. Two of the ten Tuesdays were a holiday eve: worked or not (the
    first week is cut by the start, so ten weeks give nine whole nights)."""
    case = _case("2023-02-27", "2023-05-08", [2], NIGHT, [("2023-02-27", "2023-05-08", "weekly", 1, [(1, 1)])])
    if holidays:
        case["holiday_eve_work"] = "regular"
    assert _calc(case)["rights_results"]["meal_allowance"]["grand_total_nights"] == nights
