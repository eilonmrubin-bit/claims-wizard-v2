"""Holiday rest windows (user decision 09.12.2026).

Work on a holiday is priced like work on the rest day, from the holiday's entry to its
exit, and the holiday eve is an eve of rest. Entry/exit times per district come from
data/holiday_times/{district}.csv (scripts/generate_holiday_times.py, same method as the
Shabbat times). For a Friday or Sunday rest day the holiday is its calendar day.
"""

import csv
from datetime import date, datetime, time, timedelta
from pathlib import Path

from ...ssot import District, RestDay
from .shabbat_times import DISTRICT_FILES

_cache: dict[District, list[tuple[date, datetime, datetime]]] = {}
_ids: dict[District, dict[date, str]] = {}


def holiday_ids(district: District) -> dict[date, str]:
    """Holiday id (e.g. "yom_kippur") by the holiday's date."""
    _load(district)
    return _ids[district]


def _load(district: District) -> list[tuple[date, datetime, datetime]]:
    if district in _cache:
        return _cache[district]
    path = Path(__file__).parent.parent.parent.parent / "data" / "holiday_times" / DISTRICT_FILES[district]
    rows: list[tuple[date, datetime, datetime]] = []
    ids: dict[date, str] = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = date.fromisoformat(row["date"])
            ids[d] = row["holiday_id"]
            entry = datetime.combine(d - timedelta(days=1), time.fromisoformat(row["entry"]))
            exit_ = datetime.combine(d, time.fromisoformat(row["exit"]))
            rows.append((d, entry, exit_))
    _cache[district] = rows
    _ids[district] = ids
    return rows


def get_named_holiday_windows(
    start: date,
    end: date,
    district: District,
    rest_day: RestDay,
) -> list[tuple[datetime, datetime, date]]:
    """Rest windows of the holidays between start and end (inclusive, with a day's margin),
    each with the holiday's date."""
    windows = []
    for d, entry, exit_ in _load(district):
        if d < start - timedelta(days=1) or d > end + timedelta(days=1):
            continue
        if rest_day == RestDay.SATURDAY:
            windows.append((entry, exit_, d))
        else:
            windows.append((datetime.combine(d, time(0, 0)), datetime.combine(d + timedelta(days=1), time(0, 0)), d))
    return windows


def get_holiday_windows(
    start: date,
    end: date,
    district: District,
    rest_day: RestDay,
) -> list[tuple[datetime, datetime]]:
    """Rest windows of the holidays between start and end (inclusive, with a day's margin)."""
    return [(entry, exit_) for entry, exit_, _ in get_named_holiday_windows(start, end, district, rest_day)]
