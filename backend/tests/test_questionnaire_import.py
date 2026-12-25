"""Intake questionnaire file in the Drive folder → a new client (app/questionnaire_*.py).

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
from app.questionnaire_format import FormatError, by_id, check_answers, read_questionnaire
from app.questionnaire_import import build_input, questionnaire_case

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
    """The text of the file the questionnaire saves."""
    payload = {"q": 1, "lang": lang, "staff": False, "at": "2025-10-05T08:00:00.000Z", "a": answers}
    token = base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode().rstrip("=")
    return f"שאלון קליטה\nשם מלא: {answers.get('full_name', '')}\n\n#שאלון:{token}"


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    case_transfer._staged.clear()
    return folder


def test_who_still_works_there_is_not_recorded_as_fired():
    """User, 25.12.2026: the reason stays empty and a flag asks for it."""
    a = {k: v for k, v in ANSWERS.items() if k not in ("end_month", "end_reason")}
    result = build_input(read_questionnaire(message({**a, "still_working": True})))
    assert result["termination_reason"] is None
    assert any("עדיין עובד" in f["text"] for f in result["intake"]["flags"])
    opened = questionnaire_case(message({**a, "still_working": True}), "a.txt")["input"]
    assert opened["termination_reason"] is None
    # unanswered, and does not work there any more: "fired" is filled in advance (user, 22.12.2026)
    unanswered = questionnaire_case(message({**a, "still_working": False, "end_month": "2025-09"}), "a.txt")["input"]
    assert unanswered["termination_reason"] == "fired"


def test_every_question_is_handled_by_the_importer():
    """No question of the agreed format is ignored by the importer."""
    source = IMPORTER.read_text(encoding="utf-8")
    missing = [i for i in by_id() if not re.search(rf'["\']{i}["\']', source)]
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
                                    "type": "daily", "net_or_gross": "net"}]
    # the same sum for a long day: the lawyer decides whether the pay is global (user, 24.12.2026)
    assert any("לא סומן כגלובלי" in f["text"] for f in inp["intake"]["flags"])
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


# ---- the synced Drive folder (app/questionnaire_inbox.py) ----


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
    assert api.get("/questionnaires/inbox").json() == {"path": "", "exists": False, "items": [], "invalid": []}
    listed = api.put("/questionnaires/inbox", json={"path": str(inbox)}).json()
    assert listed["exists"] is True
    by_name = {i["name"]: i for i in listed["items"]}
    assert set(by_name) == {"פלוני אלמוני בן דוגמה", "לקוח אחר"}  # deeper than client folder: not read
    assert not any(i["in_wizard"] for i in listed["items"])

    first = by_name["פלוני אלמוני בן דוגמה"]
    r = api.post("/cases/import", json={"questionnaire_file": first["file"]}).json()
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
        r = api.post("/cases/import", json={"questionnaire_file": bad}).json()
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


def test_handover_to_the_lawyer_is_listed_and_flagged(inbox):
    """User 21.12.2026: the staffer hands a Hebrew-speaking client over to the lawyer through Drive;
    the wizard lists it as "להמשך אצל חנוך", and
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
    assert moved["ready"] is False
    flags = [f["text"] for f in build_input(read_questionnaire(text))["intake"]["flags"]]
    assert any("להמשך הקליטה אצל חנוך" in f for f in flags)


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
    assert preview["existing_case_id"] is None

    corrected = {**d, "last_name": "בן דוגמה", "defendant_name": "בנייה לדוגמה 2020 בע\"מ"}
    result = api.post("/cases/import", json={"questionnaire_file": item["file"], "details": corrected}).json()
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


# ---- the format is enforced (the questionnaire is a separate project; user, 21.12.2026) ----


@pytest.mark.parametrize("text, reason", [
    ("סתם טקסט", "שורת הנתונים"),
    ("#שאלון:not-base64!!", "פגומה"),
    ('{"q": 1}', "בתבנית"),
    ('{"q": 2, "a": {}}', "גרסת"),
])
def test_a_file_not_in_the_format_is_refused_with_the_reason(inbox, text, reason):
    with pytest.raises(FormatError, match=reason):
        read_questionnaire(text)
    folder = inbox / "פגום"
    folder.mkdir()
    (folder / "פגום - שאלון קליטה.txt").write_text(text, encoding="utf-8")
    api = TestClient(app)
    listed = api.put("/questionnaires/inbox", json={"path": str(inbox)}).json()
    assert len(listed["items"]) == 2 and len(listed["invalid"]) == 1 and reason in listed["invalid"][0]["reason"]
    r = api.post("/cases/import", json={"questionnaire_file": listed["invalid"][0]["file"]}).json()
    assert r["status"] == "invalid" and reason in r["message"]


def test_the_fixture_answers_are_all_in_the_format():
    assert check_answers(ANSWERS) == (ANSWERS, [])


