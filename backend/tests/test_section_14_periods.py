"""Section 14 by the periods deposited for (severance/SKILL.md §Section 14 by Deposit Periods, user
decision 25.12.2026): 28% of the last wage where the 6% was deposited, the full severance elsewhere."""

import io
import re
import zipfile

import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.request_validation import validate_calculate_request
from tests.qa_cases import _long_day_case, _period_case
from tests.test_claim_consistency import _calc
from tests.test_limitation_payment_date import _sheets

START, MID, END = "2019-01-01", "2021-01-01", "2022-12-31"
FIRST = [{"start": START, "end": "2020-12-31"}]


def _case(deposits, periods=None, industry="construction", raise_to=8000, start=START, reason="fired", **kw) -> dict:
    """6,000 a month for two years, then 8,000; `periods` = the periods deposited for."""
    c = _long_day_case(start, END, industry=industry, birth_year=1985, filing_date="2023-06-01", termination_reason=reason, **kw)
    tier = {"type": "monthly", "net_or_gross": "gross"}
    c["salary_tiers"] = [{"id": "a", "start": start, "end": "2020-12-31", "amount": "6000", **tier},
                         {"id": "b", "start": MID, "end": END, "amount": str(raise_to), **tier}]
    c["right_specific_inputs"] = {"pension": {"insured_at_start": True}}
    if periods is not None:
        c["right_specific_inputs"]["severance"] = {"deposit_periods": periods}
    c["deductions_input"] = {**c.get("deductions_input", {}), "severance": str(deposits)}
    return c


def _sv(case: dict) -> tuple[dict, float, dict]:
    ssot = _calc(case)
    row = next((r for r in ssot["claim_summary"]["per_right"] if r["right_id"] == "severance"), {})
    return ssot["rights_results"]["severance"], float(row.get("after_deductions") or 0), ssot


