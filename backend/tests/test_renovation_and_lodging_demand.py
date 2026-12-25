"""Construction, user 25.12.2026: the renovation worker (construction-tariff, meal-allowance §14) and
the employer's demand to sleep away from home (meal-allowance §3.2)."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal as D

import pytest

from app.modules.construction_tariff import construction_tariff
from app.modules.lodging_demand import lodging_demand
from app.ssot import ClaimDocumentInput, LodgingInput, LodgingPeriod, Shift
from tests.qa_cases import _on_site_case, _period_case, tr
from tests.test_claim_export import _export, _paragraphs
from tests.test_travel_cost import _calc


def tariff_for(on, months, foreman=False, renovation=False):
    return construction_tariff(on, months, None, 0, foreman, renovation).monthly


# --- the tariff ---------------------------------------------------------------------------------

@pytest.mark.parametrize("months, wage", [
    (0, 5400), (35, 5400), (36, 5750), (71, 5750), (72, 5960), (95, 5960), (96, 6270), (119, 6270),
    (120, 6590), (143, 6590), (144, 7210), (400, 7210)])
def test_grades_until_the_2025_order(months, wage):
    assert tariff_for(date(2022, 1, 1), months, renovation=True) == wage


def test_a_foreman_keeps_his_table():
    for when in (date(2022, 1, 1), date(2025, 6, 1)):
        assert tariff_for(when, 200, foreman=True, renovation=True) == tariff_for(when, 200, foreman=True)


def test_2025_never_below_the_ordinary_worker_with_the_same_seniority():
    for months in range(0, 240, 6):
        assert tariff_for(date(2025, 6, 1), months, renovation=True) >= tariff_for(date(2025, 6, 1), months)


# --- אש"ל per work day --------------------------------------------------------------------------

def _worker(**kw):
    return _calc(_period_case("2023-01-01", "2023-12-30", industry="construction", wage=60, wage_type="hourly",
                              birth_year=1985, **{"is_renovation_worker": True, **kw}))


def test_twenty_for_every_work_day_without_a_meal():
    none, two = _worker(employer_meal_days=0), _worker(employer_meal_days=2)
    days = len({s["date"] for s in none["shifts"]})
    assert none["rights_results"]["daily_meals"]["grand_total"] == 20 * days
    assert two["rights_results"]["daily_meals"]["grand_total"] == 20 * (days - 2 * 52)  # 52 whole weeks
    assert _worker()["rights_results"]["daily_meals"]["grand_total"] == 20 * days  # not stated: none supplied


def test_only_a_renovation_worker_and_only_when_claimed():
    off = {"right_toggles": {"daily_meals": {"enabled": False}}}
    for case in (_worker(is_renovation_worker=False), _worker(**off), _worker(employer_meal_days=7)):
        assert not case["rights_results"]["daily_meals"]["entitled"]


def test_meals_not_stated_is_a_yellow_sentence():
    stated, not_stated = (" ".join(_paragraphs(_export(_worker(employer_meal_days=n)))) for n in (0, None))
    assert "20 ₪" in stated and stated != not_stated
    assert "דמי כלכלה" not in stated + not_stated


def _on_site(end="17:30", km=60, reno=False, **claim):
    case = _on_site_case("construction", "weekly", 3, travel_distance_km=km, is_renovation_worker=reno)
    case["claim_document"].pop("lodging_demand")
    case["claim_document"] |= claim
    case["work_patterns"][0]["default_shifts"] = [tr("08:00", end)]
    return _calc(case)


def test_a_night_claimed_replaces_the_day():
    """§47(ד): the higher of the two, not both."""
    with_nights = _on_site(reno=True, lodging_demand="employer")["rights_results"]
    without = _on_site(reno=True, lodging_demand="own_choice")["rights_results"]
    nights = with_nights["meal_allowance"]["grand_total_nights"]
    gap = without["daily_meals"]["grand_total"] - with_nights["daily_meals"]["grand_total"]
    assert nights > 0 and gap == pytest.approx(20 * nights)


# --- who demanded the lodging -------------------------------------------------------------------

FACTS = {"employer_transport": False}


@pytest.mark.parametrize("kw, basis, reason", [
    ({"lodging_demand": "employer", "end": "15:00", "km": 5}, "employer", None),
    ({"lodging_demand": "own_choice", "lodging_claim_anyway": True, **FACTS}, None, "own_choice"),
    (FACTS, "circumstances", None),
    ({"lodging_demand": "no_way_home", **FACTS}, "circumstances", None),
    ({"km": 40, **FACTS}, "circumstances", None),
    ({}, None, "demand_not_shown"),
    ({"employer_transport": True}, None, "demand_not_shown"),
    ({"km": 39, **FACTS}, None, "demand_not_shown"),
    ({"km": None, **FACTS}, None, "demand_not_shown"),
    ({"end": "17:00", **FACTS}, None, "demand_not_shown"),  # after 17:00, not at 17:00
    ({"end": "17:00", "lodging_claim_anyway": True, **FACTS}, "lawyer", None),
])
def test_when_the_nights_are_claimed(kw, basis, reason):
    meal = _on_site(**kw)["rights_results"]["meal_allowance"]
    assert (meal["demand_basis"], meal["not_entitled_reason"]) == (basis, reason)
    assert meal["entitled"] == (basis is not None) == (meal["grand_total_value"] > 0)


def _shifts(*ends):
    """One shift a day from 08:00 on 1.1.2023; hours of the end counted from midnight."""
    first = date(2023, 1, 1)
    out = []
    for i, hours in enumerate(ends):
        day = first + timedelta(days=i)
        start = datetime.combine(day, time(8))
        out.append(Shift(id=str(i), date=day, start=start, end=datetime.combine(day, time(0)) + timedelta(hours=hours)))
    return out


@pytest.mark.parametrize("ends, late", [
    ((18, 18, 16), True), ((18, 16), False), ((26, 26, 16), True),  # past midnight is late
    ((), None)])
def test_most_of_the_days_ended_late(ends, late):
    period = LodgingInput(periods=[LodgingPeriod(id="l", start=date(2023, 1, 1), end=date(2023, 1, 31), pattern_type="weekly")])
    assert lodging_demand(ClaimDocumentInput(), D(60), _shifts(*ends), period).late_finish is late


def test_travel_does_not_depend_on_the_demand():
    a, b = (_on_site(lodging_demand=d)["rights_results"]["travel"]["grand_total_value"] for d in ("employer", "own_choice"))
    assert a == b


def test_the_claim_argues_only_what_is_relied_on():
    text = {k: " ".join(_paragraphs(_export(_on_site(**kw)))) for k, kw in {
        "employer": {"lodging_demand": "employer", "lodging_demand_details": "מנהל העבודה הורה לו ללון באתר"},
        "circumstances": FACTS, "lawyer": {"lodging_claim_anyway": True}, "none": {}}.items()}
    assert "מנהל העבודה הורה לו ללון באתר" in text["employer"] and "17:00" not in text["employer"]
    assert "17:00" in text["circumstances"] and "סויטי" in text["circumstances"] and "סויטי" not in text["employer"]
    assert 'אש"ל' not in text["none"]
