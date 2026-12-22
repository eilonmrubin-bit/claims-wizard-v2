"""Reading single values of the JSON (dates, times, durations, shifts) into SSOT types."""

from datetime import date, datetime as dt, time
from decimal import Decimal
from typing import Any

from ..ssot import DayShifts, Duration, TimeRange


def parse_date(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        return date.fromisoformat(val)
    return None


def parse_time(val: Any) -> time | None:
    if val is None:
        return None
    if isinstance(val, time):
        return val
    if isinstance(val, str):
        return time.fromisoformat(val)
    return None


def parse_datetime(val: Any) -> dt | None:
    if val is None:
        return None
    if isinstance(val, dt):
        return val
    if isinstance(val, str):
        return dt.fromisoformat(val)
    return None


def parse_duration(d: dict | None) -> Duration:
    if d is None:
        return Duration()
    return Duration(
        days=d.get("days", 0),
        months_decimal=Decimal(str(d.get("months_decimal", 0))),
        years_decimal=Decimal(str(d.get("years_decimal", 0))),
        months_whole=d.get("months_whole", 0),
        days_remainder=d.get("days_remainder", 0),
        years_whole=d.get("years_whole", 0),
        months_remainder=d.get("months_remainder", 0),
        display=d.get("display", ""),
    )


def parse_time_range(d: dict) -> TimeRange:
    return TimeRange(
        start_time=parse_time(d.get("start_time")),
        end_time=parse_time(d.get("end_time")),
    )


def parse_day_shifts(d: dict | None) -> DayShifts | None:
    if d is None:
        return None
    return DayShifts(
        shifts=[parse_time_range(s) for s in d.get("shifts", [])],
        breaks=[parse_time_range(b) for b in d.get("breaks", [])] if d.get("breaks") else None,
    )


def optional_decimal(raw: Any) -> Decimal | None:
    return None if raw is None else Decimal(str(raw))
