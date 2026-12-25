"""Matters (תיקים): groups of clients kept in matters.json; client files are never rewritten."""

import pytest
from fastapi.testclient import TestClient

from app import cases, matters
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    return folder


def _input(first, defendant="חברה בע\"מ"):
    return {
        "case_metadata": {"case_name": first},
        "personal_details": {"first_name": first, "last_name": "חסן", "birth_year": 1980},
        "defendant_details": {"name": defendant, "id_number": "514"},
        "additional_defendants": [{"name": "משה", "role": "owner", "gender": "male"}],
        "industry": "construction",
        "district": "haifa",
        "rest_day": "saturday",
        "claim_document": {"defendant_gender": "female", "job_title": "טייח"},
        "employment_periods": [{"id": "e", "start": "2020-01-01", "end": "2021-01-01"}],
    }


def test_group_and_ungroup_keeps_client_files(cases_dir):
    cases.save_case("a", _input("אחמד"))
    cases.save_case("b", _input("מוחמד"))
    before = (cases_dir / "a.case").read_bytes()
    m = client.post("/matters", json={"name": "האחים חסן", "client_ids": ["a", "b"]}).json()
    listed = client.get("/matters").json()["matters"]
    assert [(x["name"], x["client_ids"]) for x in listed] == [("האחים חסן", ["a", "b"])]
    assert client.delete(f"/matters/{m['id']}").json()["success"]
    assert client.get("/matters").json()["matters"] == []
    assert (cases_dir / "a.case").read_bytes() == before
    assert {c.case_id for c in cases.list_cases()} == {"a", "b"}


def test_client_is_in_one_matter_only():
    cases.save_case("a", _input("אחמד"))
    m1 = matters.create_matter("1", ["a"])
    m2 = matters.create_matter("2")
    matters.add_client(m2["id"], "a")
    by_name = {m["name"]: m["client_ids"] for m in matters.list_matters()}
    assert by_name == {"1": [], "2": ["a"]}
    assert m1["id"] != m2["id"]


def test_deleting_a_client_takes_it_out_of_its_matter():
    cases.save_case("a", _input("אחמד"))
    cases.save_case("b", _input("מוחמד"))
    matters.create_matter("x", ["a", "b"])
    assert client.delete("/cases/a").json()["success"]
    assert matters.list_matters()[0]["client_ids"] == ["b"]


def test_new_client_in_matter_gets_shared_fields_only():
    cases.save_case("a", _input("אחמד"))
    m = matters.create_matter("x", ["a"])
    data = client.get(f"/matters/{m['id']}/new-client").json()["input"]
    assert data["defendant_details"]["name"] == "חברה בע\"מ"
    assert data["additional_defendants"][0]["name"] == "משה"
    assert data["industry"] == "construction" and data["district"] == "haifa"
    assert data["claim_document"] == {"defendant_gender": "female"}
    assert "personal_details" not in data and "employment_periods" not in data
    assert data["right_toggles"]["training_fund"] == {"enabled": True}


def test_new_client_in_a_large_metal_plant():
    big = {**_input("אחמד"), "industry": "metal", "right_specific_inputs": {"industry": {"employer_size": "large"}, "pension": {"x": 1}}}
    cases.save_case("a", big)
    m = matters.create_matter("x", ["a"])
    data = client.get(f"/matters/{m['id']}/new-client").json()["input"]
    assert data["right_specific_inputs"] == {"industry": {"employer_size": "large"}}


def test_first_save_puts_new_client_in_its_matter():
    m = matters.create_matter("x")
    r = client.post("/cases/save", json={"case_id": "c", "input": _input("עלי"), "matter_id": m["id"]}).json()
    assert r["success"]
    assert matters.list_matters()[0]["client_ids"] == ["c"]


def test_unknown_matter_is_404():
    assert client.put("/matters/nope", json={"name": "x"}).status_code == 404
