"""Unlawful deductions (docs/skills/unlawful-deductions/SKILL.md): the edge cases, the
anti-patterns, a regular path and one integration case."""

from datetime import date
from decimal import Decimal as D

from fastapi.testclient import TestClient

from app.main import app
from app.modules.unlawful_deductions import compute_unlawful_deductions
from tests.qa_cases import make_case

EMP = [(date(2023, 1, 15), date(2023, 6, 10))]


def test_regular_path_every_month_of_the_employment():
    r = compute_unlawful_deductions({"monthly_amount": 300, "start": "", "end": ""}, EMP)
    assert r.entitled and [m.month for m in r.monthly_breakdown] == [(2023, m) for m in range(1, 7)]
    assert r.grand_total == D(1800)


def test_partial_first_and_last_month_count_whole():
    # edge case 2: the deduction was made in the month, nominal amount
    r = compute_unlawful_deductions({"monthly_amount": 300}, EMP)
    assert r.monthly_breakdown[0].claim_amount == D(300) and r.monthly_breakdown[-1].claim_amount == D(300)


def test_range_outside_the_employment_has_no_months():
    # edge case 1
    r = compute_unlawful_deductions({"monthly_amount": 300, "start": "2024-01", "end": ""}, EMP)
    assert not r.entitled and r.grand_total == 0


def test_range_inside_the_employment():
    r = compute_unlawful_deductions({"monthly_amount": "450.5", "start": "2023-03", "end": "2023-04"}, EMP)
    assert [m.month for m in r.monthly_breakdown] == [(2023, 3), (2023, 4)] and r.grand_total == D("901.0")


def test_no_amount_is_not_a_right():
    assert not compute_unlawful_deductions({"monthly_amount": 0}, EMP).entitled
    assert not compute_unlawful_deductions(None, EMP).entitled


def test_integration_in_the_summary_and_layer8():
    case = make_case(2)
    case.setdefault("claim_document", {})["permit_deduction"] = {"monthly_amount": 200, "start": "", "end": "2024-06"}
    s = TestClient(app).post("/calculate", json=case).json()["ssot"]
    per = {p["right_id"]: p for p in s["claim_summary"]["per_right"]}
    ud = per["unlawful_deductions"]
    assert ud["full_amount"] == float(s["rights_results"]["unlawful_deductions"]["grand_total"])
    (line,) = s["presentation"]["rights"]["unlawful_deductions"]["groups"][0]["lines"]
    assert line["amount"] == ud["after_limitation"]
    assert s["limitation_results"]["wage_delay"]["per_right"].get("unlawful_deductions") in (None, "wage")
