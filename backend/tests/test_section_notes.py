"""Notes of the form sections: kept by section, and never part of the calculation."""
import copy

from fastapi.testclient import TestClient

from app.main import app
from app.ssot_io.read_input import read_ssot_input
from app.ssot_io.serialize import serialize_dataclass

from .qa_cases import REGRESSION_CASES

client = TestClient(app)


def _with_notes(notes):
    case = copy.deepcopy(REGRESSION_CASES[0])
    case["case_metadata"]["section_notes"] = notes
    return case


def test_kept_by_section():
    data = serialize_dataclass(read_ssot_input(_with_notes({"salary": "הערה", "patterns": " "})))
    assert data["case_metadata"]["section_notes"] == {"salary": "הערה"}


def test_missing_or_bad_notes_are_empty():
    for bad in (None, "x", [1], {"salary": 3}):
        assert read_ssot_input(_with_notes(bad)).case_metadata.section_notes == {}


def test_do_not_change_the_calculation():
    def amounts(case):
        ssot = client.post("/calculate", json=case).json()["ssot"]
        return {key: value for key, value in ssot.items() if key not in ("input", "input_key")}
    assert amounts(_with_notes({"salary": "הערה"})) == amounts(_with_notes({}))
