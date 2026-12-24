"""A questionnaire whose hours, pay or lodging change over time (user, 24.12.2026).

The case behind it: day work and then night work, told in free text. The import spread the night
hours over the whole employment and the client was shown as complete. The client here is fictitious.
Skill: docs/skills/intake-questionnaire/SKILL.md
"""

import copy
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.questionnaire_answer import enter
from app.questionnaire_format import check_answers, read_questionnaire
from app.questionnaire_import import build_input
from app.questionnaire_status import status
from app.questionnaire_summary import summary
from app.questionnaire_sync import snapshot
from app.required_inputs import missing_required

BASE = {
    "full_name": "פלוני דוגמה", "id_number": "000000018", "birth_year": 1985, "gender": "male",
    "employer_name": "מחסן לדוגמה", "employer_id": "510000000", "industry": "general",
    "start_month": "2022-01", "end_month": "2025-06", "work_days": [0, 1, 2, 3, 4, 5],
    "start_time": "18:00", "end_time": "06:30", "break_minutes": 30,
    "nights": True, "nights_per_month": 25, "hours_changed": True,
    "hours_changed_details": "ביום עד 02/2023, ואחר כך בלילה",
    "salary_type": "monthly", "salary_amount": 11000, "long_day_paid": "same",
    "home_daily": False, "lodging_place": "sites", "return_frequency": "monthly", "end_reason": "other_stop",
}
HOURS = [
    {"from": "2022-01", "to": "2023-02", "days": [0, 1, 2, 3, 4, 5], "start": "04:00", "end": "15:00", "break_minutes": 30,
     "friday_start": "04:00", "friday_end": "12:00"},
    {"from": "2023-03", "to": "2025-06", "days": [0, 1, 2, 3, 4], "start": "18:00", "end": "06:30", "break_minutes": 30},
]


def build(**changes):
    return build_input({"q": 1, "at": "2025-10-05T08:00:00.000Z", "a": {**BASE, **changes}})


def client(**changes):
    """The client as saved: the input with the questionnaire it came from."""
    data = {"q": 1, "at": "2025-10-05T08:00:00.000Z", "a": {**BASE, **changes}}
    built = build_input(data)
    built["intake"]["questionnaire"] = {"data": data, "seen": data["a"]}
    return built


def flags(inp, severity=None):
    return [f["text"] for f in inp["intake"]["flags"] if severity in (None, f["severity"])]


def test_changed_hours_without_periods_are_not_spread_and_block_the_calculation():
    inp = build()
    assert inp["work_patterns"][0]["work_days"] == [] and inp["work_patterns"][0]["per_day"] == {}
    assert any("דפוס עבודה 1" in e["message"] for e in missing_required(inp))
    r = TestClient(app).post("/calculate", json={**inp, "district": "jerusalem", "filing_date": "2025-12-01"})
    assert r.status_code != 200 or r.json().get("success") is False
    assert any("לא יהיה חישוב" in t for t in flags(inp, "red"))


def test_the_blocked_hours_are_an_open_item_until_they_are_entered():
    c = client()
    s = status(c)
    assert s["state"] == "waiting"
    assert [(i["kind"], i["question"], i["input"]) for i in s["items"]] == [("blocking", "hours_periods", None)]
    c["work_patterns"] = build(hours_periods=HOURS)["work_patterns"]
    assert status(c)["items"] == []


def test_a_table_of_periods_fills_a_pattern_for_each():
    inp = build(hours_periods=HOURS)
    first, second = inp["work_patterns"]
    assert (first["start"], first["end"], second["start"], second["end"]) == ("2022-01-01", "2023-02-28", "2023-03-01", "2025-06-30")
    assert first["per_day"]["0"]["shifts"] == [{"start_time": "04:00:00", "end_time": "15:00:00", "break_minutes": 30}]
    assert first["per_day"]["5"]["shifts"] == [{"start_time": "04:00:00", "end_time": "12:00:00", "break_minutes": 30}]
    assert second["work_days"] == [0, 1, 2, 3, 4]
    assert flags(inp, "red") == [] and missing_required(inp) == []
    r = TestClient(app).post("/calculate", json={**inp, "district": "jerusalem", "filing_date": "2025-12-01"})
    assert r.status_code == 200 and r.json().get("success", True) is not False, r.text[:500]


