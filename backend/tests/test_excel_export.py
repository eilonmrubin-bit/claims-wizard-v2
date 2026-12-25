"""Tests for the Excel calculation appendix export (POST /export/excel)."""

import io

import pytest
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
        assert response.status_code == 200
        assert wb.sheetnames[0] == "סיכום"
        from app.export.claim_docx import SUMMARY_ORDER
        # in the order of the components in the statement of claim (user, 12.12.2026)
        per = sorted(ssot["claim_summary"]["per_right"], key=lambda p: SUMMARY_ORDER.index(p["right_id"]))
        shown = [p["name"] for p in per if p["full_amount"]]
        assert wb.sheetnames[1] == "תחשיב שכר"
        # then the monthly hours averages the claim states (user, 16.12.2026)
        assert wb.sheetnames[2] == "ממוצע שעות חודשי"
        # the overtime shift by shift as the last sheet (user, 21.12.2026)
        daily = "שעות נוספות" in shown
        assert len(wb.sheetnames) == 3 + len(shown) + daily
        if daily:
            assert wb.sheetnames[-1] == "פירוט שעות נוספות יומי"
            assert any("פירוט שעות נוספות יומי" in str(c.value or "") for row in wb["שעות נוספות"].iter_rows()
                       for c in row)
        # summary table: one row per right, every amount a formula linked to its sheet
        ws = wb["סיכום"]
        names = [r[1] for r in ws.iter_rows(values_only=True) if isinstance(r[0], int)]
        assert names == shown
        for row in ws.iter_rows():
            if isinstance(row[0].value, int):
                # no deductions in this case: only "סכום לתביעה" (no zero column, user 12.12.2026)
                assert str(row[2].value).startswith("='")
                assert row[3].value is None
        assert "ניכוי (₪)" not in [c.value for r in ws.iter_rows() for c in r]

    def test_print_and_style_settings(self):
        _, wb = _export(_computed_ssot(termination_reason="fired"))
        for ws in wb.worksheets:
            assert ws.sheet_view.rightToLeft
            assert int(ws.page_setup.paperSize) == 9  # A4
            assert int(ws.page_setup.fitToWidth) == 1
            assert ws.page_setup.orientation == "portrait"  # user 12.12.2026: all portrait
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

    def test_time_barred_periods_are_left_out(self):
        """User decision 10.12: months wholly outside the claim period are not in the appendix,
        and a right that is wholly time-barred has no sheet and no summary row."""
        ssot = _computed_ssot(termination_reason="fired", filing_date="2030-10-15")
        windows = {w["type_id"]: w for w in ssot["limitation_results"]["windows"]}
        start = windows["general"]["effective_window_start"]
        assert "2023-01-01" < start < "2023-06-30"   # the window cuts the employment in the middle
        response, wb = _export(ssot)
        assert response.status_code == 200
        ws = wb["שעות נוספות"]
        months = [r[0] for r in ws.iter_rows(min_row=8, values_only=True) if hasattr(r[0], "year")]
        assert months, "the claim period months are shown"
        cut_month = start[:7]
        assert all(m.strftime("%Y-%m") >= cut_month for m in months)
        barred = [p["name"] for p in ssot["claim_summary"]["per_right"]
                  if p["full_amount"] and abs(p["after_limitation"]) < 0.005]
        assert barred, "this case has a wholly time-barred right"
        summary_names = [r[1] for r in wb["סיכום"].iter_rows(values_only=True) if isinstance(r[0], int)]
        for name in barred:
            assert name not in summary_names

    def test_missing_results_returns_hebrew_400(self):
        response = client.post("/export/excel", json={"ssot": {}})
        assert response.status_code == 400
        assert "לחשב" in response.json()["detail"]