def _claim(ssot: dict) -> str:
    data, problems = build_claim_docx_checked(ssot)[:2]
    assert problems == []
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    return "\n".join("".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", p)) for p in xml.split("</w:p>"))


def test_two_years_deposited_and_two_not():
    """The example of the decision: 28% of 8,000 for two years and 8,000 for each of the other two."""
    sv, claimed, ssot = _sv(_case(8640, FIRST, "general"))
    assert (sv["path"], sv["section_14_partial"]) == ("section_14_holds", True)
    assert claimed == pytest.approx(20480, rel=1e-3)
    assert float(sv["section_14_covered"]) == pytest.approx(0.72 * 16000, rel=1e-3)
    assert sum(float(m["claim_amount"]) for m in sv["monthly_breakdown"]) == pytest.approx(claimed)
    text = _claim(ssot)
    assert "לפי סעיף 14 לחוק פיצויי פיטורים בתקופת ההפקדות 01.01.2019–31.12.2020 (72% מהפיצויים בגין אותה תקופה)" in text
    sheet = next(t for k, t in _sheets(ssot).items() if "פיצויי פיטורין" in k)
    assert "בתקופה שבה לא בוצעו הפקדות נתבעים הפיצויים במלואם" in sheet and "72%" in sheet


def test_deposited_all_along_is_the_top_up_of_the_last_wage():
    sv, claimed, ssot = _sv(_case(20160, None, "general"))
    assert (sv["path"], sv["section_14_partial"]) == ("section_14_holds", False)
    assert claimed == pytest.approx(8960, rel=1e-3)
    assert "(72% מהפיצויים בגין כל התקופה)" in _claim(ssot)


@pytest.mark.parametrize("deposits,periods", [(8640, None), (5000, FIRST), (0, FIRST), (8640, [])])
def test_without_the_periods_or_with_too_little_they_are_credited(deposits, periods):
    """No periods, or deposits below the periods' own requirement: section 14 falls, as before."""
    sv, claimed, _ = _sv(_case(deposits, periods, "general"))
    assert sv["path"] == "section_14_falls" and not sv["section_14_partial"]
    assert claimed == pytest.approx(32000 - deposits, rel=1e-3)


@pytest.mark.parametrize("deposits,periods,expected", [
    (28000, None, 1120),  # 8.33% all along: only the rise of the wage is left of the 28%
    (12000, FIRST, 16000 + 4480 - 3360),  # 8.33% in the first two years only
    (20000, FIRST, 16000),  # never more than the top-up of the months deposited for
])
def test_deposits_above_the_orders_rate_are_on_account_of_the_top_up(deposits, periods, expected):
    sv, claimed, ssot = _sv(_case(deposits, periods, "general"))
    assert sv["path"] == "section_14_holds" and float(sv["section_14_excess"]) > 0
    assert claimed == pytest.approx(expected, abs=12)
    assert sum(float(m["claim_amount"]) for m in sv["monthly_breakdown"]) == pytest.approx(claimed)
    assert "וההפקדות שמעבר לשיעור שבצו" in _claim(ssot)
    _sheets(ssot)


def test_industries_whose_deposit_replaces_the_whole_severance():
    for industry in ("construction", "cleaning"):
        sv, claimed, ssot = _sv(_case(16000, FIRST, industry))
        months = {tuple(m["month"]): float(m["claim_amount"]) for m in sv["monthly_breakdown"]}
        assert sv["path"] == "section_14_holds", industry
        assert all(v == pytest.approx(0, abs=0.01) for (y, _), v in months.items() if y < 2021), industry
        assert all(v > 600 for (y, _), v in months.items() if y >= 2021), industry
        assert claimed == pytest.approx(sum(months.values())), industry
        assert "בתקופת ההפקדות" in _claim(ssot), industry


def test_a_month_deposited_in_part_and_two_periods():
    periods = [{"start": START, "end": "2019-01-15"}, {"start": "2020-01-01", "end": "2020-12-31"}]
    sv, _, ssot = _sv(_case(5000, periods, "general"))
    share = {tuple(d["month"]): float(d["deposited_share"]) for d in sv["full_severance"]["base_monthly_detail"]}
    assert share[2019, 1] == pytest.approx(15 / 31) and share[2019, 2] == 0 and share[2020, 6] == 1
    assert "01.01.2019–15.01.2019 ו-01.01.2020–31.12.2020" in _claim(ssot)


def test_the_waiting_months_are_claimed_in_full():
    """Months in which the order did not oblige a deposit are not replaced by one."""
    c = _case(6480, FIRST, "general")  # 18 months of 360
    c["right_specific_inputs"]["pension"] = {}
    sv, _, _ = _sv(c)
    d = {tuple(x["month"]): x for x in sv["full_severance"]["base_monthly_detail"]}
    assert float(d[2019, 3]["section_14_covered"]) == 0 and float(d[2019, 9]["section_14_covered"]) > 0


def test_resignation_is_not_touched():
    with_p, without = (_sv(_case(8640, p, "general", reason="resigned"))[1] for p in (FIRST, None))
    assert with_p == without


def test_a_short_employment_after_a_long_break():
    """The order's contributions of the short employment are claimed only where none were deposited."""
    c = _case(8640, FIRST, "general")
    c["employment_periods"] = [{"id": "ep0", "start": START, "end": "2021-06-30"}, {"id": "ep1", "start": "2022-03-01", "end": END}]
    sv, _, ssot = _sv(c)
    assert sv["section_14_partial"] and float(sv["short_period_contributions"]["grand_total"]) == pytest.approx(8000 * .06 * 10, rel=1e-3)
    c["right_specific_inputs"]["severance"]["deposit_periods"] = [*FIRST, {"start": "2022-03-01", "end": END}]
    c["deductions_input"]["severance"] = "13440"
    sv, _, ssot = _sv(c)
    assert sv["section_14_partial"] and sv["short_period_contributions"] is None
    _claim(ssot)


@pytest.mark.parametrize("row,word", [({"start": "2020-05-01"}, "תאריך הסיום"),
                                      ({"start": "2020-05-01", "end": "2020-04-01"}, "קודם")])
def test_a_broken_period_is_refused_in_hebrew(row, word):
    errors = validate_calculate_request(_case(1, [row]))
    assert any("הפקדה לפיצויים 1" in e["message"] and word in e["message"] for e in errors)
    assert validate_calculate_request(_case(1, [{"start": None, "end": None}])) == []


# ---- 25.12.2026: deposits made before the order's age are on account of the severance of those months ----

def _young(deposits, periods=None, **kw) -> dict:
    """6,000 a month for two years, 21 (a woman 20) at the end of the first."""
    c = _period_case("2023-01-01", "2024-12-31", **({"wage": 6000, "birth_year": 2003} | kw))
    c["right_specific_inputs"] = {"pension": {"insured_at_start": True}, "severance": {"deposit_periods": periods or []}}
    c["deductions_input"] = {"severance": str(deposits)}
    return c


@pytest.mark.parametrize("deposits, credited, due", [
    (8640, 4320, 3360),   # the example of the decision: 6% all along
    (4320, 0, 7680),      # only from 21
    (20000, 6000, 0),  # the severance before 21 in full, and the rest is above the rate
])
def test_deposits_before_21_are_credited(deposits, credited, due):
    sv, claimed, ssot = _sv(_young(deposits))
    assert sv["path"] == "section_14_holds" and sv["on_account"] == pytest.approx(credited, rel=1e-3)
    assert claimed == pytest.approx(due, rel=1e-3)
    assert ("לפני שמלאו לתובע 21 שנה, על חשבון הפיצויים" in _claim(ssot)) == (credited > 0 and due > 0)


def test_deposits_before_the_age_other_cases():
    woman = _sv(_young(8640, birth_year=2004, gender="female"))[0]
    assert woman["on_account_age"] == 20 and woman["on_account"] == pytest.approx(4320, rel=1e-3)
    # only the entered periods hold: a half year before 21 and a half year after it
    part = _sv(_young(4000, [{"start": "2023-07-01", "end": "2024-06-30"}]))[0]
    assert part["section_14_partial"] and part["on_account"] == pytest.approx(1840, rel=1e-3)
    # an order without an age, and a worker who was 21 all along
    for kw in ({"industry": "construction"}, {"birth_year": 1990}):
        assert _sv(_young(12000, **kw))[0]["on_account"] == 0


def test_the_age_by_the_full_birth_date():
    case = _young(0)
    case["personal_details"]["birth_date"] = "2003-05-16"
    rows = {tuple(m["month"]): m["amount"] for m in _sv(case)[0]["required_contributions"]["base_monthly_detail"]}
    assert rows[(2024, 4)] == 0 and rows[(2024, 5)] == pytest.approx(360 * 16 / 31) and rows[(2024, 6)] == pytest.approx(360)


@pytest.mark.parametrize("deposits, periods, credited, excess, due", [
    (12000, None, 6000, 1680, 0),  # 8.33% all along: nothing is left
    (6000, [{"start": "2024-01-01", "end": "2024-12-31"}], 0, 1680, 6000),  # 8.33% from 21 only: the year before it in full
    (4320, [{"start": "2024-01-01", "end": "2024-12-31"}], 0, 0, 7680),  # 6% from 21 only
    (6000, None, 1680, 0, 6000),  # the periods were not entered
    (30000, None, 6000, 1680, 0),
])
def test_the_surplus_before_21_and_above_the_rate_is_counted_once(deposits, periods, credited, excess, due):
    sv, claimed, ssot = _sv(_young(deposits, periods))
    assert (sv["on_account"], sv["section_14_excess"]) == (pytest.approx(credited, abs=1), pytest.approx(excess, abs=1))
    assert claimed == pytest.approx(due, abs=1)
    assert ("לפני שמלאו לתובע 21 שנה" in _claim(ssot)) == (credited > 0 and due > 0)
    _sheets(ssot)


def test_the_registry_report_stays_cited_with_the_early_deposits():
    """The exhibit had a letter that nothing in the claim referred to (25.12.2026)."""
    case = _young(9000)
    case["claim_document"] = {**(case.get("claim_document") or {}), "work_permit": "with"}
    text = _claim(_sv(case)[2])
    assert "ריכוז נתוני השתכרות שנתיים מסומן באות" in text and "9,000.00 ₪" in text
    assert "ניכה התובע את כל הסכומים" not in text and "על חשבון הפיצויים: 4,680.00 ₪" in text


@pytest.mark.parametrize("born, start, insured, first_day", [
    ("2003-05-08", "2023-01-01", True, "2024-05-08"),  # 21 inside a month
    ("1990-01-01", "2023-01-15", False, "2023-07-15"),  # the end of the waiting period inside a month
])
def test_deposits_from_a_duty_that_starts_inside_a_month(born, start, insured, first_day):
    """That month's contribution is only for the days from the duty on, and was cut by the deposit days once
    more (25.12.2026): periods that hold every duty looked partial."""
    def case(deposits, from_day):
        c = _period_case(start, "2024-12-31", wage=6000, birth_year=int(born[:4]))
        c["personal_details"]["birth_date"] = born
        c["right_specific_inputs"] = {"pension": {"insured_at_start": insured},
                                      "severance": {"deposit_periods": [{"start": from_day, "end": "2024-12-31"}]}}
        c["deductions_input"] = {"severance": str(deposits)}
        return c

    sv, _, _ = _sv(case(1, first_day))
    required = sv["section_14_comparison"]["required_contributions_total"]
    for deposits in (required + 0.01, required + 500):
        sv, claimed, _ = _sv(case(deposits, first_day))
        cmp_ = sv["section_14_comparison"]
        assert cmp_["required_in_deposit_periods"] == pytest.approx(required) and sv["section_14_partial"]
        assert sv["on_account"] == 0 and sv["section_14_excess"] == pytest.approx(deposits - required, abs=0.02)
        assert claimed == pytest.approx(sv["full_severance"]["grand_total"] - deposits, abs=0.05)
    # from a week later, a week of the duty was not deposited for
    later = first_day[:-2] + f"{int(first_day[-2:]) + 7:02d}"
    part = _sv(case(required - 1, later))[0]["section_14_comparison"]["required_in_deposit_periods"]
    assert part == pytest.approx(required - 360 * 7 / 31)


def test_a_wage_change_inside_the_month_the_duty_starts():
    c = _young(20000, [{"start": "2024-05-20", "end": "2024-12-31"}])
    c["personal_details"]["birth_date"] = "2003-05-20"
    tier = c["salary_tiers"][0]
    c["salary_tiers"] = [{**tier, "end": "2024-05-10"}, {**tier, "id": "t1", "amount": "7000", "start": "2024-05-11"}]
    cmp_ = _sv(c)[0]["section_14_comparison"]
    assert cmp_["required_in_deposit_periods"] == pytest.approx(cmp_["required_contributions_total"])
