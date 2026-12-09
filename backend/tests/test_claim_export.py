"""Tests for the statement-of-claim export (POST /export/claim)."""

import io
import re
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.export.claim_docx import TEMPLATE_PATH, money
from app.main import app
from tests.test_api import create_valid_input

client = TestClient(app)


def _computed_ssot(**overrides) -> dict:
    data = create_valid_input()
    data.update(overrides)
    response = client.post("/calculate", json=data)
    assert response.status_code == 200
    return response.json()["ssot"]


def _export(ssot: dict) -> str:
    response = client.post("/export/claim", json={"ssot": ssot})
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return xml


def _paragraphs(xml: str) -> list[str]:
    out = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        out.append("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)))
    return out


def _text(xml: str) -> str:
    return "\n".join(_paragraphs(xml))


class TestTemplate:
    def test_every_placeholder_is_its_own_run(self):
        xml = zipfile.ZipFile(TEMPLATE_PATH).read("word/document.xml").decode("utf-8")
        texts = re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml)
        mixed = [t for t in texts if "[" in t and not re.fullmatch(r"\[[^\]]+\]", t)]
        assert mixed == []


class TestClaimExport:
    def test_parties_and_total(self):
        ssot = _computed_ssot(termination_reason="fired")
        text = _text(_export(ssot))
        pd = ssot["input"]["personal_details"]
        if pd.get("first_name"):
            assert pd["first_name"] in text
        total = ssot["claim_summary"]["total_after_deductions"]
        assert f"סכום התביעה: {money(total)} ₪" in text
        assert f'ובסה"כ: {money(total)} ₪' in text

    def test_each_claimed_right_appears_in_summary_with_its_amount(self):
        ssot = _computed_ssot(termination_reason="fired")
        paras = _paragraphs(_export(ssot))
        summary_lines = [p for p in paras if p.endswith("₪;")]
        claimed = [r for r in ssot["claim_summary"]["per_right"] if r["show"] and r["after_deductions"] > 0]
        assert len(summary_lines) == len(claimed)
        amounts = {money(r["after_deductions"]) for r in claimed}
        assert {re.search(r"([\d,]+\.\d\d) ₪;$", line).group(1) for line in summary_lines} == amounts

    def test_manual_items_are_added_to_total_and_keep_their_section(self):
        ssot = _computed_ssot(
            termination_reason="fired",
            claim_document={"manual_items": {"prior_notice": 5600, "section_26": 20000}, "job_title": "מאבטח"},
        )
        text = _text(_export(ssot))
        total = ssot["claim_summary"]["total_after_deductions"] + 25600
        assert f"סכום התביעה: {money(total)} ₪" in text
        assert "הודעה מוקדמת:" in text
        assert "פיצויים לדוגמא לפי סעיף 26" in text
        assert "כמאבטח" in text
        # sections without an amount are removed
        assert "פיצויי פיטורים שלא כדין" not in text
        assert "השלמת שכר - שכר החודשים" not in text
        assert "פיצויים בגין אי מסירת הודעה לעובד" not in text
        assert "סעדים כספיים" in text

    def test_right_switched_off_drops_its_section(self):
        ssot = _computed_ssot(termination_reason="fired", right_toggles={"recreation": {"enabled": False}})
        assert not any(r["right_id"] == "recreation" and r["after_deductions"] > 0
                       for r in ssot["claim_summary"]["per_right"])
        text = _text(_export(ssot))
        assert "הבראה:" not in text

    def test_facts_without_data_stay_as_placeholders(self):
        text = _text(_export(_computed_ssot(termination_reason="fired")))
        assert "[פירוט עובדתי נוסף]" in text
        assert "[נסיבות הפסקת העבודה]" in text

    def test_missing_results_returns_hebrew_400(self):
        response = client.post("/export/claim", json={"ssot": {}})
        assert response.status_code == 400
        assert "לחשב" in response.json()["detail"]


