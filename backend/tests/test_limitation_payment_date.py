"""Limitation by the date the payment was due (limitation/SKILL.md §Filtering Results, user decision
25.12.2026): the month at the window's start whole, recreation by its summer."""

import io

import openpyxl
import pytest

from app.export.claim_docx import build_claim_docx_checked
from app.export.excel_appendix import build_appendix
from tests.qa_cases import _long_day_case
from tests.test_claim_consistency import _calc

FALKOWITZ, MASUDA = "49974-09-12", "36041-10-21"


def _case(filed: str, industry: str = "general", wage_type: str = "hourly", wage: int = 45, start: str = "2017-01-01") -> dict:
    ssot = _calc(_long_day_case(start, "2023-11-15", industry=industry, wage=wage, wage_type=wage_type,
                                birth_year=1985, filing_date=filed))
    assert build_claim_docx_checked(ssot)[1] == []
    return ssot


def _sheets(ssot: dict) -> dict[str, str]:
    data, problems = build_appendix(ssot)
    assert problems == []
    return {str(ws["A1"].value): "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value is not None)
            for ws in openpyxl.load_workbook(io.BytesIO(data))}


def _general(ssot: dict) -> dict:
    return next(w for w in ssot["limitation_results"]["windows"] if w["type_id"] == "general")


def _years(ssot: dict) -> dict[int, float]:
    return {int(y["year_start"][:4]): float(y["claimable_fraction"]) for y in ssot["rights_results"]["recreation"]["years"]}


def test_the_boundary_month_is_whole_in_every_monthly_right():
    ssot = _case("2026-12-20")
    w = _general(ssot)
    assert w["effective_window_start"][:7] == "2019-06" and w["effective_window_start"] > "2019-06-01" == w["claim_start"]
    lim = ssot["limitation_results"]["per_right"]
    assert all(not lim[r].get("partial_months") for r in ("overtime", "pension", "travel"))
    june = [m for m in ssot["rights_results"]["pension"]["months"] if tuple(m["month"]) >= (2019, 6)]
    assert float(lim["pension"]["claimable_amount"]) == pytest.approx(sum(float(m["month_value"]) for m in june))


@pytest.mark.parametrize("filed,share", [("2026-12-20", 1), ("2027-05-10", 0)])
def test_recreation_goes_by_the_summer(filed, share):
    """A calendar work year 2019: a window that starts in June claims it whole, in November not at all."""
    ssot = _case(filed)
    assert _years(ssot)[2019] == share and _years(ssot)[2018] == 0 and _years(ssot)[2020] == 1


def test_cleaning_hourly_goes_by_the_month_and_monthly_by_the_summer():
    hourly, monthly = (_years(_case("2026-12-20", "cleaning", t, w)) for t, w in (("hourly", 45), ("monthly", 9000)))
    assert hourly[2019] == pytest.approx(214 / 365) and monthly[2019] == 1  # June to December


def test_the_excel_explains_it():
    text = _sheets(_case("2026-12-20"))
    ot = next(t for k, t in text.items() if "שעות נוספות" in k and FALKOWITZ in t)
    rec = next(t for k, t in text.items() if "הבראה" in k)
    hol = next((t for k, t in text.items() if "חגים" in k), "")
    assert ot and MASUDA in rec and FALKOWITZ not in rec and FALKOWITZ not in hol


def test_nothing_is_explained_when_nothing_is_time_barred():
    text = "\n".join(_sheets(_case("2026-12-20", start="2020-01-01")).values())
    assert FALKOWITZ not in text and MASUDA not in text
