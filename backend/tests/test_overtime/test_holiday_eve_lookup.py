"""The fast holiday-eve lookup must give exactly the linear check's answer."""

from datetime import datetime, timedelta

from app.modules.overtime.stage4_threshold import _starts_on_holiday_eve, is_eve_of_holiday
from app.ssot import Shift


def test_fast_lookup_matches_linear_check():
    entries = [datetime(2024, 4, 22, 18, 30), datetime(2024, 4, 28, 18, 40), datetime(2024, 10, 2, 18, 0)]
    windows = [(e, e + timedelta(hours=25)) for e in reversed(entries)]  # order must not matter
    starts = [None]
    for e in entries:
        starts += [e - timedelta(hours=24, minutes=1), e - timedelta(hours=24), e - timedelta(minutes=1), e, e + timedelta(hours=3)]
    for start in starts:
        shift = Shift(id="s", date=(start or entries[0]).date(), start=start)
        assert _starts_on_holiday_eve(start, sorted(entries)) == is_eve_of_holiday(shift, windows), start
    assert _starts_on_holiday_eve(datetime(2024, 4, 22, 9, 0), []) is False
