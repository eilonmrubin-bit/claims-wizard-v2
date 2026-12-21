"""Intake questionnaire (questionnaire/) → a new client (app/questionnaire_import.py).

The client is fictitious. Skill: docs/skills/intake-questionnaire/SKILL.md
"""

import base64
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import case_transfer, cases
from app.main import app
from app.questionnaire_import import build_input, questionnaire_case, read_questionnaire

QUESTIONS = Path(__file__).resolve().parents[2] / "questionnaire" / "questions.json"
IMPORTER = Path(__file__).resolve().parents[1] / "app" / "questionnaire_import.py"

ANSWERS = {
    "full_name": "פלוני אלמוני בן דוגמה", "id_number": "000000018", "birth_year": 1985, "gender": "male",
    "residence": "חברון", "employer_name": "בנייה לדוגמה בע\"מ", "employer_id": "510000000",
    "employer_address": "רחוב הדוגמה 1, ירושלים", "settlement": True, "same_payer": True,
    "industry": "construction", "job_title": "טפסן",
    "start_month": "2022-03", "still_working": False, "end_month": "2025-09", "long_break": False,
    "work_days": [0, 1, 2, 3, 4, 5], "start_time": "06:30", "end_time": "17:00",
    "friday_different": True, "friday_start": "06:30", "friday_end": "13:00", "break_minutes": 30,
    "friday_break_minutes": 15,
    "nights": False, "hours_changed": False,
    "salary_type": "daily", "salary_amount": 400, "long_day_paid": "same", "salary_changed": True,
    "salary_changes": "מינואר 2024 קיבל 450 ליום", "payment_method": "cash", "unpaid": True, "unpaid_amount": 2400,
    "home_daily": False, "lodging_place": "sites", "return_frequency": "weekly", "travel_cost": 60,
    "work_permit": "with", "payslips": "fictitious", "contract": "hebrew_only",
    "end_reason": "fired", "end_payment": True, "end_payment_amount": 3000, "holidays_worked": False,
    "notice_given": False, "hearing": False, "intermediary": True, "intermediary_details": "כוח אדם לדוגמה בע\"מ", "pension_before": False,
    "work_phone": "050-0000000 סלקום", "speaks_hebrew": False, "employer_phone": "02-0000000",
    "friday_pay_different": True, "friday_pay": "200 ש\"ח", "ot_premium_paid": True,
    "ot_premium_details": "מהשעה 16:00, 10 ש\"ח לשעה", "home_days": "שישי ושבת", "lodging_paid": 300,
    "slept_with_unpermitted": True, "driver": "נהג לדוגמה",
}


def message(answers: dict, lang: str = "ar") -> str:
    """The WhatsApp message the questionnaire page builds (questionnaire/app.js)."""
    payload = {"q": 1, "lang": lang, "staff": False, "at": "2025-10-05T08:00:00.000Z", "a": answers}
    token = base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode().rstrip("=")
    return f"שאלון קליטה\nשם מלא: {answers.get('full_name', '')}\n\n#שאלון:{token}"


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    case_transfer._staged.clear()
    return folder


def test_every_question_is_handled_by_the_importer():
    """The questionnaire and the wizard are one unit: no question the importer ignores."""
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    source = IMPORTER.read_text(encoding="utf-8")
    ids = [q["id"] for s in questions["sections"] for q in s["questions"]]
    assert len(ids) == len(set(ids))
    missing = [i for i in ids if not re.search(rf'["\']{i}["\']', source)]
    assert missing == []


def test_permit_deduction_is_flagged_as_unlawful_deduction():
    """User 21.12.2026: permit cost deducted from wages = unlawful deduction, its own cause."""
    answers = dict(ANSWERS, work_permit="bought", permit_deducted=True, permit_deduction_amount=500,
                   permit_deduction_from="2022-07")
    flags = build_input(read_questionnaire(message(answers)))["intake"]["flags"]
    text = next(f["text"] for f in flags if "היתר העבודה" in f["text"])
    assert "500.00 ₪ לחודש, מ-07.2022 עד סוף העבודה" in text and "ניכויים שלא כדין" in text
    inp = build_input(read_questionnaire(message(answers)))
    end = inp["employment_periods"][0]["end"][:7]
    assert inp["claim_document"]["permit_deduction"] == {"monthly_amount": 500, "start": "2022-07", "end": end}
    assert "permit_deduction" not in build_input(read_questionnaire(message(ANSWERS)))["claim_document"]