class TestOpenInWord:
    """"open": the Windows program saves the file and opens it in Word; elsewhere the file is answered."""

    def test_open_off_windows_answers_the_file(self, monkeypatch):
        from app import winpaths
        monkeypatch.setattr(winpaths, "save_and_open", lambda content, name: None)  # as off Windows; the release build runs on Windows
        ssot = _computed_ssot(termination_reason="fired")
        response = client.post("/export/claim", json={"ssot": ssot, "open": True, "file_name": "כתב תביעה.docx"})
        assert response.status_code == 200
        assert response.content[:2] == b"PK"

    def test_open_on_windows_saves_and_answers_the_path(self, monkeypatch, tmp_path):
        from app import winpaths
        opened = []

        def fake_save(content, name):
            path = tmp_path / name
            path.write_bytes(content)
            opened.append(path)
            return path

        monkeypatch.setattr(winpaths, "save_and_open", fake_save)
        ssot = _computed_ssot(termination_reason="fired")
        response = client.post("/export/claim", json={"ssot": ssot, "open": True, "file_name": "כתב/תביעה.docx"})
        assert response.json()["opened"] is True
        assert opened and opened[0].name == "כתבתביעה.docx"  # forbidden characters removed
        assert opened[0].read_bytes()[:2] == b"PK"


class TestFramework:
    """Normative framework: construction text only for construction (user, 09.12.2026)."""

    @pytest.mark.parametrize("industry, first, absent", [
        ("general", "על יחסי הצדדים חלים חוקי המגן", "צו ההרחבה בענף"),
        ("cleaning", "על הצדדים חל צו ההרחבה בענף הניקיון", "צו ההרחבה בענף החקלאות"),
        ("agriculture", "על הצדדים חל צו ההרחבה בענף החקלאות", "צו ההרחבה בענף הניקיון"),
    ])
    def test_other_industries_get_approved_text(self, industry, first, absent):
        """Approved wording per industry (approval form, 09.12.2026), replacing the placeholder."""
        from app.export.claim_docx import FRAMEWORK_TEXT
        paras = _paragraphs(_export(_computed_ssot(termination_reason="fired", industry=industry)))
        text = "\n".join(paras)
        assert "[המסגרת הנורמטיבית]" not in text
        assert "צווי ההרחבה בענף הבניה" not in text
        assert "שכר נטו" not in text
        assert absent not in text
        i = paras.index("המסגרת הנורמטיבית:")
        assert paras[i + 1:i + 1 + len(FRAMEWORK_TEXT[industry])] == FRAMEWORK_TEXT[industry]
        assert paras[i + 1].startswith(first)

    def test_construction_keeps_text_without_net_salary_paragraphs(self):
        ssot = _computed_ssot(termination_reason="fired", industry="construction")
        text = _text(_export(ssot))
        assert "[המסגרת הנורמטיבית]" not in text
        assert "צווי ההרחבה בענף הבניה ועבודות ציבוריות" in text
        assert "משסוכם על דרך תשלום של שכר נטו" not in text
        assert "בשיעור כולל 12% עבור פנסיה" not in text
        # the user's edits on the approval form (09.12.2026)
        assert "הלכה למעשה הנהיגה הנתבעת" not in text
        assert "צו ההרחבה קובע כי זכויות העובד" in text
        assert "בצו ההרחבה אף נקבעה זכותו" in text

    def test_construction_pension_rate_by_period(self):
        def rate_line(first, last):
            data = {"start": first, "end": last}
            ssot = _computed_ssot(
                termination_reason="fired", industry="construction",
                employment_periods=[{"id": "ep1", **data}],
                work_patterns=[{**p, **data} for p in create_valid_input()["work_patterns"]],
                salary_tiers=[{**t, **data} for t in create_valid_input()["salary_tiers"]],
            )
            return next(p for p in _paragraphs(_export(ssot)) if "לפנסיה מקיפה בשיעור" in p)

        assert "6% - חלק מעביד (ומיום 01.07.2018 בשיעור 7.1%)" in rate_line("2017-01-01", "2019-12-31")
        assert "7.1% - חלק מעביד" in rate_line("2019-01-01", "2020-12-31")
        assert "(ומיום" not in rate_line("2019-01-01", "2020-12-31")


