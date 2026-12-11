"""Intake data (input.intake) from an external intake tool, e.g. the WhatsApp bot.

The field is optional, kept as is in the case file, and never read by the calculation
(ssot SKILL: "intake").
"""

import json

import pytest
from fastapi.testclient import TestClient

from app import __version__, case_transfer, cases
from app.main import app
from tests.test_api import create_valid_input

# The example from the intake bot's request
INTAKE = {
    "source": "whatsapp_bot",
    "collected_at": "2026-12-11T13:00:00",
    "evidence": [{"topic": "salary", "description": "תלוש שכר מרץ 2022", "file_name": "payslip_2022_03.pdf",
                  "covers_from": "2022-03-01", "covers_to": "2022-03-31"}],
    "unproven_claims": [{"topic": "work_hours", "claim": "עבד 06:00-17:00 בשנת 2023", "reason": "אין דוח נוכחות"}],
    "flags": [
        {"severity": "red", "type": "employer_unidentified", "text": "אין ח.פ./ת\"ז למעסיק"},
        {"severity": "yellow", "type": "salary_change_no_date", "text": "שינוי שכר ללא תאריך מדויק"},
    ],
    "transcript_he_url": None,
}


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    case_transfer._staged.clear()
    return folder


def test_imported_intake_is_kept_in_the_case_file():
    inp = {**create_valid_input(), "intake": INTAKE}
    content = json.dumps({"version": __version__, "input": inp}, ensure_ascii=False)
    result = case_transfer.import_case(content)
    assert result.status == "imported"
    loaded = cases.load_case(result.case_id)
    assert loaded.success
    assert loaded.input["intake"] == INTAKE


def test_saving_again_keeps_intake():
    inp = {**create_valid_input(), "intake": INTAKE}
    cases.save_case("c1", inp)
    assert cases.load_case("c1").input["intake"] == INTAKE


def test_case_without_intake_unchanged():
    inp = create_valid_input()
    cases.save_case("c2", inp)
    assert "intake" not in cases.load_case("c2").input


def test_intake_does_not_change_the_calculation():
    client = TestClient(app)
    plain = client.post("/calculate", json=create_valid_input())
    with_intake = client.post("/calculate", json={**create_valid_input(), "intake": INTAKE})
    assert plain.status_code == with_intake.status_code == 200
    assert plain.json()["ssot"]["claim_summary"] == with_intake.json()["ssot"]["claim_summary"]