def test_message_is_read_from_pasted_text_and_raw_json():
    msg = message(ANSWERS)
    assert read_questionnaire(msg)["a"]["full_name"] == ANSWERS["full_name"]
    assert read_questionnaire(json.dumps({"q": 1, "a": {"full_name": "x"}}))["a"] == {"full_name": "x"}
    assert read_questionnaire("סתם טקסט") is None
    assert read_questionnaire("#שאלון:not-base64!!") is None


def test_regular_path_fills_the_form():
    inp = build_input(read_questionnaire(message(ANSWERS)))
    assert inp["personal_details"] == {
        "first_name": "פלוני", "last_name": "דוגמה", "id_number": "000000018",
        "birth_year": 1985, "residency": "area",
    }
    assert inp["defendant_details"]["id_number"] == "510000000"
    assert inp["employment_periods"] == [{"id": "ep1", "start": "2022-03-01", "end": "2025-09-30"}]
    wp = inp["work_patterns"][0]
    assert wp["work_days"] == [0, 1, 2, 3, 4, 5]
    assert wp["per_day"]["5"]["shifts"] == [{"start_time": "06:30:00", "end_time": "13:00:00", "break_minutes": 15}]
    assert wp["per_day"]["0"]["shifts"][0]["end_time"] == "17:00:00"
    assert inp["salary_tiers"] == [{"id": "st1", "start": "2022-03-01", "end": "2025-09-30", "amount": "400",
                                    "type": "daily", "net_or_gross": "net", "is_global": True}]
    assert inp["industry"] == "construction"
    assert inp["termination_reason"] == "fired"
    assert inp["seniority_input"]["prior_months"] == 0
    assert inp["deductions_input"] == {"severance": "3000"}
    claim = inp["claim_document"]
    assert claim["payslips"] == "fictitious"
    assert claim["contract_hebrew_only"] is True
    assert claim["lodging_place"] == "sites"
    assert claim["manual_items"] == {"unpaid_wages": "2400"}
    assert "no_prior_notice" not in claim and "no_hearing" not in claim  # defaults: no notice, no hearing
    texts = [f["text"] for f in inp["intake"]["flags"]]
    assert any("מדרגות שכר" in t for t in texts)
    assert any("תקופות הלינה" in t for t in texts)
    assert any("חברת כוח אדם" in t for t in texts)
    assert "שינויים בשכר: מינואר 2024 קיבל 450 ליום" in inp["case_metadata"]["notes"]
    assert any("לנכות" in t for t in texts)  # overtime premium paid
    notes = inp["case_metadata"]["notes"]
    for line in ("טלפון המעסיק: 02-0000000", "לא דובר עברית", "שילם על הלינה: 300 ₪ לחודש",
                 "ישנו איתו עובדים מהשטחים בלי היתר", "הנהג שהסיע לעבודה: נהג לדוגמה", "ימי היציאה הביתה: שישי ושבת"):
        assert line in notes


def test_edge_cases_flag_instead_of_guessing():
    a = {"full_name": "דוגמה", "industry": "wood", "employer_over_20": True, "still_working": False,
         "end_reason": "resigned", "resign_reason": "pay_cut", "work_permit": "without", "payslips": "received",
         "start_month": "2024-13", "end_month": "2024-02"}
    inp = build_input(read_questionnaire(message(a, lang="he")))
    assert inp["industry"] == "wood_large"
    assert inp["termination_reason"] == "resigned"  # dismissal-by-resignation is the lawyer's call
    assert inp["claim_document"]["payslips"] == "none"  # no permit = no payslips
    assert inp["employment_periods"] == [] and inp["salary_tiers"] == []
    flags = {f["severity"] + ":" + f["text"] for f in inp["intake"]["flags"]}
    assert any(f.startswith("red:חסרים תאריך התחלה") for f in flags)
    assert any(f.startswith("red:חסר מספר החברה") for f in flags)
    assert any("התפטרות בדין מפוטר" in f for f in flags)
    assert any("תושב ישראל" in f for f in flags)


