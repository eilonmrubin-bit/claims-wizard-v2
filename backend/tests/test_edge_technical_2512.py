"""The technical faults the user approved on 25.12.2026 (questions of the edge-case report), each with
its neighbour that must not change (claims-wizard-spec/SKILL.md, "מאגר מקרי הקצה")."""

from datetime import date, datetime, time, timedelta

import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.modules.overtime.stage1_assembly import assemble_shifts
from app.ssot import DailyRecord, TimeRange
from tests.qa_cases import _born, _period_case, tr
from tests.test_claim_consistency import _calc, _paras


def net(s, right):
    return next(x["after_deductions"] for x in s["claim_summary"]["per_right"] if x["right_id"] == right)


def claim_text(s) -> str:
    data, problems = build_claim_docx_checked(s)
    assert not problems
    return "\n".join(_paras(data))


# ---------------------------------------------------------------- two shifts around midnight
def around_midnight(first=("15:00", "23:00"), second=("01:00", "07:00"), **kw):
    c = _period_case("2025-02-09", "2025-02-12", wage=50, wage_type="hourly", **kw)
    c["work_patterns"][0].update(work_days=[0, 1], default_shifts=[], per_day={
        "0": {"shifts": [tr(*first)]}, "1": {"shifts": [tr(*second)]}})
    return c


@pytest.mark.parametrize("second, spans", [
    (("01:00", "07:00"), [("2025-02-09T15:00:00", "2025-02-10T07:00:00", 14)]),
    (("02:00", "07:00"), [("2025-02-09T15:00:00", "2025-02-10T07:00:00", 13)]),  # exactly three hours
    (("02:01", "07:00"), [("2025-02-09T15:00:00", "2025-02-09T23:00:00", 8), ("2025-02-10T02:01:00", "2025-02-10T07:00:00", None)]),
])
def test_a_short_break_around_midnight_is_one_work_day(second, spans):
    found = [(x["start"], x["end"], x["net_hours"]) for x in _calc(around_midnight(second=second))["shifts"]]
    assert [f[:2] for f in found] == [s[:2] for s in spans]
    assert all(s[2] is None or f[2] == s[2] for f, s in zip(found, spans))


def test_the_overtime_of_the_joined_day():
    # 14 hours, a night's day of 7: two at 125%, five at 150%
    assert net(_calc(around_midnight()), "overtime") == pytest.approx(2 * 12.5 + 5 * 25)


def _records(*days, period=lambda d: "EP1"):
    return [DailyRecord(date=d, effective_period_id=period(d), is_work_day=True, shift_templates=[
        TimeRange(start_time=time(a), end_time=time(b)) for a, b in shifts]) for d, shifts in days]


def test_joined_shifts_stay_inside_a_day_and_a_period():
    first = date(2025, 2, 9)
    days = [(first + timedelta(days=k), [(6, 4)]) for k in range(4)]  # 22 hours a day, two hours between
    assert [s.start for s in assemble_shifts(_records(*days))] == [datetime(2025, 2, 9 + k, 6) for k in range(4)]
    two = [(first, [(15, 23)]), (first + timedelta(days=1), [(1, 7)])]
    assert len(assemble_shifts(_records(*two))) == 1
    by_day = _records(*two, period=lambda d: f"EP{d.day}")
    assert len(assemble_shifts(by_day)) == 2
    assert len(assemble_shifts(by_day, {"EP9": 50, "EP10": 50})) == 1  # the same wage: one work day
    assert len(assemble_shifts(by_day, {"EP9": 50, "EP10": 60})) == 2
    assert len(assemble_shifts(by_day, {"EP9": None, "EP10": None})) == 2  # assumed hours (averages)


# ---------------------------------------------------------------- lodging and travel
def lodging(start, end, *periods, industry="construction"):
    return _period_case(start, end, industry=industry, lodging_input={"periods": [
        {"id": f"l{i}", "start": a, "end": b, "pattern_type": kind, "cycle_weeks": 1,
         "visit_groups": [{"id": f"v{i}", "nights_per_visit": n, "count": 1}]}
        for i, (a, b, kind, n) in enumerate(periods)]},
        claim_document={"plaintiff_gender": "male", "defendant_gender": "female", "lodging_demand": "employer"})


def test_nights_of_a_week_cut_between_months():
    span = ("2020-01-05", "2023-12-30")  # 208 whole weeks
    s = _calc(lodging(*span, (*span, "weekly", 4)))
    assert s["rights_results"]["meal_allowance"]["grand_total_nights"] == 832
    one = ("2024-02-25", "2024-03-02")  # the work days in February, the Friday and Saturday in March
    s = _calc(lodging(*one, (*one, "weekly", 4)))
    assert s["rights_results"]["meal_allowance"]["grand_total_nights"] == 4


@pytest.mark.parametrize("periods, days", [
    # the lodging ends on the Sunday of the second week: one trip and four days from home
    ([("2024-01-07", "2024-01-14", "weekly", 4)], [2, 5, 5]),
    # it ends on the Tuesday: out on Sunday, back on Tuesday, two days from home
    ([("2024-01-07", "2024-01-16", "weekly", 4)], [2, 4, 5]),
    # it starts on the Wednesday
    ([("2024-01-17", "2024-01-27", "weekly", 4)], [5, 5, 2]),
    # touches the second week outside the work days only
    ([("2024-01-19", "2024-01-27", "weekly", 4)], [5, 5, 2]),
    # another lodging from the Wednesday: Sunday and Tuesday of the first, Wednesday and Thursday of the second
    ([("2024-01-07", "2024-01-16", "weekly", 4), ("2024-01-17", "2024-01-27", "weekly", 4)], [2, 4, 2]),
    # whole weeks: the formula, as before
    ([("2024-01-07", "2024-01-27", "weekly", 4)], [2, 2, 2]),
    ([("2024-01-07", "2024-01-27", "weekly", 2)], [4, 4, 4]),
])
@pytest.mark.parametrize("industry", ["construction", "general"])
def test_travel_in_a_week_lodged_in_part(periods, days, industry):
    s = _calc(lodging("2024-01-07", "2024-01-27", *periods, industry=industry))
    travel = s["rights_results"]["travel"]
    assert [w["travel_days"] for w in travel["weekly_detail"]] == days
    assert travel["grand_total_travel_days"] == sum(days)


