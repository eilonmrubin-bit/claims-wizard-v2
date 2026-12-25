"""Section 14 by the periods deposited for (severance/SKILL.md §Section 14 by Deposit Periods, user
decision 25.12.2026): 28% of the last wage where the 6% was deposited, the full severance elsewhere."""

import io
import re
import zipfile

import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.request_validation import validate_calculate_request
from tests.qa_cases import _long_day_case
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
