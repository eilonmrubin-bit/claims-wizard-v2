"""Tests for the Excel calculation appendix export (POST /export/excel)."""

import io

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app
from tests.test_api import create_valid_input

client = TestClient(app)


def _computed_ssot(**overrides) -> dict:
    data = create_valid_input()
    data.update(overrides)
    response = client.post("/calculate", json=data)
    assert response.status_code == 200
    return response.json()["ssot"]


def _export(ssot: dict):
    response = client.post("/export/excel", json={"ssot": ssot})
    assert response.status_code == 200
    return response, load_workbook(io.BytesIO(response.content))


class TestExcelExport:
    def test_regular_case_builds_summary_and_right_sheets(self):
        ssot = _computed_ssot(termination_reason="fired")
        response, wb = _export(ssot)
        assert response.headers["X-Appendix-Mismatch"] == "0"
        assert wb.sheetnames[0] == "ריכוז"
        shown = [p["name"] for p in ssot["claim_summary"]["per_right"] if p["full_amount"]]
        assert len(wb.sheetnames) == 1 + len(shown)
        # summary table: one row per right, every amount a formula linked to its sheet
        ws = wb["ריכוז"]
        names = [r[1] for r in ws.iter_rows(values_only=True) if isinstance(r[0], int)]
        assert names == shown
        for row in ws.iter_rows():
            if isinstance(row[0].value, int):
                assert str(row[5].value).startswith("='")

    def test_print_and_style_settings(self):
        _, wb = _export(_computed_ssot(termination_reason="fired"))
        for ws in wb.worksheets:
            assert ws.sheet_view.rightToLeft
            assert int(ws.page_setup.paperSize) == 9  # A4
            assert int(ws.page_setup.fitToWidth) == 1
        ws = wb.worksheets[1]
        assert ws.print_title_rows
        body = [c for row in ws.iter_rows() for c in row if c.value is not None]
        assert all(c.font.name == "David" for c in body)
        assert any(c.font.size == 12 for c in body)

    def test_rows_are_formulas_not_values(self):
        _, wb = _export(_computed_ssot(termination_reason="fired"))
        ws = wb["שעות נוספות"]
        formulas = [c.value for row in ws.iter_rows() for c in row
                    if isinstance(c.value, str) and c.value.startswith("=")]
        assert any("*" in f for f in formulas)
        assert any(f.startswith("=SUM(") for f in formulas)

    def test_missing_results_returns_hebrew_400(self):
        response = client.post("/export/excel", json={"ssot": {}})
        assert response.status_code == 400
        assert "לחשב" in response.json()["detail"]
