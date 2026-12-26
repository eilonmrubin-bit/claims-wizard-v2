"""Tests for salary completion (docs/skills/salary-completion/SKILL.md)."""
from copy import deepcopy
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.salary_completion import compute_salary_completion
from app.ssot import PeriodMonthRecord, SalaryType
from tests.qa_cases import REGRESSION_CASES, _period_case, make_case

client = TestClient(app)
GLOBAL_CASES = [c for c in REGRESSION_CASES if c["case_metadata"]["case_name"].startswith("global below the minimum")]


def _pmr(month, gross, minimum, reg, ot, typ=SalaryType.HOURLY, hourly=None):
    applied = gross < minimum
    eff = minimum if applied else gross
    return PeriodMonthRecord(
        effective_period_id="ep1", month=month, salary_input_type=typ,
        salary_gross_amount=gross, minimum_applied=applied,
        minimum_gap=(minimum - gross) if applied else Decimal("0"), effective_amount=eff,
        salary_hourly=hourly if hourly is not None else eff,
        total_regular_hours=reg, total_ot_hours=ot,
    )


def test_gap_on_all_hours_including_ot():
    """30 ₪/h vs 35 minimum, 180 regular + 10 OT → 5 × 190."""
    r = compute_salary_completion([_pmr((2024, 1), Decimal("30"), Decimal("35"), Decimal("180"), Decimal("10"))], [])
    assert r.entitled
    assert r.grand_total == Decimal("950")
    assert r.monthly_breakdown[0].hourly_gap == Decimal("5")


def test_monthly_input_gap_converted_to_hourly():
    """Monthly 5,460 vs 6,370 minimum: hourly gap = 910 / 182 = 5."""
    eff = Decimal("6370")
    p = _pmr((2024, 1), Decimal("5460"), eff, Decimal("182"), Decimal("0"),
             typ=SalaryType.MONTHLY, hourly=eff / Decimal("182"))
    r = compute_salary_completion([p], [])
    assert r.grand_total == Decimal("910")


def test_no_gap_and_toggle():
    above = _pmr((2024, 1), Decimal("40"), Decimal("35"), Decimal("100"), Decimal("0"))
    assert compute_salary_completion([above], []).entitled is False
    below = _pmr((2024, 1), Decimal("30"), Decimal("35"), Decimal("100"), Decimal("0"))
    assert compute_salary_completion([below], [], right_enabled=False).grand_total == Decimal("0")


# ---- 24.12.2026: the gap on overtime hours claimed in full was claimed twice (global pay) ----

def _ssot(case: dict) -> dict:
    r = client.post("/calculate", json=case)
    assert r.status_code == 200, r.text[:300]
    return r.json()["ssot"]


def _rows(s: dict) -> list[tuple[tuple, dict]]:
    return [((sh["effective_period_id"], tuple(sh["assigned_month"])), row)
            for sh in s["shifts"] if sh.get("assigned_day") for row in sh["pricing_breakdown"] or []]


def _total(s: dict, right: str) -> float:
    return next((float(x["full_amount"]) for x in s["claim_summary"]["per_right"] if x["right_id"] == right), 0.0)


def _every_hour_once(s: dict) -> int:
    """An hour is in the completion or claimed in full in overtime, never in both. Returns the months checked."""
    worked, in_full = {}, {}
    for key, row in _rows(s):
        worked[key] = worked.get(key, 0) + float(row["hours"])
        if row["unpaid_base"]:
            in_full[key] = in_full.get(key, 0) + float(row["hours"])
    months = (s["rights_results"].get("salary_completion") or {}).get("monthly_breakdown") or []
    for m in months:
        key = (m["effective_period_id"], tuple(m["month"]))
        due = worked.get(key, 0) - in_full.get(key, 0) + float(m["holiday_hours"])
        assert float(m["hours"]) == pytest.approx(due, abs=1e-6), key
        assert float(m["unpaid_hours"]) == pytest.approx(in_full.get(key, 0), abs=1e-6), key
    return len(months)


def test_golden_monthly_global_june_2023():
    """3,000 ₪ a month, 5 days × 10 h, June 2023 (21 days). Paid 16.48 an hour, minimum 30.61, gap 14.13.
    21 × 8.4 = 176.4 regular hours; the 33.6 overtime hours are claimed in full in overtime."""
    case = next(c for c in GLOBAL_CASES if c["case_metadata"]["case_name"].endswith("monthly 3000, 5 days"))
    s = _ssot(case)
    m = next(m for m in s["rights_results"]["salary_completion"]["monthly_breakdown"] if tuple(m["month"]) == (2023, 6))
    gap = (5571.75 - 3000) / 182
    assert float(m["hourly_gap"]) == pytest.approx(gap, abs=1e-6)
    assert (float(m["hours"]), float(m["unpaid_hours"])) == (pytest.approx(176.4), pytest.approx(33.6))
    assert float(m["claim_amount"]) == pytest.approx(2492.62, abs=0.005)  # 2,967.40 before: 474.78 claimed twice


