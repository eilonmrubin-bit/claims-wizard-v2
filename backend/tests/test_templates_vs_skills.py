"""Contradictions found by the survey of 24.12.2026 between the claim, the affidavit and the Excel
appendix on one side and the skills on the other: each stays fixed, in its neighbours too."""

import io
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.export.affidavit_docx import build_affidavit_docx_checked, parse_options
from app.export.claim_docx import build_claim_docx_checked
from app.export.claim_travel import singular
from app.export.excel_appendix import _formula_problems, build_appendix
from app.export.excel_check import FormulaError, Sheets
from app.export.excel_net_gross_sources import base_text
from app.main import app
from app.modules.vacation_weeks import _week_work_days
from app.ssot import WorkPattern
from tests.compare_exports import _paras
from tests.qa_cases import REGRESSION_CASES, _period_case

client = TestClient(app)
CASES = {c["case_metadata"]["case_name"]: c for c in REGRESSION_CASES}
SURVEY = ["the pattern changes in mid-week", "monthly wage marked not global", "net wage in the first period only",
          "net wage in the second period only", "a woman who resigned", "one month of lodging"]
_done: dict[str, tuple] = {}


def _docs(name: str) -> tuple[dict, str, str]:
    """(ssot, claim, affidavit) of a case, each made once."""
    if name not in _done:
        r = client.post("/calculate", json=CASES[name])
        assert r.status_code == 200, r.text[:300]
        s = r.json()["ssot"]
        claim, bad = build_claim_docx_checked(s)[:2]
        aff, bad_aff = build_affidavit_docx_checked(
            s, parse_options({"document": "main", "language": "arabic"}, s, {}))[:2]
        assert not bad and not bad_aff
        _done[name] = s, "\n".join(_paras(claim)), "\n".join(_paras(aff))
    return _done[name]


# ---- the appendix's own formulas ----

@pytest.mark.parametrize("name", SURVEY + ["pension waiting, age 21 before its end", "metal, 6% first months",
                                           "agriculture", "limitation cuts the period"])
def test_the_sheets_formulas_give_the_claims_amounts(name):
    assert build_appendix(_docs(name)[0], today=date(2026, 12, 24))[1] == []


def test_a_sheet_that_totals_more_is_caught():
    data, _ = build_appendix(_docs("a woman who resigned")[0], today=date(2026, 12, 24))
    wb = load_workbook(io.BytesIO(data))
    ws = wb["חופשה"]
    cell = next(c for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))

    class Result:
        claimable_cell = final_cell = cell.coordinate

    class Sheet:
        name, result = "חופשה", Result

    amount = Sheets(wb).cell("חופשה", cell.coordinate)
    right = {"name": "חופשה", "after_limitation": amount, "after_deductions": amount}
    assert _formula_problems(Sheets(wb), right, Sheet) == []
    cell.value += "+1"
    assert len(_formula_problems(Sheets(wb), right, Sheet)) == 2
    cell.value = "=VLOOKUP(A1,B1:C3,2)"  # not known: said, never passed over
    assert "אינה ניתנת לבדיקה" in _formula_problems(Sheets(wb), right, Sheet)[0]
    with pytest.raises(FormulaError):
        Sheets(wb).formula("חופשה", "VLOOKUP(A1,B1:C3,2)")


# ---- the vacation week ----

def _wp(a: str, b: str, days: list[int]) -> WorkPattern:
    return WorkPattern(id=a, start=date.fromisoformat(a), end=date.fromisoformat(b), work_days=days)


def test_a_week_follows_the_pattern_of_each_day():
    sun_thu, mon_fri = [0, 1, 2, 3, 4], [1, 2, 3, 4, 5]
    change = [_wp("2022-01-02", "2022-06-14", sun_thu), _wp("2022-06-15", "2022-12-31", mon_fri)]
    assert _week_work_days(date(2022, 6, 12), change) == 6  # Sunday-Tuesday, then Wednesday-Friday: all worked
    back = [_wp("2022-01-02", "2022-06-14", mon_fri), _wp("2022-06-15", "2022-12-31", sun_thu)]
    assert _week_work_days(date(2022, 6, 12), back) == 4  # Monday, Tuesday, Wednesday, Thursday
    assert _week_work_days(date(2021, 12, 26), [_wp("2021-12-29", "2022-12-31", sun_thu)]) == 5  # the first week


# ---- facts ----

def test_a_monthly_wage_marked_not_global_is_not_called_global():
    _, claim, aff = _docs("monthly wage marked not global")
    assert "גלובלי" not in claim and "גלובלי" not in aff


