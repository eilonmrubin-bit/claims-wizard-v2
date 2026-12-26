"""Shift supplement of a metal plant with more than 20 workers (industry-bonuses/SKILL.md §5)."""
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.qa_cases import _period_case, _shift_pattern

client = TestClient(app)
SPAN = ("2022-01-02", "2022-06-30")


def _case(begins: str, ends: str, breaks=(), size="large", shift_work=True, **kw) -> dict:
    c = _period_case(*SPAN, wage=kw.pop("wage", 40), wage_type=kw.pop("wage_type", "hourly"), industry=kw.pop("industry", "metal"),
                     right_specific_inputs={"industry": {"employer_size": size, "shift_work": shift_work}}, **kw)
    c["work_patterns"] = [_shift_pattern("wp0", *SPAN, begins, ends)]
    c["work_patterns"][0]["default_breaks"] = [{"start_time": a, "end_time": b} for a, b in breaks]
    return c


def _run(*a, **kw) -> dict:
    r = client.post("/calculate", json=_case(*a, **kw))
    assert r.status_code == 200, r.text
    return r.json()["ssot"]


def _hours_per_shift(*a, **kw) -> tuple[set[str], float]:
    """(kinds of shift, supplement hours of one shift). Sunday to Thursday: no rest-window hours."""
    rows = _run(*a, **kw)["rights_results"]["shift_supplement"]["monthly_breakdown"]
    n = sum(m["shifts"] for m in rows)
    return {m["basis"] for m in rows}, (sum(m["base"] for m in rows) / n if n else 0)


@pytest.mark.parametrize("begins, ends, kind, hours", [
    ("22:00:00", "06:00:00", "night_shift", 0.425 * (7 + 1.25)),            # 11.75625 with the pay of the hours
    ("21:00:00", "07:00:00", "night_shift", 0.425 * (7 + 2 * 1.25 + 1.5)),  # 15.675
    ("14:00:00", "00:00:00", "night_shift", 0.425 * (7 + 2 * 1.25 + 1.5)),  # two hours in the night: all the shift
    ("13:00:00", "23:00:00", "second_shift", 0.225 * (8 + 2 * 1.25)),       # 12.8625
    ("14:00:00", "22:00:00", "second_shift", 0.225 * 8),
    ("14:00:00", "21:30:00", "second_shift", 5 / 3),   # the order's shortened shift: 9:10 in all
    ("23:00:00", "05:30:00", "night_shift", 2.75),     # 9:15 in all
    ("04:00:00", "12:00:00", "night_shift", 0.425 * (7 + 1.25)),
])
def test_supplement_of_a_shift(begins, ends, kind, hours):
    kinds, per_shift = _hours_per_shift(begins, ends)
    assert kinds == {kind} and per_shift == pytest.approx(hours, abs=1e-6)


@pytest.mark.parametrize("begins, ends", [
    ("07:00:00", "19:00:00"),  # a day worker who stays is not on a second shift
    ("08:00:00", "16:00:00"),
    ("15:00:00", "22:00:00"),  # 7 hours: less than the order's shortened second shift
    ("00:00:00", "06:00:00"),  # 6 hours: less than the shortened night shift
])
def test_no_supplement(begins, ends):
    assert not _run(begins, ends)["rights_results"]["shift_supplement"]["entitled"]


@pytest.mark.parametrize("begins, ends, hours, days, kw", [
    ("01:00:00", "10:00:00", 0.425 * (7 + 2 * 1.25), [0, 1, 2, 3, 4], {"worked_on_holidays": True}),
    ("20:00:00", "07:00:00", 0.425 * (7 + 2 * 1.25 + 2 * 1.5), [0, 1, 5], {}),  # Friday night: the weekly rest
])
def test_overtime_on_a_holiday_or_in_the_weekly_rest(begins, ends, hours, days, kw):
    """The first two overtime hours count 125% there too, though the overtime itself is paid 200% (26.12.2026)."""
    c = {**_case(begins, ends), **kw}
    c["work_patterns"][0]["work_days"] = days
    s = client.post("/calculate", json=c).json()["ssot"]
    assert any(float(x["rest_window_ot_tier2_hours"]) > 0 for x in s["shifts"]), "no overtime in the rest window"
    rows = s["rights_results"]["shift_supplement"]["monthly_breakdown"]
    assert rows
    for m in rows:
        assert m["base"] / m["shifts"] == pytest.approx(hours, abs=1e-6), m["month"]


def test_breaks_are_not_working_hours():
    kinds, per_shift = _hours_per_shift("14:00:00", "22:30:00", breaks=[("18:00:00", "19:00:00")])
    assert kinds == {"second_shift"} and per_shift == pytest.approx(5 / 3, abs=1e-6)  # 8.5 less a break = 7.5


def test_only_in_metal_over_20_when_marked():
    night = ("22:00:00", "06:00:00")
    for kw in ({"size": "small"}, {"shift_work": False}, {"shift_work": None}, {"industry": "garages"},
               {"right_toggles": {"shift_supplement": {"enabled": False}}}):
        assert not _run(*night, **kw)["rights_results"]["shift_supplement"]["entitled"], kw


def test_overtime_is_not_claimed_twice():
    """Wage paid + overtime + supplement = the National rule: (hours × 1 / 1.25 / 1.5) × 142.5% of the wage."""
    with_it, without = _run("21:00:00", "07:00:00"), _run("21:00:00", "07:00:00", shift_work=False)
    assert with_it["rights_results"]["overtime"] == without["rights_results"]["overtime"]
    shifts = [s for s in with_it["shifts"]]
    n = len(shifts)
    supplement = with_it["rights_results"]["shift_supplement"]["grand_total"]
    wage = with_it["rights_results"]["shift_supplement"]["monthly_breakdown"][0]["rate"]
    overtime = sum(s["claim_amount"] for s in shifts)
    assert float(D(str(wage))) * 10 * n + overtime + supplement == pytest.approx(15.675 * wage * n, rel=1e-6)


def test_paid_sum_is_deducted_and_limitation_is_monthly():
    s = _run("22:00:00", "06:00:00", deductions_input={"shift_supplement": "1000"}, filing_date="2029-10-15")
    row = next(r for r in s["claim_summary"]["per_right"] if r["right_id"] == "shift_supplement")
    months = s["rights_results"]["shift_supplement"]["monthly_breakdown"]
    open_months = sum(m["claim_amount"] for m in months if tuple(m["month"]) >= (2022, 4))
    assert row["after_limitation"] == pytest.approx(open_months, abs=0.01)
    assert row["after_deductions"] == pytest.approx(open_months - 1000, abs=0.01)


def test_claim_check_reads_the_line_of_a_year():
    """A year's line has no multiplication: a wrong amount in it must still be caught."""
    from app.export.claim_check import check_claim
    from app.export.claim_docx import build_claim_docx_checked
    from tests.test_claim_consistency import _paras
    ssot = _run("22:00:00", "07:00:00")
    data, problems = build_claim_docx_checked(ssot)
    paras = _paras(data)
    i = next(i for i, p in enumerate(paras) if p.startswith("2022, ") and "משמרות לילה" in p)
    assert problems == [] and check_claim(paras, ssot) == []
    paras[i] = paras[i].rsplit(":", 1)[0] + ": 1.00 ₪"
    assert check_claim(paras, ssot)
