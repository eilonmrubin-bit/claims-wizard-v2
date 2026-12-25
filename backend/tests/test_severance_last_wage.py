"""The severance's determining wage in the documents (severance/SKILL.md §Last Salary Determination, user
decision 25.12.2026: the last wage, "עם הפניה לפסק הדין באקסל"). The calculation: test_severance.py."""

import io

import openpyxl
import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.export.excel_appendix import build_appendix
from tests.qa_cases import _wages_case
from tests.test_claim_consistency import _calc, _paras

GOLAN = "42463-09-11"
REG_8 = "תקנה 8 לתקנות פיצויי פיטורים"


def _case(first: int, last: int, reason: str = "fired", industry: str = "general") -> dict:
    ssot = _calc(_wages_case([("2020-01-01", "2023-06-30", first, "monthly"), ("2023-07-01", "2023-12-31", last, "monthly")],
                             reason, industry=industry))
    assert ssot is not None
    return ssot


def _severance_sheet(ssot: dict) -> str:
    data, problems = build_appendix(ssot)
    assert problems == []
    ws = next(w for w in openpyxl.load_workbook(io.BytesIO(data)) if "פיצויי פיטורין" in f"{w.title} {w['A1'].value}")
    return "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value is not None)


def _claim(ssot: dict) -> str:
    data, problems = build_claim_docx_checked(ssot)
    assert problems == []
    return "\n".join(_paras(data))


@pytest.mark.parametrize("industry", ["general", "construction"])
def test_a_rise_cites_the_ruling_in_the_excel(industry):
    ssot = _case(8000, 9500, industry=industry)
    sheet = _severance_sheet(ssot)
    assert sheet.count(GOLAN) == 1 and REG_8 not in sheet and "ממוצע" not in sheet
    assert "הופחת במהלך" not in _claim(ssot)


@pytest.mark.parametrize("industry", ["general", "construction"])
def test_a_reduction_cites_regulation_8(industry):
    ssot = _case(9500, 8000, industry=industry)
    sheet, claim = _severance_sheet(ssot), _claim(ssot)
    assert sheet.count(REG_8) == 1 and GOLAN not in sheet
    assert "השכר ערב ההפחתה, עד 30.06.2023: 9,500.00 ₪." in sheet
    assert claim.count("שכרו של התובע הופחת במהלך עבודתו") == 1
    assert "לפי שכרו ערב ההפחתה: 9,500.00 ₪ עד יום 30.06.2023." in claim


def test_the_same_wage_and_the_orders_contributions_cite_neither():
    for ssot in (_case(9000, 9000), _case(8000, 9500, "resigned")):
        sheet = _severance_sheet(ssot)
        assert GOLAN not in sheet and REG_8 not in sheet
