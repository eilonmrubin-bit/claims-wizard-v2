"""Job scope from the work pattern (docs/skills/job-scope/JOB_SCOPE_TEST_FIXTURES.md)."""
from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.job_scope import compute_pattern_scopes, run_job_scope
from app.ssot import DailyRecord, EffectivePeriod, MonthAggregate, TimeRange
from tests.qa_cases import REGRESSION_CASES


def _ep(ep_id, pattern_id):
    return EffectivePeriod(id=ep_id, start=YEAR[0], end=YEAR[1], work_pattern_id=pattern_id)


def _records(start, end, ep_id, workdays, hours_per_day, holidays=()):
    """Daily records; work on weekday() in workdays with a single shift of hours_per_day."""
    out = []
    d = start
    while d <= end:
        dr = DailyRecord(date=d, effective_period_id=ep_id)
        if d.weekday() in workdays and hours_per_day > 0:
            minutes = int(hours_per_day * 60)
            st = time(8, 0)
            en = time(8 + minutes // 60, minutes % 60)
            dr.is_work_day = True
            if d in holidays:
                dr.holiday_name = "חג"
                dr.holiday_pattern_hours = Decimal(str(hours_per_day))
            else:
                dr.shift_templates = [TimeRange(start_time=st, end_time=en)]
        out.append(dr)
        d += timedelta(days=1)
    return out


SUN_THU = {6, 0, 1, 2, 3}  # Python weekday(): Mon=0 .. Sun=6


def _scope(records, eps, month):
    scopes = compute_pattern_scopes(records, eps)
    ma = MonthAggregate(month=month)
    run_job_scope([ma], records, eps, scopes)
    return ma, scopes


# Patterns are spread over a year so the weekly average is stable
YEAR = (date(2024, 1, 1), date(2024, 12, 31))


def test_1_full_time():
    recs = _records(*YEAR, "ep1", SUN_THU, 8.4)
    ma, scopes = _scope(recs, [_ep("ep1", "p1")], (2024, 5))
    assert abs(scopes["p1"][0] - Decimal("42")) < Decimal("0.3")
    assert ma.job_scope == Decimal("1")


def test_2_part_time():
    recs = _records(*YEAR, "ep1", SUN_THU, 4.2)
    ma, _ = _scope(recs, [_ep("ep1", "p1")], (2024, 5))
    assert abs(ma.job_scope - Decimal("0.5")) < Decimal("0.005")


def test_3_capped():
    recs = _records(*YEAR, "ep1", {6, 0, 1, 2, 3, 4}, 9)
    ma, _ = _scope(recs, [_ep("ep1", "p1")], (2024, 5))
    assert ma.raw_scope == Decimal("1") and ma.job_scope == Decimal("1")


def test_4_no_pattern_hours():
    recs = _records(*YEAR, "ep1", set(), 0)
    ma, _ = _scope(recs, [_ep("ep1", "p1")], (2024, 5))
    assert ma.job_scope == Decimal("0")


def test_5_partial_month():
    recs = _records(date(2024, 3, 16), date(2024, 12, 31), "ep1", SUN_THU, 8.4)
    ma, _ = _scope(recs, [_ep("ep1", "p1")], (2024, 3))
    assert ma.employed_days == 16 and ma.days_in_month == 31
    assert abs(ma.job_scope - Decimal("16") / Decimal("31")) < Decimal("0.005")


def test_6_pattern_change_mid_month():
    a = _records(date(2024, 1, 1), date(2024, 4, 15), "ep1", SUN_THU, 8.4)
    b = _records(date(2024, 4, 16), date(2024, 8, 31), "ep2", SUN_THU, 4.2)
    ma, _ = _scope(a + b, [_ep("ep1", "full"), _ep("ep2", "half")], (2024, 4))
    assert abs(ma.job_scope - Decimal("0.75")) < Decimal("0.005")


def test_7_short_month_full_time():
    recs = _records(*YEAR, "ep1", SUN_THU, 8.4)
    ma, _ = _scope(recs, [_ep("ep1", "p1")], (2024, 2))
    assert ma.job_scope == Decimal("1")


def test_8_holiday_keeps_scope():
    hol = {date(2024, 4, 23), date(2024, 4, 29)}
    recs = _records(*YEAR, "ep1", SUN_THU, 8.4, holidays=hol)
    ma, _ = _scope(recs, [_ep("ep1", "p1")], (2024, 4))
    assert ma.job_scope == Decimal("1")


def _weekly_ep(ep_id="ep1", pattern_id="p1"):
    return EffectivePeriod(id=ep_id, start=YEAR[0], end=YEAR[1], work_pattern_id=pattern_id,
                           pattern_work_days=[0, 1, 2, 3, 4],
                           pattern_default_shifts=[TimeRange(start_time=time(8), end_time=time(12, 12))])


def test_9_weekly_pattern_without_a_whole_week():
    recs = _records(date(2024, 6, 2), date(2024, 6, 6), "ep1", SUN_THU, 4.2)
    ma, scopes = _scope(recs, [_weekly_ep()], (2024, 6))
    assert scopes["p1"] == (Decimal("21"), Decimal("0.5"))
    assert ma.job_scope == Decimal("2.5") / Decimal("30")


def test_cyclic_pattern_without_a_whole_week_is_by_its_days():
    recs = _records(date(2024, 6, 2), date(2024, 6, 6), "ep1", SUN_THU, 4.2)
    _, scopes = _scope(recs, [_ep("ep1", "p1")], (2024, 6))
    assert abs(scopes["p1"][0] - Decimal("29.4")) < Decimal("0.0001")


SHORT = [c for c in REGRESSION_CASES if c["case_metadata"]["case_name"].startswith("short pattern")]


@pytest.mark.parametrize("case", SHORT, ids=lambda c: c["case_metadata"]["case_name"])
def test_a_short_pattern_keeps_the_scope(case):
    """The same 21 weekly hours all along: every month is half-time by its employed days, one hourly
    wage, and no wage completion."""
    r = TestClient(app).post("/calculate", json=case)
    assert r.status_code == 200, r.text[:300]
    s = r.json()["ssot"]
    for m in s["month_aggregates"]:
        assert m["pattern_weekly_hours"] == pytest.approx(21)
        assert m["job_scope"] == pytest.approx(0.5 * m["employed_days"] / m["days_in_month"])
    assert len({round(p["salary_hourly"], 6) for p in s["period_month_records"]}) == 1
    completion = [float(p["full_amount"]) for p in s["claim_summary"]["per_right"] if p["right_id"] == "salary_completion"]
    assert sum(completion) == 0