def test_salary_periods_breaks_and_lodging_go_to_the_form():
    inp = build(hours_periods=HOURS, lodging_nights=26, long_break=True, work_breaks=[{"from": "2024-01", "to": "2024-02"}],
                salary_periods=[{"from": "2022-01", "to": "2023-12", "type": "daily", "amount": 400},
                                {"from": "2024-01", "to": "2025-06", "type": "monthly", "amount": 11000}])
    assert [(p["id"], p["start"], p["end"]) for p in inp["employment_periods"]] == [
        ("ep1", "2022-01-01", "2023-12-31"), ("ep2", "2024-03-01", "2025-06-30")]
    assert [(t["type"], t["amount"], t["start"], t["end"]) for t in inp["salary_tiers"]] == [
        ("daily", "400", "2022-01-01", "2023-12-31"), ("monthly", "11000", "2024-01-01", "2025-06-30")]
    lodging = inp["lodging_input"]["periods"]
    assert [(p["snap_ref_id"], p["pattern_type"], p["visit_groups"][0]["nights_per_visit"]) for p in lodging] == [
        ("ep1", "monthly", 26), ("ep2", "monthly", 26)]
    assert not any("תקופות הלינה" in t or "לפצל את תקופת" in t for t in flags(inp))
    r = TestClient(app).post("/calculate", json={**inp, "district": "jerusalem", "filing_date": "2025-12-01"})
    assert r.status_code == 200 and r.json().get("success", True) is not False, r.text[:500]


@pytest.mark.parametrize("frequency, nights, expected", [
    ("weekly", 5, ("weekly", 1)), ("biweekly", 12, ("weekly", 2)), ("weekly", 8, None), ("other", 5, None), ("monthly", None, None)])
def test_lodging_units(frequency, nights, expected):
    inp = build(return_frequency=frequency, lodging_nights=nights)
    got = inp.get("lodging_input")
    assert (got and (got["periods"][0]["pattern_type"], got["periods"][0]["cycle_weeks"])) == expected
    assert any("תקופות הלינה" in t for t in flags(inp)) is (expected is None)


@pytest.mark.parametrize("rows", [
    [HOURS[1], HOURS[0]],                                    # not in order
    [HOURS[0], {**HOURS[1], "from": "2023-02"}],             # overlap
    [{k: v for k, v in HOURS[0].items() if k != "end"}],     # a missing detail
    [{**HOURS[0], "days": []}], [{**HOURS[0], "x": 1}], [{**HOURS[0], "friday_end": None}], ["טקסט"], "טקסט"])
def test_a_table_that_is_not_whole_is_reported_and_nothing_is_spread(rows):
    good, problems = check_answers({"hours_periods": rows})
    assert good == {} and len(problems) == 1
    assert build(hours_periods=rows)["work_patterns"][0]["work_days"] == []


def test_long_days_that_cannot_be_entered_are_flagged():
    """They used to disappear without a word when the end time was missing."""
    plain = {"hours_changed": False, "hours_changed_details": None, "nights": False, "start_time": "07:00", "end_time": "16:00"}
    assert any("הימים הארוכים לא הוזנו" in t for t in flags(build(**plain, long_days=True, long_days_min=6)))
    assert any("ימים ארוכים" in t for t in flags(build(hours_periods=HOURS, long_days=True)))
    assert not any("ימים ארוכים" in t or "הימים הארוכים" in t for t in flags(build(**plain)))


def test_night_hours_already_entered_are_not_asked_for_again():
    night = next(t for t in flags(build(hours_changed=False)) if "בלילות" in t)
    assert "לא להוסיף אותם פעמיים" in night
    day = next(t for t in flags(build(hours_changed=False, start_time="07:00", end_time="16:00")) if "בלילות" in t)
    assert "להוסיף משמרות לילה" in day
    empty = next(t for t in flags(build()) if "בלילות" in t)            # the hours are still to be entered
    assert "לכלול אותם" in empty