def test_import_saves_a_new_client_that_calculates():
    result = case_transfer.import_case(message(ANSWERS))
    assert result.status == "imported"
    saved = json.loads(cases._case_path(result.case_id).read_text(encoding="utf-8"))
    assert saved["input"]["intake"]["source"] == "questionnaire"
    # A new client starts with this computer's defaults, saved in the client (user, 21.12.2026)
    assert saved["input"]["claim_document"]["manual_items"]["notice_law"] == 15000
    assert saved["input"]["personal_details"]["net_to_gross_method"] == "brackets"
    # The same message again opens the same client
    assert case_transfer.import_case(message(ANSWERS)).status == "exists"
    inp = {**saved["input"], "district": "jerusalem", "filing_date": "2025-12-01"}
    r = TestClient(app).post("/calculate", json=inp)
    assert r.status_code == 200, r.text
    assert r.json().get("success", True) is not False


def test_not_a_questionnaire_is_refused():
    assert questionnaire_case("{}") is None
    assert case_transfer.import_case("שלום").status == "invalid"


# ---- שאלונים חדשים: the synced Drive folder (app/questionnaire_inbox.py) ----


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))
    folder = tmp_path / "drive" / "תיקים חדשים להכנה"
    client = folder / "פלוני אלמוני 000000018"
    client.mkdir(parents=True)
    (client / "פלוני אלמוני - שאלון קליטה.txt").write_text(message(ANSWERS), encoding="utf-8")
    (client / "תז פלוני.jpg").write_bytes(b"\xff\xd8")           # other files are ignored
    other = folder / "לקוח אחר"
    other.mkdir()
    (other / "לקוח אחר - שאלון קליטה.txt").write_text(message({"full_name": "לקוח אחר"}), encoding="utf-8")
    deep = client / "a" / "b"
    deep.mkdir(parents=True)
    (deep / "x - שאלון קליטה.txt").write_text(message({"full_name": "עמוק"}), encoding="utf-8")
    return folder


def test_inbox_lists_new_questionnaires_and_marks_imported_ones(inbox):
    api = TestClient(app)
    assert api.get("/questionnaires/inbox").json() == {"path": "", "exists": False, "items": []}
    listed = api.put("/questionnaires/inbox", json={"path": str(inbox)}).json()
    assert listed["exists"] is True
    by_name = {i["name"]: i for i in listed["items"]}
    assert set(by_name) == {"פלוני אלמוני בן דוגמה", "לקוח אחר"}  # deeper than client folder: not read
    assert not any(i["in_wizard"] for i in listed["items"])

    first = by_name["פלוני אלמוני בן דוגמה"]
    r = api.post("/questionnaires/inbox/import", json={"file": first["file"]}).json()
    assert r["status"] == "imported"
    after = {i["name"]: i["in_wizard"] for i in api.get("/questionnaires/inbox").json()["items"]}
    assert after == {"פלוני אלמוני בן דוגמה": True, "לקוח אחר": False}


def test_inbox_matching_by_id_then_name():
    from app.questionnaire_inbox import is_known
    clients = [("000000018", "פלוני"), ("", "אלמונית")]
    assert is_known("000000018", "שם אחר", clients)
    assert not is_known("123456782", "פלוני", clients)   # different ID: a different person
    assert is_known("", "פלוני", clients)                 # no ID in the questionnaire: by name
    assert is_known("123456782", "אלמונית", clients)      # saved client has no ID: by name


