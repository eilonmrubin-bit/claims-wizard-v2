"""What a travel day is worth: the plaintiff's cost against the daily cap, and the warnings
(travel/SKILL.md §Daily Cost, user decisions 22.12.2026)."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.travel_cost import capped, day_costs
from app.pipeline import run_full_pipeline
from tests.qa_cases import _on_site_case, _period_case
from tests.test_claim_consistency import _calc, _paras, build_claim_docx_checked
from tests.test_claim_export import _computed_ssot, _export, _text
from tests.test_golden_rules import run

DAY = date(2024, 3, 5)
def cap(industry, km, d):
    return D("33.9") if km and km >= 40 else D("22.6")


@pytest.mark.parametrize("industry, km, fare, rate", [
    ("general", None, "18", "18"), ("general", None, "40", "22.6"), ("general", None, None, "22.6"),
    ("cleaning", None, "11.8", "11.8"), ("halls", None, "18", "18"),
    ("construction", 0, "30", "22.6"), ("construction", 40, "30", "30"), ("construction", 40, "50", "33.9"),
    # the order refunds the fare itself; never below the general rate (user, 13.12 and 22.12.2026)
    ("wood", None, "30", "30"), ("wood", None, "18", "22.6"), ("agriculture", None, "18", "22.6"),
])
def test_lower_of_cost_and_cap(industry, km, fare, rate):
    assert capped(cap, D(fare) if fare else None)(industry, km, DAY) == D(rate)


def test_day_costs():
    # slept on site: a day of leaving or returning is one way, half of the trip home and back
    assert day_costs(None, D(36), on_site=True) == (36, 18)
    assert day_costs(D(30), D(36), on_site=True) == (30, 18)
    assert day_costs(D(30), None, on_site=True) == (30, 15)
    # home or an apartment: the trip home is not the daily way to work
    assert day_costs(D(30), D(90), on_site=False)[0] == 30
    assert day_costs(None, D(90), on_site=False)[0] is None and day_costs(D(0), None, on_site=False) == (None, None)


def _on_site(home_cost, nights=3, pattern="weekly", count=1, end="2024-05-20", filing="2026-12-01"):
    case = _period_case("2021-02-10", end, birth_year=1985, industry="construction", filing_date=filing)
    case["claim_document"] |= {"lodging_place": "sites", "home_travel_cost": home_cost, "lodging_demand": "employer"}
    case["lodging_input"] = {"periods": [{"id": "l", "start": "2021-02-01", "end": end, "pattern_type": pattern,
        "cycle_weeks": 1, "visit_groups": [{"id": "g", "nights_per_visit": nights, "count": count}]}]}
    return _calc(case)


@pytest.mark.parametrize("pattern, nights", [("weekly", 3), ("monthly", 12)])
def test_sleeping_on_site_prices_each_kind_of_day(pattern, nights):
    """Five work days, three nights: two days of one way (18 ₪), one day both ways (36 → the cap)."""
    t = _on_site("36", nights, pattern)["rights_results"]["travel"]
    assert t["missing_details"] == ["route"] and t["cost_below_cap"]
    for m in t["monthly_breakdown"]:
        trips = m["travel_days"] - m["commute_days"]
        assert not trips or D(str(m["trip_rate"])) == 18
        assert D(str(m["claim_amount"])) == trips * 18 + D("22.6") * m["commute_days"]
    assert any(m["commute_days"] for m in t["monthly_breakdown"])
    dear = _on_site("120", nights, pattern)["rights_results"]["travel"]
    assert all(D(str(m["claim_amount"])) == D("22.6") * m["travel_days"] for m in dear["monthly_breakdown"])
    assert _on_site(None, nights, pattern)["rights_results"]["travel"]["missing_details"] == ["route", "home_cost"]


@pytest.mark.parametrize("filing", ["2026-12-01", "2029-01-17"])
def test_claim_with_two_travel_rates(filing):
    """The claim check adds up every line, also when the claim period starts inside a month."""
    paras = _paras(build_claim_docx_checked(_on_site("36", filing=filing))[0])
    assert any("בסך 18.00 ₪ ליום יציאה לביתו או חזרה לאתר, ו-22.60 ₪ ליום שבו נסע מביתו לעבודה וחזר." in p
               for p in paras)
    assert any(" ימי נסיעה * 18.00 ₪ + " in p for p in paras)
    # the month the claim period starts in is whole: no line at the month's average (user, 25.12.2026)
    assert not any("ימי נסיעה, ובסה\"כ" in p for p in paras)


def test_pipeline_uses_the_cost_and_reports_what_is_missing():
    s = run(date(2023, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1))
    t = s.rights_results.travel
    assert t.missing_details == ["route", "daily_cost"] and not t.cost_below_cap
    s.input.travel_daily_fare, s.input.travel_route = D(18), "אוטובוס"
    res = run_full_pipeline(s.input)
    assert res.success
    low = res.ssot.rights_results.travel
    assert low.missing_details == [] and low.cost_below_cap
    assert low.grand_total_value == low.grand_total_travel_days * D(18)
    assert low.grand_total_travel_days == t.grand_total_travel_days


def test_claim_states_the_route_and_the_cost():
    # the figures inside the route are the lawyer's words: the claim check does not stop on them
    text = _text(_export(_computed_ssot(termination_reason="fired", travel_daily_fare=17.5,
                                        travel_route="אוטובוס מהבית למחסום (6.50 ₪) ומוניות שירות לעבודה (11 ₪).")))
    assert ("וחזרה, בעלות יומית של 17.50 ₪, על חשבונו. מסלול הנסיעה: אוטובוס מהבית למחסום (6.50 ₪) "
            "ומוניות שירות לעבודה (11 ₪)." in text)
    assert "בסך 17.50 ₪ לכל יום עבודה" in text and "[עלות הנסיעה" not in text and "[קטעי" not in text


def test_travel_not_claimed_asks_for_nothing():
    text = _text(_export(_computed_ssot(termination_reason="fired", right_toggles={"travel": {"enabled": False}})))
    assert "וחזרה, על חשבונו." in text and "מסלול הנסיעה" not in text and "[עלות הנסיעה" not in text


def test_daily_travel_from_an_apartment():
    text = _text(_export(_computed_ssot(
        termination_reason="fired", industry="construction", travel_daily_fare=12, travel_route="אוטובוס",
        claim_document={"lodging_place": "own_apartment", "home_travel_cost": 60})))
    assert "התובע נסע מדי יום ממקום לינתו לעבודה וחזרה, בעלות יומית של 12.00 ₪, על חשבונו. מסלול הנסיעה: אוטובוס." in text


def test_pension_warns_after_a_long_break_without_changing_the_amount():
    from tests.test_golden_rules import FULL, SUN_THU
    def pension(gap_end, industry="general"):
        eps = [(date(2021, 1, 1), date(2021, 12, 31)), (gap_end, date(2024, 12, 31))]
        return run(eps=eps, patterns=[(a, b, SUN_THU, [FULL], []) for a, b in eps],
                   salaries=[(a, b, 50, "hourly") for a, b in eps], filing=date(2025, 6, 1),
                   industry=industry, insured=False).rights_results.pension
    long = pension(date(2022, 9, 1))
    assert long.restarts_after_long_break == [date(2022, 9, 1)]
    assert next(m for m in long.months if m.month == (2022, 9)).month_value > 0
    assert pension(date(2022, 6, 1)).restarts_after_long_break == []
    assert pension(date(2022, 9, 1), "construction").restarts_after_long_break == []


# --- slept at the work place, every industry (user, 24.12.2026) ---------------------------------------
def test_home_once_a_month_outside_construction():
    """The reported case: two travel days a month, not every work day; no אש"ל outside construction."""
    case = _on_site_case("general", "monthly", 22)
    s = _calc(case)
    t = s["rights_results"]["travel"]
    assert {(m["travel_days"], m["commute_days"]) for m in t["monthly_breakdown"]} == {(2, 0)}
    assert not (s["rights_results"].get("meal_allowance") or {}).get("grand_total_value")
    text = "\n".join(_paras(build_claim_docx_checked(s)[0]))
    assert "הולן באתרי הנתבעת" in text and 'אש"ל' not in text
    every_day = _calc(case | {"claim_document": case["claim_document"] | {"lodging_place": "employer_apartment"}})
    assert every_day["rights_results"]["travel"]["grand_total_travel_days"] > 800