def test_a_yellow_flag_is_open_until_marked_as_handled():
    """The client was shown as "השאלון הושלם" with four flags nobody had seen to."""
    c = client(hours_periods=HOURS)
    s = status(c)
    assert (s["state"], s["items"]) == ("review", []) and s["open_flags"] == len(flags(c, "yellow")) > 0
    for f in c["intake"]["flags"]:
        f["handled"] = True
    assert (status(c)["state"], status(c)["open_flags"]) == ("complete", 0)
    c = enter(c, "residence", "חברון")                      # a handled flag is not opened again
    assert status(c)["open_flags"] == 0


def test_what_was_changed_in_the_form_is_shown_beside_the_questionnaire():
    c = client(hours_periods=HOURS)
    assert status(c)["differences"] == []
    changed = copy.deepcopy(c)
    changed["termination_reason"] = "fired"
    changed["right_toggles"]["travel"]["enabled"] = False
    changed["work_patterns"][1]["per_day"]["1"]["shifts"][0]["end_time"] = "07:00:00"
    changed["salary_tiers"][0].update(amount="11000.0", is_global=True)     # the same sum; global is the user's decision
    got = {d["label"]: d for d in status(changed)["differences"]}
    assert set(got) == {"סיבת סיום העסקה", "דמי נסיעות", "ימים ושעות"}
    assert (got["סיבת סיום העסקה"]["questionnaire"], got["סיבת סיום העסקה"]["form"]) == ("הפסקת עבודה אחרת", "פוטר")
    assert "שני 18:00 עד 07:00" in got["ימים ושעות"]["form"]


def test_holidays_chosen_one_by_one_are_not_shown_as_no_work():
    c = client(hours_periods=HOURS, holidays_worked=True)
    c.update(worked_on_holidays=False, worked_holidays=["pesach_1"])
    assert [(d["questionnaire"], d["form"]) for d in status(c)["differences"]] == [("כן", "בחלק מהחגים")]


def test_hours_the_questionnaire_left_empty_are_not_a_difference():
    c = client()
    c["work_patterns"] = build(hours_periods=HOURS)["work_patterns"]
    assert status(c)["differences"] == []


def test_the_summary_shows_the_tables_in_hebrew():
    rows = [r["a"] for s in summary({"a": {**BASE, "hours_periods": HOURS}})["sections"] for r in s["rows"]]
    assert any("01.2022 עד 02.2023" in a and "בשישי 04:00 עד 12:00" in a and "18:00 עד 06:30" in a for a in rows)


def test_a_table_the_client_could_not_complete_is_an_open_item():
    """The questionnaire project (24.12.2026): the table is not sent, its id is in `missing`, `draft` is ignored."""
    gone = ["hours_periods", "salary_periods", "work_breaks", "long_end_from"]
    answers = {k: v for k, v in BASE.items() if k not in ("work_days", "start_time", "end_time", "salary_type", "salary_amount")}
    answers.update(salary_changed=True, long_break=True, long_days=True, long_days_min=2)
    data = read_questionnaire(json.dumps({"q": 1, "at": "2025-10-05T08:00:00.000Z", "a": answers, "missing": gone,
                                          "draft": {"hours_periods": [{"from": "2022-01"}]}}))
    c = build_input(data)
    c["intake"]["questionnaire"] = snapshot(data)
    s = status(c)
    assert s["state"] == "waiting" and {i["question"] for i in s["items"]} == set(gone)
    assert {i["question"] for i in s["items"] if i["input"]} == {"long_end_from"}
    assert missing_required(c)
    full = build(hours_periods=HOURS, long_break=True, work_breaks=[{"from": "2024-01", "to": "2024-02"}])
    c.update({k: full[k] for k in ("work_patterns", "salary_tiers", "employment_periods")})
    assert [i["question"] for i in status(c)["items"]] == ["long_end_from"]
    assert status(enter(c, "long_end_from", "20:00"))["items"] == []


def test_a_break_that_needs_no_split_is_settled_by_marking_its_flag():
    c = client(hours_periods=HOURS, long_break=True)
    c["intake"]["questionnaire"]["data"]["missing"] = ["work_breaks"]
    assert [i["question"] for i in status(c)["items"]] == ["work_breaks"]
    for f in c["intake"]["flags"]:
        f["handled"] = True
    assert status(c)["state"] == "complete"