def test_inbox_matching_against_lawpalace_clients():
    from app.questionnaire_inbox import in_lawpalace
    clients = [(frozenset({"18"}), frozenset({"פלוני", "אלמוני"})),
               (frozenset(), frozenset({"אלמונית", "פלונית", "בת", "דוגמה"}))]
    assert in_lawpalace("000000018", "שם אחר", clients)        # ID, leading zeros ignored
    assert not in_lawpalace("123456782", "אלמוני פלוני", clients)  # different ID: a different person
    assert in_lawpalace("", "אלמוני פלוני", clients)            # no ID: same words, any order
    assert in_lawpalace("123456782", "פלונית אלמונית", clients)  # client has no ID: by name
    assert not in_lawpalace("", "פלונית", clients)              # one word is not enough
    assert not in_lawpalace("", "פלונית כהן", clients)


def test_inbox_marks_clients_found_in_lawpalace(inbox, monkeypatch):
    from app.hub import lawpalace
    monkeypatch.setattr(lawpalace, "clients", lambda: [(frozenset(), frozenset({"לקוח", "אחר"}))])
    api = TestClient(app)
    items = api.put("/questionnaires/inbox", json={"path": str(inbox)}).json()["items"]
    assert {i["name"]: i["in_lawpalace"] for i in items} == {"פלוני אלמוני בן דוגמה": False, "לקוח אחר": True}


def test_inbox_summary_is_in_hebrew_with_arabic_text_marked(inbox):
    """User 21.12.2026: whoever prepares the claim reads the answers in Hebrew."""
    from app.questionnaire_summary import summary
    s = summary({"lang": "ar", "a": {"full_name": "פלוני", "work_days": [0, 5], "home_daily": False,
                                      "start_month": "2022-07", "notes": "اشتغلت كثير"}})
    rows = {r["q"]: r for sec in s["sections"] for r in sec["rows"]}
    assert s["lang"] == "ערבית" and s["to_translate"] == 1
    assert any(r["a"] == "ראשון, שישי" for r in rows.values())
    assert any(r["a"] == "לא" for r in rows.values()) and any(r["a"] == "07.2022" for r in rows.values())
    assert [r for r in rows.values() if r["arabic"]][0]["a"] == "اشتغلت كثير"
    partial = summary({"a": {"full_name": "פלוני"}, "missing": ["birth_year"]})
    assert partial["missing"] == 1 and partial["sections"][0]["title"] == "חסר בשאלון"
    assert partial["sections"][0]["rows"][0] == {"q": "שנת לידה", "a": "לא נענתה", "arabic": False}
    api = TestClient(app)
    first = api.put("/questionnaires/inbox", json={"path": str(inbox)}).json()["items"][0]
    out = api.get("/questionnaires/inbox/summary", params={"file": first["file"]}).json()
    assert out["sections"] and all("q" in r for sec in out["sections"] for r in sec["rows"])
    assert api.get("/questionnaires/inbox/summary", params={"file": "../x - שאלון קליטה.txt"}).status_code == 400


def test_inbox_refuses_files_outside_the_folder(inbox, tmp_path):
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    (tmp_path / "secret - שאלון קליטה.txt").write_text(message(ANSWERS), encoding="utf-8")
    for bad in ("../secret - שאלון קליטה.txt", "פלוני אלמוני 000000018/תז פלוני.jpg"):
        r = api.post("/questionnaires/inbox/import", json={"file": bad}).json()
        assert r["status"] == "invalid"


def test_four_part_name_keeps_first_and_family_name():
    """User, 21.12.2026: the claim names the first name and the fourth (family) name."""
    inp = build_input({"q": 1, "a": {"full_name": "פלוני  בן  אלמוני דוגמה"}})
    assert (inp["personal_details"]["first_name"], inp["personal_details"]["last_name"]) == ("פלוני", "דוגמה")
    assert any("השם המלא בשאלון" in f["text"] for f in inp["intake"]["flags"])
    inp = build_input({"q": 1, "a": {"full_name": "פלוני בן אלמוני אבו דוגמה"}})
    assert inp["personal_details"]["last_name"] == "אבו דוגמה"
    inp = build_input({"q": 1, "a": {"full_name": "פלוני אלמוני דוגמה"}})
    assert (inp["personal_details"]["first_name"], inp["personal_details"]["last_name"]) == ("פלוני", "אלמוני דוגמה")
    assert not any("השם המלא בשאלון" in f["text"] for f in inp["intake"]["flags"])