class TestAlternativeExport:
    """The alternative calculation (results side panel, user 13.12.2026): Excel only."""

    ALT = {"net_as_gross": True, "hourly_basis": "actual_hours", "claim_scope": "legal", "monthly_ot_cap": 30}

    def _ssot(self):
        data = create_valid_input()
        for t in data["salary_tiers"]:
            t["net_or_gross"] = "net"
        return _computed_ssot(termination_reason="fired", salary_tiers=data["salary_tiers"], alternative=self.ALT)

    def test_builds_the_appendix_sheets_with_the_options(self):
        ssot = self._ssot()
        response = client.post("/export/excel/alternatives", json={"ssot": ssot})
        assert response.status_code == 200
        assert response.status_code == 200
        wb = load_workbook(io.BytesIO(response.content))
        assert wb.sheetnames[0] == "סיכום"
        texts = [c.value for ws in wb.worksheets for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
        assert any(t.startswith("תחשיב חלופי") for t in texts)
        assert any("בלי גילום" in t for t in texts)
        # it may be shown to the court: nothing says what it is for (user, 13.12.2026)
        assert not any("משא ומתן" in t or "לא לכתב התביעה" in t for t in texts)

    def test_nine_hours_and_gardening_by_the_general_law(self):
        """The sheets follow the options (user, 25.12.2026), also when the results come from another version."""
        ssot = _computed_ssot(termination_reason="fired", industry="gardening",
                              alternative={"daily_threshold": "nine", "gardening_general_law": True})
        for body in (ssot, {**ssot, "calc_stamp": "old"}):
            response = client.post("/export/excel/alternatives", json={"ssot": body})
            assert response.status_code == 200, response.text
            wb = load_workbook(io.BytesIO(response.content))
            texts = [c.value for ws in wb.worksheets for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
            assert any("מעבר ל-9 שעות ביום" in t for t in texts)
            assert any("בלי צו ההרחבה בחקלאות" in t for t in texts)
            assert any("9 שעות בשבוע של חמישה ימים, 8 שעות" in t for t in texts)
            assert not any("8.4 שעות בשבוע" in t for t in texts)
            assert not any("זלום" in t for t in texts)  # the ruling on the 8.4-hour day
            assert any("סעיף 2.1" in t or "סעיפים 2(א)" in t or "2(א)" in t for t in texts)
            assert "כללי" in texts and "גננות ונוי" not in texts

    def test_court_documents_refuse_the_alternative(self):
        ssot = self._ssot()
        for url in ("/export/excel", "/export/excel/detailed", "/export/claim"):
            assert client.post(url, json={"ssot": ssot}).status_code == 400

    def test_regular_calculation_has_no_alternative_file(self):
        ssot = _computed_ssot(termination_reason="fired")
        response = client.post("/export/excel/alternatives", json={"ssot": ssot})
        assert response.status_code == 400


class TestSummaryParties:
    """Summary sheet "סיכום": parties as entered in the form."""

    @staticmethod
    def _details(ws) -> dict:
        out = {}
        for row in ws.iter_rows(min_row=4, max_row=14):
            if row[0].value and row[2].value:
                out[row[0].value] = row[2]
        return out

    def test_names_and_further_defendants(self):
        ssot = _computed_ssot(
            termination_reason="fired",
            personal_details={"first_name": "מוחמד", "last_name": "אבו-סלאמה", "id_number": "987654321", "birth_year": 1980},
            defendant_details={"name": "א.ב. בניין בע\"מ", "id_number": "514567890"},
            additional_defendants=[{"name": "יוסף כהן", "id_number": "012345678", "role": "owner"}],
        )
        _, wb = _export(ssot)
        ws = wb["סיכום"]
        det = self._details(ws)
        assert det["התובע"].value == "מוחמד אבו-סלאמה, ת\"ז 987654321"
        assert det["נתבע 1"].value == "א.ב. בניין בע\"מ, ח\"פ 514567890"
        assert det["נתבע 2"].value == "יוסף כהן, ת\"ז 012345678"
        assert ws["A2"].value == "מוחמד אבו-סלאמה נ' א.ב. בניין בע\"מ ואח'"

    def test_missing_name_is_yellow_placeholder_not_generic_word(self):
        ssot = _computed_ssot(termination_reason="fired")
        ssot["input"]["personal_details"] = {"birth_year": 1980}
        ssot["input"]["defendant_details"] = {}
        _, wb = _export(ssot)
        det = self._details(wb["סיכום"])
        assert det["התובע"].value == "[שם התובע]"
        assert det["הנתבע"].value == "[שם הנתבע]"
        assert det["התובע"].fill.fgColor.rgb.endswith("FFFF00")

    @pytest.mark.parametrize("reason,word", [("fired", "פוטרה"), ("resigned", "התפטרה"),
                                             ("resigned_as_fired", "התפטרה בדין מפוטרת")])
    def test_the_end_of_the_employment_of_a_woman(self, reason, word):
        ssot = _computed_ssot(termination_reason=reason)
        ssot["input"]["claim_document"] = {"plaintiff_gender": "female"}
        _, wb = _export(ssot)
        assert self._details(wb["סיכום"])["סיום ההעסקה"].value == word

    def test_every_sheet_header_has_the_names(self):
        ssot = _computed_ssot(termination_reason="fired",
                              personal_details={"first_name": "יאסר", "last_name": "חמאיל", "birth_year": 1985},
                              defendant_details={})
        _, wb = _export(ssot)
        for ws in wb.worksheets:
            assert ws["A2"].value == "יאסר חמאיל נ' [שם הנתבע]"

    def test_one_print_prints_every_sheet_with_its_appendix_label(self):
        """User, 16.12.2026: Ctrl+P prints all sheets; each lettered sheet shows "נספח א'"
        bold in the top-left corner of every page, and counts its pages from 1."""
        _, wb = _export(_computed_ssot(termination_reason="fired"))
        assert all(ws.sheet_view.tabSelected for ws in wb.worksheets)
        assert wb.active.title == "סיכום"
        lettered = [ws for ws in wb.worksheets if str(ws["A1"].value or "").startswith("נספח ")
                    and not str(ws["A1"].value).startswith("נספח חישובים")]
        assert lettered
        for ws in lettered:
            label = str(ws["A1"].value).split(" – ")[0]
            assert ws.oddHeader.left.text.rstrip("\u200f") == label
            assert "Bold" in ws.oddHeader.left.font
            assert ws.page_setup.firstPageNumber == 1

    def test_holidays_sheet_names_the_rest_day(self):
        _, wb = _export(_computed_ssot(termination_reason="fired", rest_day="friday"))
        if "דמי חגים" in wb.sheetnames:
            text = " ".join(str(c.value) for row in wb["דמי חגים"].iter_rows(max_row=6) for c in row if c.value)
            assert "ביום המנוחה השבועי (שישי)" in text


class TestSeveranceAndTables:
    """User, 11.12.2026: severance states its legal basis + limitation; entitlement tables by seniority."""

    def _sheet(self, ssot, name):
        _, wb = _export(ssot)
        return wb[name] if name in wb.sheetnames else None

    def test_severance_states_basis_and_limitation(self):
        # the sample works 6 months: fired or resigned, only the order's contributions (user, 20.12.2026)
        for reason in ("fired", "resigned"):
            ssot = _computed_ssot(termination_reason=reason)
            assert ssot["rights_results"]["severance"]["contributions_only"] is True
            ws = self._sheet(ssot, "פיצויי פיטורין")
            text = " ".join(str(ws.cell(i, 1).value) for i in range(3, 8))
            assert "לפני תום שנת עבודה, ולכן נתבעות ההפרשות לפיצויים בלבד" in text and "לצו ההרחבה" in text
            assert "התיישנות כללית" in text

    def test_entitlement_tables_only_relevant_rows(self):
        from app.export.rights_seniority import seniority_rows
        table = [(1, 5, 14, 12), (6, 6, 16, 14), (7, 7, 18, 15), (8, 8, 19, 16), (13, 999, 24, 20)]
        assert seniority_rows([(a, b, d5) for a, b, d6, d5 in table], 6, 7) == [("6", 14), ("7", 15)]
        assert seniority_rows([(1, 1, 5), (2, 3, 6), (4, 10, 7), (11, 15, 8)], 2, 12) == [("2–3", 6), ("4–10", 7), ("11–15", 8)]
        assert seniority_rows([(1, 1, 5), (2, 2, 5), (3, 999, 6)], 1, 4) == [("1–2", 5), ("3 ומעלה", 6)]


def _export_detailed(ssot: dict):
    response = client.post("/export/excel/detailed", json={"ssot": ssot})
    assert response.status_code == 200
    return response, load_workbook(io.BytesIO(response.content))


class TestDetailedExport:
    """The detailed file for the affidavits stage (user, 11.12.2026): overtime shift by shift."""

    def test_same_summary_as_the_appendix(self):
        ssot = _computed_ssot(termination_reason="fired")
        response, wb = _export_detailed(ssot)
        assert response.status_code == 200
        _, appendix = _export(ssot)
        assert wb.sheetnames == [n for n in appendix.sheetnames if n != "פירוט שעות נוספות יומי"]
        assert wb["סיכום"]["A1"].value.startswith("פירוט חישובים")
        rows = lambda w: [r for r in w["סיכום"].iter_rows(values_only=True) if isinstance(r[0], int)]
        assert [r[1] for r in rows(wb)] == [r[1] for r in rows(appendix)]

    def test_one_row_per_shift_with_month_subtotals(self):
        ssot = _computed_ssot(termination_reason="fired")
        _, wb = _export_detailed(ssot)
        ws = wb["שעות נוספות"]
        dates = [r[0] for r in ws.iter_rows(values_only=True) if hasattr(r[0], "year")]
        assert len(dates) == len(ssot["shifts"])
        subtotals = [r[0] for r in ws.iter_rows(values_only=True) if str(r[0]).startswith("סה\"כ ")]
        assert len(subtotals) == 6  # January to June 2023
        heads = [c.value for c in next(r for r in ws.iter_rows() if r[0].value == "תאריך")]
        for h in ("כניסה", "יציאה", "שעות נטו", "סף יומי", "שעות רגילות", "שכר שעתי (₪)", "לתביעה (₪)"):
            assert h in heads

    def test_time_barred_months_are_left_out(self):
        ssot = _computed_ssot(termination_reason="fired", filing_date="2030-10-15")
        start = {w["type_id"]: w for w in ssot["limitation_results"]["windows"]}["general"]["effective_window_start"]
        response, wb = _export_detailed(ssot)
        assert response.status_code == 200
        ws = wb["שעות נוספות"]
        dates = [r[0] for r in ws.iter_rows(values_only=True) if hasattr(r[0], "year")]
        assert dates and all(x.strftime("%Y-%m") >= start[:7] for x in dates)

    def test_detailed_file_is_its_own_kind(self, monkeypatch):
        """A client keeps one file of each kind: the detailed file never replaces the appendix."""
        import app.api.exports as exports
        seen = []
        monkeypatch.setattr(exports, "_deliver_export", lambda *a, **k: seen.append(k.get("kind")) or {})
        ssot = _computed_ssot(termination_reason="fired")
        exports.export_detailed_endpoint({"ssot": ssot})
        exports.export_excel_endpoint({"ssot": ssot})
        assert seen == ["detailed", "appendix"]


def test_holidays_sheet_includes_temporary_worker_pay():
    """Agriculture: 2% of the wage instead of holidays before the 6-month gate (holidays SKILL)
    was missing from the sheet, so its total differed from the app."""
    ssot = _computed_ssot(termination_reason="fired", industry="agriculture")
    years = ssot["rights_results"]["holidays"]["per_year"]
    assert any(y.get("temp_pay_months") for y in years)
    response, wb = _export(ssot)
    assert response.status_code == 200
    names = [r[1] for r in wb["דמי חגים"].iter_rows(values_only=True)]
    assert any(str(n).startswith("עובד זמני") for n in names)


def test_missing_name_line_is_yellow_and_nothing_inapplicable():
    """User 11.12.2026: placeholders yellow on every sheet; what does not apply is not written."""
    ssot = _computed_ssot(termination_reason="fired")
    ssot["input"]["defendant_details"] = {}
    _, wb = _export(ssot)
    for ws in wb.worksheets:
        assert ws["A2"].fill.fgColor.rgb.endswith("FFFF00")
        text = " ".join(str(c.value) for row in ws.iter_rows(max_row=8) for c in row if c.value)
        assert "לא חלה על רכיב זה" not in text and "בלי הקפאת" not in text


def test_salary_sheet_heading_and_links():
    """User 12.12.2026: "סיכום" first, then "תחשיב שכר"; each right has the heading
    "כללי חישוב זכות" and a link to the salary column it uses."""
    ssot = _computed_ssot(termination_reason="fired")
    _, wb = _export(ssot)
    assert wb.sheetnames[:2] == ["סיכום", "תחשיב שכר"]
    assert wb["סיכום"]["A1"].value.endswith("– סיכום")
    sal = wb["תחשיב שכר"]
    heads = [c.value for c in sal[5]]
    assert "שכר שעתי (₪)" in heads and "שכר יומי (₪)" in heads
    texts = [str(c.value) for row in sal.iter_rows() for c in row if c.value]
    assert any(t.startswith("שכר שעתי:") for t in texts)
    hourly_col = heads.index("שכר שעתי (₪)") + 1
    assert sal.cell(6, hourly_col).value == ssot["period_month_records"][0]["salary_hourly"]
    for ws in [w for w in wb.worksheets[2:] if w.title != "ממוצע שעות חודשי"]:
        # The explanation sits left of the table (user, 12.12.2026), its heading in the header row
        texts = [c.value for row in ws.iter_rows(max_row=8) for c in row if c.value]
        assert "כללי חישוב זכות" in texts, ws.title
        links = [c.hyperlink.location for row in ws.iter_rows() for c in row if c.hyperlink]
        assert any(loc.startswith("'תחשיב שכר'!") for loc in links), ws.title
    ot = wb["שעות נוספות"]
    loc = next(c.hyperlink.location for row in ot.iter_rows() for c in row if c.hyperlink)
    col = sal.cell(5, hourly_col).column_letter
    assert loc == f"'תחשיב שכר'!{col}5:{col}{5 + 1}" or loc.startswith(f"'תחשיב שכר'!{col}5:{col}")


def test_holiday_entitlement_start_only_inside_claim_period():
    """User 12.12.2026: an entitlement start before the claim period is not mentioned."""
    _, wb = _export(_computed_ssot(termination_reason="fired"))
    if "דמי חגים" in wb.sheetnames:
        text = " ".join(str(c.value) for row in wb["דמי חגים"].iter_rows(max_row=9) for c in row if c.value)
        assert "אינו נכלל" in text


def _empty_columns(wb) -> list[tuple[str, str]]:
    """Table columns (a header cell) with nothing under them."""
    from app.export.layout import FILL_HEAD
    head = FILL_HEAD.fgColor.rgb
    found = []
    for ws in wb.worksheets:
        for col in ws.iter_cols():
            heads = [c for c in col if c.value not in (None, "") and c.fill.fill_type == "solid"
                     and c.fill.fgColor.rgb == head]
            if not heads:
                continue
            below = [c.value for c in col if c.row > heads[-1].row]
            # empty, or only zeros typed in (an unused column, user 12.12.2026)
            if all(v in (None, "") or (isinstance(v, (int, float)) and v == 0) for v in below):
                found.append((ws.title, str(heads[0].value)))
    return found


def test_no_empty_columns():
    """User 12.12.2026: a column that would be wholly empty does not appear (salary sheet's
    minimum wage when it never applied, a temporary worker's weekday, ...)."""
    cases = [_computed_ssot(termination_reason="fired"),
             _computed_ssot(termination_reason="fired", industry="agriculture")]
    for ssot in cases:
        for path in ("/export/excel", "/export/excel/detailed"):
            response = client.post(path, json={"ssot": ssot})
            assert response.status_code == 200
            wb = load_workbook(io.BytesIO(response.content))
            assert _empty_columns(wb) == [], path
            assert "שכר מינימום (כשהוחל)" not in [c.value for c in wb["תחשיב שכר"][5]]


def test_monthly_hours_sheet_matches_claim_averages():
    """User 16.12.2026: the averages the claim states, month by month. A full month shows no
    weight; with no partial month the days and weight columns are left out. Totals are formulas."""
    ssot = _computed_ssot(termination_reason="fired")
    _, wb = _export(ssot)
    ws = wb["ממוצע שעות חודשי"]
    mh = ssot["claim_summary"]["monthly_hours"]
    assert all(m["weight"] == 1 for m in mh["months"])
    heads = [c.value for c in ws[5]]
    assert "משקל החודש" not in heads and "ימי העסקה בחודש" not in heads
    rows = [r for r in ws.iter_rows(min_row=6) if isinstance(r[1].value, (int, float))]
    assert len(rows) == len(mh["months"])
    for r, m in zip(rows, mh["months"]):
        assert r[1].value == m["regular_hours"] and r[2].value == m["ot_hours"]
    formulas = [str(c.value) for row in ws.iter_rows() for c in row if str(c.value).startswith("=") and "ROWS(" in str(c.value)]
    assert formulas


def test_monthly_hours_sheet_partial_month():
    """A partial month shows its days and weight (÷); a full month's weight is hidden."""
    data = create_valid_input()
    for key in ("employment_periods", "work_patterns", "salary_tiers"):
        for item in data[key]:
            item["start"] = "2023-01-16"
    data["termination_reason"] = "fired"
    ssot = client.post("/calculate", json=data).json()["ssot"]
    _, wb = _export(ssot)
    ws = wb["ממוצע שעות חודשי"]
    assert [c.value for c in ws[5]][:4] == ["חודש", "ימי העסקה בחודש", "ימים בחודש", "משקל החודש"]
    jan, feb = ws[6], ws[7]
    assert jan[1].value == 16 and jan[2].value == 31 and jan[3].value == "=B6/C6"
    assert feb[1].value == "חודש מלא" and feb[2].value is None and feb[3].value is None
    assert "B7:D7" in [str(m) for m in ws.merged_cells.ranges]


def test_pension_wage_ceiling_matches_and_noted():
    """General order: a wage above the average wage is insured up to it (17.12.2026)."""
    data = create_valid_input()
    for t in data["salary_tiers"]:
        t["amount"] = "300"   # hourly 300 → far above the average wage
    response = client.post("/calculate", json=data)
    ssot = response.json()["ssot"]
    months = ssot["rights_results"]["pension"]["months"]
    assert any(m.get("wage_ceiling") for m in months)
    resp, wb = _export(ssot)
    assert resp.status_code == 200
    texts = [str(c.value) for row in wb["פנסיה"].iter_rows() for c in row if c.value]
    assert any("השכר הממוצע במשק" in t for t in texts)


class TestCourtReady:
    """User, 22.12.2026: the file is served to the court and the other side. No word about the program
    or its form, the gross-up before the salary built on it, no Excel warning marks."""

    PROGRAM_WORDS = ("שהוזן", "הוזן", "בתוכנה", "אשף התביעות", "לחיצה על", "נבחר", "vii.", "הסברים משפטיים", "לא נמצאה פסיקה")

    @staticmethod
    def _cases():
        from tests.qa_cases import make_case
        from tests.test_claim_consistency import _calc
        ssots = [_calc(make_case(i)) for i in range(18)]  # every industry twice, net and gross wages
        return [s for s in ssots if s]

    def test_no_program_words(self):
        from app.export.excel_appendix import build_appendix
        for ssot in self._cases():
            for kind in ("appendix", "detailed"):
                wb = load_workbook(io.BytesIO(build_appendix(ssot, kind=kind)[0]))
                assert not wb.properties.creator
                # nothing hidden travels with the file (the collapsed legal notes, removed 22.12.2026)
                assert not [ws.title for ws in wb if ws.sheet_state != "visible"
                            or any(d.hidden for d in [*ws.row_dimensions.values(), *ws.column_dimensions.values()])]
                texts = [c.value for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
                assert not [t for t in texts if any(w in t for w in self.PROGRAM_WORDS)]

    def test_gross_up_before_salary(self):
        from app.export.excel_appendix import build_appendix
        seen = 0
        for ssot in self._cases():
            wb = load_workbook(io.BytesIO(build_appendix(ssot)[0]))
            if "גילום נטו לברוטו" not in wb.sheetnames:
                continue
            seen += 1
            assert wb.sheetnames[:4] == ["סיכום", "גילום נטו לברוטו", "תחשיב שכר", "מקורות לגילום"]
            heads = [c.value for c in wb["תחשיב שכר"][5]]
            assert "השכר ששולם" in heads and "השכר ברוטו (₪)" in heads
        assert seen

    def test_no_warning_triangles(self):
        import zipfile
        from app.export.excel_appendix import build_appendix
        with zipfile.ZipFile(io.BytesIO(build_appendix(self._cases()[0])[0])) as z:
            sheets = [z.read(n) for n in z.namelist() if n.startswith("xl/worksheets/sheet")]
        assert sheets and all(s.count(b"<ignoredErrors>") == 1 for s in sheets)
