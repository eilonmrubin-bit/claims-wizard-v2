"""Every input field, emptied (user, 22.12.2026: a missing birth year used to be calculated silently).

Each field of three rich cases is emptied in turn (left out, null, empty text). The program must
refuse to calculate, or give the same amounts, or the default must be declared in DEFAULTS below.
A new field that changes the amounts when it is empty fails here until someone decides what an
empty field means; a new field that no case holds fails test_every_input_field_is_covered.
"""

from copy import deepcopy
from dataclasses import fields

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ssot import SSOTInput
from tests.qa_cases import _period_case

client = TestClient(app)
SPAN = ("2023-06-10", "2024-08-20")

# field → what an empty one means. A list index is "*".
NO_ITEM = "לא נבחר בטופס = לא קיים"
DEFAULTS = {
    "personal_details.residency": "תושב חוץ (net-to-gross)",
    "personal_details.worker_status": "נקודות הזיכוי שהוזנו ידנית (net-to-gross)",
    "personal_details.tax_credit_points": "0 נקודות (net-to-gross)",
    "work_patterns.*.default_shifts": "רק ימים שיש להם שעות משלהם; בלי אף שעה החישוב נחסם",
    "work_patterns.*.default_breaks": "בלי הפסקות",
    "work_patterns.*.per_day": "שעות ברירת המחדל של הדפוס",
    "work_patterns.*.per_day.2": "שעות ברירת המחדל של הדפוס",
    "work_patterns.*.per_day.2.shifts": "שעות ברירת המחדל של הדפוס",
    "work_patterns.*.per_day.2.breaks": "בלי הפסקות",
    "salary_tiers.*.amount": "שכר שלא שולם, 0 (המשתמש, 22.12.2026: לא חוסמים)",
    "salary_tiers.*.type": "שעתי. ריק נחסם; רק שדה שאינו בקובץ",
    "salary_tiers.*.net_or_gross": "ברוטו. ריק נחסם; רק שדה שאינו בקובץ",
    "salary_tiers.*.is_global": "שכר שעתי קבוע, לא גלובלי (salary-conversion)",
    "salary_tiers.*.day_hours_basis": "יום עבודה מלא לפי החוק (salary-conversion)",
    "salary_tiers.*.absence_deduction": "לא נוכו ימי היעדרות",
    "rest_day": "שבת. ריק נחסם; רק שדה שאינו בקובץ",
    "rest_hours_notice": "לא נמסרה הודעה ברורה על שעות המנוחה (המשתמש, 25.12.2026)",
    "district": "תל אביב. ריק נחסם; רק שדה שאינו בקובץ",
    "industry": "כללי",
    "filing_date": "תאריך החישוב, עם הערה בתוצאות (limitation)",
    "worked_on_holidays": "לא עבד בחגים (המשתמש, 12.12.2026)",
    "worked_holidays": "הכול או כלום, לפי worked_on_holidays (holidays)",
    "worked_holiday_exceptions": "אין שנה חריגה: הסימון לכל השנים (holidays)",
    "holiday_eve_work": "ערב חג כמו ערב מנוחה (המשתמש, 12.12.2026)",
    "termination_reason": "אין פיצויים, רק הפרשות (severance); הטופס ממלא \"פוטר\"",
    "is_construction_foreman": "עובד, לא מנהל עבודה",
    "is_renovation_worker": "עובד בניין, לא עובד שיפוצים",
    "employer_meal_days": "לא סופקו ארוחות, עם משפט צהוב בכתב התביעה (meal-allowance §14)",
    "work_sites": "לא נתבע זמן נסיעה, והתוצאות אומרות מה חסר (travel §Travel Time)",
    "work_sites.*.start": "מתחילת העבודה, כפי שכתוב בשדה",
    "work_sites.*.end": "עד סוף העבודה, כפי שכתוב בשדה",
    "work_sites.*.days": "כל יום עבודה, כפי שכתוב בשדה",
    "work_sites.*.days_unit": "ימים בשבוע",
    "work_sites.*.distance_km": "האתר לא נתבע, עם אזהרה בתוצאות",
    "work_sites.*.travel_minutes": "האתר לא נתבע, עם אזהרה בתוצאות",
    "is_cleaning_supervisor": "עובד, לא אחראי ניקיון",
    "seniority_input": "בלי ותק קודם",
    "seniority_input.prior_months": "בלי ותק קודם",
    "deductions_input": "לא שולם דבר", "deductions_input.pension": "לא שולם דבר",
    "right_toggles": "ברירת המחדל של כל מתג", "right_toggles.holidays": "ברירת המחדל של המתג",
    "right_toggles.holidays.include_monthly": "בלי דמי חגים לעובד חודשי (holidays)",
    "travel_distance_km": "פחות מ-40 ק\"מ (travel)",
    "travel_daily_fare": "התקרה היומית, עם אזהרה בתוצאות (travel §Daily Cost)",
    "claim_document": "לא צוין", "claim_document.lodging_place": "לא צוין = לן באתר (meal-allowance)",
    "claim_document.lodging_demand": "לא צוין מי דרש ללון: רק לפי שלושת התנאים (meal-allowance §3.2)",
    "claim_document.lodging_demand_details": "מקום צהוב בכתב התביעה",
    "claim_document.employer_transport": "לא צוין: התנאי לא התקיים (meal-allowance §3.2)",
    "claim_document.lodging_claim_anyway": "לא נתבע כשחסר תנאי (meal-allowance §3.2)",
    "claim_document.home_travel_cost": "התקרה היומית, עם אזהרה בתוצאות (travel §Daily Cost)",
    "claim_document.payslips": "לא צוין = חלק העובד בפנסיה אינו בגילום (net-to-gross)",
    "claim_document.permit_deduction": "לא נוכה",
    "claim_document.permit_deduction.monthly_amount": "לא נוכה; הטופס מבטל את הסימון ומודיע",
    "claim_document.permit_deduction.start": "מתחילת העבודה (unlawful-deductions)",
    "claim_document.permit_deduction.end": "עד סוף העבודה (unlawful-deductions)",
    "lodging_input": NO_ITEM, "lodging_input.periods": NO_ITEM,
    "lodging_input.periods.*.pattern_type": "בלי לינה", "lodging_input.periods.*.visit_groups": "בלי לינה",
    "lodging_input.periods.*.cycle_weeks": "כל שבוע. ריק נחסם; רק שדה שאינו בקובץ",
    "lodging_input.periods.*.visit_groups.*.nights_per_visit": "לילה אחד. ריק נחסם; רק שדה שאינו בקובץ",
    "lodging_input.periods.*.visit_groups.*.count": "פעם אחת. ריק נחסם; רק שדה שאינו בקובץ",
    "right_specific_inputs": "ברירת המחדל של כל שדה",
    "right_specific_inputs.vacation": "לא נוצלו ימי חופשה",
    "right_specific_inputs.vacation.deduct_used_days": "לא נוצלו ימי חופשה",
    "right_specific_inputs.vacation.used_days_total": "לא נוצלו; הטופס מבטל את הסימון ומודיע",
    "right_specific_inputs.vacation.used_days_order": "הימים שנוצלו הם מתקופת התביעה (vacation)",
    "right_specific_inputs.pension": "לא היה מבוטח", "right_specific_inputs.pension.insured_at_start": "לא היה מבוטח",
    "training_fund_tiers": "לפי הענף (training-fund)",
    "training_fund_tiers.*.seniority_type": "ותק אצל המעסיק; ריק = מדרגה שלא חלה",
    "training_fund_tiers.*.from_months": "מתחילת העבודה",
    "training_fund_tiers.*.to_months": "ללא הגבלה (training-fund)",
    "training_fund_tiers.*.employer_rate": "0% (training-fund, מקרה קצה 5)",
}

