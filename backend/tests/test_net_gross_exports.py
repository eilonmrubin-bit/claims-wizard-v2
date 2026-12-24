import re
"""Net → gross gross-up in the claim and the Excel appendix (user, 13.12.2026; net-to-gross SKILL)."""

import io
import subprocess
import shutil
import tempfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

from tests.test_api import create_valid_input
from tests.test_claim_export import _computed_ssot, _export, _paragraphs, client
from tests.test_excel_export import _export as _export_excel


def _net_ssot(personal=None):
    base = create_valid_input()
    st = {**base["salary_tiers"][0], "amount": "300", "type": "daily", "net_or_gross": "net"}
    pd = {**base["personal_details"], **(personal or {})}
    return _computed_ssot(termination_reason="fired", salary_tiers=[st], personal_details=pd)



def _plain(v: str) -> str:
    """Without the left-to-right embedding marks around arithmetic (user, 21.12.2026)."""
    return v.replace("\u202a", "").replace("\u202c", "")

class TestClaimSection:
    def test_no_chapter_salary_cites_appendix(self):
        """User, 15.12.2026: the chapter "גילום שכר הנטו לשכר ברוטו" is out of the claim; the
        salary paragraphs cite the gross-up sheet (first appendix) by its Excel letter."""
        text = "\n".join(_paragraphs(_export(_net_ssot())))
        assert "גילום שכר הנטו לשכר ברוטו:" not in text
        for src in ("3393-02-17", "47662-06-25", "272/06", "1631/08", "רטנר", "597-03-19"):
            assert src not in text
        # user's wording (15.12.2026): the agreement, and the letter of the Excel gross-up sheet
        assert "בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכר התובע" in text
        assert "בדרך של גילום, והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף." in text
        # the letter on a line of its own (user, 23.12.2026)
        assert 'מצ"ב תחשיב רלוונטי מסומן א\'.' in text
        assert "כמפורט בפרק" not in text

    def test_gross_salary_has_no_section(self):
        text = "\n".join(_paragraphs(_export(_computed_ssot(termination_reason="fired"))))
        assert "גילום שכר הנטו לשכר ברוטו:" not in text


