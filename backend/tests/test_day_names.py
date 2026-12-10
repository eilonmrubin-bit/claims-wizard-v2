"""Display names of eve-of-rest and rest hours (overtime/day_names.py)."""

from datetime import date, datetime
from decimal import Decimal

from app.modules.overtime.day_names import name_rest_days
from app.ssot import District, RestDay, Shift


def _shift(day: date, start: str, end: str, reason: str, rest_hours: str = "0") -> Shift:
    return Shift(
        id=f"s{day}", date=day, start=datetime.fromisoformat(f"{day}T{start}"), end=datetime.fromisoformat(f"{day}T{end}"),
        assigned_day=day, threshold_reason=reason, rest_window_regular_hours=Decimal(rest_hours),
    )


def test_holiday_eve_and_holiday_are_named():
    eve = _shift(date(2019, 10, 8), "08:00", "17:00", "eve of rest")          # Yom Kippur eve
    hol = _shift(date(2019, 10, 21), "08:00", "17:00", "5-day week", "8.4")   # Shemini Atzeret
    friday = _shift(date(2019, 10, 11), "08:00", "13:00", "eve of rest")
    saturday = _shift(date(2019, 10, 12), "08:00", "13:00", "5-day week", "5")
    plain = _shift(date(2019, 10, 15), "08:00", "17:00", "5-day week")
    name_rest_days([eve, hol, friday, saturday, plain], RestDay.SATURDAY, District.TEL_AVIV)
    assert eve.eve_name == "ערב יום כיפור"
    assert hol.rest_name == "שמחת תורה"
    assert friday.eve_name == "ערב שבת"
    assert saturday.rest_name == "שבת"
    assert plain.eve_name == "" and plain.rest_name == ""