# Input fields that no case below holds: they do not change the calculated amounts of a claim
NOT_IN_CASES = {"additional_defendants", "pattern_sources", "alternative"}


def _shift(a: str, b: str) -> dict:
    return {"start_time": f"{a}:00", "end_time": f"{b}:00"}


def _construction() -> dict:
    c = _period_case(*SPAN, industry="construction", wage=9000, birth_year=1968, filing_date="2025-06-01")
    c["salary_tiers"][0].update(net_or_gross="net", is_global=True, absence_deduction=True, absence_divisor_days=25)
    c["personal_details"].update(residency="resident", tax_credit_points="2.25", marital_status="single",
                                 net_to_gross_method="brackets")
    c["work_patterns"][0].update(
        work_days=[0, 1, 2, 3, 4], default_shifts=[_shift("08:00", "18:00")],
        default_breaks=[_shift("12:00", "12:30")],
        per_day={"2": {"shifts": [_shift("08:00", "13:00")], "breaks": [_shift("10:00", "10:30")]}})
    c.update(travel_distance_km=60, travel_daily_fare=20, travel_route="א", is_construction_foreman=True, is_renovation_worker=True, employer_meal_days=2,
             work_sites=[{"place": "חיפה", "start": "2023-07-01", "end": "2023-12-31", "days": 2, "days_unit": "month", "origin": "pickup",
                          "distance_km": 120, "travel_minutes": 90, "estimated": True}],
             worked_on_holidays=True, holiday_eve_work="regular", district="haifa", rest_day="friday", rest_hours_notice=True,
             deductions_input={"pension": 500}, right_toggles={"holidays": {"include_monthly": True}},
             seniority_input={"method": "prior_plus_pattern", "prior_months": 50},
             lodging_input={"periods": [{
                 "id": "l", "start": "2023-06-10", "end": "2024-02-29", "pattern_type": "weekly", "cycle_weeks": 2,
                 "visit_groups": [{"id": "v", "nights_per_visit": 3, "count": 2}]}]})
    c["claim_document"].update(
        lodging_place="sites", lodging_demand="no_way_home", lodging_demand_details="לא היה אוטובוס",
        employer_transport=False, lodging_claim_anyway=True, home_travel_cost=50, payslips="fictitious", manual_items={"unpaid_wages": 900},
        permit_deduction={"monthly_amount": 700, "start": "2023-08", "end": "2024-01"})
    return c


