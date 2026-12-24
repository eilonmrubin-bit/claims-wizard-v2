"""The page "שאלון קליטה": status and entering answers (docs/skills/intake-questionnaire, user 22.12.2026)."""

import json

import pytest
from fastapi.testclient import TestClient

from app import case_transfer, cases, questionnaire_inbox, questionnaire_status, questionnaire_sync
from app.main import app
from app.questionnaire_answer import enter
from app.questionnaire_import import build_input
from app.questionnaire_inbox import InboxError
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


def _handled(client_input):
    """The client after the user marked every yellow flag as handled."""
    for f in (client_input.get("intake") or {}).get("flags") or []:
        if f["severity"] == "yellow":
            f["handled"] = True
    return client_input


def status(case_id):
    return questionnaire_status.status(_handled(cases.load_case(case_id).input))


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
    assert [i["question"] for i in s["items"]] == ["employer_id", "end_month"]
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


# ---- entering an answer beside an open item (app/questionnaire_answer.py) ----


def _load(case_id):
    return cases.load_case(case_id).input


def _open(client_input):
    return [i["question"] for i in questionnaire_status.status(client_input)["items"]]


def test_an_entered_answer_fills_the_same_fields_as_the_questionnaire(client):
    """Entering what was missing gives the same form as a questionnaire that had it all along."""
    write, take_in, file = client
    gone = ("employer_id", "birth_year", "end_month", "salary_amount", "work_days")
    data = _load(take_in({**_without(*gone), "travel_cost": "60 שקל"}, missing=list(gone[1:])))
    before = file.read_bytes()
    assert set(_open(data)) == {*gone, "travel_cost"}
    for qid in (*gone, "travel_cost"):
        data = enter(data, qid, ANSWERS[qid])
        assert qid not in _open(data)
    assert questionnaire_status.status(_handled(data))["state"] == "complete"
    assert file.read_bytes() == before
    full = build_input({"q": 1, "at": OLD, "a": ANSWERS})
    for key in ("personal_details", "defendant_details", "employment_periods", "work_patterns", "salary_tiers"):
        assert {k: data[key][k] for k in full[key]} == full[key] if isinstance(full[key], dict) else data[key] == full[key]
    assert data["claim_document"]["home_travel_cost"] == "60"
    assert [f for f in data["intake"]["flags"] if f["severity"] == "red"] == []


def test_a_detail_filled_by_hand_closes_the_item_and_is_never_overwritten(client):
    _, take_in, _ = client
    data = _load(take_in(_without("birth_year"), missing=["birth_year"]))
    data["personal_details"]["birth_year"] = 1970
    assert _open(data) == []
    with pytest.raises(InboxError):
        enter(data, "birth_year", 1985)


def test_an_empty_number_field_of_the_form_is_filled(client):
    _, take_in, _ = client
    data = _load(take_in(_without("birth_year"), missing=["birth_year"]))
    data["personal_details"]["birth_year"] = 0           # how the form keeps an empty year
    assert enter(data, "birth_year", 1985)["personal_details"]["birth_year"] == 1985


def test_an_answer_without_a_field_is_added_to_the_notes(client):
    _, take_in, _ = client
    data = _load(take_in(_without("driver")))
    data["case_metadata"]["notes"] = "הערה שלי"
    assert enter(data, "driver", "נהג לדוגמה")["case_metadata"]["notes"] == "הערה שלי\nהנהג שהסיע לעבודה: נהג לדוגמה"


@pytest.mark.parametrize("question, value", [
    ("salary_amount", "400"), ("birth_year", None), ("full_name", "  "), ("gender", "x"), ("no_such_question", "x"),
    ("birth_year", 19), ("salary_amount", 0), ("end_month", "0202-05")])
def test_an_answer_not_in_the_format_is_refused(client, question, value):
    _, take_in, _ = client
    data = _load(take_in(_without("birth_year")))
    with pytest.raises(InboxError):
        enter(data, question, value)


def test_a_later_update_from_the_staffer_keeps_what_the_lawyer_entered(client):
    write, take_in, file = client
    case_id = take_in(_without("birth_year", "residence"), missing=["birth_year"])
    cases.save_case(case_id, enter(_load(case_id), "birth_year", 1985))
    write(_without("birth_year"), missing=["birth_year"])
    questionnaire_sync.apply(case_id, "לקוח/לקוח - שאלון קליטה.txt", ["residence"])
    data = _load(case_id)
    assert data["personal_details"]["birth_year"] == 1985 and data["claim_document"]["plaintiff_residence"] == "חברון"
    assert questionnaire_status.status(_handled(data))["state"] == "complete"


def test_status_and_answer_endpoints(client):
    _, take_in, _ = client
    api = TestClient(app)
    data = _load(take_in(_without("birth_year"), missing=["birth_year"]))
    item = api.post("/questionnaires/case-status", json={"input": data}).json()["items"][0]
    assert (item["question"], item["input"]["type"]) == ("birth_year", "number")
    data = api.post("/questionnaires/case-answer", json={"input": data, "question": "birth_year", "value": 1985}).json()["input"]
    assert api.post("/questionnaires/case-status", json={"input": data}).json()["items"] == []
    assert api.post("/questionnaires/case-answer", json={"input": data, "question": "x", "value": 1}).status_code == 400