@pytest.mark.parametrize("qid, value", [
    ("salary_amount", "400"), ("still_working", "false"), ("industry", "בנייה"), ("start_month", "03/2022"),
    ("start_time", "6:30"), ("work_days", ["0"]), ("work_days", [7]), ("birth_year", True), ("full_name", 5),
    ("no_such_question", "x"),
])
def test_an_answer_not_in_the_format_is_reported_and_not_entered(qid, value):
    good, problems = check_answers({**ANSWERS, qid: value})
    assert qid not in good and len(problems) == 1
    flags = build_input({"q": 1, "a": {**ANSWERS, qid: value}})["intake"]["flags"]
    assert [f["severity"] for f in flags if f["type"] == "questionnaire_format"] == ["yellow"]


def test_a_questionnaire_is_taken_in_only_from_the_folder():
    """No pasting or dropping a questionnaire: "לקוח חדש" reads the Drive folder only."""
    r = TestClient(app).post("/cases/import", json={"content": message(ANSWERS)}).json()
    assert r["status"] == "invalid"
    assert case_transfer.import_case("שלום").status == "invalid"


def test_a_client_from_the_folder_is_saved_and_calculates(inbox):
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    before = sorted(p.name for p in inbox.rglob("*"))
    file = str(Path("פלוני אלמוני 000000018") / "פלוני אלמוני - שאלון קליטה.txt")
    result = api.post("/cases/import", json={"questionnaire_file": file}).json()
    assert result["status"] == "imported"
    assert sorted(p.name for p in inbox.rglob("*")) == before      # nothing is written to the Drive folder
    saved = cases.load_case(result["case_id"]).input
    assert saved["intake"]["source"] == "questionnaire"
    # A new client starts with this computer's defaults, saved in the client (user, 21.12.2026)
    assert saved["claim_document"]["manual_items"]["notice_law"] == 15000
    assert saved["personal_details"]["net_to_gross_method"] == "brackets"
    r = api.post("/calculate", json={**saved, "district": "jerusalem", "filing_date": "2025-12-01"})
    assert r.status_code == 200, r.text
    assert r.json().get("success", True) is not False


def _named(api, name):
    return next(i for i in api.get("/questionnaires/inbox").json()["items"] if i["name"] == name)


def test_update_from_the_staffer_changes_only_what_is_approved(inbox):
    """User 21.12.2026: a newer questionnaire of a client already taken in is an update the user
    approves answer by answer; his own edits stay."""
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    file = _named(api, "לקוח אחר")["file"]
    case_id = api.post("/cases/import", json={"questionnaire_file": file}).json()["case_id"]
    item = _named(api, "לקוח אחר")
    assert item["in_wizard"] and not item["update"]

    own = cases.load_case(case_id).input
    own["claim_document"] = {**(own.get("claim_document") or {}), "plaintiff_residence": "תוקן ידנית"}
    cases.save_case(case_id, own)

    (inbox / "לקוח אחר" / "לקוח אחר - שאלון קליטה.txt").write_text(
        message({"full_name": "לקוח אחר", "birth_year": 1985, "residence": "שכם"}), encoding="utf-8")
    assert _named(api, "לקוח אחר")["update"] is True
    changes = api.get("/questionnaires/inbox/changes", params={"file": file}).json()["changes"]
    assert {c["id"] for c in changes} == {"birth_year", "residence"} and all(c["added"] for c in changes)

    api.post("/questionnaires/inbox/update", json={"file": file, "accept": ["birth_year"]})
    after = cases.load_case(case_id).input
    assert after["personal_details"]["birth_year"] == 1985
    assert after["claim_document"]["plaintiff_residence"] == "תוקן ידנית"
    assert _named(api, "לקוח אחר")["update"] is False     # seen: not offered again


def test_ready_waiting_long_and_put_to_sleep_by_the_staffer(inbox):
    api = TestClient(app)
    api.put("/questionnaires/inbox", json={"path": str(inbox)})
    full, partial = _named(api, "פלוני אלמוני בן דוגמה"), _named(api, "לקוח אחר")
    assert full["ready"] is True and full["blocking"] == [] and not full["stale"] and full["asleep"] is None
    assert partial["ready"] is False and partial["blocking"]          # no employer ID, no dates
    assert partial["stale"] is True and partial["waiting_days"] >= 7  # completed 5.10.2025
    folder = inbox / "ישן"
    folder.mkdir()
    payload = {"q": 1, "at": "2025-10-05T08:00:00.000Z", "a": {**ANSWERS, "full_name": "לקוח ישן", "id_number": "111"},
               "sleep": {"at": "2025-10-05T08:00:00.000Z", "reason": "תלושים"}}
    (folder / "ישן - שאלון קליטה.txt").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    asleep = _named(api, "לקוח ישן")
    # an answer that is not in the format: the claim is not ready to prepare
    payload = {"q": 1, "a": {**ANSWERS, "full_name": "סכום כטקסט", "id_number": "222", "salary_amount": "400"}}
    (folder / "x - שאלון קליטה.txt").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    bad = _named(api, "סכום כטקסט")
    assert bad["ready"] is False and len(bad["bad_answers"]) == 1
    assert asleep["asleep"] == "תלושים" and asleep["ready"] is False and asleep["stale"] is False