def _cleaning() -> dict:
    c = _period_case("2025-08-01", "2026-10-15", industry="cleaning", wage=300, wage_type="daily",
                     filing_date="2026-11-01")
    c["is_cleaning_supervisor"] = True
    c["salary_tiers"][0]["day_hours_basis"] = "average"
    c["seniority_input"] = {"method": "total_plus_pattern", "total_industry_months": 130}
    c["right_specific_inputs"] = {"vacation": {"deduct_used_days": True, "used_days_total": 5,
                                               "used_days_order": "oldest_first"}}
    return c


def _general() -> dict:
    c = _period_case(*SPAN, wage=40, wage_type="hourly", filing_date="2025-06-01")
    c["personal_details"]["worker_status"] = "palestinian"
    c.update(worked_holidays=["shavuot", "pesach"],
             worked_holiday_exceptions=[{"year": 2024, "holiday_id": "shavuot", "worked": False}])
    c["training_fund_tiers"] = [{"seniority_type": "industry", "from_months": 12, "to_months": 20,
                                 "employer_rate": 0.05}]
    c["seniority_input"] = {"method": "prior_plus_pattern", "prior_months": 10}
    c["right_specific_inputs"] = {"pension": {"insured_at_start": True}}
    return c


CASES = {"construction": _construction, "cleaning": _cleaning, "general": _general}


def _paths(x, at=()):
    """Every field in the case; of a list, its first item."""
    items = x.items() if isinstance(x, dict) else enumerate(x[:1]) if isinstance(x, list) else ()
    for key, value in items:
        if isinstance(x, dict):
            yield at + (key,)
        yield from _paths(value, at + (key,))


def _emptied(case: dict, path: tuple, value) -> dict:
    out = deepcopy(case)
    parent = out
    for key in path[:-1]:
        parent = parent[key]
    if value == "absent":
        del parent[path[-1]]
    else:
        parent[path[-1]] = value
    return out


def _name(path: tuple) -> str:
    return ".".join("*" if isinstance(k, int) else k for k in path)


def _amounts(case: dict) -> list | None:
    """The amounts of the claim; None = refused with a message."""
    r = client.post("/calculate", json=case)
    if r.status_code == 400:
        assert r.json()["detail"]["errors"], "סירוב בלי הודעה"
        return None
    assert r.status_code == 200, r.text[:300]
    return [(x["right_id"], x["full_amount"], x["after_deductions"])
            for x in r.json()["ssot"]["claim_summary"]["per_right"]]


@pytest.mark.parametrize("value", ["absent", None, ""])
@pytest.mark.parametrize("name", CASES)
def test_an_empty_field_never_changes_the_claim_silently(name, value):
    case = CASES[name]()
    full = _amounts(case)
    assert full
    silent = []
    for path in _paths(case):
        amounts = _amounts(_emptied(case, path, value))
        if amounts not in (None, full) and _name(path) not in DEFAULTS:
            silent.append(_name(path))
    assert silent == [], "שדה ריק משנה את הסכומים בלי חסימה ובלי ברירת מחדל מוצהרת (DEFAULTS)"


def test_every_input_field_is_covered():
    held = {key for make in CASES.values() for key in make()}
    assert {f.name for f in fields(SSOTInput)} - held - NOT_IN_CASES == set(), \
        "שדה קלט חדש: להוסיף לאחד התיקים כאן, או ל-NOT_IN_CASES אם אינו משנה סכומים"


def test_no_stale_default():
    held = {_name(p) for make in CASES.values() for p in _paths(make())}
    assert set(DEFAULTS) - held == set()
