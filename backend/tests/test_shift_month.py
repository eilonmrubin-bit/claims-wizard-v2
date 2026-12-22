"""The month a shift is counted in (overtime-calculation/SKILL.md Stage 2; bug of 22.12.2026):
the last night shift of a period is assigned to the day after it, and made a row for a month the
period does not have."""

import io
from collections import Counter
from datetime import date

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.export.excel_appendix import build_appendix
from app.main import app
from tests.qa_cases import REGRESSION_CASES

client = TestClient(app)
CASES = {c["case_metadata"]["case_name"]: c for c in REGRESSION_CASES if "last night" in c["case_metadata"]["case_name"]}


@pytest.fixture(scope="module")
def ssots() -> dict[str, dict]:
    out = {}
    for name, case in CASES.items():
        r = client.post("/calculate", json=case)
        assert r.status_code == 200, r.text[:300]
        out[name] = r.json()["ssot"]
    return out


def _month(iso: str) -> tuple[int, int]:
    return int(iso[:4]), int(iso[5:7])


def _months(start: str, end: str) -> set[tuple[int, int]]:
    (y0, m0), (y1, m1) = _month(start), _month(end)
    return {(i // 12, i % 12 + 1) for i in range(y0 * 12 + m0 - 1, y1 * 12 + m1)}


@pytest.mark.parametrize("name", CASES)
def test_no_month_outside_the_period(ssots, name):
    s = ssots[name]
    of_period = {ep["id"]: _months(ep["start"], ep["end"]) for ep in s["effective_periods"]}
    employed = set().union(*of_period.values())
    for pmr in s["period_month_records"]:
        assert tuple(pmr["month"]) in of_period[pmr["effective_period_id"]]
    assert {tuple(m["month"]) for m in s["month_aggregates"]} == employed
    for right in ("travel", "overtime"):
        assert {tuple(m["month"]) for m in s["rights_results"][right]["monthly_breakdown"]} <= employed


@pytest.mark.parametrize("name", [n for n in CASES if "lodging" not in n])
def test_no_travel_day_is_lost(ssots, name):
    s = ssots[name]
    days = {sh["assigned_day"] for sh in s["shifts"]}
    assert sum(m["travel_days"] for m in s["rights_results"]["travel"]["monthly_breakdown"]) == len(days)


def test_the_last_night_is_counted_in_the_month_it_started(ssots):
    s = ssots["last night of a month, monthly"]
    last = max(s["shifts"], key=lambda x: x["start"])
    assert (last["date"], last["assigned_day"], last["assigned_month"]) == ("2024-01-31", "2024-02-01", [2024, 1])
    nights = Counter(_month(sh["date"]) for sh in s["shifts"])
    jan = next(m for m in s["month_aggregates"] if m["month"] == [2024, 1])
    # the night of 31.12 is assigned to 1.1 and stays in January: only the last one moves
    assert jan["total_shifts"] == nights[(2024, 1)] + 1
    assert sum(m["total_shifts"] for m in s["month_aggregates"]) == len(s["shifts"])


@pytest.mark.parametrize("kind", ["appendix", "detailed"])
def test_excel_has_no_row_after_the_employment(ssots, kind):
    kw = {"kind": "detailed"} if kind == "detailed" else {}
    data, _ = build_appendix(ssots["last night of a month, daily"], today=date(2026, 12, 21), **kw)
    for ws in load_workbook(io.BytesIO(data)).worksheets:
        for row in ws.iter_rows(values_only=True):
            assert not any(isinstance(v, date) and (v.year, v.month) == (2024, 2) for v in row), ws.title
