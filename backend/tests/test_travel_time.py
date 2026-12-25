"""A renovation worker's travel time beyond 50 km each way (travel SKILL §Travel Time, order 2015 §66;
user 25.12.2026) and the distance estimate that fills the form."""

import io
from datetime import date
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.export.affidavit_docx import build_affidavit_docx_checked
from app.export.excel_appendix import build_appendix
from app.main import app
from app.modules.travel_time import assign_sites, minutes_beyond
from app.ssot import WorkSite
from app.utils.locality_distance import estimate, find_localities
from tests.qa_cases import APARTMENT_SITES, FAR_SITES, _on_site_case, _period_case
from tests.test_affidavit import _lines, _options
from tests.test_claim_export import _export, _paragraphs
from tests.test_travel_cost import _calc

TEL_AVIV = FAR_SITES[0]


def _worker(sites=(TEL_AVIV,), start="2023-01-01", **kw):
    return _calc(_period_case(start, "2023-12-30", industry="construction", wage=60, wage_type="hourly",
                              birth_year=1985, **{"is_renovation_worker": True, "work_sites": list(sites), **kw}))


def _tt(result):
    return result["rights_results"]["travel_time"]


# --- the rule -----------------------------------------------------------------------------------

@pytest.mark.parametrize("km, minutes, beyond", [
    (120, 80, D(80) * 70 / 120), (100, 60, D(30)), (50, 45, D(0)), (49, None, D(0)), (51, 51, D(1)),
    (None, 60, None), (120, None, None)])
def test_only_the_time_beyond_fifty_km(km, minutes, beyond):
    site = WorkSite(distance_km=D(km) if km else None, travel_minutes=D(minutes) if minutes else None)
    assert minutes_beyond(site, D(50)) == beyond


def test_two_trips_a_day_at_the_regular_hourly_wage():
    r = _worker([{"place": "תל אביב", "distance_km": 100, "travel_minutes": 60}])
    days = len({s["date"] for s in r["shifts"]})
    assert _tt(r)["sites"][0]["days"] == days
    assert _tt(r)["grand_total"] == pytest.approx(days * 60)  # 2 trips × 30 minutes × 60 ₪
    assert all(m["trips"] == 2 * m["days"] and m["rate"] == 60 for m in _tt(r)["monthly_breakdown"])


def test_the_days_are_shared_between_the_sites():
    sunday = date(2024, 1, 7)
    week = [date.fromordinal(sunday.toordinal() + i) for i in range(6)]
    sites = [WorkSite(), WorkSite(days=2), WorkSite(days=1, days_unit="month"), WorkSite(days=7, end=date(2023, 12, 31))]
    assert [assign_sites(week, sites)[d] for d in week] == [1, 1, 2, 0, 0, 0]


def test_not_claimed():
    off = {"right_toggles": {"travel_time": {"enabled": False}}}
    for r, reason in ((_worker(is_renovation_worker=False), None), (_worker(**off), None), (_worker([]), "no_sites"),
                      (_worker([FAR_SITES[2]]), "near"), (_worker([FAR_SITES[3]]), "missing"),
                      (_worker([{**TEL_AVIV, "end": "2020-01-01"}]), "no_days")):
        assert not _tt(r)["entitled"] and _tt(r)["not_entitled_reason"] == reason
        assert "travel_time" not in {p["right_id"] for p in r["claim_summary"]["per_right"]}
        assert "זמן נסיעה" not in " ".join(_paragraphs(_export(r)))


@pytest.mark.parametrize("pattern, nights", [("weekly", 3), ("monthly", 15)])
def test_sleeping_at_the_site_leaves_one_trip_out_and_one_back(pattern, nights):
    case = _on_site_case("construction", pattern, nights, is_renovation_worker=True)
    r = _calc({**case, "work_sites": [{**TEL_AVIV, "days": None}]})
    trips = sum(m["trips"] for m in _tt(r)["monthly_breakdown"])
    commuting = _calc({**case, "claim_document": {**case["claim_document"], "lodging_place": "home"},
                       "work_sites": [{**TEL_AVIV, "days": None}]})
    assert 0 < trips < sum(m["trips"] for m in _tt(commuting)["monthly_breakdown"])
    assert any(m["trips"] < 2 * m["days"] for m in _tt(r)["monthly_breakdown"])


def test_limitation_and_the_sum_paid():
    case = _period_case("2014-01-01", "2023-12-30", industry="construction", wage=60, wage_type="hourly", birth_year=1985,
                        is_renovation_worker=True, work_sites=[TEL_AVIV], deductions_input={"travel_time": 1000})
    r = _calc(case)
    row = next(p for p in r["claim_summary"]["per_right"] if p["right_id"] == "travel_time")
    assert 0 < row["after_limitation"] < row["full_amount"]
    assert row["after_deductions"] == pytest.approx(row["after_limitation"] - 1000)


