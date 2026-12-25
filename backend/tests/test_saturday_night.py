"""Saturday night is part of the weekly rest until midnight, unless the employer gave the worker a clear
notice of the rest hours (user, 25.12.2026; overtime-calculation/SKILL.md §7.2 rule 2)."""

import pytest

from app.export.ot_method_notes import SATURDAY_NIGHT_LINE, overtime_method_notes
from tests.qa_cases import _period_case, tr
from tests.test_claim_consistency import _calc

# Sunday 07.01.2024 to Saturday 13.01.2024: Shabbat enters on Friday at 16:3x and ends on Saturday at 17:3x
WEEK = ("2024-01-07", "2024-01-14")


def rest_hours(shift=("20:00", "02:00"), friday=None, sunday=None, rest="saturday", **kw):
    per_day = {"6": {"shifts": [tr(*shift)]}, **({"5": {"shifts": [tr(*friday)]}} if friday else {}),
               **({"0": {"shifts": [tr(*sunday)]}} if sunday else {})}
    c = _period_case(*WEEK, wage=50, wage_type="hourly", birth_year=1985, rest_day=rest, **kw)
    c["work_patterns"][0].update(work_days=[int(d) for d in per_day], default_shifts=[], per_day=per_day)
    s = _calc(c)
    hours = {x["start"][:13]: sum(float(x[f"rest_window_{k}_hours"]) for k in ("regular", "ot_tier1", "ot_tier2")) for x in s["shifts"]}
    return hours, s


@pytest.mark.parametrize("notice, hours", [(None, 4), (False, 4), (True, 0)])
def test_until_midnight_without_a_notice(notice, hours):
    found, s = rest_hours(**({} if notice is None else {"rest_hours_notice": notice}))
    assert found["2024-01-13T20"] == hours
    assert overtime_method_notes(s["input"], s["shifts"], s["weeks"]) == ([SATURDAY_NIGHT_LINE] if hours else [])


def test_a_worker_who_starts_on_sunday_morning_gets_no_rest_rate():
    found, _ = rest_hours(sunday=("06:00", "14:00"))
    assert found["2024-01-14T06"] == 0


def test_friday_hours_are_not_added_when_the_36_hours_fit_elsewhere():
    # Friday until 16:00: the 36 hours run on after midnight, where he worked two hours, or before
    # Shabbat, where he worked more
    found, _ = rest_hours(friday=("08:00", "16:00"))
    assert found["2024-01-13T20"] == 6 and found["2024-01-12T08"] == 0


@pytest.mark.parametrize("rest, hours", [("friday", 0), ("sunday", 2)])
def test_the_other_rest_days_are_calendar_days(rest, hours):
    plain, _ = rest_hours(rest=rest)
    noticed, _ = rest_hours(rest=rest, rest_hours_notice=True)
    assert plain == noticed and plain["2024-01-13T20"] == hours


def test_the_excel_note_needs_work_on_saturday_night():
    _, s = rest_hours(shift=("08:00", "12:00"))
    assert overtime_method_notes(s["input"], s["shifts"], s["weeks"]) == []
