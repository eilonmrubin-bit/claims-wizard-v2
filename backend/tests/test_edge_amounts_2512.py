"""Mistakes of 25.12.2026 whose fix changes amounts, one case each, with its sum after the fix
(claims-wizard-spec/SKILL.md, "מאגר מקרי הקצה")."""

import copy

import pytest

from app.export.ot_method_notes import NIGHTS_LINE, WAGE_CHANGE_LINE, overtime_method_notes
from tests.qa_cases import _period_case, tr
from tests.test_claim_consistency import _calc


def hourly(start="2024-01-07", end="2024-02-03", **kw):
    return _period_case(start, end, wage=50, wage_type="hourly", **kw)


def per_day(c, days, **kw):
    """{day: ([(start, end)...], [(break start, end)...])}"""
    c["work_patterns"][0].update(work_days=sorted(days), default_shifts=[], default_breaks=[], per_day={
        str(d): {"shifts": [tr(*s) for s in sh], "breaks": [tr(*b) for b in br] or None} for d, (sh, br) in days.items()})
    c.update(kw)
    return c


def averages(rest="saturday", nights=1, night_hours=8, brk=0, place="employer_favor"):
    c = hourly("2024-01-07", "2024-02-03", rest_day=rest)
    c["work_patterns"][0].update(pattern_type="statistical", work_days=[], default_shifts=[])
    types = [{"type_id": "regular", "count": 5, "count_period": "weekly", "hours": 8, "break_minutes": 0},
             {"type_id": "night", "count": nights, "count_period": "weekly", "hours": night_hours, "break_minutes": brk}]
    c["pattern_sources"] = [{"id": "wp0", "type": "statistical", "start": "2024-01-07", "end": "2024-02-03",
                             "level_c_data": {"day_types": types, "night_placement": place}}]
    return c


def wage_change(first, second):
    """A night that ends on the day the wage changes."""
    c = _period_case("2025-02-09", "2025-02-12")
    day, night = ([("07:00", "16:00")], []), ([("07:00", "16:00"), ("22:00", "06:00")], [])
    per_day(c, {0: day, 1: night, 2: day, 3: day})
    daily = {"amount": "400", "type": "daily", "net_or_gross": "gross", "is_global": True}
    by_hour = {"amount": "50", "type": "hourly", "net_or_gross": "gross"}
    kinds = {"daily": daily, "hourly": by_hour}
    c["salary_tiers"] = [{"id": "a", "start": "2025-02-09", "end": "2025-02-10", **kinds[first]},
                         {"id": "b", "start": "2025-02-11", "end": "2025-02-12", **kinds[second]}]
    return c


