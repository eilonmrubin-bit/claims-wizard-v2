"""Layer 8 figures of the results screen (presentation/SKILL.md "מסך התוצאות", plan step 7)."""
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.presentation_screen import combine, month_status, tf_month_rate
from app.ssot import TrainingFundMonthDetail, TrainingFundSegment
from tests.qa_cases import make_case

client = TestClient(app)


def test_month_status_by_the_window_start():
    ws = date(2020, 3, 15)
    assert month_status((2020, 2), ws) == "excluded"
    assert month_status((2020, 3), ws) == "partial"
    assert month_status((2020, 4), ws) == "claimable"
    assert month_status((2020, 3), None) == "claimable"
    assert month_status((2020, 3), date(2020, 3, 1)) == "claimable"


def test_combine_statuses():
    assert combine([]) == "claimable"
    assert combine(["excluded", "excluded"]) == "excluded"
    assert combine(["excluded", "claimable"]) == "partial"


def test_training_fund_rate_of_a_split_month_by_days():
    m = TrainingFundMonthDetail(segments=[TrainingFundSegment(days=10, employer_rate=Decimal("0.025")),
                                          TrainingFundSegment(days=20, employer_rate=Decimal("0.075"))])
    assert tf_month_rate(m) == (Decimal("0.025") * 10 + Decimal("0.075") * 20) / 30


@pytest.mark.parametrize("i", range(0, 60, 4))
def test_year_rows_add_up_to_the_right(i):
    ssot = client.post("/calculate", json=make_case(i)).json()
    ssot = ssot.get("ssot", ssot)
    screen = ssot["presentation"]["screen"]
    per_right = ssot["limitation_results"]["per_right"]
    rr = ssot["rights_results"]
    for rid in ("pension", "vacation", "holidays"):  # the rights whose year rows show the claimed part
        if rid in screen and rid in per_right:
            claimed = sum(y["claimed"] for y in screen[rid]["years"])
            assert claimed == pytest.approx(per_right[rid]["claimable_amount"], abs=0.01), rid
    if "pension" in screen:
        total = sum(y["total"] for y in screen["pension"]["years"])
        assert total == pytest.approx(sum(m["month_value"] for m in rr["pension"]["months"]), abs=1e-6)
        assert screen["pension"]["expired_total"] == pytest.approx(
            sum(y["total"] for y in screen["pension"]["years"] if y["status"] == "excluded"), abs=1e-6)
    if "severance" in screen:
        sev = screen["severance"]
        assert sev["expired_total"] == pytest.approx(sum(y["total"] for y in sev["expired_years"]), abs=1e-6)


def test_limitation_by_right_totals():
    ssot = client.post("/calculate", json=make_case(7)).json()
    ssot = ssot.get("ssot", ssot)
    lbr = ssot["presentation"]["limitation_by_right"]
    shown = [r for r in ssot["claim_summary"]["per_right"] if r["show"] and r["full_amount"] > 0]
    assert lbr["total_full"] == pytest.approx(sum(r["full_amount"] for r in shown))
    assert lbr["total_expired"] == pytest.approx(lbr["total_full"] - lbr["total_after"])
    assert [r["right_id"] for r in lbr["rows"]] == [r["right_id"] for r in sorted(shown, key=lambda r: -r["full_amount"])]
    assert lbr["rows"][0]["bar_share"] == pytest.approx(1)
