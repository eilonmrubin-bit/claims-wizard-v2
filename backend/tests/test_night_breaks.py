"""A break in a shift that crosses midnight (overtime-calculation/SKILL.md, stage 1).

24.12.2026: a break after midnight was placed on the day the shift started, outside the shift, and
was never subtracted. The pattern's average hours did subtract it, so the two disagreed.
"""

import copy
from datetime import date, datetime, time
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.overtime.stage1_assembly import assemble_shifts
from app.ssot import DailyRecord, TimeRange
from tests.qa_cases import _night_break_case

client = TestClient(app)
DAY = date(2024, 1, 7)  # Sunday


def _t(text: str) -> time:
    return time.fromisoformat(text)


def _shifts(shifts: list[tuple[str, str]], breaks: list[tuple[str, str]]):
    return assemble_shifts([DailyRecord(
        date=DAY, effective_period_id="EP1", is_work_day=True,
        shift_templates=[TimeRange(_t(a), _t(b)) for a, b in shifts],
        break_templates=[TimeRange(_t(a), _t(b)) for a, b in breaks],
    )])


@pytest.mark.parametrize("brk", [
    ("18:00", "18:30"), ("22:00", "22:30"), ("23:30", "00:00"), ("23:45", "00:15"),
    ("00:00", "00:30"), ("02:00", "02:30"), ("06:00", "06:30"),
])
def test_break_counts_wherever_it_falls_in_the_night(brk):
    (shift,) = _shifts([("18:00", "06:30")], [brk])
    assert shift.net_hours == Decimal("12")
    (placed,) = shift.breaks
    assert shift.start <= placed.start < placed.end <= shift.end


def test_break_after_midnight_is_on_the_next_day():
    (shift,) = _shifts([("18:00", "06:30")], [("00:00", "00:30")])
    assert shift.breaks[0].start == datetime(2024, 1, 8, 0, 0)


def test_day_shift_break_stays_on_its_day():
    (shift,) = _shifts([("07:00", "16:00")], [("11:15", "11:45")])
    assert shift.net_hours == Decimal("8.5")
    assert shift.breaks[0].start == datetime(2024, 1, 7, 11, 15)


def test_break_outside_the_shift_is_not_subtracted():
    (shift,) = _shifts([("18:00", "02:00")], [("12:00", "12:30")])
    assert shift.net_hours == Decimal("8") and shift.breaks == []


def test_day_and_night_shift_each_keep_their_break():
    day, night = _shifts([("07:00", "12:00"), ("18:00", "04:00")], [("09:15", "09:45"), ("00:45", "01:15")])
    assert (day.net_hours, night.net_hours) == (Decimal("4.5"), Decimal("9.5"))


def test_one_break_is_never_counted_in_two_shifts():
    early, night = _shifts([("00:00", "08:00"), ("18:00", "06:30")], [("03:45", "04:15")])
    assert (early.net_hours, night.net_hours) == (Decimal("7.5"), Decimal("12.5"))
    early, night = _shifts([("00:00", "08:00"), ("18:00", "06:30")], [("03:45", "04:15"), ("03:45", "04:15")])
    assert (early.net_hours, night.net_hours) == (Decimal("7.5"), Decimal("12"))


def _calc(case: dict) -> dict:
    r = client.post("/calculate", json=case)
    assert r.status_code == 200, r.text[:300]
    return r.json()["ssot"]


def _statistical(case: dict) -> dict:
    wp = case["work_patterns"][0]
    level_c = {"day_types": [{"type_id": "night", "count": 5, "count_period": "weekly", "hours": 12.5,
                              "break_minutes": 30}], "night_placement": "average"}
    return {**case, "pattern_sources": [{"id": wp["id"], "type": "statistical", "start": wp["start"],
                                         "end": wp["end"], "level_c_data": level_c}]}


def _cyclic(case: dict) -> dict:
    wp = case["work_patterns"][0]
    day = {"shifts": wp["default_shifts"], "breaks": wp["default_breaks"]}
    week = {"id": wp["id"], "start": wp["start"], "end": wp["end"], "work_days": [0, 1, 2, 3],
            "default_shifts": [], "default_breaks": [], "per_day": {str(d): day for d in range(4)}}
    return {**case, "pattern_sources": [{"id": wp["id"], "type": "cyclic", "start": wp["start"], "end": wp["end"],
                                         "level_b_data": {"cycle_length": 1, "cycle": [week]}}]}


@pytest.mark.parametrize("shape", [lambda c: c, _cyclic, _statistical], ids=["weekly", "cyclic", "statistical"])
def test_every_pattern_kind_subtracts_the_night_break(shape):
    case = _night_break_case(("18:00", "06:30"), ("00:00", "00:30"), wage=9000)
    ssot = _calc(shape(copy.deepcopy(case)))
    assert ssot["shifts"] and {s["net_hours"] for s in ssot["shifts"]} == {12.0}


def test_overtime_is_the_same_before_and_after_midnight():
    hours = []
    for brk in (("22:00", "22:30"), ("00:00", "00:30")):
        ssot = _calc(_night_break_case(("18:00", "06:30"), brk, wage=9000))
        hours.append(sum(s["ot_tier1_hours"] + s["ot_tier2_hours"] for s in ssot["shifts"]))
    assert hours[0] == hours[1] > 0
