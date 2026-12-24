"""A resident under 18 pays no national insurance and no health tax (net-to-gross SKILL, "מתחת לגיל 18")."""
import io
from datetime import date
from decimal import Decimal as D

import pytest
from openpyxl import load_workbook

from app.export.excel_appendix import build_appendix
from app.modules.net_to_gross import gross_up, segment_of
from app.utils.age import under_18
from tests.qa_cases import REGRESSION_CASES
from tests.test_claim_consistency import _calc

CASES = {c["case_metadata"]["case_name"].split(", ", 2)[2]: c for c in REGRESSION_CASES
         if c["case_metadata"]["case_name"].startswith("net wage, turned 18")}
JUNE = date(2023, 6, 1)


def _case(prefix: str) -> dict:
    return _calc(next(c for name, c in CASES.items() if name.startswith(prefix)))


def test_under_18_until_the_birthday():
    born = date(2005, 9, 14)
    assert under_18(born, date(2023, 9, 13)) and not under_18(born, date(2023, 9, 14))
    assert not under_18(None, JUNE)


def test_resident_minor_pays_income_tax_only():
    gu = gross_up(D(9000), JUNE, "resident", D(0), False, minor=True)
    d = gu.deductions
    assert (d.national_insurance, d.health) == (0, 0) and d.income_tax > 0
    assert abs(gu.gross - d.income_tax - 9000) < D("1e-20")
    assert gu.gross < gross_up(D(9000), JUNE, "resident", D(0), False).gross
    # the national insurance threshold is no breakpoint when nothing is deducted by it
    seg = segment_of(D(9000), JUNE, "resident", D(0), False, minor=True)
    assert "ni" not in (seg.low_kind, seg.high_kind)


@pytest.mark.parametrize("residency", ["non_resident", "area"])
def test_age_does_not_matter_for_a_non_resident(residency):
    """Their share is maternity insurance, charged at any age (National Insurance Law §335(a), §342(c)(1))."""
    minor, adult = (gross_up(D(9000), JUNE, residency, D(0), False, minor=m) for m in (True, False))
    assert minor == adult and minor.deductions.national_insurance > 0


def test_deduction_starts_the_month_after_the_birthday():
    ssot = _case("resident, monthly 9000")
    flags = {tuple(r["month"]): r["net_to_gross"]["ni_minor"] for r in ssot["period_month_records"]}
    assert flags[(2023, 9)] is True and flags[(2023, 10)] is False
    # birth year only: 1 January 2005, so the deduction starts in January 2023
    ssot = _case("resident, hourly 45")
    flags = {tuple(r["month"]): r["net_to_gross"]["ni_minor"] for r in ssot["period_month_records"]}
    assert flags[(2022, 12)] is True and flags[(2023, 1)] is False


def _sheets(ssot: dict) -> dict[str, str]:
    out = build_appendix(ssot)
    wb = load_workbook(io.BytesIO(out[0] if isinstance(out, tuple) else out))
    return {ws.title: "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value is not None)
            for ws in wb}


def test_excel_explains_the_exemption_only_for_a_resident():
    s = _sheets(_case("resident, monthly 9000"))
    assert "בחודשים שבהם טרם מלאו לתובע 18 שנים" in s["גילום נטו לברוטו"]
    assert "בחודשים שבהם טרם מלאו לתובע 18 שנים: אין ניכוי" in s["מקורות לגילום"]
    s = _sheets(_case("non_resident"))
    assert "18 שנים" not in s["גילום נטו לברוטו"]


def test_nothing_deducted_when_the_credits_cover_the_tax():
    ssot = _case("resident, monthly 4000")
    r = next(r for r in ssot["period_month_records"] if tuple(r["month"]) == (2022, 5))
    assert D(str(r["gross_monthly_basis"])) == 4000
    text = _sheets(ssot)["גילום נטו לברוטו"]
    assert "מתקזז במלואו בזיכויים" in text and "()" not in text