def test_payslips_default_to_none():
    """User, 21.12.2026: no answer about payslips = he got none."""
    for answers in ({"work_permit": "with"}, {"work_permit": "bought"}, {}):
        assert build_input({"q": 1, "a": answers})["claim_document"]["payslips"] == "none"
    assert build_input({"q": 1, "a": {"work_permit": "with", "payslips": "received"}})["claim_document"]["payslips"] == "received"


def test_handover_to_the_lawyer_is_listed_flagged_and_can_be_continued(inbox):
    """User 21.12.2026: the staffer hands a Hebrew-speaking client over to the lawyer through Drive;
    the wizard lists it as "להמשך אצל חנוך", gives its text to the in-wizard questionnaire, and
    the import keeps a flag."""
    payload = {"q": 1, "lang": "he", "staff": True, "at": "2026-12-21T08:00:00.000Z",
               "a": {"full_name": "לקוח מועבר"}, "missing": ["birth_year", "gender"], "handover": "lawyer"}
    token = base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode().rstrip("=")
    text = f"שאלון קליטה\nלהמשך אצל חנוך: לקוח דובר עברית\n\n#שאלון:{token}"
    folder = inbox / "לקוח מועבר"
    folder.mkdir()
    (folder / "לקוח מועבר - שאלון קליטה.txt").write_text(text, encoding="utf-8")
    api = TestClient(app)
    items = {i["name"]: i for i in api.put("/questionnaires/inbox", json={"path": str(inbox)}).json()["items"]}
    moved = items["לקוח מועבר"]
    assert moved["handover"] is True and moved["missing"] == 2
    assert items["לקוח אחר"]["handover"] is False and items["לקוח אחר"]["missing"] == 0
    assert api.get("/questionnaires/inbox/file", params={"file": moved["file"]}).json()["text"] == text
    assert api.get("/questionnaires/inbox/file", params={"file": "../x - שאלון קליטה.txt"}).status_code == 400
    flags = [f["text"] for f in build_input(read_questionnaire(text))["intake"]["flags"]]
    assert any("להמשך הקליטה אצל חנוך" in f for f in flags)


def test_wizard_questionnaire_page_is_the_embedded_staff_page():
    html = TestClient(app).get("/questionnaires/page").json()["html"]
    assert "window.QUESTIONNAIRE_EMBED = true" in html and "window.QUESTIONNAIRE_STAFF = true" in html
    assert '<script src="app.js">' not in html and "questionnaire-import" in html
    assert "</script>" not in html.split("window.QUESTIONNAIRE_DATA = ", 1)[1].split(";</script>", 1)[0]


