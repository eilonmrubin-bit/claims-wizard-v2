"""Holidays on a pattern work day are not worked (user decision 08.12.2026)."""
from datetime import date, time
from decimal import Decimal


from app.pipeline import _remove_holidays_from_pattern
from app.ssot import DailyRecord, TimeRange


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


