"""Holidays on a pattern work day are not worked (user decision 08.12.2026)."""
from datetime import date, time
from decimal import Decimal


from fastapi.testclient import TestClient

from app.main import app
from app.modules.holidays import HOLIDAY_NAMES
from app.pipeline import _remove_holidays_from_pattern
from app.questionnaire_sync import _put
from app.ssot import DailyRecord, TimeRange
from tests.qa_cases import _period_case


def _day(d, start=time(8, 0), end=time(17, 0), brk=True):
    return DailyRecord(
        date=d, effective_period_id="ep1", is_work_day=True,
        shift_templates=[TimeRange(start_time=start, end_time=end)],
        break_templates=[TimeRange(start_time=time(12, 0), end_time=time(12, 30))] if brk else [],
    )


def test_holiday_on_work_day_has_no_shift():
    pesach = _day(date(2024, 4, 23))
    normal = _day(date(2024, 4, 22))
    removed = _remove_holidays_from_pattern([pesach, normal])
    assert len(removed) == 1
    assert removed[0].name == "פסח"
    assert removed[0].pattern_hours == Decimal("8.5")
    assert pesach.shift_templates == [] and pesach.is_work_day is True
    assert pesach.holiday_name == "פסח"
    assert normal.shift_templates and normal.holiday_name is None



# --- which holidays were worked (user decision 24.12.2026, holidays/SKILL.md §Which Holidays) ---

ALL = list(HOLIDAY_NAMES)


def _calc(**kw) -> dict:
    # Sun-Thu, hourly. On a work day: Pesach Tue 23.4.2024 and Thu 6.4.2023, Shavuot Wed 12.6.2024
    case = _period_case("2022-06-01", "2024-08-31", wage=40, wage_type="hourly", filing_date="2025-01-01", **kw)
    r = TestClient(app).post("/calculate", json=case).json()
    assert r["success"], r
    return r["ssot"]


def _amounts(ssot):
    return ssot["claim_summary"], ssot["shifts"], ssot["rights_results"]


def _shift_dates(ssot):
    return {s["assigned_day"] for s in ssot["shifts"]}


def test_an_old_file_and_the_same_answer_by_list_give_the_same_amounts():
    assert _amounts(_calc(worked_on_holidays=True)) == _amounts(_calc(worked_holidays=ALL))
    assert _amounts(_calc(worked_on_holidays=False)) == _amounts(_calc(worked_holidays=[]))


def test_only_the_marked_holidays_are_worked():
    worked = _shift_dates(_calc(worked_holidays=["pesach"]))
    assert {"2023-04-06", "2024-04-23"} <= worked
    assert "2024-06-12" not in worked


def test_one_year_can_differ_both_ways():
    ssot = _calc(worked_holidays=["pesach"], worked_holiday_exceptions=[
        {"year": 2023, "holiday_id": "pesach", "worked": False},
        {"year": 2024, "holiday_id": "shavuot", "worked": True}])
    worked = _shift_dates(ssot)
    assert "2023-04-06" not in worked
    assert {"2024-04-23", "2024-06-12"} <= worked


def test_holiday_pay_does_not_depend_on_the_mark():
    pay = [_calc(worked_holidays=w)["rights_results"]["holidays"]["grand_total_days"] for w in ([], ["pesach"], ALL)]
    assert pay[0] == pay[1] == pay[2] > 0


def test_a_mark_never_adds_a_shift_to_a_day_off():
    # 2023: Rosh Hashana 1 is on Saturday 16.9, Rosh Hashana 2 on Sunday 17.9
    worked = _shift_dates(_calc(worked_holidays=["rosh_hashana_1", "rosh_hashana_2"]))
    assert "2023-09-17" in worked and "2023-09-16" not in worked


def test_a_broken_mark_is_refused():
    for bad in ({"worked_holidays": ["purim"]},
                {"worked_holidays": [], "worked_holiday_exceptions": [{"holiday_id": "pesach", "worked": True}]},
                {"worked_holidays": [], "worked_holiday_exceptions": [{"year": 2024, "holiday_id": "pesach"}]}):
        case = _period_case("2022-06-01", "2024-08-31", **bad)
        r = TestClient(app).post("/calculate", json=case)
        assert "סימון החגים" in r.text


def test_a_new_questionnaire_answer_replaces_the_marks():
    client = {"worked_on_holidays": False, "worked_holidays": ["pesach"], "worked_holiday_exceptions": []}
    _put(client, ("worked_on_holidays",), True)
    assert client == {"worked_on_holidays": True}
