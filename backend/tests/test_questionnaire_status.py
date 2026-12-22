"""The questionnaire status panel in "קליטה" (docs/skills/intake-questionnaire, user 22.12.2026)."""

import json

import pytest

from app import case_transfer, cases, questionnaire_inbox
from app.questionnaire_inbox import InboxError
from app.questionnaire_status import status
from tests.test_questionnaire_import import ANSWERS

NAME = "פלוני אלמוני בן דוגמה"
OLD = "2025-10-05T08:00:00.000Z"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """(save the questionnaire file, open a client from it)"""
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "cases")
    folder = tmp_path / "drive"
    (folder / "לקוח").mkdir(parents=True)
    questionnaire_inbox.set_path(str(folder))
    file = folder / "לקוח" / "לקוח - שאלון קליטה.txt"

    def write(answers, **extra):
        file.write_text(json.dumps({"q": 1, "at": OLD, "a": answers, **extra}, ensure_ascii=False), encoding="utf-8")

    def take_in(answers, **extra):
        write(answers, **extra)
        rel = str(file.relative_to(folder))
        return case_transfer.import_case(questionnaire_inbox.read_file(rel), None, rel, None).case_id

    return write, take_in, file


def _without(*ids):
    return {k: v for k, v in ANSWERS.items() if k not in ids}


def _kinds(s):
    return [i["kind"] for i in s["items"]]


def test_a_full_questionnaire_is_complete(client):
    _, take_in, _ = client
    s = status(take_in(ANSWERS))
    assert (s["state"], s["items"], s["stale"], s["update"], s["from_folder"]) == ("complete", [], False, False, True)


def test_an_item_goes_away_when_the_answer_arrives(client):
    write, take_in, _ = client
    case_id = take_in(_without("salary_amount"), missing=["salary_amount"])
    s = status(case_id)
    assert s["state"] == "waiting" and s["stale"] and s["waiting_days"] >= 7 and _kinds(s) == ["missing"]
    write(ANSWERS)
    s = status(case_id)
    assert s["state"] == "complete" and s["items"] == [] and s["update"] is True


def test_a_red_flag_goes_away_when_the_form_has_the_detail(client):
    _, take_in, _ = client
    case_id = take_in(_without("employer_id", "end_month"))
    s = status(case_id)
    assert _kinds(s) == ["blocking", "blocking"]
    assert [i["question"] for i in s["items"]] == ["employer_id", "start_month"]
    data = cases.load_case(case_id).input
    data["defendant_details"]["id_number"] = "510000000"
    data["employment_periods"] = [{"id": "ep1", "start": "2022-03-01", "end": "2025-09-30"}]
    cases.save_case(case_id, data)
    assert status(case_id)["state"] == "complete"


def test_a_bad_answer_stays_open(client):
    _, take_in, _ = client
    items = status(take_in({**ANSWERS, "salary_amount": "400"}))["items"]
    assert [(i["kind"], i["question"]) for i in items] == [("bad_answer", "salary_amount")]


def test_asleep_and_handover(client):
    write, take_in, _ = client
    case_id = take_in(ANSWERS, sleep={"at": OLD, "reason": "תלושים"})
    s = status(case_id)
    assert (s["state"], s["asleep"], s["stale"]) == ("asleep", "תלושים", False)
    write(ANSWERS, handover="lawyer")
    assert status(case_id)["state"] == "handover"


def test_without_the_file_the_copy_in_the_client_is_used(client):
    write, take_in, file = client
    case_id = take_in(ANSWERS, sleep={"at": OLD, "reason": "תלושים"})
    write({**ANSWERS, "full_name": "אדם אחר", "id_number": "222"})     # another client's file in its place
    assert status(case_id)["from_folder"] is False
    file.unlink()
    s = status(case_id)
    assert s["from_folder"] is False and s["state"] == "asleep"


def test_only_reads(client):
    _, take_in, file = client
    case_id = take_in(ANSWERS)
    before = (file.read_bytes(), [p.name for p in file.parent.iterdir()], cases._case_path(case_id).read_bytes())
    status(case_id)
    assert before == (file.read_bytes(), [p.name for p in file.parent.iterdir()], cases._case_path(case_id).read_bytes())


def test_a_client_not_from_a_questionnaire_has_no_status(client):
    cases.save_case("manual", {"personal_details": {"first_name": "פלוני"}})
    with pytest.raises(InboxError):
        status("manual")
