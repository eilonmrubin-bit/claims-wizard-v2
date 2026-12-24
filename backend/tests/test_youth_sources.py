"""The normative sources of a minor's wage at the end of the salary sheet (user, 24.12.2026)."""

import io

import openpyxl
import pytest

from app.export.excel_appendix import build_appendix
from app.export.youth_sources import SEE, TITLE
from tests.qa_cases import REGRESSION_CASES
from tests.test_claim_consistency import _calc

REG_HOUR = "יהיה החלק ה-173 של שכר המינימום החודשי"
REG_FULL_TIME = "אם הוא מועסק 40 שעות בשבוע"
REG_RATES = "שטרם מלאו לו שש-עשרה שנה - 70%"
LAW_DAY = "לא יועסק נער יותר משמונה שעות עבודה ליום"
ALL = {REG_HOUR, REG_FULL_TIME, REG_RATES, LAW_DAY}


def _sheet(prefix: str):
    case = next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"].startswith(prefix))
    ws = openpyxl.load_workbook(io.BytesIO(build_appendix(_calc(case))[0]))["תחשיב שכר"]
    return ws, "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value is not None)


@pytest.mark.parametrize("case, shown, images", [
    ("minor, monthly 9000 gross, 5 days to 18:00, general", {REG_HOUR, REG_FULL_TIME, LAW_DAY}, 1),
    ("minor, monthly 3000 gross, 5 days to 18:00", ALL, 1),
    ("minor, daily 400 gross, 5 days, 08:00-18:00, general", {LAW_DAY}, 0),
])
def test_only_the_provisions_used_are_quoted(case, shown, images):
    ws, text = _sheet(case)
    assert TITLE in text and SEE in text
    assert {t for t in ALL if t in text} == shown
    assert len(ws._images) == images
    # a result that doesn't fit the division stays in the office (LEGAL_TEXT.md, youth-hours)
    assert "ששון" not in text and "לא נמצא" not in text


def test_no_youth_sources_for_an_adult():
    case = next(c for c in REGRESSION_CASES if not c["case_metadata"]["case_name"].startswith("minor")
                and not c["personal_details"].get("birth_date"))
    _, text = _sheet(case["case_metadata"]["case_name"])
    assert TITLE not in text and SEE not in text