# ---------------------------------------------------------------- holidays in a cut week
@pytest.mark.parametrize("work_days, paid", [([0, 1, 2, 3, 4, 5], True), ([0, 1, 2, 3, 4], False)])
def test_holiday_on_the_eve_of_rest_in_a_cut_week(work_days, paid):
    """Back at work on Wednesday 2.10.2024; Friday is the second day of Rosh Hashana."""
    c = _period_case("2023-01-01", "2024-12-31", wage=50, wage_type="hourly")
    c["employment_periods"] = [{"id": "a", "start": "2023-01-01", "end": "2024-06-30"}, {"id": "b", "start": "2024-10-02", "end": "2024-12-31"}]
    c["work_patterns"][0].update(work_days=work_days, default_shifts=[tr("08:00", "15:00")])
    found = [h for y in _calc(c)["rights_results"]["holidays"]["per_year"] for h in y["holidays"]]
    friday = next(h for h in found if h["gregorian_date"] == "2024-10-04")
    assert friday["entitled"] is paid


# ---------------------------------------------------------------- work that has not been done yet
def test_an_end_that_has_not_come():
    c = _period_case("2024-01-01", "2090-06-30", filing_date=None)
    today = date.today().isoformat()
    s = _calc(c)
    assert s["input_normalizations"] == [
        {"rule": "future_end", "field": "employment_periods", "entered": "2090-06-30", "used": today}]
    now = _period_case("2024-01-01", today, filing_date=None)
    assert s["claim_summary"]["per_right"] == _calc(now)["claim_summary"]["per_right"]


# ---------------------------------------------------------------- a minor's hour in the industry's minimum
@pytest.mark.parametrize("industry", ["construction", "cleaning"])
def test_a_minors_hour_is_the_same_for_every_wage(industry):
    def record(wage, kind):
        s = _calc(_born(_period_case("2026-01-01", "2026-03-31", industry=industry, wage=wage, wage_type=kind), "2009-06-01"))
        r = s["period_month_records"][0]
        month = r["tariff_monthly"] or r["industry_min_monthly"]
        shown = s["presentation"]["minimum_wages"][0]
        assert r["salary_hourly"] == pytest.approx(month / 173)
        assert shown["value"] == pytest.approx(month if kind == "monthly" else month / 173)
        return r["salary_hourly"]
    hours = [record(w, k) for w, k in ((26, "hourly"), (200, "daily"), (4500, "monthly"))]
    assert max(hours) - min(hours) < 1e-9


def test_an_adults_hour_stays_1_182():
    s = _calc(_period_case("2026-01-01", "2026-03-31", industry="construction", wage=26, wage_type="hourly"))
    r = s["period_month_records"][0]
    assert r["salary_hourly"] == pytest.approx(r["tariff_monthly"] / 182)


# ---------------------------------------------------------------- the claim's wording
def with_break(back):
    c = _period_case("2022-01-01", "2024-12-31")
    c["employment_periods"] = [{"id": "a", "start": "2022-01-01", "end": "2022-12-31"}, {"id": "b", "start": back, "end": "2024-12-31"}]
    return c


@pytest.mark.parametrize("back, leave", [("2023-07-01", True), ("2023-07-02", False)])
def test_a_break_of_more_than_half_a_year_is_not_a_leave(back, leave):
    text = claim_text(_calc(with_break(back)))
    assert ('הוצא התובע לחל"ת' in text) is leave
    assert ("חלה הפסקה בעבודתו של התובע" in text) is not leave


@pytest.mark.parametrize("end, near", [("2024-12-10", True), ("2025-01-31", False)])
def test_fired_after_11_months_cites_section_3(end, near):
    text = claim_text(_calc(_period_case("2024-01-01", end)))
    assert ("סעיף 3 לחוק, פיטורים סמוך לפני סוף שנת העבודה הראשונה" in text) is near


def permit_case(**claim):
    c = _period_case("2022-01-01", "2024-12-31", industry="construction", wage=50, wage_type="hourly")
    c["work_patterns"][0]["default_shifts"] = [tr("07:00", "17:00")]
    c["personal_details"]["residency"] = "palestinian"
    c["claim_document"].update(work_permit="with", **claim)
    return c


def test_the_report_is_not_relied_on_beside_the_claim_that_it_is_partial():
    relied, partial = 'מעיון בדו"חות אגף המת"ש', "דיווח חלקי"
    text = claim_text(_calc(permit_case(payslips="fictitious")))
    assert partial in text and relied not in text
    text = claim_text(_calc(permit_case(payslips="received")))
    assert partial not in text and relied in text


def test_not_all_until_the_deposits_are_entered():
    c = permit_case(payslips="received")
    text = claim_text(_calc(c))
    assert "[הפרשות לפיצויים]" in text and "תשלום עבור פיצויי פיטורים" in text
    assert "כל תשלום עבור פיצויי פיטורים" not in text
    c = _period_case("2022-01-01", "2024-12-31")
    assert "כל תשלום עבור פיצויי פיטורים" in claim_text(_calc(c))