class TestUnfilledPlaceholders:
    """User 09.12.2026: every placeholder left unfilled gets Word's yellow highlight."""

    def test_every_unfilled_placeholder_is_highlighted(self):
        xml = _export(_computed_ssot(termination_reason="fired"))
        runs = re.findall(r"<w:r>(?:(?!</w:r>).)*?</w:r>", xml, re.S)
        with_ph = [r for r in runs if re.search(r"<w:t[^>]*>[^<]*\[[^\[\]<]+\][^<]*</w:t>", r)]
        assert with_ph, "the sample case leaves factual placeholders open"
        for r in with_ph:
            assert '<w:highlight w:val="yellow" />' in r
            assert re.fullmatch(r"\[[^\[\]]+\]", re.search(r"<w:t[^>]*>([^<]*)</w:t>", r).group(1))
        highlighted = [r for r in runs if "<w:highlight" in r]
        assert len(highlighted) == len(with_ph)  # filled text is not highlighted

    def test_highlight_follows_schema_order(self):
        xml = _export(_computed_ssot(termination_reason="fired"))
        for rpr in re.findall(r"<w:rPr>(?:(?!</w:rPr>).)*<w:highlight[^>]*/>(?:(?!</w:rPr>).)*</w:rPr>", xml):
            assert rpr.index("<w:highlight") < rpr.index("<w:rtl") if "<w:rtl" in rpr else True
            assert rpr.index("<w:highlight") > rpr.index("<w:szCs") if "<w:szCs" in rpr else True

    def test_party_names_fill(self):
        ssot = _computed_ssot(termination_reason="fired")
        ssot["input"]["personal_details"].update(first_name="משה", last_name="כהן")
        ssot["input"]["defendant_details"].update(name="חברה בע\"מ", address="רחוב הרצל 1, חיפה")
        text = _text(_export(ssot))
        assert "משה כהן" in text and "חברה בע\"מ" in text and "רחוב הרצל 1, חיפה" in text
        assert "[שם התובע]" not in text and "[שם הנתבעת]" not in text and "[כתובת הנתבעת]" not in text


class TestFactText:
    def test_free_text_facts_fill_one_paragraph_per_line(self):
        ssot = _computed_ssot(termination_reason="fired")
        ssot["input"]["claim_document"] = {
            "case_number": "12345-01-26",
            "work_conditions": "התובע עבד באתר בנייה.\nהשכר שולם במזומן.",
            "additional_facts": "לא נמסרו תלושי שכר.",
            "termination_details": "התובע פוטר בעל פה.",
        }
        paras = _paragraphs(_export(ssot))
        text = "\n".join(paras)
        assert "12345-01-26" in text
        i = paras.index("התובע עבד באתר בנייה.")
        assert paras[i + 1] == "השכר שולם במזומן."
        assert "לא נמסרו תלושי שכר." in paras and "התובע פוטר בעל פה." in paras
        for label in ("פירוט עובדתי - תנאי העבודה", "פירוט עובדתי נוסף", "נסיבות הפסקת העבודה", "מספר תיק"):
            assert f"[{label}]" not in text


class TestSeveralPatterns:
    def test_one_sentence_per_pattern_period(self):
        base = create_valid_input()
        wp = base["work_patterns"][0]
        p1 = {**wp, "id": "p1", "end": "2023-03-31"}
        p2 = {**wp, "id": "p2", "start": "2023-04-01", "work_days": wp["work_days"][:4]}
        paras = _paragraphs(_export(_computed_ssot(termination_reason="fired", work_patterns=[p1, p2])))
        lines = [p for p in paras if "ימים בשבוע ושעות העבודה הרגילות" in p]
        assert len(lines) == 2
        assert lines[0].startswith("בתקופה 01.01.2023-31.03.2023 עבד התובע חמישה ימים")
        assert lines[1].startswith("בתקופה 01.04.2023-30.06.2023 עבד התובע ארבעה ימים")
        assert "כך למעשה" not in lines[0] and "כך למעשה" in lines[1]

    def test_identical_patterns_fill_single_sentence(self):
        base = create_valid_input()
        wp = base["work_patterns"][0]
        pats = [{**wp, "id": "p1", "end": "2023-03-31"}, {**wp, "id": "p2", "start": "2023-04-01"}]
        text = _text(_export(_computed_ssot(termination_reason="fired", work_patterns=pats)))
        assert "ככלל, עבד התובע חמישה ימים בשבוע" in text
        assert "[שעת התחלה]" not in text


