"""Exports are built only from results of the current calculation (architecture review, 21.12.2026).

/calculate stamps its SSOT with the calculation's fingerprint (calc_stamp). An export whose SSOT
carries another stamp, or none (a case saved before an update), is calculated again from its own
input; when that is impossible the export is refused with a Hebrew message.
"""

from fastapi.testclient import TestClient

from app.api.exports import _export_ssot
from app.calc_fingerprint import calc_stamp
from app.main import app
from tests.qa_cases import REGRESSION_CASES

client = TestClient(app)


def _ssot() -> dict:
    r = client.post("/calculate", json=REGRESSION_CASES[0])
    assert r.status_code == 200
    return r.json()["ssot"]


def test_calculate_stamps_the_ssot():
    assert _ssot()["calc_stamp"] == calc_stamp()


def test_current_results_are_used_as_sent():
    s = _ssot()
    payload = {"ssot": s}
    assert _export_ssot(payload) is s


def test_results_of_another_calculation_are_recalculated():
    s = _ssot()
    stale = {**s, "calc_stamp": "an older calculation",
             "claim_summary": {**s["claim_summary"], "total_after_deductions": "1"}}
    payload = {"ssot": stale}
    fresh = _export_ssot(payload)
    assert fresh["calc_stamp"] == calc_stamp()
    assert fresh["claim_summary"]["total_after_deductions"] == s["claim_summary"]["total_after_deductions"]
    assert payload["ssot"] is fresh


def test_unstamped_results_are_recalculated():
    s = _ssot()
    s.pop("calc_stamp")
    assert _export_ssot({"ssot": s})["calc_stamp"] == calc_stamp()


def test_results_that_cannot_be_recalculated_are_refused():
    s = _ssot()
    bad = {**s, "calc_stamp": "old", "input": {**s["input"], "employment_periods": "broken"}}
    r = client.post("/export/claim", json={"ssot": bad})
    assert r.status_code == 400
    assert "גרסה קודמת" in r.json()["detail"]


def test_a_form_change_the_calculation_reads_is_recalculated():
    """The screen sends the form's claim_document as it is now (withCurrentDetails) without
    calculating again. The permit deduction there is a calculated right (unlawful-deductions
    SKILL): an export with a deduction added after the calculation must include it."""
    s = _ssot()
    assert "unlawful_deductions" not in {p["right_id"] for p in s["claim_summary"]["per_right"]
                                         if float(p.get("after_deductions") or 0) > 0}
    cd = {**(s["input"].get("claim_document") or {}),
          "permit_deduction": {"monthly_amount": 300, "start": "", "end": ""}}
    payload = {"ssot": {**s, "input": {**s["input"], "claim_document": cd}}}
    fresh = _export_ssot(payload)
    assert fresh is not s and fresh["input_key"] != s["input_key"]
    rows = {p["right_id"]: p for p in fresh["claim_summary"]["per_right"]}
    assert float(rows["unlawful_deductions"]["after_deductions"]) > 0


def test_the_input_key_survives_the_round_trip():
    """Results sent back unchanged (through JSON, as the screen keeps them) are not calculated again."""
    import json
    s = json.loads(json.dumps(_ssot()))
    assert _export_ssot({"ssot": s}) is s
