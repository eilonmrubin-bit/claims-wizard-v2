"""Daily minimum wage uses the month's actual week type (salary-conversion/SKILL.md)."""
from datetime import date, timedelta

from app.pipeline import _week_type_by_pmr
from app.ssot import DailyRecord, Week, WeekType


def _days(start, n, ep="ep1"):
    return [DailyRecord(date=start + timedelta(days=i), effective_period_id=ep, is_work_day=True)
            for i in range(n)]


def test_six_day_weeks_give_six_day_type():
    weeks = [Week(id="w", start_date=date(2024, 3, 1), end_date=date(2024, 3, 31),
                  week_type=WeekType.SIX_DAY)]
    assert _week_type_by_pmr(_days(date(2024, 3, 3), 10), weeks)[("ep1", (2024, 3))] == WeekType.SIX_DAY


def test_majority_and_tie():
    weeks = [Week(id="a", start_date=date(2024, 3, 1), end_date=date(2024, 3, 15), week_type=WeekType.SIX_DAY),
             Week(id="b", start_date=date(2024, 3, 16), end_date=date(2024, 3, 31), week_type=WeekType.FIVE_DAY)]
    assert _week_type_by_pmr(_days(date(2024, 3, 10), 4) + _days(date(2024, 3, 16), 4), weeks)[
        ("ep1", (2024, 3))] == WeekType.FIVE_DAY
    assert _week_type_by_pmr(_days(date(2024, 3, 10), 5) + _days(date(2024, 3, 16), 4), weeks)[
        ("ep1", (2024, 3))] == WeekType.SIX_DAY
