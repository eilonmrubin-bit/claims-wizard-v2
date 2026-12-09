#!/usr/bin/env python3
"""Generate holiday_times CSV files for each district.

For every holiday in data/holiday_dates.csv: entry = candle lighting on the holiday eve,
exit = havdalah on the holiday itself. Same astronomical method and city customs as
generate_shabbat_times.py (user decision 09.12.2026: work on a holiday is priced like
work on the rest day, from the holiday's entry to its exit).

Output format:
    date,holiday_id,entry,exit
    2024-04-23,pesach,18:41,19:58
"""

import csv
import sys
from datetime import date, timedelta
from pathlib import Path

from astral import LocationInfo

sys.path.insert(0, str(Path(__file__).parent))
from generate_shabbat_times import DISTRICTS, get_shabbat_times  # noqa: E402


def main():
    data_dir = Path(__file__).parent.parent / "data"
    with open(data_dir / "holiday_dates.csv", encoding="utf-8") as f:
        holidays = [(date.fromisoformat(r["gregorian_date"]), r["holiday_id"]) for r in csv.DictReader(f)]
    holidays.sort()
    out_dir = data_dir / "holiday_times"
    out_dir.mkdir(parents=True, exist_ok=True)
    for district in DISTRICTS:
        location = LocationInfo(district.city, "Israel", "Asia/Jerusalem", district.latitude, district.longitude)
        rows = []
        for hdate, hid in holidays:
            times = get_shabbat_times(location, hdate - timedelta(days=1), district.candle_minutes)
            if times:
                rows.append({"date": hdate.isoformat(), "holiday_id": hid, "entry": times[0], "exit": times[1]})
        with open(out_dir / f"{district.id}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["date", "holiday_id", "entry", "exit"])
            w.writeheader()
            w.writerows(rows)
        print(f"{district.id}: {len(rows)} holidays")


if __name__ == "__main__":
    main()