@pytest.mark.parametrize("name", ["net wage in the first period only", "net wage in the second period only"])
def test_a_net_agreement_is_said_only_of_its_periods(name):
    _, claim, aff = _docs(name)
    assert claim.count("הוסכם על שכר נטו בחלק מתקופות העבודה, כך שבתקופות אלה") == 1
    assert aff.count("הוסכם על שכר נטו בחלק מתקופות העבודה, כך שבתקופות אלה") == 1


def test_the_affidavit_letters_the_gross_up_appendix():
    _, claim, aff = _docs("net wage in the first period only")
    letters = lambda t: re.findall(r"מסומן (?:באות )?([א-ת]+(?:\"[א-ת])?')", t)  # noqa: E731
    assert "תחשיב רלוונטי מסומן" in claim and "תחשיב רלוונטי מסומן" in aff
    assert len(set(letters(aff))) == len(letters(aff))


def test_who_resigned_was_not_fired_and_a_woman_is_a_woman():
    _, claim, aff = _docs("a woman who resigned")
    assert "התובעת פוטרה" not in claim and "פוטרתי" not in aff
    assert not re.search(r"היה מבוטח(?!ת)|יתבע התובעת", claim)
    assert not re.search(r"הייתי מבוטח(?!ת)", aff)


@pytest.mark.parametrize("name", SURVEY)
def test_amounts_and_plurals_are_written_right(name):
    for text in _docs(name)[1:]:
        assert "₪ ₪" not in text
        assert not re.search(r"(?<![\d.,\-])1 (חודשים|ימים|שבועות|יציאות)(?![א-ת])", text)


def test_one_of_a_thing():
    assert singular("1 חודשים * 1 ימים = 11 ימים, 0.1 חודשים") == "חודש אחד * יום אחד = 11 ימים, 0.1 חודשים"


def test_the_trips_home_carry_the_dates_of_the_lodging():
    _, claim, _ = _docs("one month of lodging")
    assert "(בתקופת הלינה שמיום 01.02.2023 ועד יום 28.02.2023)" in claim


# ---- explanations in the appendix ----

@pytest.mark.parametrize("ot, has, lacks", [
    ((False, False), "בכל חודש. ", "שעות העבודה הנוספות"), ((True, False), "ששולם בעד שעות העבודה הנוספות", "חלק משעות"),
    ((True, True), "חלק משעות העבודה הנוספות", "לרבות שכר הבסיס ששולם בעד שעות"), ((False, True), "שלא שולם בעדן כל שכר", "שכר הבסיס ששולם")])
def test_the_gross_up_base_by_what_was_paid(ot, has, lacks):
    text = base_text(ot)
    assert has in text and lacks not in text
    assert (", אינן" in text) == any(ot)  # the comma closes the added clause only


# ---- the construction wage orders: the claim period decides which one is stated (user, 24.12.2026) ----

@pytest.mark.parametrize("start, end, old, new", [("2022-01-01", "2025-03-31", True, False),
                                                  ("2022-01-01", "2025-04-01", True, True),
                                                  ("2025-04-01", "2026-06-30", False, True)])
def test_the_construction_wage_order_by_the_claim_period(start, end, old, new):
    r = client.post("/calculate", json=_period_case(start, end, industry="construction", wage=5000))
    text = "\n".join(_paras(build_claim_docx_checked(r.json()["ssot"])[0]))
    assert ("כל 3 שנות ותק בענף, עד דרגה 3" in text) is old
    assert ("סעיפים 8–10 ו-16 לצו ההרחבה מ-2025" in text) is new
    assert ("עד ליום 31.03.2025 לא יפחת" in text) is (old and new)
    orders = {(True, False): "צו ההרחבה לשנת 2015", (True, True): "צווי ההרחבה לשנת 2015 ולשנת 2025",
              (False, True): "צו ההרחבה לשנת 2025"}[old, new]
    assert f"בהתאם להוראות {orders}, וכדלהלן" in text


@pytest.mark.parametrize("permit, said", [(None, False), ("without", False), ("bought", False), ("with", True)])
def test_the_permit_is_named_only_when_there_was_one(permit, said):
    case = _period_case("2021-01-01", "2024-06-30", industry="construction")
    case["claim_document"]["work_permit"] = permit
    s = client.post("/calculate", json=case).json()["ssot"]
    claim = "\n".join(_paras(build_claim_docx_checked(s)[0]))
    aff = "\n".join(_paras(build_affidavit_docx_checked(
        s, parse_options({"document": "main", "language": "arabic"}, s, {}))[0]))
    for text in (claim, aff):
        assert "שנים בענף הבנייה" in text
        assert ('עפ"י אישור מדור מת"ש שברשות האוכלוסין' in text) is said and 'אישור התמ"ת' not in text
