"""Right switches (right_toggles.<right>.enabled) and lodging / seniority input validation.

A right switched off is left out of limitation, deductions and the claim summary, the same
way for every right (travel / meal_allowance / vacation / pension / training fund already
did this; overtime, holidays, recreation and severance did not). Switching a right off must
not change the other rights' amounts.
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _input(industry: str = "general") -> dict:
    return {
        "case_metadata": {"case_name": "toggles"},
        "personal_details": {"birth_year": 1980},
        "employment_periods": [{"id": "ep1", "start": "2021-01-01", "end": "2023-12-31"}],
        "work_patterns": [{
            "id": "wp1", "start": "2021-01-01", "end": "2023-12-31",
            "work_days": [0, 1, 2, 3, 4, 5],
            "default_shifts": [{"start_time": "07:00:00", "end_time": "17:00:00"}],
            "default_breaks": [{"start_time": "12:00:00", "end_time": "12:30:00"}],
        }],
        "salary_tiers": [{
            "id": "st1", "start": "2021-01-01", "end": "2023-12-31",
            "amount": "45", "type": "hourly", "net_or_gross": "gross",
        }],
        "rest_day": "saturday",
        "district": "tel_aviv",
        "industry": industry,
        "filing_date": "2024-06-01",
        "termination_reason": "fired",
        "seniority_input": {"method": "prior_plus_pattern", "prior_months": 0},
        "right_toggles": {},
        "deductions_input": {},
        "right_specific_inputs": {},
    }


def _calc(data: dict) -> dict:
    response = client.post("/calculate", json=data)
    assert response.status_code == 200, response.text
    return response.json()["ssot"]


def _per_right(ssot: dict) -> dict[str, Decimal]:
    return {r["right_id"]: Decimal(str(r["after_deductions"])) for r in ssot["claim_summary"]["per_right"]}


@pytest.mark.parametrize("right_id", ["overtime", "holidays", "recreation", "severance"])
def test_switched_off_right_is_not_claimed_and_others_unchanged(right_id):
    base = _calc(_input())
    base_rights = _per_right(base)
    assert base_rights.get(right_id, Decimal("0")) > 0

    data = _input()
    data["right_toggles"] = {right_id: {"enabled": False}}
    off = _calc(data)
    off_rights = _per_right(off)

    assert right_id not in off_rights
    assert right_id not in off["limitation_results"]["per_right"]
    assert right_id not in off["deduction_results"]
    for other, amount in base_rights.items():
        if other != right_id:
            assert off_rights[other] == amount, other
    total_base = Decimal(str(base["claim_summary"]["total_after_deductions"]))
    total_off = Decimal(str(off["claim_summary"]["total_after_deductions"]))
    assert abs(total_base - total_off - base_rights[right_id]) < Decimal("0.0001")


def test_enabled_true_is_the_same_as_no_switch():
    data = _input()
    data["right_toggles"] = {r: {"enabled": True} for r in ("overtime", "holidays", "recreation", "severance")}
    assert _per_right(_calc(data)) == _per_right(_calc(_input()))


@pytest.mark.parametrize("right_id", ["overtime", "recreation"])
def test_cleaning_severance_and_training_fund_keep_their_components(right_id):
    """Cleaning severance includes overtime and recreation components (severance/SKILL.md);
    switching the overtime or recreation claim off must not change severance / training fund."""
    base = _calc(_input("cleaning"))
    data = _input("cleaning")
    data["right_toggles"] = {right_id: {"enabled": False}}
    off = _calc(data)

    assert Decimal(str(off["rights_results"]["severance"]["total_claim"])) == \
        Decimal(str(base["rights_results"]["severance"]["total_claim"]))
    base_tf = base["rights_results"]["training_fund"]
    off_tf = off["rights_results"]["training_fund"]
    assert Decimal(str(off_tf["claim_before_deductions"])) == Decimal(str(base_tf["claim_before_deductions"]))
    assert right_id not in _per_right(off)


def test_recreation_switched_off_keeps_years_for_audit():
    data = _input()
    data["right_toggles"] = {"recreation": {"enabled": False}}
    rec = _calc(data)["rights_results"]["recreation"]
    assert rec["entitled"] is False
    assert rec["not_entitled_reason"] == "disabled"
    assert rec["years"]


# =============================================================================
# Lodging validation (meal-allowance/SKILL.md §3: "Periods must not overlap")
# =============================================================================


def _lodging_input(periods: list[dict]) -> dict:
    data = _input("construction")
    data["work_patterns"][0]["work_days"] = [0, 1, 2, 3, 4]
    data["lodging_input"] = {"periods": [
        {"id": f"lp{i}", "snap_to": None, "snap_ref_id": None, "cycle_weeks": 1, **p}
        for i, p in enumerate(periods)
    ]}
    return data


def _weekly(start, end, nights, count=1, cycle_weeks=1):
    return {"start": start, "end": end, "pattern_type": "weekly", "cycle_weeks": cycle_weeks,
            "visit_groups": [{"id": "vg", "nights_per_visit": nights, "count": count}]}


def test_overlapping_lodging_periods_are_rejected():
    data = _lodging_input([
        _weekly("2023-01-01", "2023-12-31", 4),
        _weekly("2023-06-01", "2024-03-31", 4),
    ])
    response = client.post("/calculate", json=data)
    assert response.status_code == 400
    messages = [e["message"] for e in response.json()["detail"]["errors"]]
    assert "יש חפיפה בין תקופת לינה 1 לתקופת לינה 2, מ-01.06.2023 עד 31.12.2023." in messages


def test_adjacent_lodging_periods_are_accepted():
    data = _lodging_input([
        _weekly("2021-01-01", "2022-12-31", 4),
        _weekly("2023-01-01", "2023-12-31", 3),
    ])
    assert client.post("/calculate", json=data).status_code == 200


def test_lodging_nights_above_work_days_are_rejected():
    data = _lodging_input([_weekly("2023-01-01", "2023-12-31", 7)])
    response = client.post("/calculate", json=data)
    assert response.status_code == 400
    errors = response.json()["detail"]["errors"]
    assert errors[0]["type"] == "lodging_nights_exceed_work_days"
    assert errors[0]["message"].startswith("בתקופת לינה 1 יש 7 לילות לשבוע")


def test_lodging_nights_per_cycle_compare_to_cycle_work_days():
    # 2-week cycle with a 5-day week: up to 10 nights per cycle
    ok = _lodging_input([_weekly("2023-01-01", "2023-12-31", 10, cycle_weeks=2)])
    assert client.post("/calculate", json=ok).status_code == 200
    bad = _lodging_input([_weekly("2023-01-01", "2023-12-31", 11, cycle_weeks=2)])
    assert client.post("/calculate", json=bad).status_code == 400


# =============================================================================
# Seniority method ב: total below defendant months is a validation error
# (seniority/SKILL.md: "If total < at_defendant → validation error")
# =============================================================================


def test_total_industry_seniority_below_defendant_months_is_a_400_with_hebrew_message():
    data = _input()
    data["seniority_input"] = {"method": "total_plus_pattern", "total_industry_months": 0}
    response = client.post("/calculate", json=data)
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["phase"] == "seniority"
    message = detail["errors"][0]["message"]
    assert "לא יכול להיות קטן" in message
    assert "שגיאה פנימית" not in message
