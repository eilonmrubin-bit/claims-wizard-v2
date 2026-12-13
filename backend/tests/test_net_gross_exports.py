"""Net → gross gross-up in the claim and the Excel appendix (user, 13.12.2026; net-to-gross SKILL)."""

import io
import subprocess
import shutil
import tempfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

from tests.test_api import create_valid_input
from tests.test_claim_export import _computed_ssot, _export, _paragraphs
from tests.test_excel_export import _export as _export_excel


def _net_ssot(personal=None):
    base = create_valid_input()
    st = {**base["salary_tiers"][0], "amount": "300", "type": "daily", "net_or_gross": "net"}
    pd = {**base["personal_details"], **(personal or {})}
    return _computed_ssot(termination_reason="fired", salary_tiers=[st], personal_details=pd)


class TestClaimSection:
    def test_section_with_sources_table_and_check(self):
        text = "\n".join(_paragraphs(_export(_net_ssot())))
        head = text.index("גילום שכר הנטו לשכר ברוטו:")
        assert head < text.index("העילות:")
        section = text[head:text.index("העילות:")]
        for src in ("3393-02-17", "47662-06-25", "272/06", "1631/08", "תקנה 3(א)", "תוספת א'", "תשנ\"ג-1993", "רטנר"):
            assert src in section
        assert "תושב חוץ" in section
        # short: a summary table and the full calc in the Excel appendix, first letter (13.12.2026)
        assert "השווה לשכר הנטו ששולם" not in section
        assert "מפורט בנספח א'" in section
        assert "לא היו לתובע הכנסות נוספות מלבד שכרו מהנתבעת" in section
        # marital status not filled → yellow placeholder
        assert "[מצב משפחתי]" in section


    def test_resident_with_points(self):
        text = "\n".join(_paragraphs(_export(_net_ssot(
            {"residency": "resident", "tax_credit_points": 2.25, "marital_status": "married"}))))
        section = text[text.index("גילום שכר הנטו לשכר ברוטו:"):text.index("העילות:")]
        assert "תושב ישראל" in section and "נשוי" in section and "2.25" in section
        assert "[מצב משפחתי]" not in section


    def test_gross_salary_has_no_section(self):
        text = "\n".join(_paragraphs(_export(_computed_ssot(termination_reason="fired"))))
        assert "גילום שכר הנטו לשכר ברוטו:" not in text


    def test_no_notice_burden_sentence(self):
        s = _net_ssot()
        section = lambda t: t[t.index("גילום שכר הנטו לשכר ברוטו:"):t.index("העילות:")]
        assert "597-03-19" not in section("\n".join(_paragraphs(_export(s))))
        s["input"].setdefault("claim_document", {})["no_employment_notice"] = True
        text = section("\n".join(_paragraphs(_export(s))))
        assert "597-03-19" in text and "27940-03-20" in text and "הנטל" in text


class TestExcelSheet:
    def test_sheet_exists_only_for_net(self):
        _, wb = _export_excel(_net_ssot())
        assert "גילום נטו לברוטו" in wb.sheetnames
        assert wb["גילום נטו לברוטו"]["A1"].value.startswith("נספח א'")
        _, wb = _export_excel(_computed_ssot())
        assert "גילום נטו לברוטו" not in wb.sheetnames

    @pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
    def test_check_equals_net_after_recalc(self):
        resp, _ = _export_excel(_net_ssot())
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in.xlsx"
            src.write_bytes(resp.content)
            out = Path(d) / "out"
            subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(src)],
                           check=True, capture_output=True, timeout=120)
            ws = load_workbook(out / "in.xlsx", data_only=True)["גילום נטו לברוטו"]
            diffs = [row[3] for row in ws.iter_rows(values_only=True)
                     if row[0] and str(row[0]).startswith("הפרש מהנטו")]
            assert diffs and all(abs(v or 0) < 0.005 for v in diffs)