def two_periods(c, *spans):
    pat = c["work_patterns"][0]
    c["employment_periods"] = [{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]
    c["work_patterns"] = [{**copy.deepcopy(pat), "id": f"wp{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]
    t = c["salary_tiers"][0]
    c["salary_tiers"] = [{**t, "id": f"st{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]
    return c


def six_days():
    c = _period_case("2022-01-01", "2023-12-31")
    c["work_patterns"][0].update(work_days=[0, 1, 2, 3, 4, 5], default_shifts=[tr("08:00", "15:00")])
    return two_periods(c, ("2022-01-01","2023-03-31"),("2023-08-01","2023-12-31"))


def raise_mid():
    c = _period_case("2023-01-01", "2024-06-30", wage=10000, termination_reason="resigned")
    c["salary_tiers"] = [{"id":"a","start":"2023-01-01","end":"2023-09-14","amount":"10000","type":"monthly","net_or_gross":"gross"},
                         {"id":"b","start":"2023-09-15","end":"2024-06-30","amount":"20000","type":"monthly","net_or_gross":"gross"}]
    return c


def part_time_break():
    c = _period_case("2022-03-15","2023-12-31", industry="cleaning", wage=50, wage_type="hourly")
    c["work_patterns"][0]["default_shifts"] = [tr("08:00", "12:12")]
    return two_periods(c, ("2022-03-15","2022-04-20"),("2023-01-01","2023-12-31"))


def day(a, b, *breaks):
    return [(a, b)], list(breaks)


def _net(ssot: dict, right: str) -> float:
    return sum(r["after_deductions"] for r in ssot["claim_summary"]["per_right"] if r["right_id"] == right)


@pytest.mark.parametrize("case, right, amount", [
    # a night on the date of a day shift keeps its break: 4 weeks × 1 hour less at 125% = 50 less
    (averages(brk=60, night_hours=9), "overtime", 450),
    # a global daily wage beside an hourly one, on the day of the change: each shift by its own wage
    (wage_change("daily", "hourly"), "overtime", 98.33),
    (wage_change("hourly", "daily"), "overtime", 98.93),
    # an hour's break at 22:00: 1.5 night hours of work, so the day is not a night's seven hours.
    # 0.1 h over 8.4 × 5 days × 4 weeks × 50 × 25% = 25
    (per_day(hourly(), {d: day("15:00", "00:30", ("22:00", "23:00")) for d in range(5)}), "overtime", 25),
    # Saturday 20:00-04:00 before a week without work: four hours of the Sunday rest, at 150%
    (per_day(hourly("2024-01-07", "2024-01-13", rest_day="sunday"),
             {**{d: day("08:00", "16:00") for d in (1, 2, 3, 4)}, 6: day("20:00", "04:00")}), "overtime", 112.5),
    # for the employer, a night is not placed inside the rest day while another night is free
    (averages(rest="sunday"), "overtime", 450),
    # and so for the employer's half of an average
    (averages(rest="sunday", nights=2, place="average"), "overtime", 1150),
    # the wage ceiling of a month with two wages: on the month, as in the pension
    (raise_mid(), "severance", 8561.76),
    # weeks of a break in the employment are not five-day weeks
    (six_days(), "vacation", 7538.46),
    # agriculture, less than a month: 3% like the 2% of the holidays
    (_period_case("2023-05-01", "2023-05-25", industry="agriculture", wage=9100), "recreation", 220.16),
    # a first short job without a whole month: by the half-time worked, neither full nor diluted
    (part_time_break(), "recreation", 1727.74),
], ids=["night break", "global then hourly", "hourly then global", "break in the night", "rest day of a week off",
        "night outside the rest day", "average, the same", "ceiling of a month", "weeks of a break",
        "under a month", "short first job"])
def test_the_amount(case, right, amount):
    assert _net(_calc(case), right) == pytest.approx(amount, abs=0.01)


def _notes(case):
    s = _calc(case)
    return overtime_method_notes(s["input"], s["shifts"], s["weeks"])


def test_the_excel_explains_the_two_rare_situations():
    assert _notes(averages()) == [NIGHTS_LINE]
    assert _notes(averages(place="employee_favor")) == []
    assert _notes(wage_change("daily", "hourly")) == [WAGE_CHANGE_LINE]
    assert _notes(hourly()) == []


def test_a_cut_week_goes_by_most_of_the_year():
    """A cyclic six-day worker whose work stops on a Wednesday is not a five-day worker that week."""
    from datetime import date, timedelta
    from app.modules.vacation_weeks import week_types
    from app.ssot import DayShifts, TimeRange, WorkPattern
    from datetime import time
    start, end = date(2023, 1, 1), date(2023, 3, 15)
    days = [start + timedelta(days=k) for k in range((end - start).days + 1)]
    pattern = WorkPattern(id="p", start=start, end=end, daily_overrides={
        x: DayShifts(shifts=[TimeRange(start_time=time(8), end_time=time(15))]) for x in days if x.weekday() != 5})
    kinds = [k for _, k in week_types(start, date(2023, 12, 31), [pattern])]
    assert kinds == ["six_day"] * 11


def test_first_of_may_is_a_day_off_in_wood():
    wood, other = (_calc(_period_case("2024-04-01", "2024-06-30", industry=i, wage=50, wage_type="hourly"))
                   for i in ("wood", "general"))
    assert "2024-05-01" in {h["date"] for h in wood["pattern_holidays"]}
    assert "2024-05-01" not in {h["date"] for h in other["pattern_holidays"]}
