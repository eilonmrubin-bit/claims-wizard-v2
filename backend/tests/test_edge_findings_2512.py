"""The mistakes the edge bank and the skills-against-code reading found on 25.12.2026, one test each.
None of them changed an amount that was right; the wrong ones refused a calculation or a document, or
showed on the screen a sum that is not the claim."""

import copy
import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.export.affidavit_docx import build_affidavit_docx_checked, parse_options
from app.export.claim_docx import build_claim_docx_checked
from app.export.excel_appendix import build_appendix
from app.main import app
from tests.qa_cases import REGRESSION_CASES, _long_day_case, _period_case
from tests.test_claim_consistency import _calc, _paras

client = TestClient(app)


def _case(name: str) -> dict:
    return copy.deepcopy(next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"] == name))


def _claim(ssot: dict) -> str:
    return "\n".join(_paras(build_claim_docx_checked(ssot)[0]))


def _cells(ssot: dict, kind: str = "appendix") -> str:
    data, problems = build_appendix(ssot, kind=kind)
    assert problems == []
    return "\n".join(str(c.value) for ws in load_workbook(io.BytesIO(data)).worksheets for row in ws.iter_rows() for c in row
                     if c.value is not None)


# ------------------------------------------------------------------------------------ entering hours

def _clock(kind: str, count: int, start: str, end: str, rest: tuple | None = None) -> dict:
    """A day type entered as "טווח (שעה-שעה)", as the form sends it."""
    return {"type_id": kind, "count": count, "count_period": "weekly", "hours": 0, "break_minutes": 0,
            "shifts": [{"start_time": start, "end_time": end}],
            "breaks": [{"start_time": rest[0], "end_time": rest[1]}] if rest else None}


def _averages(types: list[dict], place: str = "average", **level_c) -> dict:
    c = _period_case("2024-01-01", "2024-06-30", wage=50, wage_type="hourly", birth_year=1985)
    c["work_patterns"][0].update(pattern_type="statistical", work_days=[])
    c["pattern_sources"] = [{"id": "wp0", "type": "statistical", "start": "2024-01-01", "end": "2024-06-30",
                             "level_c_data": {"day_types": types, "night_placement": place, **level_c}}]
    return c


def test_averages_entered_by_clock_are_calculated_as_the_same_length():
    clock = _calc(_averages([_clock("regular", 5, "07:00", "17:00", ("12:00", "12:30"))], input_mode="time_range"))
    length = _calc(_averages([{"type_id": "regular", "count": 5, "count_period": "weekly", "hours": 10, "break_minutes": 30}]))
    assert clock["claim_summary"] == length["claim_summary"]


@pytest.mark.parametrize("place", ["average", "employer_favor", "employee_favor"])
def test_a_night_by_clock_is_added_once_a_week_and_not_to_every_day(place):
    types = [_clock("regular", 4, "07:00", "15:00"), _clock("night", 1, "22:00", "06:00", ("01:00", "02:00"))]
    ssot = _calc(_averages(types, place, input_mode="time_range"))
    assert {round(m["pattern_weekly_hours"], 6) for m in ssot["month_aggregates"]} == {4 * 8 + 7}


def test_averages_by_clock_without_the_times_ask_for_them():
    r = client.post("/calculate", json=_averages(
        [{"type_id": "regular", "count": 5, "count_period": "weekly", "hours": 9, "break_minutes": 0}], input_mode="time_range"))
    assert r.status_code == 400 and "יש להזין שעת התחלה ושעת סיום עבור ימים רגילים" in r.text


@pytest.mark.parametrize("start,end", [("11:00", "03:00"), ("08:00", "08:00"), ("06:00", "00:00")])
def test_a_default_shift_that_ends_the_next_day_is_accepted_as_a_days_own(start, end):
    shift = {"start_time": start, "end_time": end}
    default = _period_case("2024-01-01", "2024-06-30", wage=50, wage_type="hourly", birth_year=1985)
    default["work_patterns"][0]["default_shifts"] = [shift]
    own = copy.deepcopy(default)
    own["work_patterns"][0].update(default_shifts=[], per_day={str(d): {"shifts": [shift], "breaks": []} for d in range(5)})
    assert _calc(default)["claim_summary"] == _calc(own)["claim_summary"]


# ----------------------------------------------------------------------------- the screen is the claim

def _screen(ssot: dict, rid: str) -> tuple[float, float]:
    claimed = next(r for r in ssot["claim_summary"]["per_right"] if r["right_id"] == rid)["after_limitation"]
    if rid == "overtime":
        return sum(t["amount_after"] for t in ssot["presentation"]["overtime_screen"]["total"]["tiers"]), claimed
    return sum(y["claimed"] for y in ssot["presentation"]["screen"][rid]["years"]), claimed


def test_a_month_whose_days_all_precede_the_claim_period_is_claimed_whole_on_the_screen():
    """The claim period starts after the last day before a break: the wage of that month was due at
    its end, so the month is claimed whole (user, 25.12.2026; its part was 0 before)."""
    c = _long_day_case("2015-01-01", "2024-05-31", wage=30, wage_type="hourly", birth_year=1985, filing_date="2026-12-20")
    c["employment_periods"] = [{"id": "ep0", "start": "2015-01-01", "end": "2019-06-10"},
                               {"id": "ep1", "start": "2019-08-01", "end": "2024-05-31"}]
    ssot = _calc(c)
    share = {tuple(m["month"]): m["fraction"] for m in ssot["limitation_results"]["month_fractions"]["general"]}
    window = next(w for w in ssot["limitation_results"]["windows"] if w["type_id"] == "general")["effective_window_start"]
    first = (int(window[:4]), int(window[5:7]))
    assert share.get(first) == 1
    for rid in ("overtime", "pension", "travel"):
        shown, claimed = _screen(ssot, rid)
        assert shown == pytest.approx(claimed, abs=0.01), rid
    # and the minimum-wage table of the claim starts with a month that is claimed
    rows = ssot["presentation"]["minimum_wages"]
    assert rows and tuple(rows[0]["first"]) >= first


def test_a_month_with_two_wages_is_claimed_once_on_the_screen():
    c = _period_case("2017-01-01", "2024-05-31", industry="construction", birth_year=1985, filing_date="2026-12-20")
    window = next(w for w in _calc(c)["limitation_results"]["windows"] if w["type_id"] == "general")["effective_window_start"]
    change = f"{window[:8]}10"
    c["seniority_input"]["prior_months"] = 40
    c["right_toggles"] = {"training_fund": {"enabled": True}}
    c["salary_tiers"] = [{"id": "a", "start": "2017-01-01", "end": f"{window[:8]}09", "amount": "8000", "type": "monthly", "net_or_gross": "gross"},
                         {"id": "b", "start": change, "end": "2024-05-31", "amount": "11000", "type": "monthly", "net_or_gross": "gross"}]
    ssot = _calc(c)
    for rid in ("training_fund", "pension", "travel"):
        shown, claimed = _screen(ssot, rid)
        assert shown == pytest.approx(claimed, abs=0.01), rid


# --------------------------------------------------------------------------------------- the documents

def test_overtime_partly_paid_says_so_also_for_a_global_daily_wage():
    for gender in ("male", "female"):
        ssot = _calc(_case(f"global daily wage, overtime paid in part, {gender}"))
        text = _claim(ssot)
        assert "עבור חלקן לא קיבל" in text and "כל תשלום (לא את שכר הבסיס" not in text
        doc, _ = build_affidavit_docx_checked(ssot, parse_options(
            {"document": "main", "verification": "physical", "language": "arabic"}, ssot, {}))
        assert "כל תשלום (לא את שכר הבסיס" not in "\n".join(_paras(doc))


def test_a_woman_is_spoken_of_in_the_feminine():
    c = _case("a woman who resigned as dismissed")
    c["claim_document"]["resignation_reason"] = "wage_withholding"
    text = _claim(_calc(c))
    assert "לדרוש ממנה כי תמשיך בעבודתה" in text and "ממנה כי ימשיך" not in text
    assert "אין לדרוש מהעובד שימשיך בעבודתו" in text  # the law's own words stay
    c = _long_day_case("2021-02-10", "2024-05-20", gender="female", birth_year=1985, wage=45, wage_type="hourly")
    c["salary_tiers"][0]["net_or_gross"] = "net"
    for kind in ("appendix", "detailed"):
        cells = _cells(_calc(c), kind)
        assert "שכרה החודשי ברוטו של התובעת" in cells and "שכרו החודשי" not in cells
        assert "ממשכורת התובעת" in cells and ("השעות שביצעה התובעת" in cells or kind == "detailed")
        # a ruling about another worker is quoted as it is
        assert "תחשיב התובע, שגילם את שכר הנטו" in cells


def test_the_youth_minimum_wage_line_fits_a_woman_and_the_first_person():
    for gender in ("male", "female"):
        c = _period_case("2021-01-01", "2024-06-30", wage=20, wage_type="hourly", gender=gender)
        c["personal_details"].update(birth_year=2004, birth_date="2004-08-17")
        ssot = _calc(c)
        assert ("עד שמלאו לתובעת 18 שנה" if gender == "female" else "עד שמלאו לתובע 18 שנה") in _claim(ssot)
        doc, _ = build_affidavit_docx_checked(ssot, parse_options(
            {"document": "main", "verification": "physical", "language": "arabic"}, ssot, {}))
        text = "\n".join(_paras(doc))
        assert "עד שמלאו לי 18 שנה, משכר המינימום לנער עובד" in text and "מלאו לו" not in text


def test_the_excel_cites_only_rules_that_the_case_used():
    adult = _cells(_calc(_long_day_case("2021-02-10", "2024-05-20", birth_year=1985)))
    assert "עבודת הנוער" not in adult and "22.6.2026" not in adult
    late = _cells(_calc(_long_day_case("2023-02-10", "2026-11-20", birth_year=1985)))
    assert "22.6.2026" in late


def test_vacation_years_all_claimed_are_not_said_to_be_partly_barred():
    """The general limitation cuts the employment; vacation, whose limitation is its own, is not cut."""
    ssot = _calc(_long_day_case("2019-01-01", "2024-05-20", birth_year=1985, filing_date="2026-12-01"))
    years = ssot["rights_results"]["vacation"]["years"]
    cut = any(y["claimable_fraction"] < 1 for y in years)
    line = next(p for p in _claim(ssot).split("\n") if "ימי חופשה" in p and "זכאי" in p and "שנת" in p)
    assert ("בשנים שלא התיישנו" in line) is cut


def test_a_total_and_its_rest_that_round_apart_by_an_agora_are_not_a_mistake():
    """521.235 less 500 is written 521.24 and 21.23: each is right by itself."""
    from app.export.claim_check import run_sums
    run = [(0, '20,849.40 ₪ * 2.5% = 521.24 ₪;'), (1, 'סה"כ: 521.24 ₪'), (2, 'בניכוי סכומים ששילמה הנתבעת: 500.00 ₪')]
    assert run_sums([*run, (3, 'סה"כ לתביעה: 21.23 ₪')])[3] == []
    assert run_sums([*run, (3, 'סה"כ לתביעה: 21.20 ₪')])[3]


def test_the_youth_minimum_in_the_excel_fits_a_woman():
    c = _period_case("2024-01-01", "2024-06-30", birth_year=2007, wage=3000, gender="female")
    cells = _cells(_calc(c))
    assert "לתובעת טרם מלאו 18 שנה, ולכן חל שכר המינימום לנער עובד" in cells and "נמוך ממנה" not in cells
