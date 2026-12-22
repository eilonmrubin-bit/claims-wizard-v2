"""Required data (PIPELINE.md §נתוני חובה): never filled in silently, on any way to a result."""

from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.required_inputs import missing_required
from tests.qa_cases import REGRESSION_CASES, make_case

client = TestClient(app)

BIRTH = "יש להזין שנת לידה"
HOURS = "יש להזין ימי עבודה ושעות בדפוס עבודה 1."


def of_kind(kind):
    return next(c for c in map(make_case, range(400))
                if {p.get("pattern_type") for p in c["work_patterns"]} == {kind} and len(c["work_patterns"]) == 1
                and client.post("/calculate", json=c).status_code == 200)


def no_birth_year(c):
    c["personal_details"]["birth_year"] = 0


def no_shifts(c):
    c["work_patterns"][0].update(default_shifts=[], per_day=None)


def no_days(c):
    c["work_patterns"][0].update(work_days=[], per_day=None)


def errors(c):
    r = client.post("/calculate", json=c)
    assert r.status_code == 400, r.json()
    return [e["message"] for e in r.json()["detail"]["errors"]]


@pytest.mark.parametrize("value", [0, None, "", "x", "absent"])
def test_birth_year(value):
    c = of_kind("weekly_simple")
    if value == "absent":
        c["personal_details"].pop("birth_year")
    else:
        c["personal_details"]["birth_year"] = value
    assert any(BIRTH in m for m in errors(c))


@pytest.mark.parametrize("blank", [no_shifts, no_days])
def test_weekly_pattern_without_hours(blank):
    c = of_kind("weekly_simple")
    blank(c)
    assert errors(c) == [HOURS]


def test_day_type_without_hours_in_a_statistical_pattern():
    c = of_kind("statistical")
    for day in c["pattern_sources"][0]["level_c_data"]["day_types"]:
        day["hours"] = None
    errors(c)


def test_cycle():
    c = of_kind("cyclic")
    cycle = c["pattern_sources"][0]["level_b_data"]["cycle"]
    one_week_off = deepcopy(c)
    one_week_off["pattern_sources"][0]["level_b_data"]["cycle"][0].update(work_days=[], default_shifts=[], per_day={})
    assert len(cycle) > 1 and missing_required(one_week_off) == []
    for week in cycle:
        week.update(default_shifts=[], per_day={})
    assert errors(c) == [HOURS]


def test_everything_missing_is_listed_at_once():
    c = of_kind("weekly_simple")
    no_birth_year(c)
    no_shifts(c)
    found = errors(c)
    assert len(found) == 2 and BIRTH in found[0] and found[1] == HOURS


@pytest.mark.parametrize("stamp", ["current", "older"])
@pytest.mark.parametrize("endpoint", ["/export/claim", "/export/excel", "/export/excel/detailed"])
def test_documents_are_not_produced(endpoint, stamp):
    """Also from results saved before this rule, whichever version calculated them."""
    ssot = client.post("/calculate", json=of_kind("weekly_simple")).json()["ssot"]
    if stamp == "older":
        ssot["calc_stamp"] = "older"
    assert client.post(endpoint, json={"ssot": ssot}).status_code == 200
    no_birth_year(ssot["input"])
    r = client.post(endpoint, json={"ssot": ssot})
    assert r.status_code == 400 and BIRTH in r.json()["detail"]


def test_complete_cases_pass_before_and_after_the_calculation():
    """No false alarm: as the form sends them, and as the results keep them."""
    kinds = [of_kind(k) for k in ("weekly_simple", "cyclic", "statistical")]
    for c in [*kinds, *REGRESSION_CASES]:
        assert missing_required(c) == []
        assert missing_required(client.post("/calculate", json=c).json()["ssot"]["input"]) == []
    assert not any(missing_required(make_case(i)) for i in range(400))