class TestShowInFolder:
    """"הצג בתיקייה": only a bare file name inside the exports folder, only on Windows."""

    def test_saved_file_found_and_shown(self, monkeypatch, tmp_path):
        from app import main, winpaths
        monkeypatch.setattr(main.sys, "platform", "win32")
        monkeypatch.setattr(winpaths, "exports_dir", lambda: tmp_path)
        shown = []
        monkeypatch.setattr(winpaths, "show_in_explorer", lambda p: shown.append(p) or True)
        (tmp_path / "כתב תביעה.docx").write_bytes(b"PK")
        assert client.get("/export/saved", params={"name": "כתב תביעה.docx"}).json() == {"exists": True}
        assert client.post("/export/show", json={"file_name": "כתב תביעה.docx"}).json() == {"shown": True}
        assert shown == [tmp_path / "כתב תביעה.docx"]

    def test_paths_and_missing_files_refused(self, monkeypatch, tmp_path):
        from app import main, winpaths
        monkeypatch.setattr(main.sys, "platform", "win32")
        monkeypatch.setattr(winpaths, "exports_dir", lambda: tmp_path / "exports")
        (tmp_path / "secret.docx").write_bytes(b"PK")
        assert client.get("/export/saved", params={"name": "../secret.docx"}).json() == {"exists": False}
        assert client.post("/export/show", json={"file_name": "../secret.docx"}).status_code == 404
        assert client.post("/export/show", json={"file_name": "x.docx"}).status_code == 404

    def test_weekly_simple_with_per_day_hours(self):
        """Saved cases carry pattern_type "weekly_simple" and per-day shifts (case of 09.12.2026)."""
        from app.export.claim_docx import Builder
        same = {"start_time": "15:00:00", "end_time": "23:00:00", "break_minutes": 30}
        wp = {"pattern_type": "weekly_simple", "work_days": [1, 2, 5, 6],
              "default_shifts": [{"start_time": "08:00:00", "end_time": "17:00:00"}], "default_breaks": [],
              "per_day": {str(d): {"shifts": [same]} for d in (1, 2, 5, 6)}}
        v = Builder.pattern_values(wp)
        assert v == {"ימי עבודה בשבוע": "ארבעה", "שעת התחלה": "15:00", "שעת סיום": "23:00",
                     "משך ההפסקה": "חצי שעה", "שעות נטו": "7.5"}
        wp["per_day"]["6"] = {"shifts": [{**same, "end_time": "22:00:00"}]}
        assert Builder.pattern_values(wp) == {"ימי עבודה בשבוע": "ארבעה"}  # hours differ: left open


class TestGender:
    """User 09.12.2026: תובע/תובעת (default male) and נתבעת/נתבע (default female)."""

    def _paras(self, **cd):
        ssot = _computed_ssot(termination_reason="fired")
        ssot["input"]["claim_document"] = cd
        return [p for p in _paragraphs(_export(ssot)) if p.strip()]

    def test_default_is_male_plaintiff_female_defendant(self):
        text = "\n".join(self._paras())
        assert "התובע עבד בשרות הנתבעת" in text
        assert "התובעת" not in text and "הנתבע " not in text
        assert "סך חובותיה של הנתבעת לתובע " in text  # template typo "לתובעת" normalised

    def test_female_plaintiff_male_defendant(self):
        text = "\n".join(self._paras(plaintiff_gender="female", defendant_gender="male"))
        assert "התובעת, ילידת 1980" in text
        assert "התובעת עבדה בשרות הנתבע כ" in text
        assert "אז פיטר הנתבע את התובעת" in text
        assert "סך חובותיו של הנתבע לתובעת" in text
        assert "ולחייבו לשלם לתובעת" in text
        assert "עובד שאינו עובד חודשי זכאי," in text  # generic sentence untouched
        assert "פיצויי הלנה" in text or "הלנת" in text  # the noun stays
        for word in ("התובע ", "הנתבעת", "שילמה", "עבודתו", "שכרו"):
            assert word not in text, word
        assert "החל מ- " in text  # preposition, not a verb

    def test_template_has_no_company_definition(self):
        text = "\n".join(self._paras())
        assert "(להלן: \"החברה\"" not in text and "בשרות החברה" not in text


