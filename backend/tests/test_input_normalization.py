"""Pipeline step 0a, input normalization (PIPELINE.md §שלב ⓪א)."""

import ast
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.input_normalization import normalize
from app.ssot import AlternativeInput, ClaimDocumentInput, LodgingInput, LodgingPeriod, SSOTInput
from tests.test_api import create_valid_input

LARGE = {"industry": {"employer_size": "large"}}


def rules(inp):
    return [(n.rule, n.field, n.entered, n.used) for n in normalize(inp)[1]]


def test_metal_with_more_than_20_workers():
    inp = SSOTInput(industry="metal", right_specific_inputs=LARGE)
    assert normalize(inp)[0].industry == "metal_large"
    assert rules(inp) == [("metal_large", "industry", "metal", "metal_large")]


@pytest.mark.parametrize("industry, specific", [
    ("metal", {}), ("metal", {"industry": {"employer_size": "small"}}), ("wood", LARGE),
])
def test_other_plants_keep_their_industry(industry, specific):
    inp = SSOTInput(industry=industry, right_specific_inputs=specific)
    assert normalize(inp) == (inp, [])


def test_gardening_by_the_general_law_only_in_the_alternative():
    inp = SSOTInput(industry="gardening", alternative=AlternativeInput(gardening_general_law=True))
    assert normalize(inp)[0].industry == "general"
    assert rules(inp) == [("gardening_general_law", "industry", "gardening", "general")]
    for other in (SSOTInput(industry="gardening"), SSOTInput(industry="gardening", alternative=AlternativeInput())):
        assert normalize(other) == (other, [])


@pytest.mark.parametrize("payslips", [None, "received", "fictitious"])
def test_no_permit_no_payslips(payslips):
    inp = SSOTInput(claim_document=ClaimDocumentInput(work_permit="without", payslips=payslips))
    assert normalize(inp)[0].claim_document.payslips == "none"
    assert rules(inp) == [("no_permit_no_payslips", "claim_document.payslips", payslips, "none")]


@pytest.mark.parametrize("permit", [None, "with", "bought"])
def test_payslips_as_entered_otherwise(permit):
    inp = SSOTInput(claim_document=ClaimDocumentInput(work_permit=permit, payslips="fictitious"))
    assert normalize(inp) == (inp, [])


def lodging(place):
    return SSOTInput(claim_document=ClaimDocumentInput(lodging_place=place),
                     lodging_input=LodgingInput(periods=[LodgingPeriod(id="l1")]))


def test_sleeping_at_home_drops_the_lodging_periods():
    assert normalize(lodging("home"))[0].lodging_input is None
    assert rules(lodging("home")) == [("sleeps_at_home", "lodging_input", 1, None)]


@pytest.mark.parametrize("place", [None, "sites", "employer_apartment", "own_apartment"])
def test_other_places_keep_the_lodging_periods(place):
    assert normalize(lodging(place)) == (lodging(place), [])


def all_three():
    return SSOTInput(industry="metal", right_specific_inputs=LARGE, lodging_input=LodgingInput(periods=[LodgingPeriod()]),
                     claim_document=ClaimDocumentInput(work_permit="without", lodging_place="home"))


def test_the_entered_input_is_not_modified_and_a_second_run_changes_nothing():
    inp = all_three()
    before = deepcopy(inp)
    result, applied = normalize(inp)
    assert inp == before and len(applied) == 3
    assert normalize(result) == (result, [])


def test_calculate_records_what_was_normalized():
    data = create_valid_input()
    data["industry"] = "metal"
    data["right_specific_inputs"] = LARGE
    ssot = TestClient(app).post("/calculate", json=data).json()["ssot"]
    assert ssot["input"]["industry"] == "metal_large"
    assert ssot["input_normalizations"] == [
        {"rule": "metal_large", "field": "industry", "entered": "metal", "used": "metal_large"}]


@pytest.mark.parametrize("period", [
    {"start": "", "end": "", "pattern_type": "weekly"},
    {"start": "2023-01-01", "end": "2023-02-01", "cycle_weeks": None, "visit_groups": [{"count": None}]},
])
def test_half_filled_lodging_periods_do_not_stop_a_worker_who_slept_at_home(period):
    data = create_valid_input()
    data["lodging_input"] = {"periods": [period]}
    data["claim_document"] = {"lodging_place": "home"}
    client = TestClient(app)
    r = client.post("/calculate", json=data)
    assert r.status_code == 200
    ssot = r.json()["ssot"]
    assert ssot["input"]["lodging_input"] is None
    assert ssot["input_normalizations"] == [
        {"rule": "sleeps_at_home", "field": "lodging_input", "entered": 1, "used": None}]
    data["claim_document"] = {"lodging_place": "sites"}
    assert client.post("/calculate", json=data).status_code == 400


def test_reading_the_input_holds_no_legal_rule():
    """The rules live in the pipeline only: the reader never compares these answers ("home" is
    checked only to tolerate half-filled periods, see read_lodging)."""
    folder = Path(__file__).resolve().parent.parent / "app" / "ssot_io"
    for path in folder.glob("*.py"):
        compared = {c.value for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                    if isinstance(n, ast.Compare) for c in n.comparators if isinstance(c, ast.Constant)}
        assert not compared & {"metal", "large", "without"}, path.name