def test_slept_on_site_without_lodging_periods_is_reported():
    case = _on_site_case("general", "monthly", 22) | {"lodging_input": None}
    assert "lodging_periods" in _calc(case)["rights_results"]["travel"]["missing_details"]
    case["claim_document"]["lodging_place"] = "home"
    assert "lodging_periods" not in _calc(case)["rights_results"]["travel"]["missing_details"]


@pytest.mark.parametrize("cost, head", [
    ("80", "בהתאם לסעיף 39 לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה מלאות לפי תעריף התחבורה הציבורית, בסך 40.00 ₪ ליום יציאה"),
    ("36", "ובחלק מימי הנסיעה הסכום הקבוע בו גבוה מעלות הנסיעה באותם ימים. "),
    ("20", "בהתאם לצו ההרחבה הכללי במשק"),
])
def test_actual_fare_of_a_worker_who_slept_on_site(cost, head):
    s = _calc(_on_site_case("agriculture", "weekly", 3, cost=cost))
    assert any(head in p for p in _paras(build_claim_docx_checked(s)[0]))
    assert s["rights_results"]["travel"]["actual_fare"] == (cost != "20")


def test_split_day_is_doubled_only_when_travelled_from_home():
    case = _on_site_case("halls", "weekly", 3)
    case["work_patterns"][0]["default_shifts"] = [{"start_time": "08:00:00", "end_time": "12:00:00"},
                                                  {"start_time": "17:00:00", "end_time": "21:00:00"}]
    t = _calc(case)["rights_results"]["travel"]
    full = next(w for w in t["weekly_detail"] if w["work_days"] == 5)
    assert full["travel_days"] == 4  # leaving, returning, and one day from home twice