class TestMealAllowance:
    """User 09.12.2026: lodging sentence (location + who asked, highlighted) and nights × nightly rate."""

    @staticmethod
    def _period(pid, start, end, kind, nights, weeks=1):
        return {"id": pid, "start": start, "end": end, "snap_to": None, "snap_ref_id": None,
                "pattern_type": kind, "cycle_weeks": weeks,
                "visit_groups": [{"id": "vg1", "nights_per_visit": nights, "count": 1}]}

    def _paras(self, periods=None, **cd):
        ssot = _computed_ssot(
            termination_reason="fired", industry="construction",
            right_toggles={"meal_allowance": {"enabled": True}},
            lodging_input={"periods": periods or [self._period("lp1", "2023-01-01", "2023-06-30", "weekly", 4)]},
        )
        assert float(ssot["rights_results"]["meal_allowance"]["grand_total_value"]) > 0
        ssot["input"]["claim_document"] = cd
        return [p for p in _paragraphs(_export(ssot)) if p.strip()], ssot

    def test_lodging_sentence_and_nights(self):
        paras, ssot = self._paras()
        i = paras.index('אש"ל:')
        assert paras[i + 1] == ("במהלך תקופת עבודתו לן התובע [באתר העבודה / בסמוך לאתר העבודה] "
                                "לבקשת [הנתבעת ו/או מי מטעמה], 4 לילות בשבוע.")
        assert paras[i + 2] == 'בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל בסך 143.50 ₪ לכל לילה שבו לן, וסה"כ:'
        nights = float(ssot["rights_results"]["meal_allowance"]["grand_total_nights"])
        assert nights == int(nights)  # whole nights (user 09.12.2026)
        assert paras[i + 3].startswith(f"כ-{int(nights)} לילות * 143.50 ₪ = ")

    def test_gender(self):
        paras, _ = self._paras(plaintiff_gender="female", defendant_gender="male")
        text = "\n".join(paras)
        assert "במהלך תקופת עבודתה לנה התובעת [באתר העבודה / בסמוך לאתר העבודה] לבקשת [הנתבע ו/או מי מטעמו], 4 לילות" in text
        assert "לכל לילה שבו לנה" in text

    def test_several_periods_listed_by_date(self):
        paras, _ = self._paras([self._period("lp1", "2023-01-01", "2023-02-28", "weekly", 4),
                                self._period("lp2", "2023-03-01", "2023-06-30", "monthly", 1)])
        i = paras.index('אש"ל:')
        assert paras[i + 1] == "התובע לן [באתר העבודה / בסמוך לאתר העבודה] לבקשת [הנתבעת ו/או מי מטעמה], כדלהלן:"
        assert paras[i + 2] == "מיום 01.01.2023 ועד יום 28.02.2023: 4 לילות בשבוע."
        assert paras[i + 3] == "מיום 01.03.2023 ועד יום 30.06.2023: לילה אחד בחודש."

    def test_one_partial_period_gets_dates(self):
        paras, _ = self._paras([self._period("lp1", "2023-02-01", "2023-04-30", "weekly", 3)])
        i = paras.index('אש"ל:')
        assert paras[i + 1].startswith("מיום 01.02.2023 ועד יום 30.04.2023 לן התובע [באתר העבודה")
        assert paras[i + 1].endswith(", 3 לילות בשבוע.")