def test_send_questionnaire_to_a_client_on_whatsapp(tmp_path, monkeypatch):
    """User 21.12.2026: from the wizard, send the questionnaire to a client's WhatsApp. The office
    numbers stay in this computer's settings (never in the public repository)."""
    from app import questionnaire_send, winpaths
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))
    monkeypatch.setattr(winpaths, "exports_dir", lambda: tmp_path / "docs")
    monkeypatch.setattr(winpaths, "show_in_explorer", lambda p: True)
    opened = []
    monkeypatch.setattr(questionnaire_send.webbrowser, "open", opened.append)
    up = {"ok": False}
    monkeypatch.setattr(questionnaire_send, "page_is_up", lambda url: up["ok"])
    assert questionnaire_send.international("059-1234567") == "970591234567"   # Palestinian network
    assert questionnaire_send.international("050-1234567") == "972501234567"
    assert questionnaire_send.international("+972 50 123 4567") == "972501234567"
    assert questionnaire_send.international("123") == ""
    api = TestClient(app)
    assert api.post("/questionnaires/send", json={"phone": "0501234567"}).status_code == 400  # no office numbers yet
    assert api.put("/questionnaires/send-settings", json={"send": [{"to": "12"}]}).status_code == 400
    saved = api.put("/questionnaires/send-settings", json={"send": [{"to": "050-0000000", "ar": "نسرين"}, {"to": ""}]}).json()
    assert saved == {"send": [{"to": "972500000000", "ar": "نسرين", "he": "نسرين"}],
                     "page_url": questionnaire_send.DEFAULT_PAGE}

    out = api.post("/questionnaires/send", json={"phone": "059-1234567"}).json()
    # the web page does not answer (not published yet): the file is prepared instead of a dead link
    assert out["link"] == "" and out["chat"].startswith("https://wa.me/970591234567?text=") and opened == [out["chat"]]
    page = Path(out["file"]).read_text(encoding="utf-8")
    assert '"to": "972500000000"' in page and "window.QUESTIONNAIRE_STAFF = true" not in page and '<html lang="ar"' in page

    up["ok"] = True
    api.put("/questionnaires/send-settings", json={"send": saved["send"], "page_url": "https://example.org/q/"})
    out = api.post("/questionnaires/send", json={"phone": "0501234567"}).json()
    assert out["file"] == "" and out["link"].startswith("https://example.org/q/?send=972500000000~")
    assert "example.org" in out["chat"]
    assert api.put("/questionnaires/send-settings", json={"page_url": "http://x"}).status_code == 400


def test_staffer_update_status_file_and_request_to_complete(inbox, monkeypatch):
    """User 21.12.2026 (approved plan): a newer questionnaire of a client already taken in is an
    update the user approves answer by answer (his own edits stay); the wizard writes a status
    file in the client's Drive folder; a request to complete reaches the staffer."""
    from app import questionnaire_sync
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    item = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    case_id = api.post("/questionnaires/inbox/import", json={"file": item["file"]}).json()["case_id"]
    status = inbox / "לקוח אחר" / questionnaire_sync.STATUS_FILE
    assert "נקלט לאשף" in status.read_text(encoding="utf-8")
    item = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    assert item["in_wizard"] and item["case_id"] == case_id and item["from_questionnaire"] and not item["update"]

    # the user fixes something himself
    loaded = cases.load_case(case_id)
    own = loaded.input
    own["claim_document"] = {**(own.get("claim_document") or {}), "plaintiff_residence": "תוקן ע\"י חנוך"}
    cases.save_case(case_id, own)

    # the staffer uploads a newer version: birth year added, residence added
    (inbox / "לקוח אחר" / "לקוח אחר - שאלון קליטה.txt").write_text(
        message({"full_name": "לקוח אחר", "birth_year": 1985, "residence": "שכם"}), encoding="utf-8")
    item = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    assert item["update"] is True
    changes = api.get("/questionnaires/inbox/changes", params={"file": item["file"]}).json()["changes"]
    assert {c["id"] for c in changes} == {"birth_year", "residence"} and all(c["added"] for c in changes)

    # only the birth year is approved: the residence the user typed stays
    api.post("/questionnaires/inbox/update", json={"file": item["file"], "accept": ["birth_year"]})
    after = cases.load_case(case_id).input
    assert after["personal_details"]["birth_year"] == 1985
    assert after["claim_document"]["plaintiff_residence"] == "תוקן ע\"י חנוך"
    item = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    assert item["update"] is False                       # seen: not offered again
    assert "עודכן מהשאלון" in status.read_text(encoding="utf-8")

    # request to complete: kept on the client, in the status file, and a message her file reads
    info = api.get("/questionnaires/ask-info", params={"case_id": case_id}).json()
    assert any(i["id"] == "employer_name" for s in info["sections"] for i in s["items"])
    monkeypatch.setattr("webbrowser.open", lambda url: True)
    out = api.post("/questionnaires/ask", json={"case_id": case_id, "ids": ["employer_name"], "note": "דחוף",
                                                "to": "050-0000000"}).json()
    assert out["chat"].startswith("https://wa.me/972500000000?text=") and questionnaire_sync.TASK_MARK in out["text"]
    text = status.read_text(encoding="utf-8")
    assert "חנוך מבקש להשלים" in text and "הערה: דחוף" in text
    assert api.get("/questionnaires/inbox").json()["items"]
    assert next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")["asked"] == 1

    # a claim exported for the client: the date goes to the status file
    questionnaire_sync.claim_prepared(cases.load_case(case_id).input)
    assert "כתב תביעה הוכן" in status.read_text(encoding="utf-8")