# --- the documents ------------------------------------------------------------------------------

@pytest.mark.parametrize("gender", ["male", "female"])
def test_claim_affidavit_and_excel(gender):
    r = _worker(FAR_SITES, gender=gender)
    claim = _paragraphs(_export(r))
    heads = [i for i, p in enumerate(claim) if p.strip() == "זמן נסיעה:"]
    assert len(heads) == 1
    cause = " ".join(claim[heads[0]:heads[0] + 9])
    assert "המרוחק 120 ק\"מ" in cause and "[150]" in cause and "סעיף 66" in cause
    assert "לוד" not in cause and "עפולה" not in cause  # nothing is claimed for them
    data, unvoiced = build_affidavit_docx_checked(r, _options())
    sworn = " ".join(_lines(data))
    assert unvoiced == [] and "ממקום מגוריי" in sworn and "הסיעה אותי הנתבעת" in sworn
    content, problems = build_appendix(r)
    wb = load_workbook(io.BytesIO(content))
    assert problems == [] and "זמן נסיעה" in wb.sheetnames
    sources = " ".join(str(c) for row in wb["מקורות נורמטיביים"].iter_rows(values_only=True) for c in row if c)
    assert "66 הוצאות נסיעה וזמן נסיעה לעובד שיפוצים" in sources


@pytest.mark.parametrize("gender, his", [("male", "מהדירה ששכר התובע"), ("female", "מהדירה ששכרה התובעת")])
def test_the_distance_is_measured_from_the_apartment_he_travelled_from(gender, his):
    case = {**_period_case("2023-01-01", "2024-12-30", industry="construction", wage=60, wage_type="hourly", birth_year=1985, gender=gender),
            "is_renovation_worker": True, "work_sites": APARTMENT_SITES}
    r = _calc(case)
    claim = " ".join(_paragraphs(_export(r)))
    supplied = "מהדירה שסיפקה הנתבעת " + ("לתובע" if gender == "male" else "לתובעת")
    for km, origin in ((130, "ממקום מגורי"), (70, supplied), (65, his)):
        assert f"המרוחק {km} ק\"מ {origin}" in claim
    assert claim.count("ביתר ימי עבודת") == 2 and "בכל ימי עבודת" not in claim  # one day a week was from home
    data, unvoiced = build_affidavit_docx_checked(r, _options())
    sworn = " ".join(_lines(data))
    assert unvoiced == [] and "מהדירה שסיפקה לי הנתבעת" in sworn and "מהדירה ששכרתי" in sworn
    content, problems = build_appendix(r)
    sheet = " ".join(str(c) for row in load_workbook(io.BytesIO(content))["זמן נסיעה"].iter_rows(values_only=True) for c in row if c)
    assert problems == [] and "מהדירה שסיפק המעסיק, יתר ימי העבודה" in sheet and "מהדירה ששכר העובד" in sheet


def test_an_unknown_origin_is_the_home():
    assert _worker([{**TEL_AVIV, "origin": "moon"}])["input"]["work_sites"][0]["origin"] == "home"


def test_the_only_right_claimed():
    off = {k: {"enabled": False} for k in ("overtime", "holidays", "severance", "pension", "recreation", "vacation", "travel",
                                           "training_fund", "daily_meals", "salary_completion", "meal_allowance")}
    r = _worker(right_toggles=off)
    assert {p["right_id"] for p in r["claim_summary"]["per_right"] if p["after_deductions"] > 0} == {"travel_time"}
    assert "זמן נסיעה" in " ".join(_paragraphs(_export(r))) and build_appendix(r)[1] == []


# --- the estimate -------------------------------------------------------------------------------

@pytest.mark.parametrize("a, b, low, high", [
    ("חברון", "תל אביב", 75, 100), ("יטא", "תל אביב", 85, 115), ("ג'נין", "חיפה", 45, 75), ("رام الله", "ירושלים", 12, 25)])
def test_known_distances(a, b, low, high):
    assert low <= estimate(a, b)["km"] <= high


def test_spelling_and_unknown_names():
    assert find_localities("תרקומיה")[0][0].id == find_localities("טרקומיא")[0][0].id
    unknown = estimate("שםשלאקיים", "חיפה")
    assert unknown["origins"] == [] and unknown["km"] is None and unknown["minutes"] is None


def test_the_form_asks_this_computer():
    r = TestClient(app).post("/distance-estimate", json={"origin": "חברון", "destination": "תל אביב"})
    assert r.status_code == 200 and r.json()["km"] == estimate("חברון", "תל אביב")["km"]
    chosen = estimate("חברון", "תל אביב", destination_id=find_localities("חיפה")[0][0].id)
    assert chosen["destination_id"] == chosen["destinations"][0]["id"]  # an id that the name does not fit is ignored