@pytest.mark.parametrize("case", GLOBAL_CASES, ids=[c["case_metadata"]["case_name"] for c in GLOBAL_CASES])
def test_global_pay_differs_by_what_was_paid(case):
    """The same case, global against not global. The overtime hours are the same; the only difference is
    that in global pay their base was never paid. So the claim grows by those hours × the wage actually
    paid for an hour (the minimum less the gap), whatever the minimum is."""
    glob = _ssot(case)
    assert _every_hour_once(glob) > 0
    other = deepcopy(case)
    for t in other["salary_tiers"]:
        t["is_global"] = False
    plain = _ssot(other)
    assert _every_hour_once(plain) > 0
    gaps = {(m["effective_period_id"], tuple(m["month"])): float(m["hourly_gap"])
            for m in glob["rights_results"]["salary_completion"]["monthly_breakdown"]}
    paid = sum(float(row["hours"]) * (float(row["hourly_wage"]) - gaps.get(key, 0))
               for key, row in _rows(glob) if row["unpaid_base"])
    assert paid > 0
    diff = sum(_total(glob, r) - _total(plain, r) for r in ("overtime", "salary_completion"))
    assert diff == pytest.approx(paid, abs=0.05)


@pytest.mark.parametrize("i", range(0, 60, 3))
def test_every_hour_once_in_generated_cases(i):
    case = make_case(i)
    for t in case["salary_tiers"]:  # below the minimum, global in half of the cases
        t["amount"], t["is_global"] = str(float(t["amount"]) * 0.4), i % 2 == 0
    assert _every_hour_once(_ssot(case)) > 0


def test_alternative_premium_only_counts_every_hour():
    """The premium only = the base is treated as paid: the gap is due on every hour, as when not global."""
    case = deepcopy(GLOBAL_CASES[0]) | {"alternative": {"claim_scope": "premium_only"}}
    s = _ssot(case)
    plain = deepcopy(GLOBAL_CASES[0])
    plain["salary_tiers"][0]["is_global"] = False
    for right in ("overtime", "salary_completion"):
        assert _total(s, right) == pytest.approx(_total(_ssot(plain), right), abs=0.05)


# ---- 25.12.2026: a monthly wage is completed up to the full minimum, holidays included ----

def _april(**kw) -> tuple[dict, dict]:
    """April 2024 (minimum 5,880.02): the first and the seventh day of Passover on work days."""
    case = _period_case("2023-01-01", "2024-12-31", birth_year=1985, **kw)
    ssot = _ssot(case)
    row = next(m for m in ssot["rights_results"]["salary_completion"]["monthly_breakdown"] if m["month"] == [2024, 4])
    return row, ssot


def test_a_holiday_inside_a_monthly_wage_is_completed_too():
    row, ssot = _april(wage=5000)
    days = [h for h in ssot["pattern_holidays"] if h["date"].startswith("2024-04")]
    assert days and row["holiday_hours"] == pytest.approx(8.4 * len(days))
    worked = next(p for p in ssot["period_month_records"] if p["month"] == [2024, 4])
    assert row["hours"] == pytest.approx(worked["total_regular_hours"] + worked["total_ot_hours"] + row["holiday_hours"])
    assert row["claim_amount"] == pytest.approx(880.02 / 182 * row["hours"], rel=1e-4)


@pytest.mark.parametrize("wage, kind", [(25, "hourly"), (200, "daily"), (200, "per_shift")])
def test_a_wage_that_does_not_cover_the_holiday_is_as_before(wage, kind):
    assert _april(wage=wage, wage_type=kind)[0]["holiday_hours"] == 0


def test_a_holiday_deducted_from_the_monthly_wage_is_not_completed():
    case = _period_case("2023-01-01", "2024-12-31", birth_year=1985, wage=5000)
    case["salary_tiers"][0] |= {"absence_deduction": True, "absence_divisor_days": "21.67"}
    rows = _ssot(case)["rights_results"]["salary_completion"]["monthly_breakdown"]
    assert rows and all(m["holiday_hours"] == 0 for m in rows)


def test_a_long_or_a_short_day_of_a_holiday():
    """Up to a legal full day; a shorter pattern day by its own hours."""
    for end, hours in (("19:00:00", 8.4), ("12:00:00", 4)):
        case = _period_case("2024-04-01", "2024-04-30", birth_year=1985, wage=2000)
        case["work_patterns"][0]["default_shifts"] = [{"start_time": "08:00:00", "end_time": end}]
        ssot = _ssot(case)
        n = len(ssot["pattern_holidays"])
        rows = ssot["rights_results"]["salary_completion"]["monthly_breakdown"]
        assert n and sum(m["holiday_hours"] for m in rows) == pytest.approx(hours * n)