class TestExcelSheet:
    def test_sheet_exists_only_for_net(self):
        _, wb = _export_excel(_net_ssot())
        assert "גילום נטו לברוטו" in wb.sheetnames
        assert wb["גילום נטו לברוטו"]["A1"].value.startswith("נספח א'")
        _, wb = _export_excel(_computed_ssot())
        assert "גילום נטו לברוטו" not in wb.sheetnames

    def test_derivation_table_in_user_layout(self):
        """User, 20.12.2026: one amount column, a column naming the bracket, the calc spelled out with the
        plaintiff's numbers (no row letters), "יתרת הנטו לחישוב", and a check line with the tax per bracket."""
        _, wb = _export_excel(_net_ssot())
        ws = wb["גילום נטו לברוטו"]
        heads = [r for r in ws.iter_rows(values_only=True)
                 if (r[1], r[2], r[3], r[5]) == ("רכיב/פעולה", "שיעור הניכוי במדרגה המחושבת", "החישוב", "סכום")]
        assert heads
        # column A holds only the row letters (user, 20.12.2026)
        # every table spans A:F (user, 20.12.2026): the calc in D:E, the amount in F
        rows = [(r[1], r[2], r[3], r[5]) for r in ws.iter_rows(values_only=True) if isinstance(r[0], str)
                and r[0].endswith(".") and len(r[0]) <= 3 and not r[0][0].isdigit() and isinstance(r[1], str)]
        # the calc reads left to right: every line opens with a left-to-right mark (user, 20.12.2026)
        assert all(line.startswith("\u200e") for r in rows if isinstance(r[2], str) for line in r[2].split("\n"))
        rows = [(r[0], r[1], r[2].replace("\u200e", "") if isinstance(r[2], str) else r[2], *r[3:]) for r in rows]
        rest = [r for r in rows if r[0].startswith("יתרת הנטו להמרה (מדרגה ")]
        assert rest and all(" - " in r[2] and "שורה" not in r[2] for r in rest)
        add = [r for r in rows if r[0].startswith("המרת יתרת הנטו (") and r[0].endswith(") לברוטו")]
        assert add and all(re.search(r" ÷ \d+\.\d\d% \(100% - [\d.]+% מס הכנסה - ", r[2]) for r in add)
        assert all(not r[1] for r in rest)  # the bracket is named in the label only (user, 20.12.2026)
        assert all(str(r[1]).startswith('ב"ל - ') or str(r[1]).startswith('מ"ה - ') for r in add)
        gross = [r for r in rows if r[0] == "שכר ברוטו"]
        assert gross and all("\nבדיקה: " in r[2] and ' ₪ מ"ה' in r[2] and r[2].endswith("(נטו ששולם)")
                             for r in gross)
        assert [r for r in rows if r[0].startswith('ב"ל במדרגה ')]

    def test_every_text_in_david(self):
        """User, 20.12.2026: all the sheet's text in the David font, never a fallback."""
        from app.export.layout import FONT_NAME
        resp, _ = _export_excel(_net_ssot())
        wb = load_workbook(io.BytesIO(resp.content), rich_text=True)
        ws = wb["גילום נטו לברוטו"]
        bad = []
        for row in ws.iter_rows():
            for c in row:
                if c.value in (None, ""):
                    continue
                if c.font.name != FONT_NAME:
                    bad.append(c.coordinate)
                for block in getattr(c.value, "__iter__", lambda: [])() if not isinstance(c.value, str) else []:
                    f = getattr(block, "font", None)
                    if f is not None and f.rFont != FONT_NAME:
                        bad.append(c.coordinate)
        assert not bad, bad

    def test_rules_in_user_wording(self):
        """User, 15.12.2026: the rules and assumptions above the calculation, in their wording;
        item i, the NI status and credit points from the case; no marital status line (user, 20.12.2026)."""
        _, wb = _export_excel(_net_ssot())
        texts = [_plain(c.value) for row in wb["גילום נטו לברוטו"].iter_rows(max_row=20) for c in row if isinstance(c.value, str)]
        joined = "\n".join(texts)
        # the heading once, in item ג (user, 16.12.2026)
        assert joined.count("הנחות וכללי העבודה באמצעותם בוצע התחשיב:") == 1
        assert "ג.  הנחות וכללי העבודה באמצעותם בוצע התחשיב:" in texts
        assert "א.  ביצוע גילום המס ממשכורת התובע חושב לפי תקנה 3(א)" in joined
        assert "ב.  כאשר גילום השכר העביר את השכר למדרגת מס נוספת" in joined
        assert any(t.startswith("i.  שכר הנטו החודשי של התובע חושב לפי שכרו היומי נטו") and "× 52 שבועות ÷ 12 חודשים" in t
                   for t in texts)
        assert any(t.startswith("ii.  בסיס הגילום הוא שכר הנטו ששולם לתובע בפועל") for t in texts)
        for line in ('v.  מעמד התובע לעניין ביטוח לאומי (להלן: ב"ל) – תושב זר;',):
            assert line in texts
        # the division by 12 is a step of the method in item א, with its source, not an assumption (user, 22.12.2026)
        assert "והמס המתקבל מחולק ב-12" in joined and not any(t.startswith("vii.") for t in texts)
        # credit points worded per case (user, 21.12.2026): a foreign worker with 0 points → reg. 3(ד)
        assert any(t.startswith("vi.  נקודות זיכוי – ללא: התובע עובד זר") and "תקנה 3(ד)" in t for t in texts)
        # the employee pension share and its credit in one item (user, 21.12.2026)
        assert sum("חלק העובד בהפרשות לפנסיה" in t for t in texts) == 1
        assert sum("הפרשות המעסיק" in t for t in texts) == 1
        assert "מצב משפחתי" not in joined
        # no case law in the sheet (it moved to the in-app library)
        assert "3393-02-17" not in joined

    def test_base_item_by_overtime_kind(self):
        """User, 21.12.2026: item ii names exactly what of the overtime is not in the gross-up base."""
        from app.export.excel_net_gross import base_item
        prem = base_item((True, False))
        assert "לרבות שכר הבסיס ששולם בעד שעות העבודה הנוספות" in prem and "תוספת השכר בגין העבודה בשעות העבודה הנוספות" in prem
        full = base_item((False, True))
        assert "לא שולם לתובע כל שכר" in full and "לרבות שכר הבסיס" not in full
        assert "חלק משעות העבודה הנוספות" in base_item((True, True))
        none = base_item((False, False))
        assert "שעות הנוספות" not in none and none.startswith("בסיס הגילום הוא שכר הנטו ששולם לתובע בפועל.")
        assert all(t.endswith('"מקורות לגילום");') for t in (prem, full, none))

    def test_summary_numbered_in_own_column(self):
        """User, 21.12.2026: the summary table numbers its periods in a column of their own."""
        _, wb = _export_excel(_net_ssot())
        rows = list(wb["גילום נטו לברוטו"].iter_rows(values_only=True))
        k = next(i for i, r in enumerate(rows) if r[1] == "תקופה")
        assert rows[k][0] == "" or rows[k][0] is None
        assert rows[k + 1][0] == "1." and not str(rows[k + 1][1]).startswith("1.")

    def test_segment_brackets_the_net(self):
        from datetime import date
        from decimal import Decimal
        from app.modules.net_to_gross import gross_up, segment_of
        net, d = Decimal("11915.96"), date(2019, 1, 1)
        seg = segment_of(net, d)
        assert seg.net_low <= net <= seg.net_high
        assert (seg.low, seg.high) == (Decimal("14530"), Decimal("20200"))
        assert seg.low_kind == seg.high_kind == "bracket" and seg.high_rate == Decimal("0.31")
        g = gross_up(net, d).gross
        assert abs(g - (seg.low + (net - seg.net_low) / seg.net_per_gross)) < Decimal("1e-9")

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
            rows = list(ws.iter_rows(values_only=True))
            gross = [row[5] for row in rows if row[1] == "שכר ברוטו"]
            stated = [float(str(row[3]).replace("\u200e", "").split("בדיקה: ")[1].split(" ")[0].replace(",", "")) for row in rows
                      if row[1] == "שכר ברוטו"]
            assert gross and len(gross) == len(stated)
            assert all(abs(g - s) < 0.006 for g, s in zip(gross, stated))