def test_ready_stale_and_asleep_questionnaires(inbox):
    """User 21.12.2026: signal a questionnaire ready for preparing the claim (no missing answer,
    no red flag), warn about an incomplete one waiting long, and put one to sleep until the client
    brings what is missing; new answers wake it."""
    from app import questionnaire_sync
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    items = {i["name"]: i for i in api.get("/questionnaires/inbox").json()["items"]}
    full, partial = items["פלוני אלמוני בן דוגמה"], items["לקוח אחר"]
    assert full["ready"] is True and full["blocking"] == [] and not full["stale"]
    assert partial["ready"] is False and partial["blocking"]          # no employer ID, no dates
    assert partial["stale"] is True and partial["waiting_days"] >= 7  # completed 5.10.2025

    out = api.post("/questionnaires/inbox/sleep", json={"file": partial["file"], "reason": "זיהוי הנתבע"}).json()
    assert out["asleep"]["reason"] == "זיהוי הנתבע"
    partial = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    assert partial["asleep"]["reason"] == "זיהוי הנתבע" and partial["stale"] is False
    status = inbox / "לקוח אחר" / questionnaire_sync.STATUS_FILE
    assert "מורדם באשף" in status.read_text(encoding="utf-8")

    # the client brought the employer's ID: the questionnaire wakes by itself
    (inbox / "לקוח אחר" / "לקוח אחר - שאלון קליטה.txt").write_text(
        message({"full_name": "לקוח אחר", "employer_id": "510000000"}), encoding="utf-8")
    partial = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    assert partial["asleep"] is None and partial["woke"] is True

    api.post("/questionnaires/inbox/sleep", json={"file": partial["file"], "wake": True})
    partial = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == "לקוח אחר")
    assert partial["asleep"] is None and partial["woke"] is False


def test_staffer_sleep_in_her_file_is_shown():
    from app.questionnaire_waiting import sleep_of
    assert sleep_of("x.txt", {"a": {}, "sleep": {"at": "2026-12-21T10:00:00Z", "reason": "תלושים"}}) == {
        "at": "2026-12-21", "reason": "תלושים", "by": "staff"}


def test_intake_folder_is_found_without_settings(tmp_path, monkeypatch):
    """User 21.12.2026: no trip to Settings; the wizard finds "תיקים חדשים להכנה" in the synced
    Drive by itself and remembers it."""
    from app import questionnaire_inbox
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))
    drive = tmp_path / "G" / "האחסון שלי"
    folder = drive / "משרד" / "קליטה" / questionnaire_inbox.FOLDER_NAME
    (folder / "לקוח").mkdir(parents=True)
    (folder / "לקוח" / "לקוח - שאלון קליטה.txt").write_text(message(ANSWERS), encoding="utf-8")
    assert questionnaire_inbox.detect([tmp_path / "nothing", drive]) == str(folder)
    monkeypatch.setattr(questionnaire_inbox, "_drive_roots", lambda: [drive])
    monkeypatch.setattr(questionnaire_inbox, "_detect_tried", False)
    listed = TestClient(app).get("/questionnaires/inbox").json()
    assert listed["path"] == str(folder) and listed["exists"] and questionnaire_inbox.get_path() == str(folder)
    assert listed["items"][0]["brief"] == "בנייה, 2022 עד 2025"


