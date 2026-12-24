"""Overtime under 18: 8 hours a day, 7 on an eve, 40 a week (overtime SKILL §Under 18)."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal as D

import pytest

from app.modules.overtime.orchestrator import run_overtime_stages_1_to_7
from app.pipeline import _ot_config_from_settings
from app.ssot import DailyRecord, District, RestDay, TimeRange

SUNDAY = date(2024, 5, 19)  # a week with no holiday
CHILD, ADULT = date(2008, 1, 1), date(1990, 1, 1)


def _week(hours: list[float], birthday: date | None, start: int = 7, industry: str = "general"):
    records = []
    for i, h in enumerate(hours):
        if h:
            end = datetime.combine(SUNDAY, time(start)) + timedelta(hours=h)
            records.append(DailyRecord(date=SUNDAY + timedelta(days=i), effective_period_id="ep", is_work_day=True,
                                       shift_templates=[TimeRange(time(start), end.time())]))
    r = run_overtime_stages_1_to_7(records, RestDay.SATURDAY, District.TEL_AVIV, _ot_config_from_settings(industry, birthday))
    assert r.success, r.errors
    return r


def _tiers(r):
    return [(s.regular_hours, s.ot_tier1_hours, s.ot_tier2_hours) for s in r.shifts]


def test_the_ruling_five_days_of_8_5_and_a_friday_of_5_5():
    """Abu Shakra: 2.5 hours at 125%, then all of Friday: 2 at 125% and 3.5 at 150%."""
    r = _week([8.5] * 5 + [5.5], CHILD)
    assert _tiers(r) == [(8, D("0.5"), 0)] * 5 + [(0, 2, D("3.5"))]
    assert r.weeks[0].weekly_threshold == 40


def test_an_adult_is_unchanged():
    r = _week([8.5] * 5 + [5.5], ADULT)
    assert _tiers(r) == [(8, D("0.5"), 0)] * 5 + [(2, 2, D("1.5"))]
    assert r.weeks[0].weekly_threshold == 42
    assert _tiers(r) == _tiers(_week([8.5] * 5 + [5.5], None))


def test_five_day_week_counts_from_8_and_not_from_8_4():
    assert _tiers(_week([8.4] * 5, CHILD)) == [(8, D("0.4"), 0)] * 5
    assert _tiers(_week([8.4] * 5, ADULT)) == [(D("8.4"), 0, 0)] * 5
    assert _tiers(_week([8] * 5, CHILD)) == [(8, 0, 0)] * 5


def test_eve_of_rest_is_7_hours():
    r = _week([0, 0, 0, 0, 0, 8], CHILD)
    assert (r.shifts[0].threshold, r.shifts[0].threshold_reason) == (7, "eve of rest + under 18")


@pytest.mark.parametrize("birthday, industry, threshold", [
    (CHILD, "general", 8), (ADULT, "general", 7), (CHILD, "halls", 6), (ADULT, "halls", 6)])
def test_night_shift(birthday, industry, threshold):
    assert _week([9], birthday, start=20, industry=industry).shifts[0].threshold == threshold


def test_the_birthday_itself_is_adult():
    r = _week([8.4] * 5, date(2006, 5, 21))  # turns 18 on Tuesday
    assert [s.threshold for s in r.shifts] == [8, 8, D("8.4"), D("8.4"), D("8.4")]


def test_the_weekly_cap_in_the_birthday_week():
    # 18 on Friday: 40 regular hours until Thursday, and Friday completes them to 42
    r = _week([8] * 5 + [6], date(2006, 5, 24))
    assert _tiers(r)[-1] == (2, 2, 2) and r.weeks[0].weekly_threshold == 42
    # a day later Friday is still before the birthday: all of it is overtime
    assert _tiers(_week([8] * 5 + [6], date(2006, 5, 25)))[-1] == (0, 2, 4)