class TestFixed12:
    """A fixed 12% gross-up chosen per case (user, 13.12.2026: "להתאים אישית את הברוטו ל-12%")."""

    def test_records_use_fixed_ratio(self):
        from decimal import Decimal
        s = _net_ssot({"net_to_gross_method": "fixed_12"})
        recs = [r for r in s["period_month_records"] if r.get("salary_input_net_or_gross") == "net"]
        assert recs
        for r in recs:
            assert Decimal(str(r["net_to_gross_ratio"])) == Decimal("1.12")
            assert Decimal(str(r["salary_gross_amount"])) == Decimal("300") * Decimal("1.12")
            assert r["net_to_gross"] is None and r["net_to_gross_method"] == "fixed_12"

    def test_default_is_brackets(self):
        recs = [r for r in _net_ssot()["period_month_records"] if r.get("salary_input_net_or_gross") == "net"]
        assert all(r["net_to_gross_method"] == "brackets" and r["net_to_gross"] for r in recs)

    def test_claim_has_12_percent_wording_and_no_chapter(self):
        text = "\n".join(_paragraphs(_export(_net_ssot({"net_to_gross_method": "fixed_12"}))))
        assert "גילום שכר הנטו לשכר ברוטו:" not in text
        assert "הוספת 12% משכר זה" in text
        assert "כמפורט בפרק" not in text

    def test_excel_has_no_gross_up_sheet(self):
        _, wb = _export_excel(_net_ssot({"net_to_gross_method": "fixed_12"}))
        assert "גילום נטו לברוטו" not in wb.sheetnames
        texts = [_plain(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
        assert any("בתוספת 12%" in t for t in texts)
        assert not any("גיליון \"גילום נטו לברוטו\"" in t for t in texts)


class TestAreaResidency:
    def test_area_flows_to_records_and_sources_tab(self):
        """"תושב שטחים שעבד בהתנחלות" (user, 20.12.2026): the area rates in the records, the sources tab
        shows BTL's area table."""
        s = _net_ssot({"residency": "area"})
        recs = [r for r in s["period_month_records"] if r.get("net_to_gross")]
        assert recs and all(r["net_to_gross"]["residency"] == "area" for r in recs)
        _, wb = _export_excel(s)
        texts = [_plain(c.value) for row in wb["מקורות לגילום"].iter_rows() for c in row if isinstance(c.value, str)]
        assert any("תושב שטחים המועסק באזור" in t for t in texts)

    def test_sources_tab_explains_the_gross_up_base(self):
        """User, 20.12.2026: claimed rights stay out of the gross-up base; the sources tab says so,
        citing the rulings found in Nevo."""
        _, wb = _export_excel(_net_ssot())
        texts = [_plain(c.value) for row in wb["מקורות לגילום"].iter_rows() for c in row if isinstance(c.value, str)]
        joined = "\n".join(texts)
        assert "בסיס הגילום – הבהרה" in texts
        for ruling in ("3393-02-17", "20040-03-17", "20793-10-23", "46143-08-21"):
            assert ruling in joined
        # the gross-up sheet itself still has no case law
        main = "\n".join(c.value for row in wb["גילום נטו לברוטו"].iter_rows() for c in row if isinstance(c.value, str))
        assert "3393-02-17" not in main

    def test_sources_tab_says_the_gross_up_is_no_expert_opinion(self):
        """User, 24.12.2026: why no accountant's opinion is attached, in the sources tab only. Gebremskel
        (31478-01-21) never held that and the worker lost there: it stays out of the file."""
        _, wb = _export_excel(_net_ssot())
        texts = [_plain(c.value) for row in wb["מקורות לגילום"].iter_rows() for c in row if isinstance(c.value, str)]
        at = texts.index("הוכחת הגילום")
        assert "ואינו חוות דעת מומחה" in texts[at + 1]
        assert "22133-09-23" in texts[at + 2] and "9105-07-23" in texts[at + 3]
        assert "31478-01-21" not in "\n".join(texts)
        main = "\n".join(c.value for row in wb["גילום נטו לברוטו"].iter_rows() for c in row if isinstance(c.value, str))
        assert "22133-09-23" not in main and "9105-07-23" not in main


class TestAbbreviations:
    """ב"ל and ₪ in the whole Excel appendix (user, 21.12.2026)."""

    def test_ni_defined_once_then_short(self):
        from openpyxl import Workbook
        from app.export.excel_abbreviations import abbreviate
        wb = Workbook()
        ws = wb.active
        ws["A1"] = "מעמד התובע לעניין ביטוח לאומי"
        ws["A2"] = "100% - 20% מס הכנסה - 0.87% ביטוח לאומי, 5 ש\"ח"
        ws["A3"] = "מקור: שיעורים ותקרה 2022 – המוסד לביטוח לאומי"
        ws["A4"] = "חוזר – המוסד לביטוח לאומי – שינוי בתשלום דמי ביטוח לאומי"
        ws["A5"] = "יתרה: 2,667.61 ₪ (10,844.17 ₪ - 8,176.56 ₪), שייכת"
        abbreviate(wb)
        assert ws["A5"].value == "יתרה: 2,667.61 ₪ (\u202a10,844.17 ₪ - 8,176.56 ₪\u202c), שייכת"
        assert ws["A1"].value == 'מעמד התובע לעניין ביטוח לאומי (להלן: ב"ל)'
        assert ws["A2"].value == '100% - 20% מס הכנסה - 0.87% ב"ל, 5 ₪'  # Hebrew inside: not embedded
        assert ws["A3"].value == "מקור: שיעורים ותקרה 2022 – המוסד לביטוח לאומי"
        assert ws["A4"].value == "חוזר – המוסד לביטוח לאומי – שינוי בתשלום דמי ביטוח לאומי"


class TestCreditPointsPerCase:
    """User, 21.12.2026: item "נקודות זיכוי" fits the case (permit, care, area, no permit), cites the
    regulation, and the regulation itself is copied verbatim into the sources tab."""

    def _texts(self, personal):
        _, wb = _export_excel(_net_ssot(personal))
        item = next(c.value for row in wb["גילום נטו לברוטו"].iter_rows(max_row=25) for c in row
                    if isinstance(c.value, str) and "נקודות זיכוי –" in c.value)
        src = "\n".join(c.value for row in wb["מקורות לגילום"].iter_rows() for c in row if isinstance(c.value, str))
        return item, src

    def test_legal_foreign_worker_other_sector(self):
        item, src = self._texts({"worker_status": "foreign_other"})
        assert "נקודות זיכוי – 1:" in item and "תקנה 3(א1)" in item and "ב/1" in item and "תקנה 3(ג)" in item
        assert "תקנות מס הכנסה (זיכויים לעובד זר), התשע\"ה-2014" in src
        assert "תובא בחשבון נקודת זיכוי לפי סעיף 34 לפקודה." in src  # reg. 3(א1) verbatim
        assert "שר האוצר רשאי לקבוע כי הוראות פרק זה לענין זיכויים" in src  # §48א verbatim

    def test_caregiver_gets_resident_points(self):
        item, _ = self._texts({"worker_status": "foreign_care"})
        assert "נקודות זיכוי – 2.25:" in item and "בתחום הסיעוד" in item and "תקנה 3(א)" in item

    def test_no_permit(self):
        item, src = self._texts({"worker_status": "no_permit"})
        assert item.startswith("vi.  נקודות זיכוי – ללא: התובע הועסק ללא היתר") and "תקנה 3(ד)" in item
        assert "לא יחולו בחישוב המס החל על הכנסתו של עובד זר" in src  # reg. 3(ד) verbatim

    def test_palestinian(self):
        item, src = self._texts({"worker_status": "palestinian"})
        assert "צו מס הכנסה (זיכויים לתושבי האזור), התשנ\"ה-1995" in item
        assert "כאילו היו תושבי ישראל" in src
        assert "תקנות מס הכנסה (זיכויים לעובד זר)" not in src

    def test_resident(self):
        item, src = self._texts({"worker_status": "resident", "residency": "resident"})
        assert "שתי נקודות לפי סעיף 34" in item
        assert "בחישוב המס של יחיד שהיה תושב ישראל בשנת המס יובאו בחשבון שתי נקודות זיכוי." in src
        assert "חוק ביטוח בריאות ממלכתי" in src and "2.  הוראות הביטוח הלאומי וביטוח הבריאות" in src

    def test_tax_rates_and_ni_law_always_attached(self):
        _, src = self._texts({})
        assert "רשימת המקורות הנורמטיביים" in src and "121ב" in src and "חוק הביטוח הלאומי [נוסח משולב]" in src


class TestSourcesNumbering:
    """User, 21.12.2026: a number per group (income tax, NI...), letters by publication date inside it
    (1א from the earliest), only the claim period's years; the sheet's notes cite the numbers."""

    def test_heb_letters(self):
        from app.export.normative_sources import heb_letter
        assert [heb_letter(n) for n in (1, 9, 10, 11, 15, 16, 20, 21)] == ["א", "ט", "י", "יא", "טו", "טז", "כ", "כא"]

    def test_groups_and_chronology(self):
        from app.export.normative_sources import gross_up_docs
        s = _net_ssot({"worker_status": "foreign_other"})
        _, wb = _export_excel(s)
        src = [c.value for row in wb["מקורות לגילום"].iter_rows() for c in row if isinstance(c.value, str)]
        assert "1.  הוראות מס הכנסה" in src and "2.  הוראות הביטוח הלאומי" in src
        # no health insurance for a non-resident: not in the title, no health law (user, 21.12.2026)
        assert not any("ביטוח הבריאות" in t or "חוק ביטוח בריאות ממלכתי" in t for t in src)
        heads = [t for t in src if t.startswith("מקור 1") and " – " in t]
        assert heads[0] == "מקור 1 – הוראות מס הכנסה"
        assert heads[1].startswith("מקור 1א – פקודת מס הכנסה")
        assert heads[2].startswith("מקור 1ב – תקנות מס הכנסה (זיכויים לעובד זר), התשע\"ה-2014")
        assert heads[3].startswith("מקור 1ג – תקנות מס הכנסה (זיכויים לעובד זר) (תיקון), התשע\"ז-2017")

    def test_dates_ascend_inside_each_group(self):
        from types import SimpleNamespace as NS
        from app.export.normative_sources import gross_up_docs
        rows = [NS(residency="non_resident", tax_year=y, employee_pension_rate=0) for y in (2020, 2023, 2025, 2026)]
        docs = gross_up_docs({"worker_status": "foreign_other"}, rows)
        for g in ("income_tax", "social_security"):
            dates = [d.date for d in docs if d.group == g]
            assert dates == sorted(dates)
        # only the claim's years: no 2021 booklet, the 2026 brackets law is there
        assert not any(d.years == (2021,) for d in docs)
        assert any(d.key == "ordinance_288" for d in docs)
        nos = [d.no for d in docs if d.group == "income_tax"]
        assert nos[:3] == ["1א", "1ב", "1ג"]

    def test_notes_cite_the_numbers(self):
        _, wb = _export_excel(_net_ssot())
        texts = [c.value for row in wb["גילום נטו לברוטו"].iter_rows() for c in row if isinstance(c.value, str)]
        assert any(t.startswith("[1]") and "מקורות 1א" in t for t in texts)
        assert any(t.startswith("[2]") and "מקורות 1א–1ד" in t for t in texts)  # a run of sources as a range
        assert any(t.startswith("[3]") and "בגיליון \"מקורות לגילום\"" in t and "2א" in t for t in texts)
        # only this case's notes: a non-resident without the pension share has no health / pension notes
        notes = [t for t in texts if t.startswith("[")]
        assert len(notes) == 3 and not any("ביטוח בריאות ממלכתי" in t or "45א" in t for t in notes)


class TestSourcesFirstPage:
    """User, 21.12.2026: every attached document comes with its first page (what it is, from when)."""

    def test_every_document_has_page_one(self):
        from types import SimpleNamespace as NS
        from app.export.normative_sources import DATA, gross_up_docs
        rows = [NS(residency=res, tax_year=y, employee_pension_rate=0) for res in ("resident",) for y in range(2020, 2027)]
        for personal in ({"worker_status": "foreign_other"}, {"worker_status": "palestinian"}, {}):
            for d in gross_up_docs(personal, rows):
                if d.pages:  # the Ordinance is the consolidated text only
                    assert d.pages[0]["page"] == 1, d.title
                    assert all((DATA / p["file"]).exists() for p in d.pages), d.title


class TestOvertimeGrossWage:
    """The facts list a net wage's gross values after the net agreement (user, 24.12.2026)."""

    LEAD = "כמפורט בתחשיב הנ\"ל (ובהתחשב במדרגות המס המשתנות) עמד שכרו השעתי ברוטו של התובע, כדלהלן:"

    def _case(self, second: str | None = "36", **kw):
        from tests.qa_cases import _net_case
        c = _net_case("2022-07-21", "2023-10-07", wage=35, wage_type="hourly", **kw)
        c["work_patterns"][0]["default_shifts"] = [{"start_time": "07:00:00", "end_time": "18:00:00"}]
        if second:
            t = c["salary_tiers"][0]
            c["salary_tiers"] = [{**t, "end": "2022-11-30"}, {**t, "id": "st1", "start": "2022-12-01", "amount": second}]
        return c

    def _run(self, case):
        r = client.post("/calculate", json=case)
        assert r.status_code == 200, r.text
        ssot = r.json()["ssot"]
        return ssot, [p for p in _paragraphs(_export(ssot)) if p.strip()]

    def test_a_period_crossing_tax_years_has_a_line_a_year(self):
        ssot, paras = self._run(self._case())
        i = paras.index(self.LEAD)
        lines = paras[i + 1:i + 4]
        assert lines[0].startswith("בתקופה שמיום 21.07.2022 ועד ליום 30.11.2022 (סה\"כ: ")
        assert lines[1].startswith("בתקופה שמיום 01.12.2022 ועד ליום 31.12.2022, בשנת המס 2022 (סה\"כ: חודש אחד) – ")
        assert lines[2].startswith("בתקופה שמיום 01.01.2023 ועד ליום 07.10.2023, בשנת המס 2023 (")
        assert [x[-1] for x in lines] == [";", ";", "."]
        assert not any("התקופה הראשונה" in p or "התקופה השנייה" in p for p in paras)
        assert paras[i - 1] == "מצ\"ב תחשיב רלוונטי מסומן א'."
        # the calculation's own values, as in the Excel's gross-up sheet
        by_month = {tuple(r["month"]): r for r in ssot["period_month_records"]}
        for line, month in zip(lines, ((2022, 9), (2022, 12), (2023, 5))):
            r = by_month[month]
            assert f"{float(r['salary_hourly']):,.3f}".rstrip("0") in line
            assert f"{float(r['salary_daily']):,.2f} ₪ ברוטו ליום (8 שעות * " in line
            assert f"{float(r['gross_monthly_basis']):,.2f} ₪ ברוטו לחודש (גילום של " in line
            assert f"ברוטו לשעה ({float(r['gross_monthly_basis']):,.2f} ₪ ברוטו לחודש ÷ (" in line
        assert not any("כאמור, עמד שכרו" in p for p in paras)

    def test_one_net_wage_in_one_year_is_one_line(self):
        case = self._case(second=None)
        for key in ("employment_periods", "work_patterns", "salary_tiers"):
            case[key][0]["end"] = "2022-12-15"
        _, paras = self._run(case)
        assert any(p.startswith(f"{self.LEAD} בתקופה שמיום 21.07.2022 ועד ליום 15.12.2022 (") for p in paras)

    def test_below_the_minimum_wage_the_minimum_is_stated(self):
        case = self._case(second=None)
        case["salary_tiers"][0]["amount"] = "20"
        _, paras = self._run(case)
        i = paras.index(self.LEAD)
        assert "ברוטו לשעה (לפי שכר המינימום) / " in paras[i + 1] and "ברוטו לחודש" not in paras[i + 1]

    @pytest.mark.parametrize("change", ["gross", "fixed_12"])
    def test_without_a_gross_up_sheet_no_gross_lines(self, change):
        case = self._case()
        if change == "gross":
            for t in case["salary_tiers"]:
                t["net_or_gross"] = "gross"
        else:
            case["personal_details"]["net_to_gross_method"] = "fixed_12"
        _, paras = self._run(case)
        assert self.LEAD not in "\n".join(paras)

    def test_the_affidavit_says_it_in_the_first_person(self):
        from tests.test_affidavit import _lines, _options, build_affidavit_docx_checked
        ssot, _ = self._run(self._case())
        data, problems = build_affidavit_docx_checked(ssot, _options())
        assert problems == []
        text = "\n".join(_lines(data))
        assert "בהתאם לתחשיב שערך עורך הדין שלי (ובהתחשב במדרגות המס המשתנות) עמד שכרי השעתי ברוטו, כדלהלן:" in text
        assert re.search(r"^כמפורט לעיל, ביצעתי כ-[\d.]+ שעות נוספות בחודש", text, re.M)