def test_new_client_details_are_proposed_and_confirmed(inbox):
    """User 21.12.2026: the wizard proposes the client's name, ID and defendant from the
    questionnaire; the user confirms or corrects them before the client opens. The questionnaire
    stays visible beside the form (case-summary)."""
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    item = next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["id_number"] == "000000018")
    preview = api.post("/questionnaires/preview", json={"file": item["file"]}).json()
    d = preview["details"]
    assert (d["first_name"], d["last_name"], d["id_number"]) == ("פלוני", "דוגמה", "000000018")
    assert d["defendant_name"] == "בנייה לדוגמה בע\"מ" and d["defendant_id"] == "510000000"
    assert preview["existing_case_id"] is None and "#שאלון:" in preview["content"]

    corrected = {**d, "last_name": "בן דוגמה", "defendant_name": "בנייה לדוגמה 2020 בע\"מ"}
    result = api.post("/cases/import", json={"content": preview["content"], "questionnaire_file": item["file"],
                                             "details": corrected}).json()
    saved = cases.load_case(result["case_id"]).input
    assert saved["personal_details"]["last_name"] == "בן דוגמה"
    assert saved["defendant_details"]["name"] == "בנייה לדוגמה 2020 בע\"מ"

    panel = api.get("/questionnaires/case-summary", params={"case_id": result["case_id"]}).json()
    assert panel["name"] == "פלוני אלמוני בן דוגמה" and panel["sections"][0]["id"] == "personal"
    birth = next(r for r in panel["sections"][0]["rows"] if r["q"] == "שנת לידה")
    assert birth["a"] == "1985" and not birth["open"] and not birth["mixed"]
    rows = [r for sec in panel["sections"] for r in sec["rows"]]
    changes = next(r for r in rows if r["a"] == "מינואר 2024 קיבל 450 ליום")
    assert changes["open"] is True                       # free text: marked for attention
    ot = next(r for r in rows if "10 ש\"ח לשעה" in r["a"])
    assert ot["open"] is True
    again = api.post("/questionnaires/preview", json={"file": item["file"]}).json()
    assert again["existing_case_id"] == result["case_id"]


def test_long_days_enter_the_low_side_and_the_claim_gets_the_full_version():
    """User 21.12.2026 (צופאן): the form gets the low side (fewest days, earliest end time), the claim
    states the plaintiff's range ("לגרסת התובע, לכל הפחות 2-3 ימים בשבוע עבד עד השעה 20:00-21:00")."""
    answers = dict(ANSWERS, long_days=True, long_days_min=2, long_days_max=3,
                   long_end_from="20:00", long_end_to="21:00")
    inp = build_input(read_questionnaire(message(answers)))
    per_day = inp["work_patterns"][0]["per_day"]
    ends = {d: v["shifts"][0]["end_time"][:5] for d, v in per_day.items()}
    assert ends == {"0": "20:00", "1": "20:00", "2": "17:00", "3": "17:00", "4": "17:00", "5": "13:00"}
    assert inp["claim_document"]["hours_full_version"] == "לכל הפחות 2-3 ימים בשבוע עבד עד השעה 20:00-21:00"
    flag = next(f["text"] for f in inp["intake"]["flags"] if "הצד הנמוך" in f["text"])
    assert "2 ימים בשבוע (ראשון, שני) עד השעה 20:00" in flag
    # one bound only, a woman: no range, feminine verb
    one = dict(answers, long_days_max=None, long_end_to=None, long_days_min=1, gender="female")
    cd = build_input(read_questionnaire(message(one)))["claim_document"]
    assert cd["hours_full_version"] == "לכל הפחות יום אחד בשבוע עבדה עד השעה 20:00"
    # an end time not later than the regular day, or no long days: nothing changes
    for bad in (dict(answers, long_end_from="16:00"), dict(answers, long_days=False)):
        inp = build_input(read_questionnaire(message(bad)))
        assert "hours_full_version" not in inp["claim_document"]
        assert inp["work_patterns"][0]["per_day"]["0"]["shifts"][0]["end_time"][:5] == "17:00"
