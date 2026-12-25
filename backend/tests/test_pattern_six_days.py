"""Six regular days a week in an averages pattern (user, 25.12.2026): the sixth is worked on the eve of rest."""

import pytest

from tests.test_edge_findings_2512 import _averages, _calc, _clock, client


def _days(count, hours=8, kind="regular", period="weekly", rest=0):
    return {"type_id": kind, "count": count, "count_period": period, "hours": hours, "break_minutes": rest}


def _weekly(ssot):
    return {round(m["pattern_weekly_hours"], 4) for m in ssot["month_aggregates"]}


@pytest.mark.parametrize("rest_day", ["saturday", "friday", "sunday"])
def test_six_days_are_the_same_as_five_and_an_eve_of_the_same_length(rest_day):
    six, split = _averages([_days(6)]), _averages([_days(5), _days(1, kind="eve_of_rest")])
    six["rest_day"] = split["rest_day"] = rest_day
    six, split = _calc(six), _calc(split)
    assert _weekly(six) == {48}
    assert six["claim_summary"] == split["claim_summary"] and six["shifts"] == split["shifts"]


def test_daily_and_weekly_overtime_of_a_six_day_week():
    """Six days of 10 hours, Saturday rest. Sunday-Thursday: 2 hours a day beyond 8. Friday: a day of 7
    hours, 3 beyond it. The regular hours, 5 x 8 + 7 = 47, are 5 beyond 42: weekly overtime."""
    ssot = _calc(_averages([_days(6, 10)]))
    week = [s for s in ssot["shifts"] if "2024-02-04" <= s["assigned_day"] <= "2024-02-10"]
    assert len(week) == 6
    assert sum(float(s["regular_hours"]) for s in week) == pytest.approx(42)
    assert sum(float(s["ot_tier1_hours"]) + float(s["ot_tier2_hours"]) for s in week) == pytest.approx(18)


@pytest.mark.parametrize("types,weekly", [
    ([_days(5.5)], 44), ([_days(26, period="monthly")], 48),
    ([_days(5.5), _days(0.5, 5, "eve_of_rest")], 46.5),  # the sixth regular day: in the weeks without an eve of their own
    ([_days(6), _days(1, 6, "rest_day")], 54), ([_clock("regular", 6, "07:00", "15:00")], 48)])
def test_no_day_is_lost(types, weekly):
    mode = {"input_mode": "time_range"} if types[0].get("shifts") else {}
    ssot = _calc(_averages(types, **mode))
    hours = {}
    for s in ssot["shifts"]:
        hours[s["assigned_week"]] = hours.get(s["assigned_week"], 0) + float(s["net_hours"])
    whole = list(hours.values())[2:12]  # whole weeks without holidays, an even number of them
    assert sum(whole) / len(whole) == pytest.approx(weekly, abs=0.1)


@pytest.mark.parametrize("types", [[_days(7)], [_days(6), _days(1, kind="eve_of_rest")], [_days(28, period="monthly")]])
def test_more_than_six_is_refused(types):
    r = client.post("/calculate", json=_averages(types))
    assert r.status_code == 400 and "לכל היותר שישה בשבוע" in r.text
