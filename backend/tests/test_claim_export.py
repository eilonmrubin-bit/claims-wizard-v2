"""Tests for the statement-of-claim export (POST /export/claim)."""

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.export.claim_docx import TEMPLATE_PATH, Ctx, approx_duration, money
from app.main import app
from tests.test_api import create_valid_input

client = TestClient(app)


def _has(text: str, template: str) -> bool:
    """template with {N} for any number (values that depend on the tax tables)."""
    pat = re.escape(template).replace(re.escape("{N}"), r"[\d,]+(?:\.\d+)?")
    return re.search(pat, text) is not None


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


OT_AVGS = re.compile(r"(?<=מדי חודש) \(כ-[\d.,]+ שעות נוספות\)")


def _paragraphs(xml: str, avgs: bool = False) -> list[str]:
    """The paragraphs' text; the overtime averages in the work-hours paragraph (case data, tested
    in TestOvertimeAveragesInFacts) left out unless avgs."""
    out = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))
        out.append(t if avgs else OT_AVGS.sub("", t))
    return out


def _np(ps: list[str]) -> list[str]:
    """Without the 'not paid at all' lines (TestNotPaid) and the slept-at-home sentence (the form's
    default), for tests that look at neighbours."""
    return [p for p in ps if not re.match(r"(כאמור לעיל|כמפורט בסעיף \d+ לעיל), לא שילמה הנתבעת", p)
            and not p.startswith(('מעבר לשכר הנ"ל לא קיבל', "על בסיס היקף עבודתו זה", "התובע לן בביתו"))]


def _dismissal(ssot: dict) -> float:
    """Prior notice (by the notice law) + unlawful dismissal (5,000) added by default to a fired plaintiff."""
    return Ctx(ssot).manual["prior_notice"] + 5000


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
        total = ssot["claim_summary"]["total_after_deductions"] + _dismissal(ssot)
        assert f"סכום התביעה: {money(total)} ₪" in text
        assert f'ובסה"כ: {money(total)} ₪' in text

    def test_each_claimed_right_appears_in_summary_with_its_amount(self):
        ssot = _computed_ssot(termination_reason="fired")
        paras = _paragraphs(_export(ssot))
        paras = paras[next(i for i, p in enumerate(paras) if p.startswith("סך חובותיה של הנתבעת")):]
        summary_lines = [p for p in paras if p.endswith("₪;")]
        claimed = [r for r in ssot["claim_summary"]["per_right"] if r["show"] and r["after_deductions"] > 0]
        assert len(summary_lines) == len(claimed) + 2  # + prior notice + unlawful dismissal
        amounts = {money(r["after_deductions"]) for r in claimed} | {money(Ctx(ssot).manual["prior_notice"]), "5,000.00"}
        assert {re.search(r"([\d,]+\.\d\d) ₪;$", line).group(1) for line in summary_lines} == amounts

    def test_manual_items_are_added_to_total_and_keep_their_section(self):
        ssot = _computed_ssot(
            termination_reason="fired",
            claim_document={"manual_items": {"prior_notice": 5600, "section_26": 20000}, "job_title": "מאבטח",
                            "payslips": "none"},
        )
        text = _text(_export(ssot))
        total = ssot["claim_summary"]["total_after_deductions"] + 25600 + 5000
        assert f"סכום התביעה: {money(total)} ₪" in text
        assert "הודעה מוקדמת:" in text
        assert "פיצויים לדוגמא לפי סעיף 26" in text
        assert "כמאבטח" in text
        # sections without an amount are removed
        assert "השלמת שכר - שכר החודשים" not in text
        assert "פיצויים בגין אי מסירת הודעה לעובד" not in text
        assert "סעדים כספיים" in text

    def test_exemplary_damages_follow_the_facts(self):
        # §26 only with no / fictitious payslips, the notice law only when marked; default amounts
        base = _computed_ssot(termination_reason="fired")
        total = base["claim_summary"]["total_after_deductions"] + _dismissal(base)
        text = _text(_export(_computed_ssot(termination_reason="fired",
                                            claim_document={"manual_items": {"section_26": 7000, "notice_law": 9000}})))
        assert "פיצויים לדוגמא לפי סעיף 26" not in text
        assert "פיצויים בגין אי מסירת הודעה לעובד" not in text
        assert f'ובסה"כ: {money(total)} ₪' in text
        text = _text(_export(_computed_ssot(termination_reason="fired",
                                            claim_document={"payslips": "fictitious", "no_employment_notice": True})))
        assert "בשיעור של 5,000.00 ₪ (בצירוף הצמדה וריבית כחוק)" in text
        assert "קרי, 15,000.00 ₪" in text
        assert f'ובסה"כ: {money(total + 20000)} ₪' in text
        # the reason is repeated in the section; the partial report only with a work permit
        assert re.search(r"כמפורט בסעיף \d+ לעיל, \[הנתבעת מסרה לתובע תלושי שכר פיקטיביים", text)
        assert "דיווח חלקי" not in text
        assert "כפי שמוכח בנספחי התביעה" not in text

    def test_notice_amount_below_the_ceiling_is_not_full_power(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={
            "no_employment_notice": True, "manual_items": {"notice_law": 7500}})))
        assert "יטען התובע לזכאותו לקבלת פיצוי ברכיב זה בסך 7,500.00 ₪" in text
        assert "מלוא סמכות" not in text

    def test_notice_amount_is_the_clients_not_the_settings(self):
        # the settings only seed a new client (user, 21.12.2026): exporting never reads them
        from app import preferences
        preferences.save_preferences({"notice_law_default": 7500})
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={
            "no_employment_notice": True})))
        assert "בסך 7,500.00 ₪" not in text
        assert "קרי, 15,000.00 ₪" in text  # the full ceiling, as the fixed default

    def test_case_facts_after_the_employment_sentence(self):
        paras = _paragraphs(_export(_computed_ssot(termination_reason="fired", claim_document={
            "work_permit": "without", "payslips": "none", "no_employment_notice": True,
            "managers": [{"role": "מנהל המחסן", "name": "ג׳בר"}, {"role": "מנהל הנתבעת", "name": "מר אסמעיל"}]})))
        i = next(k for k, p in enumerate(paras) if p.startswith("התובע עבד בשירות הנתבעת"))
        assert paras[i + 1:i + 6] == [
            "במהלך כל תקופת העבודה הועסק התובע ללא אישור עבודה.",
            "במהלך כל תקופת העבודה העסיקה הנתבעת את התובע מבלי שהונפקו לתובע תלושי שכר.",
            "בהיעדר תלושי שכר, יבסס התובע את תביעתו על כך שלא קיבל כל תשלום מעבר לשכר היסוד.",
            "התובע נוהל בשוטף באמצעות מנהל המחסן ג׳בר ובאמצעות מנהל הנתבעת מר אסמעיל.",
            "התובע לא הוחתם על כל הסכם עבודה (ומכל מקום לא קיבל לידיו הסכם כזה), ואף לא קיבל הודעה על "
            "תנאי העבודה, כנדרש בחוק הודעה לעובד.",
        ]
        # no permit: no מת"ש reports paragraph
        assert not any(p.startswith('מעיון בדו"חות אגף המת"ש') for p in paras)

    def test_lodging_fact_before_the_pattern_and_travel_refers_to_it(self):
        data = {"termination_reason": "fired", "industry": "construction",
                "claim_document": {"lodging_place": "sites", "home_travel_cost": 1700, "lodging_demand": "employer"}}
        base = _computed_ssot(**data)
        ep = base["input"]["employment_periods"][0]
        data["lodging_input"] = {"periods": [{"id": "l1", "start": ep["start"], "end": ep["end"], "pattern_type": "weekly",
                                              "cycle_weeks": 8, "visit_groups": [{"id": "g", "nights_per_visit": 4, "count": 1}]}]}
        xml = _export(_computed_ssot(**data))
        paras = _paragraphs(xml)
        line = ("התובע הולן באתרי הנתבעת והיה שב לביתו מדי כחודשיים. עלות נסיעות התובע לביתו עמדה על כ-1,700 ₪ "
                "(הלוך ושוב) והוא נדרש לממנן על חשבונו. מסלול הנסיעה: [קטעי הדרך והעלות של כל קטע].")
        i = paras.index(line)
        assert paras[i + 1].startswith("ככלל, עבד התובע")
        numbered = [_paragraphs(p)[0] for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
                    if re.search(r'<w:ilvl w:val="0" ?/>\s*<w:numId w:val="1" ?/>', p)]
        n = numbered.index(line) + 1
        travel = paras[paras.index("דמי נסיעות:") + 1]
        assert travel.startswith(f"כמפורט בסעיף {n} לעיל, ")
        assert "REF _RefItem" in xml

    def _lodging_case(self, place):
        data = {"termination_reason": "fired", "industry": "construction",
                "claim_document": {"lodging_place": place, "home_travel_cost": 1700, "lodging_demand": "employer"}}
        ep = _computed_ssot(**data)["input"]["employment_periods"][0]
        data["lodging_input"] = {"periods": [{"id": "l1", "start": ep["start"], "end": ep["end"],
                                              "pattern_type": "weekly", "cycle_weeks": 1,
                                              "visit_groups": [{"id": "g", "nights_per_visit": 4, "count": 1}]}]}
        return _computed_ssot(**data)

    def test_lodging_place_drives_travel_meal_and_wording(self):
        """User, 12.12.2026: travel is reduced only when sleeping on site; אש"ל in the defendant's
        apartment but not in one he rented; at home the lodging periods are not used at all."""
        sites, emp, own, home = (self._lodging_case(p) for p in ("sites", "employer_apartment",
                                                                  "own_apartment", "home"))
        days = {k: sum(float(m["travel_days"]) for m in s["rights_results"]["travel"]["monthly_breakdown"]) for k, s in
                (("sites", sites), ("emp", emp), ("own", own), ("home", home))}
        assert days["sites"] < days["emp"] == days["own"] == days["home"]
        assert sites["rights_results"]["meal_allowance"] and emp["rights_results"]["meal_allowance"]
        assert not own["rights_results"].get("meal_allowance")
        assert not home["rights_results"].get("meal_allowance")
        assert home["input"]["lodging_input"] is None
        text = {k: _text(_export(s)) for k, s in (("emp", emp), ("own", own), ("home", home))}
        assert "התובע לן בדירה שסופקה לו על ידי הנתבעת והיה שב לביתו מדי שבוע." in text["emp"]
        assert "לן התובע בדירה שסופקה לו על ידי הנתבעת על פי דרישת הנתבעת ו/או מי מטעמה, 4 לילות בשבוע." in text["emp"]
        assert "התובע לן בדירה ששכר על חשבונו והיה שב לביתו מדי שבוע." in text["own"]
        assert 'אש"ל:' not in text["own"]
        assert "שב לביתו" not in text["home"] and 'אש"ל' not in text["home"] and "לן התובע" not in text["home"]
        assert "התובע לן בביתו ונסע מדי יום מביתו לאתרי העבודה של הנתבעת וחזרה, בעלות יומית של [עלות הנסיעה היומית] ₪, על חשבונו." in text["home"]
        travel = _paragraphs(_export(home))
        assert travel[travel.index("דמי נסיעות:") + 1].startswith("כמפורט בסעיף ")

    def test_no_lodging_no_lodging_fact(self):
        text = _text(_export(_computed_ssot(termination_reason="fired")))
        assert "שב לביתו" not in text
        # the form's default answer is "בביתו" (user, 13.12.2026)
        assert ("התובע לן בביתו ונסע מדי יום מביתו למקום העבודה וחזרה, בעלות יומית של [עלות הנסיעה היומית] ₪, על חשבונו."
                " מסלול הנסיעה: [קטעי הדרך והעלות של כל קטע]." in text)
        # a daily fare entered on the form (user, 13.12.2026)
        text = _text(_export(_computed_ssot(termination_reason="fired", industry="wood", travel_daily_fare=28.5)))
        assert ("התובע לן בביתו ונסע מדי יום מביתו למקום העבודה וחזרה, בעלות יומית של 28.50 ₪, על חשבונו."
                in text)
        assert ("בהתאם לסעיף 16 לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה במחירי התחבורה הציבורית, עד ארבע "
                "נסיעות ביום, בסך 28.50 ₪ לכל יום עבודה." in text)
        # a fare below the general rate: the general rate, explained (user, 13.12.2026)
        low = _computed_ssot(termination_reason="fired", industry="wood", travel_daily_fare=5)
        tr = low["rights_results"]["travel"]
        assert not tr["actual_fare"]
        assert all(float(m["claim_amount"]) / float(m["travel_days"]) > 5
                   for m in tr["monthly_breakdown"] if float(m["travel_days"]) > 0)
        text = _text(_export(low))
        assert ("בהתאם לצו ההרחבה הכללי במשק בדבר השתתפות המעביד בהוצאות נסיעה לעבודה זכאי התובע להחזר "
                "הוצאות נסיעה בסך " in text)
        assert "עמדה על 5.00 ₪" not in text and "בעלות יומית" not in text and "סעיף 16 לצו ההרחבה זכאי" not in text

    def test_case_facts_not_stated_stay_as_placeholders(self):
        text = _text(_export(_computed_ssot(termination_reason="fired")))
        assert "הועסק התובע [באישור עבודה מטעם הנתבעת / ללא אישור עבודה]." in text
        assert "התובע נוהל בשוטף באמצעות [מנהל העבודה]." in text
        assert "הוחתם" not in text

    def test_case_facts_gender(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={
            "work_permit": "without", "payslips": "none", "no_employment_notice": True,
            "plaintiff_gender": "female", "defendant_gender": "male"})))
        assert "הועסקה התובעת ללא אישור עבודה" in text
        assert "העסיק הנתבע את התובעת מבלי שהונפקו לתובעת תלושי שכר" in text
        assert "התובעת לא הוחתמה על כל הסכם עבודה (ומכל מקום לא קיבלה לידיה הסכם כזה)" in text

    def test_overtime_refers_to_the_salary_paragraph_and_mats_needs_a_permit(self):
        xml = _export(_computed_ssot(termination_reason="fired",
                                     claim_document={"work_permit": "with", "payslips": "received"}))
        paras = _paragraphs(xml)
        assert any(p.startswith('מעיון בדו"חות אגף המת"ש') for p in paras)
        # the shown number is the place of the paragraph that says no premium was paid ("מעבר לשכר
        # הנ\"ל", user 21.12.2026), else the salary paragraph's, among the numbered paragraphs
        numbered = [_paragraphs(p)[0] for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
                    if re.search(r'<w:ilvl w:val="0" ?/>\s*<w:numId w:val="1" ?/>', p)]
        n = next((k for k, p in enumerate(numbered, 1) if p.startswith('מעבר לשכר הנ"ל')), None) or \
            next(k for k, p in enumerate(numbered, 1) if p.startswith("בפועל, השתכר"))
        assert f"כמפורט בסעיף {n} לעיל, שילמה הנתבעת לתובע שכר ללא תוספת" in _text(xml)
        assert "REF _RefItem" in xml

    def test_document_is_well_formed_with_the_notice_text_box(self):
        import xml.dom.minidom
        xml_text = _export(_computed_ssot(termination_reason="fired", claim_document={"no_employment_notice": True}))
        xml.dom.minidom.parseString(xml_text.encode("utf-8"))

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
        monkeypatch.setattr(winpaths, "save_and_open", lambda content, name, fp, owner=None: None)  # as off Windows; the release build runs on Windows
        ssot = _computed_ssot(termination_reason="fired")
        response = client.post("/export/claim", json={"ssot": ssot, "open": True, "file_name": "כתב תביעה.docx"})
        assert response.status_code == 200
        assert response.content[:2] == b"PK"

    def test_open_on_windows_saves_and_answers_the_path(self, monkeypatch, tmp_path):
        from app import winpaths
        opened = []

        def fake_save(content, name, fp, owner=None):
            path = tmp_path / name
            path.write_bytes(content)
            opened.append(path)
            return path, "created"

        monkeypatch.setattr(winpaths, "save_and_open", fake_save)
        ssot = _computed_ssot(termination_reason="fired")
        response = client.post("/export/claim", json={"ssot": ssot, "open": True, "file_name": "כתב/תביעה.docx"})
        assert response.json()["opened"] is True
        assert opened and opened[0].name == "כתבתביעה.docx"  # forbidden characters removed
        assert opened[0].read_bytes()[:2] == b"PK"


class TestFramework:
    """Normative framework = the approved paragraph library (claim_framework.py, user 13.12.2026):
    an opening by industry, one paragraph per claimed right, rates of the claim period only."""

    @staticmethod
    def _framework(ssot) -> list[str]:
        paras = [p for p in _paragraphs(_export(ssot)) if p.strip()]
        i = paras.index("המסגרת הנורמטיבית:")
        j = next(k for k in range(i + 1, len(paras)) if paras[k].strip() in ("שכר מינימום:", "העילות:"))
        return paras[i + 1:j]

    @pytest.mark.parametrize("industry, first", [
        ("general", "על צדדי היחסים חלים חוקי המגן, ובהם"),
        ("cleaning", 'על צדדי היחסים חל צו ההרחבה בענף הניקיון (להלן: "צו ההרחבה")'),
        ("agriculture", "על צדדי היחסים חל צו ההרחבה בענף החקלאות"),
        ("metal", "על צדדי היחסים חל צו ההרחבה בענף תעשיית המתכת"),
        ("garages", "על צדדי היחסים חל צו ההרחבה בענף המוסכים"),
        ("wood", "על צדדי היחסים חל צו ההרחבה בענף העץ, נגרות בנין ורהיטים"),
        ("wood_large", "על צדדי היחסים חל צו ההרחבה בענף העץ"),
        ("gardening", "על צדדי היחסים חל צו ההרחבה בענף החקלאות, החל גם על גננות נוי"),
        ("halls", "על צדדי היחסים חל צו הרחבה בענף אולמות וגני אירועים בישראל 2008 (להלן"),
        ("construction", "על צדדי היחסים חל צו ההרחבה בענף הבנייה ועבודות ציבוריות"),
    ])
    def test_opening_by_industry(self, industry, first):
        fw = self._framework(_computed_ssot(termination_reason="fired", industry=industry))
        assert fw[0].startswith(first)
        text = "\n".join(fw)
        assert "[המסגרת הנורמטיבית]" not in text and "שכר נטו" not in text
        assert "הלכה למעשה" not in text and "צווי ההרחבה בענף הבניה" not in text
        # no Yalkut Pirsumim numbers or pages anywhere in the claim (user, 15.12.2026)
        whole = "\n".join(_paragraphs(_export(_computed_ssot(termination_reason="fired", industry=industry))))
        assert 'י"פ' not in whole and "עמ'" not in whole

    def test_only_claimed_rights(self):
        ssot = _computed_ssot(termination_reason="fired", industry="general")
        text = "\n".join(self._framework(ssot))
        assert "סעיף 16(א) לחוק" in text and "חוק חופשה שנתית" in text
        assert "קרן השתלמות" not in text  # not a right in the general industry
        ssot = _computed_ssot(termination_reason="fired", industry="general",
                              right_toggles={"overtime": {"enabled": False}, "vacation": {"enabled": False}})
        text = "\n".join(self._framework(ssot))
        assert "סעיף 16(א)" not in text and "חוק חופשה שנתית" not in text

    def test_construction_pension_rate_by_period(self):
        def line(first, last):
            data = {"start": first, "end": last}
            ssot = _computed_ssot(
                termination_reason="fired", industry="construction", filing_date="2021-06-01",
                employment_periods=[{"id": "ep1", **data}],
                work_patterns=[{**p, **data} for p in create_valid_input()["work_patterns"]],
                salary_tiers=[{**t, **data} for t in create_valid_input()["salary_tiers"]],
            )
            return next(p for p in self._framework(ssot) if "לתגמולים" in p)

        assert "לתגמולים 6%, ומיום 01.01.2018 – 6.5%, ומיום 01.07.2018 – 7.1% משכרו" in line("2017-01-01", "2019-12-31")
        two = line("2019-01-01", "2020-12-31")
        assert "לתגמולים 7.1% משכרו" in two and "ומיום" not in two


class TestUnfilledPlaceholders:
    """User 09.12.2026: every placeholder left unfilled gets Word's yellow highlight."""

    def test_every_unfilled_placeholder_is_highlighted(self):
        xml = _export(_computed_ssot(termination_reason="fired"))
        runs = re.findall(r"<w:r>(?:(?!</w:r>).)*?</w:r>", xml, re.S)
        with_ph = [r for r in runs if re.search(r"<w:t[^>]*>[^<]*\[(?!\()[^\[\]<]+\][^<]*</w:t>", r)]  # "[(a) + (b)]" = a calculation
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
    def test_pattern_change_by_date(self):
        """User 09.12.2026: a change is worded by its exact date, one paragraph, the tail once."""
        base = create_valid_input()
        wp = base["work_patterns"][0]
        p1 = {**wp, "id": "p1", "end": "2023-03-31"}
        p2 = {**wp, "id": "p2", "start": "2023-04-01", "work_days": wp["work_days"][:4]}
        paras = _paragraphs(_export(_computed_ssot(termination_reason="fired", work_patterns=[p1, p2])))
        # User 10.12.2026: a new period at every change, dated and named at its first mention
        text = "\n".join(paras)
        assert "שעות עבודתו של התובע השתנו במהלך תקופת עבודתו, וכדלהלן:" in paras
        # user 12.12.2026: the period's name at the end of the line that defines it
        assert ('בתקופה שמיום 01.01.2023 ועד ליום 31.03.2023 (סה"כ: 3 חודשים) – ימים א\'-ה\': בין השעה '
                '08:00 לשעה 17:00 (וסה"כ 8.5 שעות עבודה בפועל לאחר ניכוי זמן הפסקות) (להלן: "התקופה הראשונה");') in paras
        assert ('בתקופה שמיום 01.04.2023 ועד ליום 30.06.2023 (סה"כ: 3 חודשים) – ימים א\'-ד\': בין השעה '
                '08:00 לשעה 17:00 (וסה"כ 8.5 שעות עבודה בפועל לאחר ניכוי זמן הפסקות) (להלן: "התקופה השנייה").') in paras
        assert text.count("כך למעשה ביצע") == 1
        # the holidays section: an average over the claim period (user, 12.12.2026)
        assert "התובע עבד כ-4.5 ימים בשבוע במהלך כל תקופת עבודתו." in text
        assert "בהיקף משרה של 100% בתקופה הראשונה, ובתקופה השנייה – 81%." in text
        # job scope is split, never averaged (the hours sentence of the scope section aside)
        assert "ממוצע של" not in "\n".join(paras)

    def test_identical_patterns_fill_single_sentence(self):
        base = create_valid_input()
        wp = base["work_patterns"][0]
        pats = [{**wp, "id": "p1", "end": "2023-03-31"}, {**wp, "id": "p2", "start": "2023-04-01"}]
        text = _text(_export(_computed_ssot(termination_reason="fired", work_patterns=pats)))
        # the work hours as a list (user's layout, 16.12.2026)
        assert "ככלל, עבד התובע חמישה ימים בשבוע וכדלהלן:\nבימים א'-ה' - מהשעה 08:00 ועד לשעה 17:00 " \
               "כשבאמצע קיבל הפסקת אוכל בת חצי שעה (וסה\"כ 8.5 שעות בכל יום).\nעל בסיס היקף עבודתו זה" in text
        assert "[שעת התחלה]" not in text


class TestReuseExport:
    """User 10.12.2026: the button opens the file made earlier; when the data changed, it is replaced."""

    def _setup(self, monkeypatch, tmp_path):
        from app import winpaths
        monkeypatch.setattr(winpaths.sys, "platform", "win32")
        monkeypatch.setattr(winpaths, "exports_dir", lambda: tmp_path / "exports")
        monkeypatch.setattr(winpaths, "_exports_index_file", lambda: tmp_path / "exports.json")
        opened = []
        monkeypatch.setattr(winpaths.os, "startfile", lambda p: opened.append(p), raising=False)
        return opened

    def _post(self, ssot):
        return client.post("/export/claim", json={"ssot": ssot, "open": True, "file_name": "כתב תביעה.docx"})

    def test_same_data_reopens_the_file_with_its_edits(self, monkeypatch, tmp_path):
        opened = self._setup(monkeypatch, tmp_path)
        ssot = _computed_ssot(termination_reason="fired")
        assert self._post(ssot).json()["status"] == "created"
        path = tmp_path / "exports" / "כתב תביעה.docx"
        path.write_bytes(b"edited in Word")
        assert self._post(ssot).json()["status"] == "existing"
        assert path.read_bytes() == b"edited in Word"
        assert opened == [path, path]

    def test_changed_data_replaces_the_file(self, monkeypatch, tmp_path):
        self._setup(monkeypatch, tmp_path)
        ssot = _computed_ssot(termination_reason="fired")
        self._post(ssot)
        path = tmp_path / "exports" / "כתב תביעה.docx"
        path.write_bytes(b"old")
        ssot["input"]["claim_document"] = {"case_number": "123-45"}
        assert self._post(ssot).json()["status"] == "replaced"
        assert path.read_bytes()[:2] == b"PK"

    def test_file_open_in_word_asks_to_close_it(self, monkeypatch, tmp_path):
        from app import winpaths
        self._setup(monkeypatch, tmp_path)
        ssot = _computed_ssot(termination_reason="fired")
        self._post(ssot)
        ssot["input"]["claim_document"] = {"case_number": "123-45"}

        def locked(src, dst):
            raise PermissionError(dst)

        monkeypatch.setattr(winpaths.os, "replace", locked)
        response = self._post(ssot)
        assert response.status_code == 409
        assert "יש לסגור אותו ב-Word" in response.json()["detail"]
        assert not list((tmp_path / "exports").glob("*.tmp"))
        assert not list((tmp_path / "exports").glob("*(2)*"))


class TestShowInFolder:
    """"הצג בתיקייה": only a bare file name inside the exports folder, only on Windows."""

    def test_saved_file_found_and_shown(self, monkeypatch, tmp_path):
        from app import winpaths
        from app.api import exports
        monkeypatch.setattr(exports.sys, "platform", "win32")
        monkeypatch.setattr(winpaths, "exports_dir", lambda: tmp_path)
        shown = []
        monkeypatch.setattr(winpaths, "show_in_explorer", lambda p: shown.append(p) or True)
        (tmp_path / "כתב תביעה.docx").write_bytes(b"PK")
        assert client.get("/export/saved", params={"name": "כתב תביעה.docx"}).json() == {"exists": True}
        assert client.post("/export/show", json={"file_name": "כתב תביעה.docx"}).json() == {"shown": True}
        assert shown == [tmp_path / "כתב תביעה.docx"]

    def test_paths_and_missing_files_refused(self, monkeypatch, tmp_path):
        from app import winpaths
        from app.api import exports
        monkeypatch.setattr(exports.sys, "platform", "win32")
        monkeypatch.setattr(winpaths, "exports_dir", lambda: tmp_path / "exports")
        (tmp_path / "secret.docx").write_bytes(b"PK")
        assert client.get("/export/saved", params={"name": "../secret.docx"}).json() == {"exists": False}
        assert client.post("/export/show", json={"file_name": "../secret.docx"}).status_code == 404
        assert client.post("/export/show", json={"file_name": "x.docx"}).status_code == 404

class TestGender:
    """User 09.12.2026: תובע/תובעת (default male) and נתבעת/נתבע (default female)."""

    def _paras(self, **cd):
        ssot = _computed_ssot(termination_reason="fired")
        ssot["input"]["claim_document"] = cd
        return [p for p in _paragraphs(_export(ssot)) if p.strip()]

    def test_default_is_male_plaintiff_female_defendant(self):
        text = "\n".join(self._paras())
        assert "התובע עבד בשירות הנתבעת" in text
        assert "התובעת" not in text and "הנתבע " not in text
        assert "סך חובותיה של הנתבעת לתובע " in text  # template typo "לתובעת" normalised

    def test_female_plaintiff_male_defendant(self):
        text = "\n".join(self._paras(plaintiff_gender="female", defendant_gender="male"))
        assert "התובעת, ילידת 1980" in text
        assert "התובעת עבדה בשירות הנתבע כ" in text
        assert "אז פיטר הנתבע את התובעת" in text
        assert "סך חובותיו של הנתבע לתובעת" in text
        assert "ולחייבו לשלם לתובעת" in text
        assert "עובד שאינו עובד חודשי זכאי," in text  # generic sentence untouched
        assert "פיצויי הלנה" in text or "הלנת" in text  # the noun stays
        facts = "\n".join(p for p in text.split("\n") if not p.startswith("על פי "))  # rules stay generic
        for word in ("התובע ", "הנתבעת", "שילמה", "עבודתו", "שכרו"):
            assert word not in facts, word
        assert "החל מחודש " in text  # preposition, not a verb

    def test_general_rules_about_employee_untouched(self):
        """A sentence quoting the extension order about "עובד" stays masculine for a female plaintiff."""
        ssot = _computed_ssot(termination_reason="fired", industry="construction")
        ssot["input"]["claim_document"] = {"plaintiff_gender": "female"}
        text = _text(_export(ssot))
        assert "על פי סעיף 41 לצו ההרחבה, עובד זכאי לתשלום עבור 9 ימי חג" in text
        assert "עובד שעבד שעות נוספות זכאי לגמול בשיעור 125% משכרו הרגיל" in text
        assert "זכאית התובעת" in text

    def test_general_clause_about_employee_in_a_plaintiff_sentence_untouched(self):
        """25.12.2026: "ועובד שמקום עבודתה מרוחק ... מגוריה", "ועובד בשכר חודשי, למחצית משכרה"."""
        from app.export.claim_grammar import feminine_text
        assert feminine_text('זכאי התובע להחזר לכל יום עבודתו, ועובד שמקום עבודתו מרוחק ממקום מגוריו – יותר.') == \
            'זכאית התובעת להחזר לכל יום עבודתה, ועובד שמקום עבודתו מרוחק ממקום מגוריו – יותר.'
        assert feminine_text('זכאי התובע למענק (ועובד בשכר חודשי, למחצית משכרו בשנה) לפי שכרו.') == \
            'זכאית התובעת למענק (ועובד בשכר חודשי, למחצית משכרו בשנה) לפי שכרה.'

    def test_a_renovation_worker_who_is_a_woman(self):
        """25.12.2026: the sentence after the rule about "עובד" belongs to it, and in the affidavit she is "עובדת שיפוצים"."""
        from app.export.affidavit_docx import Options, build_affidavit_docx_checked
        ssot = _computed_ssot(termination_reason="fired", industry="construction", is_renovation_worker=True,
                              work_sites=[{"place": "אילת", "distance_km": 100, "travel_minutes": 90}])
        ssot["input"]["claim_document"] = {"plaintiff_gender": "female"}
        claim = _text(_export(ssot))
        with zipfile.ZipFile(io.BytesIO(build_affidavit_docx_checked(ssot, Options())[0])) as z:
            affidavit = _text(z.read("word/document.xml").decode("utf-8"))
        assert "נחשב כחלק ממניין שעות עבודתו." in claim and '"עובדת שיפוצים" כהגדרתה' in claim
        assert '"עובדת שיפוצים" כהגדרתה' in affidavit

    def test_female_plaintiff_industry_seniority_agrees(self):
        """QA 12.12.2026: "החזיק התובעת" and "הייתה התובעת בעל ותק" (construction, prior seniority)."""
        ssot = _computed_ssot(termination_reason="fired", industry="construction",
                              seniority_input={"method": "prior_plus_pattern", "prior_months": 60})
        ssot["input"]["claim_document"] = {"plaintiff_gender": "female"}
        text = _text(_export(ssot))
        assert "החזיקה התובעת בוותק ענפי" in text
        assert "החזיק התובעת" not in text and "התובעת בעל ותק" not in text

    def test_training_fund_section_has_no_employee_share(self):
        """User 11.12.2026: the employee's share is never mentioned (QA 12.12.2026 found it in the
        construction training-fund section)."""
        ssot = _computed_ssot(termination_reason="fired", industry="construction",
                              seniority_input={"method": "prior_plus_pattern", "prior_months": 80})
        text = _text(_export(ssot))
        if "קרן השתלמות:" in text:
            assert "ע\"ח העובד" not in text

    def test_template_has_no_company_definition(self):
        text = "\n".join(self._paras())
        assert "(להלן: \"החברה\"" not in text and "בשירות החברה" not in text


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
            claim_document={"lodging_demand": "employer"}, lodging_input={"periods": periods or [self._period("lp1", "2023-01-01", "2023-06-30", "weekly", 4)]},
        )
        assert float(ssot["rights_results"]["meal_allowance"]["grand_total_value"]) > 0
        ssot["input"]["claim_document"] = {"lodging_demand": "employer", **cd}
        return _np([p for p in _paragraphs(_export(ssot)) if p.strip()]), ssot

    def test_lodging_sentence_and_nights(self):
        paras, ssot = self._paras()
        i = paras.index('אש"ל:')
        assert paras[i + 1] == ("במהלך תקופת עבודתו לן התובע [באתר העבודה / בסמוך לאתר העבודה] "
                                "על פי דרישת הנתבעת ו/או מי מטעמה, 4 לילות בשבוע.")
        assert paras[i + 2] == "[מי דרש מהתובע ללון שם, מתי ובאילו נסיבות]"
        assert paras[i + 3] == 'בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל בסך 142.80 ₪ לכל לילה שבו לן, וסה"כ:'
        nights = float(ssot["rights_results"]["meal_allowance"]["grand_total_nights"])
        assert nights == int(nights)  # whole nights (user 09.12.2026)
        assert paras[i + 4].startswith(f"כ-{int(nights)} לילות * 142.80 ₪ = ")

    def test_gender(self):
        paras, _ = self._paras(plaintiff_gender="female", defendant_gender="male")
        text = "\n".join(paras)
        assert "במהלך תקופת עבודתה לנה התובעת [באתר העבודה / בסמוך לאתר העבודה] על פי דרישת הנתבע ו/או מי מטעמו, 4 לילות" in text
        assert "לכל לילה שבו לנה" in text

    def test_receipts_note_only_from_2025(self):
        """User decision 11.12.2026: construction order 2025 (receipts, written demand within
        6 months) = a yellow note for nights from 2025; none before."""
        paras, _ = self._paras()
        assert not any("משנת 2025" in p for p in paras)
        data = {"start": "2024-07-01", "end": "2025-06-30"}
        ssot = _computed_ssot(
            termination_reason="fired", industry="construction", filing_date="2025-09-01",
            employment_periods=[{"id": "ep1", **data}],
            work_patterns=[{**p, **data} for p in create_valid_input()["work_patterns"]],
            salary_tiers=[{**t, **data} for t in create_valid_input()["salary_tiers"]],
            right_toggles={"meal_allowance": {"enabled": True}},
            claim_document={"lodging_demand": "employer"}, lodging_input={"periods": [self._period("lp1", "2024-07-01", "2025-06-30", "weekly", 4)]},
        )
        text = "\n".join(_paragraphs(_export(ssot)))
        assert "[לבדוק: צו ההרחבה בענף הבנייה משנת 2025 (סעיף 16) מתנה את תשלום האש\"ל, מיום 1.4.2025" in text

    def test_rate_change_one_line_per_rate(self):
        """Treasury rate changed 1.9.2024 (142.80 -> 153.00): one calc line per rate, with its months."""
        data = {"start": "2024-07-01", "end": "2024-12-31"}
        ssot = _computed_ssot(
            termination_reason="fired", industry="construction", filing_date="2025-03-01",
            employment_periods=[{"id": "ep1", **data}],
            work_patterns=[{**p, **data} for p in create_valid_input()["work_patterns"]],
            salary_tiers=[{**t, **data} for t in create_valid_input()["salary_tiers"]],
            right_toggles={"meal_allowance": {"enabled": True}},
            claim_document={"lodging_demand": "employer"}, lodging_input={"periods": [self._period("lp1", "2024-07-01", "2024-12-31", "weekly", 4)]},
        )
        paras = _np([p for p in _paragraphs(_export(ssot)) if p.strip()])
        text = "\n".join(paras)
        assert "לפי שיעורי קצובת הכלכלה בשירות המדינה בכל תקופה" in text
        assert any(p.startswith("07.2024–08.2024: כ-") and "* 142.80 ₪ = " in p for p in paras)
        assert any(p.startswith("09.2024–12.2024: כ-") and "* 153.00 ₪ = " in p for p in paras)

    def test_several_periods_listed_by_date(self):
        paras, _ = self._paras([self._period("lp1", "2023-01-01", "2023-02-28", "weekly", 4),
                                self._period("lp2", "2023-03-01", "2023-06-30", "monthly", 1)])
        i = paras.index('אש"ל:')
        assert paras[i + 1] == "התובע לן [באתר העבודה / בסמוך לאתר העבודה] על פי דרישת הנתבעת ו/או מי מטעמה, כדלהלן:"
        assert paras[i + 2] == "מיום 01.01.2023 ועד יום 28.02.2023 (סה\"כ: 2 חודשים): 4 לילות בשבוע."
        assert paras[i + 3] == "מיום 01.03.2023 ועד יום 30.06.2023 (סה\"כ: 4 חודשים): לילה אחד בחודש."

    def test_one_partial_period_gets_dates(self):
        paras, _ = self._paras([self._period("lp1", "2023-02-01", "2023-04-30", "weekly", 3)])
        i = paras.index('אש"ל:')
        assert paras[i + 1].startswith("מיום 01.02.2023 ועד יום 30.04.2023 (סה\"כ: 3 חודשים) לן התובע [באתר העבודה")
        assert paras[i + 1].endswith(", 3 לילות בשבוע.")


class TestPeriodWording:
    """Period-aware wording approved by the user on 09.12.2026 (approval form v2)."""

    def _paras(self, **kw):
        cd = kw.pop("claim_document", None)
        ssot = _computed_ssot(termination_reason="fired", **kw)
        if cd:
            ssot["input"]["claim_document"] = cd
        return _paragraphs(_export(ssot))

    def test_per_day_hours_grouped(self):
        from app.export.claim_periods import _weekly
        same = {"start_time": "15:00:00", "end_time": "23:00:00"}
        brk = [{"start_time": "19:00:00", "end_time": "19:30:00"}]
        wp = {"pattern_type": "weekly_simple", "work_days": [1, 2, 5, 6],
              "default_shifts": [{"start_time": "08:00:00", "end_time": "17:00:00"}], "default_breaks": [],
              "per_day": {str(d): {"shifts": [same], "breaks": brk} for d in (1, 2, 5, 6)}}
        t = _weekly(wp)
        assert t.body == ("ארבעה ימים בשבוע ושעות העבודה הרגילות של התובע היו מהשעה 15:00 ועד לשעה 23:00 "
                          "כשבאמצע קיבל הפסקת אוכל בת חצי שעה (וסה\"כ 7.5 שעות בכל יום)")
        wp["per_day"]["5"] = wp["per_day"]["6"] = {"shifts": [{**same, "end_time": "22:00:00"}]}
        t = _weekly(wp)
        assert t.body == ("ארבעה ימים בשבוע: בימים ב'-ג' מהשעה 15:00 ועד לשעה 23:00 כשבאמצע קיבל הפסקת אוכל "
                          "בת חצי שעה (וסה\"כ 7.5 שעות בכל יום), ובימים ו'-ש' מהשעה 15:00 ועד לשעה 22:00 "
                          "(וסה\"כ 7 שעות בכל יום), ובסה\"כ 29 שעות נטו בשבוע")
        assert t.hours_short == "ב'-ג' 15:00-23:00, 30 דקות הפסקה; ו'-ש' 15:00-22:00"

    def test_real_gap_names_the_periods(self):
        base = create_valid_input()
        st = base["salary_tiers"][0]
        paras = self._paras(
            employment_periods=[{"id": "e1", "start": "2023-01-01", "end": "2023-02-28"},
                                {"id": "e2", "start": "2023-04-01", "end": "2023-06-30"}],
            salary_tiers=[{**st, "id": "s1", "end": "2023-02-28"}, {**st, "id": "s2", "start": "2023-04-01", "amount": "55"}])
        text = "\n".join(paras)
        # user wording, 10.12.2026; the reason is a placeholder
        assert "החל מחודש ינואר 2023 ועד לחודש יוני 2023, אז פיטרה הנתבעת את התובע." in text
        assert ('עקב [סיבת ההפסקה] הוצא התובע לחל"ת.\nבפועל, עבד התובע בשירות הנתבעת לסירוגין '
                '(בעקבות [סיבת ההפסקה]) וזאת בתקופות שלהלן:') in text
        assert 'מחודש 01.2023 ועד ליום 28.02.2023 (סה"כ: 2 חודשים, להלן: "התקופה הראשונה");' in paras
        assert 'מחודש 04.2023 ועד ליום 30.06.2023 (סה"כ: 3 חודשים, להלן: "התקופה השנייה").' in paras
        assert "שכרו של התובע נקבע על בסיס שעתי ובברוטו והשתנה במהלך תקופת עבודתו, וכדלהלן:" in text
        assert "בתקופה הראשונה – 50.00 ₪ לשעה;" in text and "בתקופה השנייה – 55.00 ₪ לשעה." in text
        assert "כאמור, עמד שכרו" not in text  # the wage is stated once, in the facts (user, 24.12.2026)
        assert "[סיבת ההפסקה]" in text and "[הסבר להפסקה בעבודה]" not in text
        # "מעבר לשכר הנ\"ל..." comes after the salary items and their closing line (user, 15.12.2026)
        lead = paras.index("שכרו של התובע נקבע על בסיס שעתי ובברוטו והשתנה במהלך תקופת עבודתו, וכדלהלן:")
        beyond = next(i for i, p in enumerate(paras) if p.startswith('מעבר לשכר הנ"ל'))
        closing = max(i for i, p in enumerate(paras) if p.startswith("בחודש"))  # the wage, month by month
        assert paras[lead + 1].startswith("בתקופה הראשונה –") and paras[lead + 2].startswith("בתקופה השנייה –")
        assert beyond == closing + 1

    def test_period_wages_bold_and_underlined(self):
        """Each period's wage as entered ("500.00 ₪ נטו") is bold + underlined (user, 15.12.2026)."""
        base = create_valid_input()
        st = {**base["salary_tiers"][0], "type": "daily", "net_or_gross": "net"}
        xml = _export(_computed_ssot(
            termination_reason="fired",
            salary_tiers=[{**st, "id": "s1", "end": "2023-02-28", "amount": "500"},
                          {**st, "id": "s2", "start": "2023-03-01", "amount": "600"}]))
        marked = []
        for run in re.findall(r"<w:r>(.*?)</w:r>", xml, re.S):
            if re.search(r"<w:b\s*/>", run) and re.search(r'<w:u w:val="single"\s*/>', run):
                marked.append("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", run)))
        assert "500.00 ₪ נטו" in marked and "600.00 ₪ נטו" in marked
        assert "⟦" not in xml and "⟧" not in xml

    def test_more_than_two_changes_make_a_table(self):
        base = create_valid_input()
        st, wp = base["salary_tiers"][0], base["work_patterns"][0]
        xml = _export(_computed_ssot(
            termination_reason="fired",
            salary_tiers=[{**st, "id": "s1", "end": "2023-02-28"}, {**st, "id": "s2", "start": "2023-03-01", "end": "2023-04-30", "amount": "55"},
                          {**st, "id": "s3", "start": "2023-05-01", "amount": "60"}],
            work_patterns=[{**wp, "id": "p1", "end": "2023-03-31"}, {**wp, "id": "p2", "start": "2023-04-01", "work_days": wp["work_days"][:4]}]))
        text = _text(xml)
        assert "תנאי עבודתו של התובע השתנו במהלך תקופת עבודתו. התובע יבסס את תביעתו על ערכי ברוטו, ובטבלה שלהלן" in text
        tables = re.findall(r"<w:tbl>.*?</w:tbl>", xml, re.S)
        rows = [[("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", tc))) for tc in re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)]
                for tr in re.findall(r"<w:tr[ >].*?</w:tr>", next(t for t in tables if "היקף משרה" in t), re.S)]
        # gross values only, with the gross hourly wage (user, 12.12.2026)
        assert rows[0] == ["תקופה", "מיום", "עד יום", "חודשים", "שכר", "שכר שעתי", "ימי עבודה", "שעות עבודה", "היקף משרה"]
        assert rows[1] == ["ראשונה", "01.01.2023", "28.02.2023", "2", "50.00 ₪ לשעה", "50.000 ₪", "5", "08:00-17:00, 30 דקות הפסקה", "100%"]
        assert rows[4] == ["רביעית", "01.05.2023", "30.06.2023", "2", "60.00 ₪ לשעה", "60.000 ₪", "4", "08:00-17:00, 30 דקות הפסקה", "81%"]
        assert any(p.startswith("התובע עבד כ-") and p.endswith("ימים בשבוע במהלך כל תקופת עבודתו.")
                   for p in text.split("\n"))
        assert "בהיקף משרה כמפורט בטבלה לעיל." in text
        # no payslips stated on the form (user, 12.12.2026)
        assert "(בניגוד לנרשם בתלוש השכר)" not in text
        assert "בפועל, השתכר" not in text and "ככלל, עבד" not in text

    def test_statistical_pattern_averages(self):
        wp = {"id": "wp1", "start": "2023-01-01", "end": "2023-06-30", "pattern_type": "statistical",
              "work_days": [], "default_shifts": [], "default_breaks": []}
        ps = [{"id": "wp1", "type": "statistical", "start": "2023-01-01", "end": "2023-06-30", "level_c_data": {
            "day_types": [{"type_id": "regular", "count": 5, "count_period": "weekly", "hours": 9.5, "break_minutes": 30},
                          {"type_id": "eve_of_rest", "count": 1, "count_period": "weekly", "hours": 6, "break_minutes": 0}],
            "night_placement": "average"}}]
        text = "\n".join(self._paras(work_patterns=[wp], pattern_sources=ps))
        assert ("ככלל, עבד התובע כ-5 ימים בשבוע, כ-9 שעות ביום, וכן יום שישי אחד בשבוע, כ-6 שעות "
                "(סה\"כ כ-51 שעות בשבוע).") in text
        assert "התובע עבד כ-6 ימים בשבוע במהלך כל תקופת עבודתו." in text

    def test_cyclic_pattern(self):
        wk = {"id": "wp1", "start": "2023-01-01", "end": "2023-06-30", "default_breaks": [], "per_day": None,
              "default_shifts": [{"start_time": "07:00:00", "end_time": "16:00:00"}]}
        wp = {**wk, "pattern_type": "cyclic", "work_days": [0, 1, 2, 3, 4]}
        ps = [{"id": "wp1", "type": "cyclic", "start": "2023-01-01", "end": "2023-06-30", "level_b_data": {
            "cycle_length": 2, "cycle": [dict(wk, work_days=[0, 1, 2, 3, 4]), dict(wk, work_days=[0, 1, 2, 3, 4, 5])]}}]
        text = "\n".join(self._paras(work_patterns=[wp], pattern_sources=ps))
        assert ("ככלל, עבד התובע במחזור של שבועיים וכדלהלן:\n"
                "בשבוע הראשון - עבד חמישה ימים, בימים א'-ה', מהשעה 07:00 ועד לשעה 16:00 (וסה\"כ 9 שעות בכל יום);\n"
                "בשבוע השני - עבד שישה ימים, בימים א'-ו', מהשעה 07:00 ועד לשעה 16:00 (וסה\"כ 9 שעות בכל יום).\n"
                "על בסיס היקף עבודתו זה") in text
        assert "התובע עבד כ-5.5 ימים בשבוע" in text

    def test_cleaning_pension_additions(self):
        """Cleaning order §9(b) (user decision 11.12.2026): recreation 7.5%, OT/rest 7.5%, travel 5%."""
        ssot = _computed_ssot(termination_reason="fired", industry="cleaning")
        paras = _paragraphs(_export(ssot))
        text = "\n".join(paras)
        assert "בהתאם לסעיף 9 לצו ההרחבה זכאי התובע להפרשות לתגמולים גם בגין:" in text
        assert re.search(r"דמי הבראה: 7\.5% \* [\d,.]+ ₪ = ", text)
        assert re.search(r"קצובת נסיעה: 5% \* [\d,.]+ ₪ = ", text)
        assert "וכן 7.5% מהתשלום בעד שעות נוספות ועבודה במנוחה ו-5% מדמי הנסיעות" in text

    def test_cleaning_seniority_bonus_section(self):
        """Cleaning order §7 (user decision 11.12.2026): hours × 0.35 from the 2nd year."""
        data = {"start": "2022-01-01", "end": "2023-12-31"}
        ssot = _computed_ssot(
            termination_reason="fired", industry="cleaning", filing_date="2024-06-01",
            employment_periods=[{"id": "ep1", **data}],
            work_patterns=[{**p, **data} for p in create_valid_input()["work_patterns"]],
            salary_tiers=[{**t, **data} for t in create_valid_input()["salary_tiers"]],
        )
        assert float(ssot["rights_results"]["seniority_bonus"]["grand_total"]) > 0
        paras = _np([p for p in _paragraphs(_export(ssot)) if p.strip()])
        i = paras.index("תוספת ותק:")
        assert paras[i + 1].startswith("בהתאם לסעיף 7 לצו ההרחבה זכאי התובע לתוספת ותק בסך 0.35 ₪ לכל שעת עבודה "
                                       "החל מהשנה השנייה לעבודתו. ")  # only the tiers he reached
        assert re.match(r"כ-[\d,.]+ שעות \* 0\.35 ₪ = [\d,.]+ ₪", paras[i + 2])

    def test_overtime_averages_say_so(self):
        text = "\n".join(_paragraphs(_export(_computed_ssot(termination_reason="fired")), avgs=True))
        # the monthly average moved to the work-hours paragraph (user, 21.12.2026)
        assert not re.search(r"\(כ-[\d.]+ שעות נוספות בחודש\)", text)
        # an item of its own, which cites the hours paragraph (user, 24.12.2026)
        n = re.search(r"^כמפורט בסעיפים (\d+) ו-(\d+) לעיל, ביצע התובע (כ-[\d.]+) שעות נוספות בחודש\.$", text, re.M)
        assert f"מדי חודש ({n[3]} שעות נוספות) עבורן" in text  # the same number in the paragraph it cites
        assert int(n[2]) == int(n[1]) + 2 and "בממוצע" not in text  # the job scope is between them
        assert int(n[1]) > 0 and "כששכרו השעתי עומד על" not in text

    def test_pension_rate_by_date(self):
        base = create_valid_input()
        st, wp = base["salary_tiers"][0], base["work_patterns"][0]
        rng = {"start": "2018-01-01", "end": "2018-12-31"}
        text = "\n".join(self._paras(employment_periods=[{"id": "ep1", **rng}], salary_tiers=[{**st, **rng}],
                                     work_patterns=[{**wp, **rng}], filing_date="2019-06-01", industry="construction"))
        assert "בשיעור של 6.5% כחלק המעסיק, ומיום 01.07.2018 – 7.1%." in text
        assert re.search(r"עד יום 30\.06\.2018: [\d,.]+ ₪ \* 6\.5% = ", text)
        assert re.search(r"מיום 01\.07\.2018: [\d,.]+ ₪ \* 7\.1% = ", text)

    def test_general_vacation_by_law(self):
        text = "\n".join(self._paras(industry="general"))
        assert "בהתאם לחוק ובהתאם לתקופת ולהיקף עבודת התובע זכאי הוא ל-" in text
        assert "ולותקו הענפי" not in text

    def test_cleaning_training_fund_source(self):
        from app.export.claim_wording_causes import TRAINING_FUND_SOURCE
        base = create_valid_input()
        st, wp = base["salary_tiers"][0], base["work_patterns"][0]
        rng = {"start": "2021-01-01", "end": "2023-06-30"}
        text = "\n".join(self._paras(industry="cleaning", employment_periods=[{"id": "ep1", **rng}],
                                     salary_tiers=[{**st, **rng}], work_patterns=[{**wp, **rng}]))
        assert str(TRAINING_FUND_SOURCE["cleaning"]) in text
        assert "[מקור הזכאות לקרן השתלמות]" not in text

    def test_gender_in_new_sentences(self):
        base = create_valid_input()
        wp = base["work_patterns"][0]
        text = "\n".join(self._paras(
            work_patterns=[{**wp, "id": "p1", "end": "2023-03-31"}, {**wp, "id": "p2", "start": "2023-04-01", "work_days": wp["work_days"][:4]}],
            claim_document={"plaintiff_gender": "female"}))
        assert "שעות עבודתה של התובעת השתנו במהלך תקופת עבודתה" in text
        assert "התובעת עבדה כ-4.5 ימים בשבוע" in text
        assert "כאמור, עמד שכרה של התובעת" in text or "שכרה" in text


class TestDroppedSectionsKeepTheRest:
    """Regression (QA 10.12.2026): with pension not claimed and no training fund, dropping a later
    manual section found its end at the summary line "קרן השתלמות: [...]" and deleted every
    section after overtime, leaving placeholders in the summary list."""

    def test_no_pension_keeps_later_sections_and_summary(self):
        ssot = _computed_ssot(termination_reason="fired", right_toggles={"pension": {"enabled": False}})
        paras = _paragraphs(_export(ssot))
        text = "\n".join(paras)
        claimed = [r for r in ssot["claim_summary"]["per_right"] if r["show"] and r["after_deductions"] > 0]
        assert claimed
        for r in claimed:
            assert f"{money(r['after_deductions'])} ₪" in text
        assert not [p for p in paras if re.search(r"\[[^\]]+\] ₪;$", p)]
        assert "דמי חגים:" in paras


GROSS_REF = ("לפיכך (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודת התובע) עמד שכרו של התובע ברוטו, "
             "שעליו מבוססת התביעה, בכל שנת מס, כמפורט בנספח א', וכדלהלן:")
# the lead joined to the net agreement paragraph above it, one reference to the appendix (user, 23.12.2026)
GROSS_MERGED = ("המצורף. לפיכך (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודת התובע) עמד שכרו של התובע "
                "ברוטו, שעליו מבוססת התביעה, בכל שנת מס כמפורט בתחשיב התובע.\nמצ\"ב תחשיב רלוונטי מסומן א'.")
# one line per tax year, gross values only (user, 22.12.2026)
GROSS_LINE = re.compile(r"(?:התקופה \S+|בחודשי?ם? [\d.–]+)(?: \(בחודשי?ם? [\d.–]+\))?: [\d,]+\.\d\d ₪ ברוטו לחודש לאחר גילום(?:, ונוכח שכר המינימום:)? ")


def _no_gross_steps(text: str) -> None:
    """A net wage grossed up by brackets, one wage or several (user, 22.12.2026, חמאיל): the net
    once, in the fact line; the gross-up itself only in the appendix, so no net/gross
    breakdown and no calculation in brackets; one line of gross values per tax year."""
    start = text.index("תנאי עבודה")  # the facts on the wage and the hours, not the causes
    text = text[start:min(k for k in (text.find(m, start) for m in ("[פירוט עובדתי נוסף]", "העילות")) if k > 0)]
    assert "שכר נטו:" not in text and "שכר ברוטו:" not in text and "בדיקה:" not in text
    assert "₪ נטו)" not in text and "(182 שעות *" not in text
    # no gross line either: the claim sends to the appendix (user, 23.12.2026: "השמט")
    assert not any(GROSS_LINE.match(p) for p in text.split("\n"))
    refs = text.count("מסומן א'") + text.count("בנספח א'")
    assert refs == 1, f"{refs} references to the gross-up appendix in the facts"


class TestDailySalaryWording:
    """Daily wage above the minimum: net → hourly → +12% gross (user wording, 10.12.2026).
    The values are the case's own; the hours are the salary conversion's divisor."""

    def _paras(self, amount="500", net_or_gross="net", end="14:45:00", breaks=None, **cd):
        base = create_valid_input()
        wp = {**base["work_patterns"][0], "default_shifts": [{"start_time": "07:00:00", "end_time": end}],
              "default_breaks": breaks or []}
        st = {**base["salary_tiers"][0], "amount": amount, "type": "daily", "net_or_gross": net_or_gross}
        ssot = _computed_ssot(termination_reason="fired", work_patterns=[wp], salary_tiers=[st])
        if cd:
            ssot["input"]["claim_document"] = cd
        return _paragraphs(_export(ssot))

    def test_net_daily_wage(self):
        text = "\n".join(self._paras())
        # user 12.12.2026: every value in ONE sentence
        assert "בפועל, השתכר התובע שכר יומי נטו של 500.00 ₪ ליום עבודה בן 7.75 שעות עבודה." in text
        # the net is grossed up per tax year (user, 13.12.2026), not by adding 12%
        # user's wording, 15.12.2026; the letter is the Excel gross-up sheet's
        assert _has(text, "בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכר התובע, לרבות מס הכנסה, דמי ביטוח לאומי ודמי ביטוח בריאות, משכך יבסס התובע את תביעתו על ערכי ברוטו וימיר את שכר הנטו שקיבל לשכר ברוטו בדרך של גילום, "
                    "והכל כמחויב בדין וכמפורט בתחשיב התובע " + GROSS_MERGED)
        # the net once, the gross-up only in the appendix (user, 22.12.2026)
        _no_gross_steps(text)
        assert text.count("500.00 ₪") == 1
        # the chapter "גילום שכר הנטו לשכר ברוטו" was removed (user, 15.12.2026)
        assert "גילום שכר הנטו לשכר ברוטו:" not in text and "12%" not in text

    def test_hours_after_break(self):
        text = "\n".join(self._paras(amount="400", end="15:30:00",
                                     breaks=[{"start_time": "12:00:00", "end_time": "12:30:00"}]))
        assert "ליום עבודה בן 8 שעות עבודה." in text
        assert GROSS_MERGED in text
        _no_gross_steps(text)

    def test_gross_daily_wage_one_paragraph(self):
        text = "\n".join(self._paras(net_or_gross="gross"))
        assert "בפועל, השתכר התובע שכר יומי של 500.00 ₪ ליום עבודה בן 7.75 שעות עבודה." in text
        assert ("לפיכך, עמד שכרו של התובע ברוטו, שעליו מבוססת התביעה, כדלהלן: שכר יומי: 500.00 ₪ ליום; שכר שעתי: 500.00 ₪ ÷ 7.75 שעות = 64.516 ₪; "
                "שכר יסוד חודשי: 182 שעות * 64.516 ₪ = 11,741.94 ₪.") in text
        assert "יבסס" not in text

    def test_below_minimum_keeps_general_sentence(self):
        text = "\n".join(self._paras(amount="100"))
        assert "בפועל, השתכר התובע שכר יומי נטו של 100.00 ₪ ליום עבודה" in text
        assert "יבסס" not in text

    def test_female_plaintiff(self):
        text = "\n".join(self._paras(plaintiff_gender="female"))
        assert "משכך תבסס התובעת את תביעתה על ערכי ברוטו ותמיר את שכר הנטו שקיבלה" in text
        assert ("המצורף. לפיכך (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודת התובעת) עמד שכרה של התובעת "
                "ברוטו, שעליו מבוססת התביעה, בכל שנת מס כמפורט בתחשיב התובעת.\nמצ\"ב תחשיב רלוונטי מסומן א'.") in text

    def test_no_minimum_wage_section_above_minimum(self):
        above = "\n".join(self._paras())
        assert "שכר המינימום השתנה" not in above and "שכר מינימום:" not in above
        assert "תנאי עבודה:" in above
        below = "\n".join(self._paras(amount="100"))
        assert "שכר המינימום השתנה במהלך תקופת עבודת התובע, וכדלהלן:" in below

    def test_values_bold_and_underlined(self):
        """Net hourly and gross hourly, daily, monthly: bold + underlined (user, 10.12.2026)."""
        base = create_valid_input()
        wp = {**base["work_patterns"][0], "default_shifts": [{"start_time": "07:00:00", "end_time": "14:45:00"}],
              "default_breaks": []}
        st = {**base["salary_tiers"][0], "amount": "500", "type": "daily", "net_or_gross": "net"}
        xml = _export(_computed_ssot(termination_reason="fired", work_patterns=[wp], salary_tiers=[st]))
        marked = []
        for run in re.findall(r"<w:r>(.*?)</w:r>", xml, re.S):
            if re.search(r"<w:b\s*/>", run) and re.search(r'<w:u w:val="single"\s*/>', run):
                marked.append("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", run)))
        # user 12.12.2026 (Yasser): only the gross values are emphasised; since 22.12.2026 the
        # gross-up of a net wage is only in the appendix, so the net wage is never emphasised
        assert "500.00 ₪" not in marked
        assert "⟦" not in xml and "⟧" not in xml

    def test_short_friday_regular_day(self):
        base = create_valid_input()
        wp = {**base["work_patterns"][0], "work_days": [0, 1, 2, 3, 4, 5],
              "default_shifts": [{"start_time": "07:00:00", "end_time": "14:45:00"}], "default_breaks": [],
              "per_day": {"5": {"shifts": [{"start_time": "07:00:00", "end_time": "12:00:00"}]}}}
        st = {**base["salary_tiers"][0], "amount": "500", "type": "daily", "net_or_gross": "net"}
        text = _text(_export(_computed_ssot(termination_reason="fired", work_patterns=[wp], salary_tiers=[st])))
        # not global: the same detailed wording without "גלובלי" (user, 10.12.2026)
        assert "בפועל, השתכר התובע שכר יומי נטו של 500.00 ₪ ליום עבודה." in text
        assert "ביום ו' - מהשעה 07:00 ועד לשעה 12:00 (וסה\"כ 5 שעות)." in text
        assert "(קרי, עבודה בהיקף של 7.75 שעות ביום), והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף." in text
        assert GROSS_MERGED in text
        _no_gross_steps(text)

    def test_global_varying_hours_lists_day_kinds(self):
        """Global net daily wage, short Friday: the pattern is listed by kind of day (10.12.2026)."""
        base = create_valid_input()
        wp = {**base["work_patterns"][0], "work_days": [0, 1, 2, 3, 4, 5],
              "default_shifts": [{"start_time": "08:30:00", "end_time": "17:00:00"}],
              "default_breaks": [{"start_time": "12:00:00", "end_time": "12:45:00"}],
              "per_day": {"5": {"shifts": [{"start_time": "08:30:00", "end_time": "14:00:00"}],
                                "breaks": [{"start_time": "11:00:00", "end_time": "11:45:00"}]}}}
        st = {**base["salary_tiers"][0], "amount": "500", "type": "daily", "net_or_gross": "net", "is_global": True}
        xml = _export(_computed_ssot(termination_reason="fired", work_patterns=[wp], salary_tiers=[st]))
        paras = _np([p for p in _paragraphs(xml) if p.strip()])
        k = paras.index("בפועל, השתכר התובע שכר יומי גלובלי נטו של 500.00 ₪ ליום עבודה.")
        assert paras[k + 1:k + 7] == [
            # the user's layout, 16.12.2026 (עאטף סלימאן): lead-in, a lettered item per kind of day, the total last
            "ככלל, עבד התובע שישה ימים בשבוע וכדלהלן:",
            "בימים א'-ה' - מהשעה 08:30 ועד לשעה 17:00 כשבאמצע קיבל הפסקת אוכל בת 45 דקות (וסה\"כ 7.75 שעות בכל יום);",
            "ביום ו' - מהשעה 08:30 ועד לשעה 14:00 כשבאמצע קיבל הפסקת אוכל בת 45 דקות (וסה\"כ 4.75 שעות).",
            # user's corrections, 12.12.2026: "רבות" only above 5 overtime hours a week (here 1.5)
            "כך למעשה ביצע התובע כעניין שבשגרה (למעט חריגים) שעות נוספות מדי חודש עבורן לא קיבל כל תשלום (לא את שכר הבסיס ולא את התוספת בגין העבודה בשעות הנוספות).",
            "בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכר התובע, לרבות מס הכנסה, דמי ביטוח לאומי ודמי ביטוח בריאות, משכך לצרכי התביעה יבסס התובע את תביעתו על ערכי ברוטו וימיר את שכר הנטו "
            "שקיבל לשכר ברוטו בדרך של גילום, וכן על בסיס דפוס העבודה העיקרי בו עבד (קרי, עבודה "
            "בהיקף של 7.75 שעות ביום), והכל כמחויב בדין וכמפורט בתחשיב התובע " + GROSS_MERGED.split("\n")[0],
            GROSS_MERGED.split("\n")[1],
        ]
        # one sentence that sends to the appendix, in place of the gross-up step by step (user, 22.12.2026)
        assert not GROSS_LINE.match(paras[k + 6])
        _no_gross_steps("\n".join(paras))
        assert re.search(r'<w:ilvl w:val="1"\s*/>', xml)

    def test_cycle_lead_by_frequency(self):
        from app.export.claim_periods import _cycle_lead
        assert _cycle_lead([5, 6], 2) == ("ככלל, עבד התובע עפ\"י דפוס קבוע במסגרתו עבד כפעמיים בחודש שבוע של "
                                          "שישה ימי עבודה, ובשאר השבועות חמישה ימי עבודה בשבוע, וכדלהלן:")
        assert "כפעם בחודש שבוע של שישה ימי עבודה" in _cycle_lead([5, 5, 5, 6], 4)
        assert "במחזור של שלושה שבועות: בשבוע הראשון" in _cycle_lead([4, 5, 6], 3)


class TestSalaryWordingAllTypes:
    """Detailed salary paragraphs for every salary type (user answers, 10.12.2026)."""

    FRIDAY = {"5": {"shifts": [{"start_time": "08:00:00", "end_time": "13:00:00"}]}}

    def _paras(self, tier, days=(0, 1, 2, 3, 4), per_day=None):
        base = create_valid_input()
        wp = {**base["work_patterns"][0], "work_days": list(days),
              "default_shifts": [{"start_time": "08:00:00", "end_time": "16:30:00"}],
              "default_breaks": [{"start_time": "12:00:00", "end_time": "12:30:00"}],
              **({"per_day": per_day} if per_day else {})}
        st = {**base["salary_tiers"][0], **tier}
        return [p for p in _paragraphs(_export(_computed_ssot(
            termination_reason="fired", work_patterns=[wp], salary_tiers=[st]))) if p.strip()]

    def test_hourly_net(self):
        text = "\n".join(self._paras(dict(amount="40", type="hourly", net_or_gross="net")))
        assert "בפועל, השתכר התובע, בשירות הנתבעת, שכר שעתי נטו של 40.00 ₪ לשעה." in text
        assert GROSS_MERGED in text
        _no_gross_steps(text)
        assert text.count("40.00 ₪") == 1  # the net once, in the fact line (user, 22.12.2026)

    def test_hourly_net_fictitious_payslips_grosses_up_employee_pension(self):
        """User, 20.12.2026: only with fictitious payslips does the gross-up include the employee
        pension share, and only then does the claim say the employer took it on."""
        base = create_valid_input()
        wp = {**base["work_patterns"][0], "default_shifts": [{"start_time": "08:00:00", "end_time": "16:30:00"}],
              "default_breaks": [{"start_time": "12:00:00", "end_time": "12:30:00"}]}
        st = {**base["salary_tiers"][0], "amount": "40", "type": "hourly", "net_or_gross": "net"}
        text = "\n".join(p for p in _paragraphs(_export(_computed_ssot(
            termination_reason="fired", work_patterns=[wp], salary_tiers=[st],
            claim_document={"payslips": "fictitious"}))) if p.strip())
        assert ("לרבות מס הכנסה, דמי ביטוח לאומי, דמי ביטוח בריאות וחלק העובד בהפרשות לפנסיה, משכך" in text)
        assert "גילתה דעתה" not in text and "מגולם גם רכיב" not in text  # no reason (user, 24.12.2026)
        assert GROSS_MERGED in text
        _no_gross_steps(text)

    # 45 hours a week = 3 overtime hours: not "רבות" (user, 12.12.2026: only above 5 a week)
    OT_SENTENCE = "כך למעשה ביצע התובע כעניין שבשגרה (למעט חריגים) שעות נוספות מדי חודש עבורן לא קיבל תוספת שכר כדין וכדלהלן:"

    def test_no_overtime_no_overtime_sentence(self):
        """5 days × 8 hours: no overtime, so no overtime sentence (user, 10.12.2026)."""
        paras = self._paras(dict(amount="40", type="hourly", net_or_gross="net"))
        k = paras.index("ככלל, עבד התובע חמישה ימים בשבוע וכדלהלן:")
        assert paras[k + 1:k + 3] == ["בימים א'-ה' - מהשעה 08:00 ועד לשעה 16:30 כשבאמצע קיבל הפסקת אוכל בת חצי שעה "
                                      "(וסה\"כ 8 שעות בכל יום).", "כך למעשה ביצע התובע 40 שעות נטו בשבוע."]
        assert not any("שעות נוספות במהלך חודשי עבודתו" in p for p in paras)

    def test_overtime_sentence_after_day_kinds(self):
        """6 days, 45 hours a week: overtime, so the sentence follows the list of day kinds."""
        paras = self._paras(dict(amount="45", type="hourly", net_or_gross="gross"),
                            days=(0, 1, 2, 3, 4, 5), per_day=self.FRIDAY)
        k = paras.index(self.OT_SENTENCE)
        # the job scope is before it (user, 24.12.2026)
        assert paras[k - 2].startswith("ביום ו' - ") and paras[k - 1].startswith("על בסיס היקף עבודתו זה")
        assert paras[k + 1].startswith("שעות עבודתו המזכות בשכר בשיעור 125%: כ-")
        assert paras[k + 3].startswith("לצרכי התביעה")

    def test_monthly_absence_deduction(self):
        """User decision 10.12.2026: a monthly wage cut by monthly ÷ N for every absence."""
        paras = self._paras(dict(amount="10000", type="monthly", net_or_gross="gross",
                                 absence_deduction=True, absence_divisor_days=24), days=(0, 1, 2, 3, 4, 5))
        assert ("שכרו של התובע נקבע על בסיס גלובלי חודשי של 10,000.00 ₪ לחודש עבודה מלא בשבוע עבודה בן "
                "שישה ימים, כאשר בגין כל יום היעדרות הפחיתה הנתבעת משכרו 1/24 מהשכר החודשי "
                "(קרי, 416.67 ₪ ליום).") in paras

    def test_monthly_never_says_global(self):
        paras = self._paras(dict(amount="10000", type="monthly", net_or_gross="gross", is_global=True))
        assert not any("חודשי גלובלי" in p or "גלובלי חודשי" in p for p in paras)

    def test_hourly_varying_explains_average(self):
        text = "\n".join(self._paras(dict(amount="45", type="hourly", net_or_gross="gross"),
                                     days=(0, 1, 2, 3, 4, 5), per_day=self.FRIDAY))
        # a day = the hourly wage × a legal full day, whatever the day lengths (user 20.12.2026)
        assert ("לצרכי התביעה יבסס התובע את תביעתו על בסיס יום עבודה מלא בן 8 שעות (בשבוע עבודה בן 6 ימים).") in text
        assert "שכר יומי: 8 שעות * 45.00 ₪ = 360.00 ₪" in text

    def test_monthly_part_time_says_no_global(self):
        text = "\n".join(self._paras(dict(amount="6000", type="monthly", net_or_gross="gross", is_global=True),
                                     days=(0, 1, 2, 3)))
        assert "בפועל, השתכר התובע שכר חודשי של 6,000.00 ₪ בהיקף משרה של 76.2%." in text
        assert "שכר שעתי: 6,000.00 ₪ ÷ 138.6667 שעות = 43.269 ₪" in text
        assert "שכר יסוד חודשי למשרה מלאה: 182 שעות * 43.269 ₪ = " in text
        assert "גלובלי" not in text

    def test_per_shift_gross(self):
        text = "\n".join(self._paras(dict(amount="400", type="per_shift", net_or_gross="gross")))
        assert "בפועל, השתכר התובע שכר של 400.00 ₪ למשמרת בת 8 שעות עבודה." in text
        assert "שכר למשמרת: 400.00 ₪ למשמרת; שכר שעתי: 400.00 ₪ ÷ 8 שעות = 50.00 ₪" in text
        assert "12%" not in text.split("המסגרת הנורמטיבית")[-1].split("העילות")[0]

    def test_part_time_divides_by_longest_day(self):
        # no day reaches a full day (8.4 in a 4-day week): the longest day, 8 h (user 20.12.2026)
        per_day = {"2": {"shifts": [{"start_time": "08:00:00", "end_time": "13:00:00"}]},
                   "3": {"shifts": [{"start_time": "08:00:00", "end_time": "14:00:00"}]}}
        text = "\n".join(self._paras(dict(amount="500", type="daily", net_or_gross="net"), days=(0, 1, 2, 3),
                                     per_day=per_day))
        assert "(קרי, עבודה בהיקף של 8 שעות ביום), והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף." in text
        assert GROSS_MERGED in text
        _no_gross_steps(text)

    def test_minimum_wage_table_only_in_claim_period(self):
        base = create_valid_input()
        ep = [{"id": "ep1", "start": "2014-01-01", "end": "2023-06-30"}]
        wp = [{**base["work_patterns"][0], "start": "2014-01-01", "end": "2023-06-30"}]
        st = base["salary_tiers"][0]
        low_early = [{**st, "id": "s1", "start": "2014-01-01", "end": "2015-12-31", "amount": "15"},
                     {**st, "id": "s2", "start": "2016-01-01", "end": "2023-06-30", "amount": "50"}]
        text = _text(_export(_computed_ssot(termination_reason="fired", employment_periods=ep, work_patterns=wp,
                                            salary_tiers=low_early, filing_date="2024-01-15")))
        assert "שכר המינימום השתנה" not in text  # below the minimum only in time-barred months
        low_late = [{**st, "id": "s1", "start": "2014-01-01", "end": "2022-12-31", "amount": "15"},
                    {**st, "id": "s2", "start": "2023-01-01", "end": "2023-06-30", "amount": "50"}]
        xml = _export(_computed_ssot(termination_reason="fired", employment_periods=ep, work_patterns=wp,
                                     salary_tiers=low_late, filing_date="2024-01-15"))
        assert "שכר המינימום השתנה" in _text(xml)
        cells = [p.strip() for p in _paragraphs(xml) if re.fullmatch(r"\d\d\.\d{4}(-\d\d\.\d{4})?", p.strip())]
        first = min(int(c[3:7]) * 100 + int(c[:2]) for c in cells)
        win = next(w for w in _computed_ssot(termination_reason="fired", employment_periods=ep, work_patterns=wp,
                                             salary_tiers=low_late, filing_date="2024-01-15")
                   ["limitation_results"]["windows"] if w["type_id"] == "general")
        start = win["effective_window_start"]
        assert first == int(start[:4]) * 100 + int(start[5:7])
        last = max(int(c[-4:]) * 100 + int(c[-7:-5]) for c in cells)
        assert last <= 202212  # from 01.2023 the salary was above the minimum: no rows


class TestClaimPeriodOnly:
    """User, 10.12.2026: the claim lists only what is not time-barred: no "בניכוי החלק
    שהתיישן" line, the per-year lines are the claim period's part and add up to the total."""

    def _paras(self):
        base = create_valid_input()
        ep = [{"id": "ep1", "start": "2015-03-01", "end": "2023-06-30"}]
        wp = {**base["work_patterns"][0], "start": "2015-03-01", "end": "2023-06-30",
              "default_shifts": [{"start_time": "07:00:00", "end_time": "18:00:00"}]}
        st = {**base["salary_tiers"][0], "start": "2015-03-01", "end": "2023-06-30", "amount": "30", "type": "hourly"}
        ssot = _computed_ssot(termination_reason="fired", employment_periods=ep, work_patterns=[wp],
                              salary_tiers=[st], filing_date="2024-01-01", industry="construction")
        return [p for p in _paragraphs(_export(ssot)) if p.strip()], ssot

    @staticmethod
    def _amount(line: str) -> float:
        return float(re.findall(r"([\d,]+\.\d\d) ₪", line)[-1].replace(",", ""))

    def test_no_time_barred_lines_and_years_add_up(self):
        paras, ssot = self._paras()
        assert not any("שהתיישן" in p for p in paras)
        per = {r["right_id"]: r for r in ssot["claim_summary"]["per_right"]}
        total = self._amount(next(p for p in paras if "המחויבת בחוק שעות עבודה ומנוחה" in p))
        assert abs(total - float(per["overtime"]["after_limitation"])) < 0.01

    def test_travel_and_recreation_claim_period(self):
        paras, ssot = self._paras()
        per = {r["right_id"]: r for r in ssot["claim_summary"]["per_right"]}
        k = paras.index("דמי נסיעות:")
        line = next(p for p in paras[k:] if " ימים * " in p)
        assert abs(self._amount(line) - float(per["travel"]["after_limitation"])) < 0.01
        # the claim period starts on 06.10.2016: the year whose summer was in 2016 is time-barred, the
        # next one is whole (user, 25.12.2026)
        years = [p for p in paras if p.startswith("שנת עבודה ")]
        assert years[0].startswith("שנת עבודה 3 (01.03.2017-28.02.2018)")


def test_boundary_month_travel_days_are_whole():
    """User decision 25.12.2026: the month the claim period starts in is claimed whole (it was cut to
    whole days since 10.12.2026)."""
    paras, ssot = TestClaimPeriodOnly()._paras()
    assert not ssot["limitation_results"]["per_right"]["travel"].get("partial_months")
    line = next(p for p in paras if " ימים * " in p and "₪" in p and "22.60" in p)
    assert re.match(r"^[\d,]+ ימים", line)


def test_every_cause_bottom_line_adds_interest():
    """Each cause of action's last amount line ends with "בתוספת ריבית והצמדה כדין" (user, 10.12.2026)."""
    from app.export.claim_docx import HEADINGS
    ssot = _computed_ssot(termination_reason="fired")
    ssot["input"]["claim_document"] = {"manual_items": {"prior_notice": 5000, "unpaid_wages": 1000}}
    ps = [p for p in _paragraphs(_export(ssot)) if p.strip()]
    end = next(i for i, p in enumerate(ps) if p.startswith("סך חובותיה"))
    extra = ("דמי נסיעות:", "השלמה לשכר מינימום:", 'אש"ל:')
    last, cur = {}, None
    for p in ps[:end]:
        if any(p.startswith(h) for h in HEADINGS.values()) or p.strip() in extra:
            cur = p
        elif cur and "₪" in p:
            last[cur] = p
    assert len(last) >= 4
    for head, line in last.items():
        assert "ריבית" in line, (head, line)
    assert "₪. בתוספת" not in "\n".join(ps)


def test_months_or_days():
    from datetime import date
    from app.export.claim_periods import months_or_days
    # the months worked, as the employment's length (user, 21.12.2026): whole months plain, else "כ-"
    assert months_or_days(date(2023, 1, 1), date(2023, 9, 30)) == "9 חודשים"
    assert months_or_days(date(2023, 1, 1), date(2023, 10, 7)) == "כ-9.2 חודשים"
    assert months_or_days(date(2024, 5, 1), date(2025, 7, 11)) == "כ-14.4 חודשים"
    assert months_or_days(date(2022, 1, 12), date(2022, 5, 31)) == "כ-4.6 חודשים"  # צופאן
    assert months_or_days(date(2024, 5, 15), date(2024, 6, 14)) == "חודש אחד"
    assert months_or_days(date(2024, 5, 15), date(2024, 5, 20)) == "6 ימים"


def _long_ssot(term: str, industry: str, two_salaries: bool = False) -> dict:
    base = create_valid_input()
    ep = [{"id": "ep1", "start": "2015-03-01", "end": "2023-06-30"}]
    wp = {**base["work_patterns"][0], "start": "2015-03-01", "end": "2023-06-30"}
    st = {**base["salary_tiers"][0], "start": "2015-03-01", "end": "2023-06-30"}
    tiers = [st]
    if two_salaries:
        tiers = [{**st, "end": "2021-12-31", "amount": "5135", "type": "monthly"},
                 {**st, "id": "s2", "start": "2022-01-01", "amount": "5300", "type": "monthly"}]
    return _computed_ssot(termination_reason=term, industry=industry, employment_periods=ep, work_patterns=[wp],
                          salary_tiers=tiers, filing_date="2024-01-01")


class TestSeveranceGeneral:
    """General industry, fired / resigned as fired (user wording, 10.12.2026)."""

    def _section(self, term):
        ps = _np([p for p in _paragraphs(_export(_long_ssot(term, "general", two_salaries=True))) if p.strip()])
        return ps[ps.index("פיצויי פיטורים:"):ps.index("חלף הפרשות לפנסיה:")]

    def test_full_severance_and_alternative(self):
        sec = self._section("resigned_as_fired")
        assert re.fullmatch(r"כמפורט בסעיף \d+ לעיל, התפטר התובע בדין מפוטר בנסיבות המזכות אותו על פי דין בפיצויי פיטורים מלאים\.", sec[1]), sec[1]
        # the determining wage, how it was set, and wage * years * job scope (user, 17.12.2026)
        assert sec[2].startswith("שכרו החודשי האחרון של התובע עמד על 5,571.75 ₪ ברוטו ומשכך, זכאי הוא")
        assert re.search(r"לקבלת פיצויים בשיעור [\d,.]+ ₪ כדלהלן:$", sec[2])
        # how the determining wage was reached, in the line itself (user, 17.12.2026)
        # the last wage, not an average of the last months (user, 25.12.2026)
        assert re.fullmatch(r"5,571\.75 ₪ \(שכר חודשי ברוטו\) \* 8\.333 שנים "
                            r"\* 100% = 46,429\.39 ₪ בתוספת ריבית והצמדה כדין ו/או הלנת פיצויי פיטורים\.", sec[3]), sec[3]
        assert sec[4].startswith("לחלופין יתבע התובע את זכויותיו בהתאם לצו הפנסיה הכללי") and "6%" in sec[4]
        assert sec[6].startswith("14 חוד' (לאחר ניכוי תקופת ההתיישנות) * 5,135.00 ₪ (שכר חודשי ברוטו) * 100% = ")
        assert sec[7] == "64 חוד' * 5,300.00 ₪ (שכר חודשי ברוטו) * 100% = 339,200.00 ₪;"  # ";" after every calculation line (16.12.2026)
        # the template's "נוכח נסיבות הפיטורין ... הלנת פיצויי פיטורין" sentence gave way to the
        # per-line suffix (Nevo, 15.12.2026)
        # calc reference = its own line under the bottom line (user, 21.12.2026)
        assert sec[-2].startswith("427,805.25 ₪ * 6% = 25,668.31 ₪ בתוספת ריבית והצמדה כדין")
        assert sec[-1] == "מצ\"ב העתק תחשיב מתאים מסומן באות ב'."

    def test_fired(self):
        assert re.fullmatch(r"כמפורט בסעיף \d+ לעיל, פוטר התובע בנסיבות המזכות אותו על פי דין בפיצויי פיטורים מלאים\.", self._section("fired")[1])


@pytest.mark.parametrize("industry", ["general", "construction", "cleaning", "agriculture"])
@pytest.mark.parametrize("term", ["fired", "resigned", "resigned_as_fired"])
def test_no_stray_full_stops(industry, term):
    """No "₪. בתוספת", "..", ".," or " ." anywhere in the claim (user, 10.12.2026)."""
    ssot = _long_ssot(term, industry)
    ssot["input"]["claim_document"] = {"manual_items": {
        "prior_notice": 5000, "unpaid_wages": 1000, "section_26": 3000, "notice_law": 2000, "unlawful_dismissal": 4000}}
    bad = re.compile(r"\.\s*\.|\.\s*,|₪\s*\.\s*בתוספת|\s+\.(?!\d)|,\s*,")
    for p in _paragraphs(_export(ssot)):
        assert not bad.search(p), p


class TestClaimStructure:
    """User, 10.12.2026: framework before the causes of action; pension refers to the items
    on salary / job scope by number; only the part that is not time-barred is spoken of."""

    def test_framework_after_termination_before_causes(self):
        ps = [p for p in _paragraphs(_export(_long_ssot("fired", "construction"))) if p.strip()]
        i_end = next(k for k, p in enumerate(ps) if p.startswith("הפסקת העבודה"))
        i_fw = next(k for k, p in enumerate(ps) if p.startswith("המסגרת הנורמטיבית"))
        i_causes = ps.index("העילות:")
        assert i_end < i_fw < i_causes
        assert next(k for k, p in enumerate(ps) if p.startswith("תנאי עבודה")) < i_end

    def test_pension_refers_to_items(self):
        ps = [p for p in _paragraphs(_export(_long_ssot("fired", "construction"))) if p.strip()]
        # the framework item on the pension order (user, 21.12.2026)
        line = next(p for p in ps if "היה על הנתבעת להפקיד לקרן פנסיה" in p)
        assert re.match(r"בהתאם לאמור בסעיף \d+ [א-ת]+' דלעיל, היה על הנתבעת", line), line

    def test_time_barred_part_not_spoken_of(self):
        ps = [p for p in _paragraphs(_export(_long_ssot("fired", "construction"))) if p.strip()]
        causes = "\n".join(ps[ps.index("העילות:"):])
        assert "שהתיישן" not in causes.replace("שלא התיישנה", "")
        assert "שכר היסוד הכולל של התובע בכל תקופת עבודתו שטרם התיישנה היה כדלהלן:" in causes
        assert "במהלך כל תקופת עבודתו" not in causes


class TestNotPaid:
    """User, 10.12.2026: after the salary 'מעבר לשכר הנ"ל לא קיבל התובע כל תוספת...', and
    every right not paid at all opens with 'כאמור לעיל, לא שילמה הנתבעת לתובע כל תשלום עבור X'."""

    def _ps(self, **cd):
        ssot = _long_ssot("fired", "construction")
        if cd:
            ssot["input"]["claim_document"] = cd
        return [p for p in _paragraphs(_export(ssot)) if p.strip()]

    def test_after_salary_and_in_each_right(self):
        ps = self._ps()
        k = next(i for i, p in enumerate(ps) if p.startswith("מעבר לשכר הנ\"ל לא קיבל התובע כל תוספת"))
        assert ps[k - 1].startswith(("בפועל, השתכר", "שכרו של התובע נקבע", "לפיכך, עמד שכרו של התובע ברוטו"))
        assert "כך למעשה לא קיבל התובע כל תשלום עבור הבראה" in ps[k]
        for head in ("הבראה:", "הפרשה לקרן פנסיה"):
            i = next(i for i, p in enumerate(ps) if p.startswith(head))
            # the reference names the paragraph "מעבר לשכר הנ\"ל" by its number (user, 21.12.2026)
            assert re.match(r"כמפורט בסעיף \d+ לעיל, לא שילמה הנתבעת לתובע כל תשלום עבור", ps[i + 1])
            # payslips unanswered on the form: the claim does not say it (23.12.2026)
            assert "פיקטיבי" not in ps[i + 1]

    def test_no_payslips_no_fictitious_component(self):
        assert not any("רכיב פיקטיבי" in p for p in self._ps(payslips="none"))

    def test_real_payslips_no_fictitious_component(self):
        """Real payslips record no fictitious component (user, 21.12.2026)."""
        assert not any("רכיב פיקטיבי" in p for p in self._ps(payslips="received"))
        assert any("רכיב פיקטיבי" in p for p in self._ps(payslips="fictitious"))


class TestScopeTiersHolidays:
    """User, 10.12.2026: job-scope section after the work pattern; OT by rate; holidays list."""

    def _ps(self):
        return [p for p in _paragraphs(_export(_long_ssot("fired", "construction"))) if p.strip()]

    def test_scope_section_after_pattern(self):
        ps = self._ps()
        k = next(i for i, p in enumerate(ps) if p.startswith("על בסיס היקף עבודתו זה ועל בסיס חוק שעות עבודה ומנוחה"))
        assert "שעות חודשיות, מתוכן כ-" in ps[k] and re.search(r"המזכות בשכר רגיל ומשכך עמד היקף המשרה של התובע על: [\d.]+%\.$", ps[k])
        assert next(i for i, p in enumerate(ps) if p.startswith("ככלל, עבד")) < k
        pension = next(p for p in ps if "היה על הנתבעת להפקיד" in p)
        assert re.match(r"בהתאם לאמור בסעיף \d+ [א-ת]+' דלעיל, ", pension), pension

    def test_overtime_by_rate_adds_up(self):
        """The cause states the amount in the entitlement; the lines are in the appendix (user, 24.12.2026)."""
        ps = self._ps()
        (p,) = [p for p in ps if "המחויבת בחוק שעות עבודה ומנוחה" in p]
        assert re.search(r', וסה"כ: [\d,]+\.\d\d ₪ בתוספת ריבית והצמדה כדין( ו/או הלנת שכר)?\.$', p)
        assert not any("שולם בעדן שכר הבסיס בלבד" in x for x in ps)

    def test_vacation_daily_salary_sentence(self):
        assert any(p.startswith("שכרו היומי של התובע במועד סיום עבודתו עמד על ") for p in self._ps())


class TestDismissalComponents:
    """Prior notice + unlawful dismissal (father's wording, 10.12.2026): only for a fired plaintiff, last in the causes."""

    def test_fired_gets_both_at_the_end_with_computed_amounts(self):
        ssot = _computed_ssot(termination_reason="fired", claim_document={"no_employment_notice": True})
        paras = _paragraphs(_export(ssot))
        c = Ctx(ssot)
        i = paras.index("הודעה מוקדמת:")
        assert re.fullmatch(r"כמפורט בסעיף \d+ לעיל, פוטר התובע ללא הודעה מוקדמת\.", paras[i + 1])
        # six months of hourly work: six days by the notice law (user, 11.12.2026)
        assert c.notice_days == 6
        assert paras[i + 2] == ("משכך, ובהתאם לוותקו ולחוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס\"א-2001, זכאי התובע "
                                f"לדמי הודעה מוקדמת השווים לשכר עבודה של 6 ימים וסה\"כ: 6 * {money(c.notice_daily)} ₪ = "
                                f"{money(c.manual['prior_notice'])} ₪ ברוטו, בתוספת ריבית והצמדה כדין.")
        j = paras.index("פיצויים בגין פיטורים שלא כדין:")
        assert j > i
        assert re.match(r"כמפורט בסעיף \d+ לעיל, פוטר התובע ללא הודעה מוקדמת ובהיעדר שימוע כנדרש בחוק וזאת לאחר כ", paras[j + 1])
        assert paras[j + 1].endswith("עבודה בשירות הנתבעת.")
        assert paras[j + 2] == "משכך, יעתור התובע לקבלת פיצויים עונשיים בשיעור של 5,000.00 ₪ בתוספת ריבית והצמדה כדין."
        # after the notice-to-employee section, right before the reliefs
        assert next(k for k, p in enumerate(paras) if p.startswith("פיצויים בגין אי מסירת הודעה לעובד")) < i
        assert paras[j + 3] == "סעדים כספיים:"

    # Prior Notice Law 2001: §3 for a monthly wage, §4 for an hourly / daily wage (Nevo, 24.12.2026;
    # replaces "every worker by the monthly-worker schedule", 11.12.2026)
    @pytest.mark.parametrize("months,monthly,days", [
        (3, False, 3), (6, False, 6), (8, False, 8), (11, False, 11), (12, False, 14), (16, False, 16),
        (23, False, 19), (24, False, 21), (29, False, 23), (35, False, 26), (36, False, None),
        (3, True, 3), (8, True, 11), (11, True, 18.5), (12, True, None)])
    def test_notice_days_by_law(self, months, monthly, days):
        from decimal import Decimal
        from app.modules.presentation_claim_items import notice_days
        got = notice_days(Decimal(months), monthly)
        assert (got if got is None else float(got)) == days

    def test_long_employment_gets_a_month(self):
        base = create_valid_input()
        rng = {"start": "2019-01-01", "end": "2023-06-30"}
        ssot = _computed_ssot(termination_reason="fired",
                              employment_periods=[{"id": "ep1", **rng}],
                              work_patterns=[{**p, **rng} for p in base["work_patterns"]],
                              salary_tiers=[{**t, **rng} for t in base["salary_tiers"]])
        paras = _paragraphs(_export(ssot))
        i = paras.index("הודעה מוקדמת:")
        c = Ctx(ssot)
        assert c.notice_days is None
        salary = money(c.manual["prior_notice"])
        assert paras[i + 2] == f'משכך זכאי התובע לתשלום בערך שכרו החודשי וסה"כ: {salary} ₪ ברוטו, בתוספת ריבית והצמדה כדין.'

    def test_resigned_gets_neither(self):
        text = _text(_export(_computed_ssot(termination_reason="resigned")))
        assert "הודעה מוקדמת:" not in text
        assert "פיצויים בגין פיטורים שלא כדין" not in text

    def test_unchecked_boxes_drop_them(self):
        ssot = _computed_ssot(termination_reason="fired", claim_document={"no_prior_notice": False, "no_hearing": True})
        paras = _paragraphs(_export(ssot))
        assert "הודעה מוקדמת:" not in paras
        j = paras.index("פיצויים בגין פיטורים שלא כדין:")
        assert re.match(r"כמפורט בסעיף \d+ לעיל, פוטר התובע בהיעדר שימוע כנדרש בחוק", paras[j + 1])
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={"no_hearing": False})))
        assert "פיצויים בגין פיטורים שלא כדין" not in text
        assert "הודעה מוקדמת:" in text

    def test_approx_duration(self):
        assert approx_duration(1) == "כחודש"
        assert approx_duration(8) == "כ-8 חודשי"
        assert approx_duration(36) == "כ-3 שנות"
        assert approx_duration(12) == "כשנה"
        assert approx_duration(18) == "כשנה וחצי"
        assert approx_duration(24) == "כשנתיים"
        assert approx_duration(42) == "כ-3 שנים וחצי"


class TestOfficeWording:
    """Wording from the office's own claims (user decisions 11.12.2026)."""

    @staticmethod
    def _ssot(industry="construction", rng=("2019-01-01", "2023-06-30"), **kw):
        base = create_valid_input()
        r = {"start": rng[0], "end": rng[1]}
        return _computed_ssot(industry=industry, employment_periods=[{"id": "ep1", **r}],
                              work_patterns=[{**p, **r} for p in base["work_patterns"]],
                              salary_tiers=[{**t, **r} for t in base["salary_tiers"]], **kw)

    def test_construction_framework_extras(self):
        ssot = self._ssot(termination_reason="fired",
                          seniority_input={"method": "prior_plus_pattern", "prior_months": 30})
        text = _text(_export(ssot))
        assert "שבוע העבודה המלא הוא 42 שעות" in text
        assert "היה על הנתבעת להפריש עבור התובע לרכיב הפיצויים 8.33% משכרו" in text
        # recreation tiers: seniority 3-7 in the claim → 3-4 and 5-10 only
        # the plaintiff's own years only (user, 15.12.2026), not the order's table
        rec = next(p for p in _paragraphs(_export(ssot)) if p.startswith("על פי סעיף 40 לצו ההרחבה"))
        assert "שנות ותק ענפי 3–4" in rec and "שנות ותק ענפי 5–" in rec and "שנת ותק ענפי 1)" not in rec
        # 7 years of industry seniority: the 5% training-fund tier is stated
        assert "ולאחר 6 שנות ותק בענף – בשיעור 5%" in text
        assert "במועד תחילת עבודתו בשירות הנתבעת החזיק התובע בוותק ענפי של 2.5 שנים." in text
        assert "[חודש תחילה בענף]" not in text and "[ותק ענפי]" not in text

    def test_burden_of_proof_follows_the_payslips(self):
        assert "להעברת נטל הראיה" not in _text(_export(self._ssot(termination_reason="fired")))
        text = _text(_export(self._ssot(termination_reason="fired", claim_document={"payslips": "fictitious"})))
        assert "שכן הנתבעת הנפיקה עבורו תלושי שכר פיקטיביים." in text
        text = _text(_export(self._ssot(termination_reason="fired", claim_document={"no_employment_notice": True})))
        assert "שכן הנתבעת לא מסרה לידיו טופס הודעה לעובד כנדרש בחוק." in text
        text = _text(_export(self._ssot(termination_reason="fired", claim_document={
            "payslips": "none", "no_employment_notice": True})))
        assert "שכן הנתבעת לא הנפיקה עבורו תלושי שכר ולא מסרה לידיו טופס הודעה לעובד כנדרש בחוק." in text

    def test_holidays_check_female_plaintiff(self):
        t = _text(_export(self._ssot(termination_reason="fired", claim_document={"plaintiff_gender": "female"})))
        assert "מבדיקה שערכה התובעת" in t and "שערך התובעת" not in t

    def test_holidays_basis_by_industry(self):
        con = _text(_export(self._ssot(termination_reason="fired")))
        gen = _text(_export(self._ssot(industry="general", termination_reason="fired")))
        for t in (con, gen):  # user 12.12: one basis sentence for every industry
            assert "הוצא התובע לחופשה כפויה" not in t
            assert "על בסיס לוח השנה העברי על פיו פעלה הנתבעת." in t
            assert "לפני ו/או אחרי החגים" in t

    def test_war_termination_only_in_october_2023(self):
        war = _text(_export(self._ssot(rng=("2021-01-01", "2023-10-07"), termination_reason="fired")))
        assert "עבודת התובע הופסקה בשל מלחמת חרבות ברזל." in war
        assert "ובכך פיטרה את התובע ללא הודעה מוקדמת ומבלי שנערך שימוע כדין." in war
        assert "[נסיבות הפסקת העבודה]" in war
        other = _text(_export(self._ssot(rng=("2021-01-01", "2023-09-30"), termination_reason="fired")))
        assert "חרבות ברזל" not in other

    @pytest.mark.parametrize("reason", ["fired", "other_stop"])
    def test_work_that_ended_before_the_war_is_not_the_wars(self, reason):
        # user, 25.12.2026: the war began on 7.10.2023
        for last, by_war in (("2023-10-01", False), ("2023-10-06", False), ("2023-10-07", True), ("2023-10-31", True)):
            text = _text(_export(self._ssot(rng=("2021-01-01", last), termination_reason=reason)))
            assert ("חרבות ברזל" in text) == by_war, (reason, last)
            assert "[נסיבות הפסקת העבודה]" in text or "[נסיבות נוספות]" in text

    def test_war_termination_bought_permit(self):
        # a bought permit is not the defendant's to stop (user, 15.12.2026)
        war = _text(_export(self._ssot(rng=("2021-01-01", "2023-10-07"), termination_reason="fired",
                                       claim_document={"work_permit": "bought"})))
        assert ("אישור העבודה של התובע בוטל, והנתבעת פיטרה את התובע ללא הודעה מוקדמת ומבלי שנערך שימוע כדין."
                in war)
        assert "הפסיקה את אישור העבודה" not in war

    def test_more_circumstances_placeholder_stays(self):
        text = _text(_export(self._ssot(termination_reason="fired",
                                        claim_document={"termination_details": "פוטר בטלפון."})))
        assert "פוטר בטלפון." in text and "[נסיבות נוספות]" in text


class TestFormFacts1112:
    """Form facts added on 11.12.2026."""

    def test_no_payslips_basis(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={"payslips": "none"})))
        assert "בהיעדר תלושי שכר, יבסס התובע את תביעתו על כך שלא קיבל כל תשלום מעבר לשכר היסוד." in text

    def test_hebrew_contract_counts_as_no_notice(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={"contract_hebrew_only": True})))
        assert "הוחתם על הסכם עבודה הכתוב בעברית" in text
        assert "פיצויים בגין אי מסירת הודעה לעובד" in text
        assert "התובע לא הוחתם" not in text
        fem = _text(_export(_computed_ssot(termination_reason="fired", claim_document={
            "contract_hebrew_only": True, "plaintiff_gender": "female"})))
        assert "שגורה בפיה ואותה אינה קוראת" in fem

    def test_resignation_reason(self):
        text = _text(_export(_computed_ssot(termination_reason="resigned_as_fired",
                                            claim_document={"resignation_reason": "wage_withholding"})))
        assert "על רקע הלנת שכרו השיטתית" in text
        assert "סעיף 11(א) לחוק פיצויי פיטורים" in text
        assert "סעיף 11(א)" not in _text(_export(_computed_ssot(termination_reason="resigned_as_fired")))

    def test_pension_heading_outside_construction(self):
        assert "חלף הפרשות לפנסיה" in _text(_export(_computed_ssot(termination_reason="fired", industry="general")))


class TestNoEmployeeShare:
    """The employee's pension / training-fund share is never mentioned (user, 11.12.2026)."""

    @pytest.mark.parametrize("industry", ["construction", "cleaning", "general"])
    def test_no_employee_share(self, industry):
        text = _text(_export(_computed_ssot(termination_reason="fired", industry=industry)))
        assert "חלק עובד" not in text
        assert 'ע"ח העובד' not in text
        assert "שיעור כולל 12%" not in text


class TestCleaningMinimum:
    """Cleaning industry minimum in the claim (cleaning-minimum-wage SKILL, 12.12.2026)."""

    def _ssot(self, amount: str) -> dict:
        data = create_valid_input()
        data["industry"] = "cleaning"
        data["filing_date"] = "2026-06-15"
        for key in ("employment_periods", "work_patterns", "salary_tiers"):
            data[key][0]["start"], data[key][0]["end"] = "2026-01-01", "2026-05-31"
        data["salary_tiers"][0]["amount"] = amount
        response = client.post("/calculate", json=data)
        assert response.status_code == 200
        return response.json()["ssot"]

    def test_below_cleaning_minimum_cites_the_order(self):
        text = _text(_export(self._ssot("36")))
        assert "צו ההרחבה בענף הניקיון (שכר מינימום ענפי, סעיף 5)" in text
        assert "משכר המינימום הענפי לפי צו ההרחבה בענף הניקיון" in text
        assert "38.04 ₪ לשעה" in text and "39.11 ₪ לשעה" in text

    def test_above_cleaning_minimum_not_mentioned(self):
        text = _text(_export(self._ssot("45")))
        assert "שכר מינימום ענפי" not in text


def test_female_plaintiff_holiday_basis_verb():
    """"תחשב התובעת" (not "יחשב") in the holidays section of a woman's claim."""
    ps = _paragraphs(_export(_computed_ssot(claim_document={"plaintiff_gender": "female"})))
    assert any("תחשב התובעת את רכיב תביעה זה" in p for p in ps)
    assert not any("יחשב התובעת" in p for p in ps)


class TestFactsLimits:
    """User, 12.12.2026: no permit = no payslips; legal ceilings on exemplary damages."""

    def test_no_permit_means_no_payslips(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", claim_document={
            "work_permit": "without", "payslips": "received"})))
        assert "מבלי שהונפקו לתובע תלושי שכר" in text
        assert "פיצויים לדוגמא לפי סעיף 26" in text

    def test_ceilings(self):
        from app.export.claim_docx import Ctx
        from app.modules.presentation_claim_items import payslip_months
        from app.ssot_io.read_input import read_ssot_input
        ssot = _computed_ssot(termination_reason="fired", claim_document={
            "payslips": "none", "no_employment_notice": True,
            "manual_items": {"section_26": 20000111, "notice_law": 99999}})
        c = Ctx(ssot)
        months = payslip_months(read_ssot_input(ssot["input"]).employment_periods)
        assert c.manual["notice_law"] == 15000
        assert c.manual["section_26"] == 5000 * months

    def test_payslip_months(self):
        from datetime import date
        from app.modules.presentation_claim_items import payslip_months
        from app.ssot import EmploymentPeriod as P
        assert payslip_months([P(id="p", start=date(2023, 1, 31), end=date(2023, 3, 1))]) == 3
        assert payslip_months([P(id="p", start=date(2023, 1, 1), end=date(2023, 2, 10)),
                               P(id="p", start=date(2023, 2, 20), end=date(2023, 4, 1))]) == 4


def hebrew_letter_(n: int) -> str:
    from app.export.excel_appendix import hebrew_letter
    return hebrew_letter(n)


class TestHolidaysAndAppendices1212:
    """User's holidays wording, appendix letters and corrections (12.12.2026)."""

    @staticmethod
    def _ssot(rng=("2017-01-01", "2023-06-30"), filing="2024-06-01", wp_extra=None, **kw):
        base = create_valid_input()
        r = {"start": rng[0], "end": rng[1]}
        wps = kw.pop("work_patterns", None) or [{**p, **r, **(wp_extra or {})} for p in base["work_patterns"]]
        return _computed_ssot(employment_periods=[{"id": "ep1", **r}], work_patterns=wps,
                              salary_tiers=[{**t, **r} for t in base["salary_tiers"]], filing_date=filing,
                              termination_reason="fired", **kw)

    @staticmethod
    def _holidays(paras: list[str]) -> list[str]:
        i = paras.index("דמי חגים:")
        j = next(k for k in range(i + 1, len(paras)) if paras[k].startswith("משכך זכאי התובע לדמי חגים"))
        return paras[i:j + 1]

    def test_election_day_is_whole_in_the_boundary_year(self):
        # user 25.12.2026: it was the year's share since 9.12, with a note that explained it
        whole = "\n".join(self._holidays(_paragraphs(_export(self._ssot(rng=("2014-01-01", "2022-12-31"), filing="2023-01-01", industry="construction")))))
        part = "\n".join(self._holidays(_paragraphs(_export(self._ssot(rng=("2014-01-01", "2022-12-31"), filing="2023-06-01", industry="construction")))))
        assert "החלק היחסי" not in part and "החלק היחסי" not in whole
        assert not re.search(r"\d+\.\d+ ימי חג", part)

    def test_rest_days_named_by_the_form_and_days_due(self):
        ssot = self._ssot()
        sec = self._holidays(_paragraphs(_export(ssot)))
        text = "\n".join(sec)
        letters = Ctx(ssot).letters
        chk = next(p for p in sec if p.startswith("מבדיקה שערך התובע בלוח השנה העברי"))
        assert "אשר לא חלו בימי המנוחה (ימי שישי ושבת), ואלה הם:" in chk
        ps = _paragraphs(_export(ssot))
        assert f"מצ\"ב העתק תחשיב מתאים מסומן באות {letters['holidays']}." in ps[ps.index(sec[-1]):ps.index(sec[-1]) + 3]
        # no list of the holidays that fell on the rest day; the days due = all days less those
        assert "'נפלו'" not in text and "[שנה]" not in text and "חלו רק" not in text
        all_days = int(re.search(r"זכאי התובע ל-(\d+) ימי חג\.", text).group(1))
        due = int(re.search(r"זכאי הוא ל-(\d+) ימי חג", chk).group(1))
        hd = ssot["rights_results"]["holidays"]["per_year"]
        cut = date.fromisoformat(Ctx(ssot).win_start("general").isoformat()) if Ctx(ssot).barred() else None
        rest = sum(1 for y in hd for x in y["holidays"] if "מנוחה" in (x.get("exclude_reason") or "")
                   and (cut is None or date.fromisoformat(x["gregorian_date"]) >= cut))
        assert all_days - due == rest
        assert "על בסיס לוח השנה העברי על פיו פעלה הנתבעת." in text

    def test_friday_rest_day(self):
        sec = self._holidays(_paragraphs(_export(self._ssot(rest_day="friday"))))
        assert any("(ימי חמישי ושישי)" in p for p in sec)
        assert not any("ימי שישי ושבת" in p for p in sec)

    def test_cyclic_pattern_saved_on_the_pattern(self):
        """The form keeps a cyclic pattern's weeks on the pattern (level_b): Yasser's case."""
        base = create_valid_input()
        r = {"start": "2023-01-01", "end": "2023-06-30"}
        day = {"shifts": [{"start_time": "07:00:00", "end_time": "16:00:00"}], "breaks": None}

        def week(days):
            return {"work_days": days, "per_day": {str(d): day for d in days}, "repeats": 1}
        wp = {**base["work_patterns"][0], **r, "pattern_type": "cyclic", "level_b": {
            "cycle_length": 2, "cycle": [week([0, 1, 2, 3, 4]), week([0, 1, 2, 3, 4, 5])]}}
        text = _text(_export(self._ssot(rng=(r["start"], r["end"]), work_patterns=[wp])))
        assert "ככלל, עבד התובע במחזור של שבועיים" in text
        assert "התובע עבד כ-5.5 ימים בשבוע" in text
        assert "[ימי עבודה בשבוע]" not in text
        assert "(ימי שבת, וימי שישי בשבועות של חמישה ימי עבודה)" in text or "(ימי שבת)" in text

    def test_letters_match_the_excel_sheets(self):
        from openpyxl import load_workbook
        ssot = self._ssot()
        letters = Ctx(ssot).letters
        assert list(letters.values())[:3] == ["א'", "ב'", "ג'"]
        text = _text(_export(ssot))
        wb = load_workbook(io.BytesIO(client.post("/export/excel", json={"ssot": ssot}).content))
        titles = [wb[n]["A1"].value for n in wb.sheetnames[2:]]
        sheet_letters = [t.split(" – ")[0].replace("נספח ", "") for t in titles]
        assert [x for x in sheet_letters if not x.startswith("חישובים")] == \
            [v for k, v in letters.items() if k != "mtsh_report"]
        for rid, letter in letters.items():
            if rid != "mtsh_report":
                assert f"מסומן באות {letter}" in text
        assert "בנספח א'" not in text.replace("(נספח", "")

    def test_no_gap_for_a_right_paid_in_full(self):
        """A right the deductions cover in full is not in the claim: it gets no letter."""
        ssot = self._ssot(rng=("2014-01-01", "2023-06-30"),
                          deductions_input={"recreation": "999999"})
        letters = Ctx(ssot).letters
        assert "recreation" not in letters
        assert list(letters.values()) == [hebrew_letter_(i + 1) for i in range(len(letters))]

    def test_mtsh_report_takes_its_letter(self):
        """The מת"ש report gets its letter where the claim first cites it: in the pension cause,
        before the pension's own calculation line (user, 21.12.2026: letters in the order they
        appear), and the deduction is stated in the user's wording."""
        ssot = self._ssot(rng=("2014-01-01", "2023-06-30"), deductions_input={"pension": "100"})
        letters = Ctx(ssot).letters
        keys = list(letters)
        assert keys[keys.index("pension") - 1] == "mtsh_report"
        text = _text(_export(ssot))
        assert f'מצ"ב העתק ריכוז נתוני השתכרות שנתיים מסומן באות {letters["mtsh_report"]}.' in text
        assert 'במסגרת תחשיבו ניכה התובע את כל הסכומים שהפרישה הנתבעת עבורו לקופת הפנסיה אצל מדור מת"ש' in text
        assert text.index(f"מסומן באות {letters['mtsh_report']}") < text.index(f"מסומן באות {letters['pension']}")

    def test_real_payslips_appendix_first_and_severance_deduction(self):
        """Real payslips (user, 21.12.2026): attached as the first appendix, and the severance cause
        says the claim deducts what the defendant paid at מדור מת"ש (amount from the form, else a
        placeholder)."""
        ssot = self._ssot(claim_document={"payslips": "received", "work_permit": "with"})
        letters = Ctx(ssot).letters
        assert list(letters)[0] == "payslips"
        text = _text(_export(ssot))
        assert "מצ\"ב העתק תלושי השכר של התובע מסומן באות א'." in text
        if "severance" in letters:
            assert "לקופת הפיצויים אצל מדור מת\"ש שברשות האוכלוסין" in text

    def test_hebrew_letters(self):
        from app.export.excel_appendix import hebrew_letter
        assert [hebrew_letter(n) for n in (1, 9, 10, 11, 15, 16, 19)] == \
            ["א'", "ט'", "י'", 'י"א', 'ט"ו', 'ט"ז', 'י"ט']

    def test_payslip_remarks_only_with_payslips(self):
        none = _text(_export(self._ssot(claim_document={"payslips": "none"})))
        got = _text(_export(self._ssot(claim_document={"payslips": "received"})))
        assert "(בניגוד לנרשם בתלוש השכר)" not in none and "(בהתאם לתלושי השכר)" not in none
        assert "(בניגוד לנרשם בתלוש השכר)" not in got  # real payslips record the wage (user, 24.12.2026)
        assert "(בניגוד לנרשם בתלוש השכר)" in _text(_export(self._ssot(claim_document={"payslips": "fictitious"})))

    def test_months_not_time_barred(self):
        text = _text(_export(self._ssot(rng=("2014-01-01", "2023-06-30"))))
        assert re.search(r"\([\d.]+ שנים\), מתוכם כ-\d+ חודשים \([\d.]+ שנים\) שלא התיישנו\.", text)
        assert "שלא התיישנו" not in _text(_export(self._ssot(rng=("2023-01-01", "2023-06-30"))))

    def test_total_line_and_overtime_weekly(self):
        text = _text(_export(self._ssot()))
        assert "בצירוף ריבית והצמדה ו/או פיצויי הלנה כדין." in text
        assert "שעות מדי יום" not in text

    def test_parties_aligned(self):
        xml = zipfile.ZipFile(TEMPLATE_PATH).read("word/document.xml").decode("utf-8")
        for start in ("בעניין:", 'ע"י ב"כ', "מרח'", "טל:", "[שם הנתבעת]", "[כתובת הנתבעת]"):
            p = next(p for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
                     if "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", p)).startswith(start))
            assert 'w:left="2880"' in p, start


class TestSeveranceLineSplitMonth:
    """A salary change mid-month splits the month into two periods. The month counts once in
    the calculation (app/utils/pmr_weights.py), so the severance line rate × base must equal the
    claimed amount and not count the split month twice (QA 12.12.2026: +2,000 ₪ on the line)."""

    def test_rate_times_base_equals_claimed_amount(self):
        tiers = [
            {"id": "st1", "start": "2023-01-01", "end": "2023-03-15", "amount": "40",
             "type": "hourly", "net_or_gross": "gross"},
            {"id": "st2", "start": "2023-03-16", "end": "2023-06-30", "amount": "50",
             "type": "hourly", "net_or_gross": "gross"},
        ]
        ssot = _computed_ssot(termination_reason="fired", industry="construction", salary_tiers=tiers)
        paras = _paragraphs(_export(ssot))
        # wage * years * job scope (user, 17.12.2026); the years = months * 8.333%
        lines = [m for p in paras if (m := re.search(r"([\d,]+\.\d\d) ₪(?: \(.*\))? \* ([\d.]+) שנים \* 100% = ([\d,]+\.\d\d) ₪", p))]
        assert lines, paras
        full = ssot["rights_results"]["severance"]["full_severance"]["base_total"]
        assert sum(float(m[3].replace(",", "")) for m in lines) == pytest.approx(full, abs=0.01)
        for m in lines:
            assert float(m[1].replace(",", "")) * float(m[2]) == pytest.approx(float(m[3].replace(",", "")), abs=0.01)


class TestFitFacts:
    """User 12.12.2026 ("להתאים לנתונים"): the payment, payslip and מת"ש sentences follow the case."""

    def _text(self, **cd):
        ssot = _computed_ssot(termination_reason="fired", industry="construction",
                              deductions_input={"travel": 500.0},
                              seniority_input={"method": "prior_plus_pattern", "prior_months": 80},
                              claim_document=cd)
        return "\n".join(_paragraphs(_export(ssot)))

    def test_deduction_says_not_all_paid(self):
        text = self._text(work_permit="with", payslips="fictitious")
        assert "לא שילמה הנתבעת לתובע כל תשלום עבור דמי נסיעות" not in text

    def test_no_permit_no_payslips_no_reports(self):
        text = self._text(work_permit="without")
        assert "רכיב פיקטיבי" not in text
        assert 'עפ"י אישור התמ"ת' not in text
        assert "ריכוזי נתוני ההשתכרות" not in text and "ריכוז נתוני השתכרות" not in text

    def test_unanswered_keeps_template(self):
        text = self._text()
        assert "עיון בריכוזי נתוני ההשתכרות של התובע מלמד" in text


class TestStyleFixes:
    """User 12.12.2026 ("לתקן את כולן"): the 16 typo and style fixes of the claim review."""

    def test_template_typos(self):
        ssot = _computed_ssot(termination_reason="resigned_as_fired", industry="construction",
                              seniority_input={"method": "prior_plus_pattern", "prior_months": 80},
                              claim_document={"payslips": "fictitious", "no_employment_notice": True})
        text = "\n".join(_paragraphs(_export(ssot)))
        for bad in ("בשרות", "משרה מלא ", "לשנים, 2010", "17א ב')", "26 א", "יכול שיעמדו",
                    "הפרישה או שילמה", "החל מ- ", "עד לפיטוריו"):
            assert bad not in text, bad
        assert "17א(ב)" not in text  # never for wages not paid at all (ע"ע 402/07; Nevo 15.12.2026)
        assert "הנתבעת לא הפרישה עבור התובע כל סכום לקרן השתלמות." in text

    def test_calc_lines_check_out(self):
        """A partial year's days carry enough decimals that days × rate = the line's total."""
        ssot = _computed_ssot(termination_reason="fired")
        for p in _paragraphs(_export(ssot)):
            m = re.search(r"([\d.,]+) ימים \* ([\d.,]+) ₪ = ([\d.,]+) ₪", p)
            if m:
                a, b, c = (float(x.replace(",", "")) for x in m.groups())
                assert round(a * b, 2) == c, p


class TestOvertimeWording1212:
    """User 12.12.2026 (approved for every salary type): hours not paid at all are claimed in full,
    hours whose regular pay was paid only the premium, rest-day hours on lines of their own."""

    def _ps(self, **kw):
        return _paragraphs(_export(_computed_ssot(termination_reason="fired", **kw)))

    @staticmethod
    def _section(ps):
        k = next(i for i, p in enumerate(ps) if p.endswith(", וכדלהלן:") and "המחויבת בחוק שעות עבודה ומנוחה" in p)
        out = []
        for p in ps[k + 1:]:
            if p.startswith('סה"כ'):
                return ps[k], out, p
            out.append(p)
            if "בתוספת ריבית" in p:  # a single line carries the amount (user, 21.12.2026)
                return ps[k], out, p
        raise AssertionError("no total")

    def test_hourly_pay_premium_only_no_inclusive_pay(self):
        ps = self._ps()
        text = "\n".join(ps)
        assert "התוספת החוקית" not in text
        assert "שכר כולל" not in text  # hourly pay is not global
        assert "השכר ששילמה הנתבעת לתובע עבור השעות הנוספות כלל את שכר הבסיס בלבד, ללא תוספת השכר המחויבת בדין." in ps

    def test_monthly_global_unpaid_full_rate_feminine(self):
        base = create_valid_input()
        st = {**base["salary_tiers"][0], "type": "monthly", "amount": "9000"}
        ps = self._ps(salary_tiers=[st], claim_document={"plaintiff_gender": "female", "payslips": "none"})
        # user's wording, 24.12.2026: a global wage without proper payslips; not said when not known
        assert any(re.fullmatch(r"הנתבעת, אשר שילמה לתובעת שכר גלובלי, כמפורט בסעיף \d+ לעיל, לא שילמה לתובעת כל תשלום "
                                r"עבור השעות הנוספות \(בסיס \+ תוספת\), וזאת בניגוד להוראות סעיף 5 לחוק הגנת השכר "
                                r"האוסר תשלום שכר כולל\.", p) for p in ps)
        ps = self._ps(salary_tiers=[st], claim_document={"payslips": "received", "work_permit": "company"})
        assert "השכר הגלובלי ששילמה הנתבעת לתובע לא כלל כל תשלום עבור השעות הנוספות, אף לא שכר הבסיס." in ps
        # the base and the premium both claimed (user, 21.12.2026)
        assert any("זכאי התובע לשכר הבסיס ולתוספת התשלום" in p and 'וסה"כ: ' in p for p in ps)


class TestSalaryValuesOneSentence1212:
    """User 12.12.2026: every salary value in one sentence, also for two periods; the period's
    name at the end of its line; a table of more than two periods shows gross values only."""

    @staticmethod
    def _paras(tiers, wps=None):
        kw = {"work_patterns": wps} if wps else {}
        return _paragraphs(_export(_computed_ssot(termination_reason="fired", salary_tiers=tiers, **kw)))

    def test_two_periods(self):
        tiers = [{"id": "s1", "start": "2023-01-01", "end": "2023-03-31", "amount": "400", "type": "daily", "net_or_gross": "net"},
                 {"id": "s2", "start": "2023-04-01", "end": "2023-06-30", "amount": "450", "type": "daily", "net_or_gross": "net"}]
        paras = self._paras(tiers)
        text = "\n".join(paras)
        # the net daily and monthly wage in the period's line, "/" between (user, 21.12.2026)
        assert _has(text, 'בתקופה שמיום 01.01.2023 ועד ליום 31.03.2023 (סה"כ: 3 חודשים) – 400.00 ₪ נטו ליום (לפי יום עבודה מלא בן 8.4 שעות) '
                    '/ {N} ₪ נטו לחודש (400.00 ₪ * {N} ימי עבודה בשבוע * 52 שבועות ÷ 12 חודשים);')
        # the gross wage by the periods' names, one line each (user, 21.12.2026)
        assert GROSS_MERGED in text
        _no_gross_steps(text)
        assert "שכר נטו:" not in paras

    def test_table_gross_with_intro(self):
        base = create_valid_input()
        wp = base["work_patterns"][0]
        wps = [{**wp, "id": "w1", "start": "2023-01-01", "end": "2023-02-28"},
               {**wp, "id": "w2", "start": "2023-03-01", "end": "2023-06-30", "work_days": [0, 1, 2, 3, 4, 5]}]
        tiers = [{"id": "s1", "start": "2023-01-01", "end": "2023-04-30", "amount": "400", "type": "daily", "net_or_gross": "net"},
                 {"id": "s2", "start": "2023-05-01", "end": "2023-06-30", "amount": "450", "type": "daily", "net_or_gross": "net"}]
        paras = self._paras(tiers, wps)
        text = "\n".join(paras)
        # the net agreement and the gross values once, above the table, as in every net case (user,
        # 22-24.12.2026); the appendix reference ends its paragraph (user, 16.12.2026)
        assert text.count("הוסכם על שכר נטו") == 1
        assert text.index("הוסכם על שכר נטו") < text.index("מצ\"ב תחשיב רלוונטי מסומן א'.") < text.index("ברוטו לשעה (") \
            < text.index("התובע יבסס את תביעתו על ערכי ברוטו, ובטבלה שלהלן מפורטים")
        # gross values per period: the wage as entered, grossed up (2023: one gross-up a period)
        assert sum(1 for p in paras if re.fullmatch(r"[\d,]+\.\d\d ₪ ליום", p)) >= 2
        assert "400.00 ₪ ליום נטו" not in paras


class TestClaimReview1512:
    """The user's review of an exported claim, 15.12.2026."""

    @staticmethod
    def _xml(**cd):
        return _export(_computed_ssot(termination_reason="fired", claim_document=cd))

    def test_unpaid_wages_in_general_terms(self):
        xml = self._xml(manual_items={"unpaid_wages": 1400})
        text = _text(xml)
        assert "השלמת שכר - שכר עבודה:" in text and "[חודשים]" not in text and "[דמי נסיעה ליום]" not in text
        assert 'משכך, זכאי התובע להשלמת שכר וסה"כ: 1,400.00 ₪' in text
        assert "השלמת שכר - שכר" not in _text(self._xml())

    def test_causes_numbered_and_lettered(self):
        xml = self._xml(manual_items={"unpaid_wages": 1400})
        on, seen = False, []
        for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
            t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))
            if t.startswith("העילות"):
                on = True
                continue
            if t.startswith("סעדים כספיים"):
                break
            lv = re.search(r'<w:ilvl w:val="(\d)"', p)
            if on and t.startswith(("השלמת שכר - שכר עבודה", "השלמת שכר - שעות נוספות", "כאמור לעיל, הלינה")):
                seen.append((t[:20], lv and lv.group(1)))
        assert seen[0][1] == "0" and seen[1][1] == "1" and ("השלמת שכר - שעות נוס", "0") in seen

    def test_amounts_and_appendix_refs_emphasised(self):
        xml = self._xml()
        marked = []
        for run in re.findall(r"<w:r>(.*?)</w:r>", xml, re.S):
            if re.search(r"<w:b\s*/>", run) and re.search(r'<w:u w:val="single"\s*/>', run):
                marked.append("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", run)))
        assert any(re.fullmatch(r"מסומן באות [א-ת]'", m) for m in marked)
        assert any(re.fullmatch(r"[\d,]+\.\d{2} ₪", m) for m in marked)

    def test_holidays_table_lists_the_dates(self):
        xml = self._xml()
        tbl = next(t for t in re.findall(r"<w:tbl>.*?</w:tbl>", xml, re.S) if "יום בשבוע" in t)
        assert "פסח" in tbl and re.search(r"\d{2}\.\d{2}\.\d{4}", tbl)

    def test_no_yalkut_and_no_construction_three_months(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", industry="construction")))
        assert 'י"פ' not in text and "שלושת חודשי הוותק הנדרשים" not in text

    def test_other_stop_is_not_a_dismissal(self):
        """"הפסקת עבודה אחרת" (user, 15.12.2026): contributions only, as resigned; no notice,
        no unlawful dismissal, no "פוטר" wording, nothing of them in the summary."""
        ssot = _computed_ssot(termination_reason="other_stop",
                              claim_document={"no_prior_notice": True, "no_hearing": True})
        sv = ssot["rights_results"]["severance"]
        same = _computed_ssot(termination_reason="resigned")["rights_results"]["severance"]
        assert (sv["path"], sv["eligible"], sv.get("claim_before_deductions")) == \
            (same["path"], same["eligible"], same.get("claim_before_deductions"))
        text = _text(_export(ssot))
        assert "הודעה מוקדמת:" not in text and "פיטורים שלא כדין" not in text
        assert "פוטר התובע" not in text and "נסיבות הפיטורין" not in text
        assert "הופסקה עבודתו של התובע" in text
        assert "עובד שעבד ברציפות שנה אחת לפחות אצל מעסיק אחד ופוטר" not in text


class TestWageDelay:
    """Delay compensation per component (Nevo, 15.12.2026; app/modules/wage_delay.py)."""

    def test_month_delayed_from_the_tenth_of_next_month(self):
        from app.modules.wage_delay import delayed_from
        assert delayed_from((2025, 1)) == date(2025, 2, 10)
        assert delayed_from((2025, 12)) == date(2026, 1, 10)

    def test_one_year_window_with_war_freeze(self):
        from app.modules.limitation import FreezePeriod
        from app.modules.wage_delay import compute_wage_delay
        war = FreezePeriod(id="w", name="war", start_date=date(2023, 10, 7), end_date=date(2024, 4, 6))
        # one year back = 15.01.2023, pushed back by the freeze days before filing (7.10.2023-15.1.2024)
        assert compute_wage_delay(date(2024, 1, 15), [war], None, {}).window_start < date(2023, 1, 15)
        assert compute_wage_delay(date(2024, 1, 15), [], None, {}).window_start == date(2023, 1, 15)

    def test_components_and_severance(self):
        from app.modules.wage_delay import compute_wage_delay
        r = compute_wage_delay(date(2024, 1, 15), [], date(2023, 1, 5), {
            "overtime": [(2022, 12)], "holidays": [(2021, 5)], "pension": [(2023, 12)]})
        # December 2022 is delayed from 10.1.2023 < 15.1.2023: time-barred; severance: 5.1 + 15 days
        assert r.per_right == {"severance": "severance"}
        r = compute_wage_delay(date(2024, 1, 5), [], None, {"overtime": [(2022, 12)], "pension": [(2023, 12)]})
        assert r.per_right == {"overtime": "wage"}  # pension never carries wage delay

    def test_wage_components_only_and_no_section_17a_b(self):
        ssot = _computed_ssot(termination_reason="fired")
        ps = _paragraphs(_export(ssot))
        i = ps.index("מצ\"ב העתק תחשיב מתאים מסומן באות א'.")
        ot = ps[i - 1]
        assert ot.endswith("בתוספת ריבית והצמדה כדין ו/או הלנת שכר.")
        pension = next(p for p in ps if p.startswith("משכך, זכאי התובע להפרשות לפנסיה"))
        assert "הלנ" not in pension
        assert not any("17א(ב)" in p for p in ps)
        # the 6-month sample is fired before a year: severance = the order's contributions, which
        # carry severance delay like any severance line (user, 20.12.2026)
        assert any(p.startswith('על הסכומים הנ"ל ביה"ד מתבקש להוסיף פיצויי הלנת שכר') for p in ps)

    def test_time_barred_delay_keeps_interest_only(self):
        ssot = _computed_ssot(termination_reason="fired", filing_date="2025-03-01")
        text = _text(_export(ssot))
        assert "הלנ" not in text
        assert "בצירוף ריבית והצמדה כדין." in text
        assert 'ביה"ד מתבקש לצרף הפרשי הצמדה וריבית' in text


class TestClaimReview1512b:
    """User's comments of 15.12.2026 (afternoon)."""

    def test_finish_sentence(self):
        from app.export.claim_docx import finish_sentence
        assert finish_sentence('הנתבע נותר חב לתובע שכר עבודה של 1,400 ש"ח') == \
            "הנתבע נותר חב לתובע שכר עבודה של 1,400 ₪."
        assert finish_sentence("כך היה:") == "כך היה:"
        assert finish_sentence("שולם 300ש״ח.") == "שולם 300 ₪."

    def test_period_name_bold_and_marked_appendix(self):
        import xml.etree.ElementTree as ET
        from app.export.claim_docx import q, emphasize_appendix_refs, ptext
        W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        root = ET.fromstring(
            f'<w:body xmlns:w="{W}"><w:p><w:r><w:t>מיום 1 (להלן: "התקופה הראשונה");</w:t></w:r></w:p>'
            f'<w:p><w:r><w:t>והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף ומסומן א\'.</w:t></w:r></w:p></w:body>')
        emphasize_appendix_refs(root)
        p1, p2 = root.findall(q("p"))
        bold = [r.find(q("t")).text for r in p1.iter(q("r")) if r.find(f"{q('rPr')}/{q('b')}") is not None]
        assert bold == ["התקופה הראשונה"]
        assert all(r.find(f"{q('rPr')}/{q('u')}") is None for r in p1.iter(q("r")))
        emph = [r.find(q("t")).text for r in p2.iter(q("r")) if r.find(f"{q('rPr')}/{q('u')}") is not None]
        assert emph == ["ומסומן א'"]
        assert ptext(p1) == 'מיום 1 (להלן: "התקופה הראשונה");'


class TestTerminationNumbering:
    def test_termination_section_is_graded(self):
        import zipfile, io
        d = create_valid_input()
        d["termination_reason"] = "fired"
        d["claim_document"] = {"termination_details": "פרט אחד"}
        r = client.post("/calculate", json=d)
        x = zipfile.ZipFile(io.BytesIO(client.post("/export/claim", json={"ssot": r.json()["ssot"]}).content)) \
            .read("word/document.xml").decode()
        paras = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)
        txt = lambda p: "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))
        lvl = lambda p: (re.search(r'<w:ilvl w:val="(\d)"', p) or [None, None])[1]
        i = next(k for k, p in enumerate(paras) if txt(p).startswith("הפסקת העבודה"))
        assert lvl(paras[i]) == "0"
        j = next(k for k in range(i + 1, len(paras)) if txt(paras[k]).startswith("המסגרת הנורמטיבית"))
        assert lvl(paras[j]) == "0"
        body = [p for p in paras[i + 1:j] if txt(p).strip()]
        assert body and all(lvl(p) == "1" for p in body)


class TestDavidNumberingAndHeader:
    def test_numbering_in_david_and_phone_line_aligned(self):
        import zipfile, io
        r = client.post("/calculate", json=create_valid_input())
        z = zipfile.ZipFile(io.BytesIO(client.post("/export/claim", json={"ssot": r.json()["ssot"]}).content))
        n = z.read("word/numbering.xml").decode()
        assert "Times New Roman" not in n
        assert all('w:cs="David"' in lvl for lvl in re.findall(r"<w:lvl [^>]*>.*?</w:lvl>", n, re.S))
        x = z.read("word/document.xml").decode()
        phone = next(p for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S) if "פקס" in p and "טל:" in p)
        assert "<w:tab" not in phone.split("<w:r>", 1)[1]


    def test_whole_claim_in_david_without_theme_fonts(self):
        """16.12.2026: cause headings ("18. השלמת שכר") came out in Arial: the template's defaults
        pointed at the theme font (minorBidi = Arial) and Word let it win over the list's David."""
        import zipfile, io
        r = client.post("/calculate", json=create_valid_input())
        z = zipfile.ZipFile(io.BytesIO(client.post("/export/claim", json={"ssot": r.json()["ssot"]}).content))
        for part in ("word/document.xml", "word/styles.xml", "word/numbering.xml"):
            x = z.read(part).decode()
            fonts = re.findall(r"<w:rFonts\b[^>]*/>", x)
            assert fonts, part
            assert not re.search(r'w:(ascii|hAnsi|eastAsia)Theme=|w:cstheme=', x), part
            for f in fonts:
                assert all(f'w:{slot}="David"' in f for slot in ("ascii", "hAnsi", "eastAsia", "cs")), (part, f)
        n = z.read("word/numbering.xml").decode()
        assert all("<w:rFonts" in lvl for lvl in re.findall(r"<w:lvl [^>]*>.*?</w:lvl>", n, re.S))


class TestRemediesNumbering:
    def test_remedies_graded_when_not_fired(self):
        import zipfile, io
        d = create_valid_input()
        d["termination_reason"] = "resigned"
        d["claim_document"] = {"no_employment_notice": True}
        r = client.post("/calculate", json=d)
        x = zipfile.ZipFile(io.BytesIO(client.post("/export/claim", json={"ssot": r.json()["ssot"]}).content)) \
            .read("word/document.xml").decode()
        paras = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)
        txt = lambda p: "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))
        lvl = lambda p: (re.search(r'<w:ilvl w:val="(\d)"', p) or [None, None])[1]
        i = next(k for k, p in enumerate(paras) if txt(p).strip().startswith("סעדים כספיים"))
        assert txt(paras[i]).strip() == "סעדים כספיים:" and lvl(paras[i]) == "0"
        assert txt(paras[i + 1]).startswith("סך חובותיה") and lvl(paras[i + 1]) == "1"
        assert lvl(paras[i + 2]) == "2" and "<w:tab" not in paras[i + 2]


class TestBoughtPermit:
    """User 15.12.2026: "עבד באישור שקנה" — a work permit bought from a third party."""

    def _text(self, **cd):
        ssot = _computed_ssot(termination_reason="fired", claim_document=cd)
        return "\n".join(_paragraphs(_export(ssot)))

    def test_fact_sentence(self):
        text = self._text(work_permit="bought", payslips="received")
        assert ("במהלך כל תקופת העבודה הועסק התובע באישור עבודה שרכש בכספו מצד שלישי, "
                "ולא באישור עבודה מטעם הנתבעת.") in text

    def test_no_defendant_reports(self):
        text = self._text(work_permit="bought", payslips="received")
        assert 'מעיון בדו"חות אגף המת"ש' not in text
        assert 'דיווחה למשרד התמ"ת' not in text
        assert 'עפ"י אישור התמ"ת' not in text

    def test_payslips_stay_as_chosen(self):
        text = self._text(work_permit="bought", payslips="fictitious")
        assert "תלושי שכר פיקטיביים" in text

    def test_gender(self):
        text = self._text(work_permit="bought", payslips="received", plaintiff_gender="female")
        assert "הועסקה התובעת באישור עבודה שרכשה בכספה מצד שלישי" in text


class TestPartialMonthAverages:
    """User, 16.12.2026: monthly averages in the claim (hours a month, overtime hours a month)
    count a month the worker started or left in the middle in proportion to its employed days,
    not as a whole month and not left out."""

    def _ssot(self):
        data = create_valid_input()
        for key in ("employment_periods", "work_patterns", "salary_tiers"):
            for item in data[key]:
                item["start"] = "2023-01-16"
                item["end"] = "2023-06-12"
        data["termination_reason"] = "fired"
        response = client.post("/calculate", json=data)
        assert response.status_code == 200
        return response.json()["ssot"]

    def test_partial_months_weighted(self):
        ssot = self._ssot()
        months = ssot["month_aggregates"]
        assert any(m["employed_days"] < m["days_in_month"] for m in months)
        weights = {tuple(m["month"]): m["employed_days"] / m["days_in_month"] for m in months}
        total = sum(m["total_regular_hours"] + m["total_ot_hours"] for m in months) / sum(weights.values())
        regular = sum(m["total_regular_hours"] for m in months) / sum(weights.values())
        ps = _paragraphs(_export(ssot), avgs=True)
        scope = next(p for p in ps if p.startswith("על בסיס היקף עבודתו זה"))
        from app.export.claim_docx import num
        assert f"כ-{num(total)} שעות חודשיות" in scope
        assert f"מתוכן כ-{num(regular)} שעות המזכות" in scope
        ot = [m for m in ssot["rights_results"]["overtime"]["monthly_breakdown"] if m["ot_hours"] > 0]
        if ot:
            avg = sum(m["ot_hours"] for m in ot) / sum(weights[tuple(m["month"])] for m in ot)
            from app.export.claim_docx import num
            assert any(f"מדי חודש (כ-{num(avg, 1)} שעות נוספות)" in p for p in ps)


class TestTravelDaysExplained:
    """User, 16.12.2026: the travel cause says how the days were counted, by the plaintiff's pattern."""

    def _paras(self, periods=None, place="sites"):
        data = create_valid_input()
        data.update(industry="construction", termination_reason="fired", filing_date="2025-12-01",
                    claim_document={"lodging_place": place, "lodging_demand": "employer"} if periods else {})
        start, end = "2024-01-01", "2025-10-31"
        data["employment_periods"][0].update(start=start, end=end)
        data["work_patterns"][0].update(start=start, end=end, work_days=[0, 1, 2, 3, 4, 5])
        data["salary_tiers"][0].update(start=start, end=end)
        if periods:
            data["lodging_input"] = {"periods": [dict(id=f"l{i}", **p) for i, p in enumerate(periods)]}
        response = client.post("/calculate", json=data)
        assert response.status_code == 200
        ssot = response.json()["ssot"]
        ps = _paragraphs(_export(ssot))
        k = ps.index("דמי נסיעות:")
        end_i = next(i for i in range(k, len(ps)) if ps[i].startswith(('סה"כ', 'מצ"ב')))
        # one calculation line carries the amount itself (user, 21.12.2026)
        return [re.sub(r" בתוספת ריבית והצמדה כדין(?: ו/או הלנת שכר)?\.$", ";", x) for x in ps[k + 2:end_i]], ssot

    @staticmethod
    def _period(start="2024-01-01", end="2025-10-31", **kw):
        return {"start": start, "end": end, **kw}

    # user, 24.12.2026: every option is yellow, the lawyer leaves the one that fits
    LODGED = ("התובע הולן [בחצרי הנתבעת / במדור אשר ניתן לו על ידי הנתבעת] והיה שב לביתו "
              "[מדי שבוע (בימי חמישי) / מדי שבועיים / מדי חודש / מדי חודשיים].")

    def test_daily(self):
        lines, ssot = self._paras()
        days = ssot["rights_results"]["travel"]["grand_total_travel_days"]
        assert lines.pop(0) == "בהתאם לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה בסך 22.60 ₪ לכל יום עבודה."
        assert lines[0].startswith(f"בתקופת התביעה (22 חודשים) עבד התובע 6 ימים בשבוע, ובסה\"כ {days} ימי עבודה (כ-")
        assert "בניכוי" not in lines[0]
        assert lines[1] == f"{days} ימים * 22.60 ₪ = {money(days * 22.6)} ₪;"

    def test_twice_a_month(self):
        lines, _ = self._paras([self._period(pattern_type="monthly",
                                             visit_groups=[{"id": "g", "nights_per_visit": 13, "count": 2}])])
        assert lines == ["בהתאם לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה בסך 22.60 ₪ ליום נסיעה.",
                         self.LODGED, "בתקופת התביעה יצא התובע לביתו פעמיים בחודש, קרי 4 ימי נסיעה "
                         "בחודש (יציאה לביתו וחזרה לאתר), וסה\"כ:",
                         "4 ימי נסיעה * 22 חודשים = 88 ימים * 22.60 ₪ = 1,988.80 ₪;"]

    def test_twice_a_month_with_days_from_home(self):
        lines, ssot = self._paras([self._period(pattern_type="monthly",
                                                visit_groups=[{"id": "g", "nights_per_visit": 12, "count": 2}])])
        days = ssot["rights_results"]["travel"]["grand_total_travel_days"]
        lines = lines[2:]
        assert lines[1] == "4 ימי נסיעה * 22 חודשים = 88 ימים"
        assert lines[2] == f"ובנוסף, {days - 88} ימי עבודה שבהם לא לן התובע באתר ונסע מביתו, וסה\"כ:"
        assert lines[3] == f"88 ימים + {days - 88} ימים = {days} ימים * 22.60 ₪ = {money(days * 22.6)} ₪;"

    def test_every_two_months(self):
        lines, _ = self._paras([self._period(pattern_type="weekly", cycle_weeks=9,
                                             visit_groups=[{"id": "g", "nights_per_visit": 53, "count": 1}])])
        assert lines == ["בהתאם לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה בסך 22.60 ₪ "
                         "בעד יום הנסיעה לאתר ויום החזרה לביתו.", self.LODGED,
                         "בתקופת התביעה (22 חודשים) יצא התובע לביתו אחת ל-9 שבועות עבודה (כחודשיים), "
                         "ובסה\"כ 11 יציאות, וסה\"כ:",
                         "11 יציאות * 2 ימי נסיעה = 22 ימים * 22.60 ₪ = 497.20 ₪;"]

    def test_weekly(self):
        lines, _ = self._paras([self._period(pattern_type="weekly", cycle_weeks=1,
                                             visit_groups=[{"id": "g", "nights_per_visit": 5, "count": 1}])])
        lines = lines[2:]
        assert lines[0].endswith("לביתו פעם בשבוע, קרי 2 ימי נסיעה בשבוע (יציאה לביתו וחזרה לאתר), וסה\"כ:")
        assert re.fullmatch(r"2 ימי נסיעה \* \d+ שבועות = [\d,]+ ימים \* 22\.60 ₪ = [\d,.]+ ₪;", lines[1])

    def test_periods_one_line_each(self):
        lines, ssot = self._paras([self._period(end="2024-12-31", pattern_type="monthly",
                                                visit_groups=[{"id": "g", "nights_per_visit": 13, "count": 2}])])
        assert lines[0] == "בהתאם לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה בסך 22.60 ₪ ליום נסיעה."
        assert lines[1:3] == [self.LODGED, "משכך, זכאי התובע לדמי נסיעות כדלהלן:"]
        lines = lines[2:]
        assert lines[1] == ("מיום 01.01.2024 ועד יום 31.12.2024 (הולן באתר, יצא לביתו פעמיים בחודש): "
                            "4 ימי נסיעה * 12 חודשים = 48 ימים * 22.60 ₪ = 1,084.80 ₪;")
        assert lines[2].startswith("מיום 01.01.2025 ועד יום 31.10.2025 (נסע מביתו מדי יום, ")
        # no second appendix reference inside the cause (user, 16.12.2026)
        assert not any("נספח" in x for x in lines)
        total = sum(float(re.search(r"= ([\d,.]+) ₪;$", x).group(1).replace(",", "")) for x in lines[1:])
        per = {r["right_id"]: r for r in ssot["claim_summary"]["per_right"]}
        assert abs(total - float(per["travel"]["after_limitation"])) < 0.01


MONTHLY_BASE = r"כמפורט בסעיף \d+ לעיל, היה שכרו החודשי של התובע \(שכר יסוד למשרה מלאה\) כדלהלן:"


class TestUserLayout1612:
    """The user's edits of the claim of עאטף סלימאן (16.12.2026), as the layout of every claim."""

    @staticmethod
    def _xml():
        sh = lambda a, b: [{"start_time": a, "end_time": b}]  # noqa: E731
        br = [{"start_time": "12:00:00", "end_time": "12:30:00"}]
        rng = {"start": "2022-07-21", "end": "2023-10-07"}
        wp = {"id": "wp1", **rng, "work_days": [0, 1, 2, 3, 4, 5], "default_shifts": sh("07:00:00", "16:00:00"),
              "default_breaks": [], "per_day": {"0": {"shifts": sh("04:30:00", "21:00:00"), "breaks": br},
                                                "4": {"shifts": sh("04:30:00", "21:00:00"), "breaks": br},
                                                "5": {"shifts": sh("03:00:00", "16:00:00"), "breaks": br}}}
        tiers = [{"id": "st1", "start": "2022-07-21", "end": "2022-11-30", "amount": "35", "type": "hourly", "net_or_gross": "net"},
                 {"id": "st2", "start": "2022-12-01", "end": "2023-10-07", "amount": "36", "type": "hourly", "net_or_gross": "net"}]
        return _export(_computed_ssot(termination_reason="other_stop", employment_periods=[{"id": "ep1", **rng}],
                                      work_patterns=[wp], salary_tiers=tiers, filing_date="2024-06-01"))

    @pytest.fixture(scope="class")
    def xml(self):
        return self._xml()

    @staticmethod
    def _p(xml: str, start: str) -> str:
        return next(p for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
                    if "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)).startswith(start))

    def test_work_hours_list(self, xml):
        ps = [p for p in _paragraphs(xml) if p.strip()]
        k = ps.index("ככלל, עבד התובע שישה ימים בשבוע וכדלהלן:")
        assert ps[k + 1:k + 5] == [
            "ביום א' - מהשעה 04:30 ועד לשעה 21:00 כשבאמצע קיבל הפסקת אוכל בת חצי שעה (וסה\"כ 16 שעות);",
            "בימים ב'-ד' - מהשעה 07:00 ועד לשעה 16:00 (וסה\"כ 9 שעות בכל יום);",
            "ביום ה' - מהשעה 04:30 ועד לשעה 21:00 כשבאמצע קיבל הפסקת אוכל בת חצי שעה (וסה\"כ 16 שעות);",
            "ביום ו' - מהשעה 03:00 ועד לשעה 16:00 כשבאמצע קיבל הפסקת אוכל בת חצי שעה (וסה\"כ 12.5 שעות).",
        ]
        p = self._p(xml, "בימים ב'-ד' - ")
        assert '<w:ilvl w:val="1"' in p
        label = re.search(r"<w:r>(?:(?!</w:r>).)*בימים ב'-ד'</w:t></w:r>", p, re.S).group(0)
        assert re.search(r"<w:b\s*/>", label) and 'w:u w:val="single"' in label

    def test_overtime_averages_in_facts(self, xml):
        """User, 24.12.2026: the job scope alone, then the overtime of a month and under it a
        lettered item for each rate, which add up."""
        ps = [p for p in _paragraphs(xml, avgs=True) if p.strip()]
        k = next(i for i, p in enumerate(ps) if p.startswith("כך למעשה ביצע התובע כעניין שבשגרה"))
        assert ps[k - 1].startswith("על בסיס היקף עבודתו זה") and "÷" not in ps[k - 1]
        assert ps[k - 1].endswith("המזכות בשכר רגיל ומשכך עמד היקף המשרה של התובע על: 100%.")
        m = re.search(r"\(למעט חריגים\) שעות נוספות רבות מדי חודש \(כ-([\d.]+) שעות נוספות\) עבורן לא קיבל "
                      r"תוספת שכר כדין וכדלהלן:$", ps[k])
        a = re.fullmatch(r"שעות עבודתו המזכות בשכר בשיעור 125%: כ-([\d.]+);", ps[k + 1])
        b = re.fullmatch(r"שעות עבודתו המזכות בשכר בשיעור 150%: כ-([\d.]+)\.", ps[k + 2])
        assert abs(float(m[1]) - float(a[1]) - float(b[1])) < 0.06
        assert '<w:ilvl w:val="1"' in self._p(xml, ps[k + 1])

    def test_no_gross_lines(self, xml):
        """The gross lines per period (21.12.2026) are out: the claim sends to the appendix (user,
        23.12.2026, "השמט כפי שביקשתי")."""
        ps = [p for p in _paragraphs(xml) if p.strip()]
        assert not any(GROSS_LINE.match(p) for p in ps)

    def test_appendix_reference_ends_its_paragraph(self, xml):
        ps = [p for p in _paragraphs(xml) if p.strip()]
        k = next(i for i, p in enumerate(ps) if p.startswith("בין הצדדים הוסכם על שכר נטו"))
        # one paragraph, the reference on its own line at its end (user, 23.12.2026)
        assert ps[k].endswith("בכל שנת מס כמפורט בתחשיב התובע.")
        assert ps[k + 1] == 'מצ"ב תחשיב רלוונטי מסומן א\'.'

    def test_the_amount_ends_the_entitlement(self, xml):
        """No calculation lines in the cause; "תוספת התשלום" underlined, the amount bold (user, 24.12.2026)."""
        p = self._p(xml, "משכך, זכאי התובע להפרשי שכר בשיעור ")
        assert "31,356.77 ₪" in p and "w:right=" not in p
        amount = re.search(r"<w:r>(?:(?!</w:r>).)*31,356\.77 ₪</w:t></w:r>", p, re.S).group(0)
        assert re.search(r"<w:b\s*/>", amount) and 'w:u w:val="single"' in amount
        assert "164.6 שעות נוספות" not in xml

    def test_contributions_base_spelled_out(self, xml):
        ps = [p for p in _paragraphs(xml) if p.strip()]
        k = ps.index("הפרשות לפיצויים:")
        sec = ps[k:ps.index("חלף הפרשות לפנסיה:")]
        # one sub-item: how the monthly wage was reached (hours * hourly wage), then the months lines
        d = sec.index(next(x for x in sec if re.fullmatch(MONTHLY_BASE, x)))
        wages = {}
        for line in sec[d + 1:]:
            m = re.fullmatch(r"182 שעות \* ([\d.]+) ₪ = ([\d,.]+) ₪;", line)
            if not m:
                break
            assert abs(182 * float(m[1]) - float(m[2].replace(",", ""))) < 0.1, line  # hourly shown to 3 places
            wages[m[2]] = m[1]
        assert len(wages) >= 2
        # the user's wording (hand edit of a real claim, 21.12.2026)
        i = sec.index("משכך, שכר היסוד הכולל של התובע בכל תקופת עבודתו, הרלוונטית לרכיב תביעה זה, היה כדלהלן:")
        assert i == d + 1 + len(wages)
        rows = []
        for line in sec[i + 1:]:
            m = re.fullmatch(r"(?:חודש אחד|([\d.]+) חודשים) \* ([\d,.]+) ₪ \* 100% = ([\d,.]+) ₪;", line)
            if not m:
                break
            months, sal, b = float(m[1] or 1), float(m[2].replace(",", "")), float(m[3].replace(",", ""))
            assert abs(sal * months - b) < 1.0, line
            assert m[2] in wages, line  # every wage in the lines is derived above
            rows.append(b)
        assert len(rows) >= 2
        total = sec[i + 1 + len(rows)]
        assert re.fullmatch(r'סה"כ: ([\d,.]+) ₪\.', total)
        assert sec[i + 2 + len(rows)] == "לפיכך, זכאי התובע להפרשות לפיצויים כדלהלן:"
        # contributions only: interest and linkage, no severance delay (user, 24.12.2026)
        assert re.fullmatch(r"[\d,.]+ ₪ \* 6% = [\d,.]+ ₪, בתוספת ריבית והצמדה כדין\.", sec[i + 3 + len(rows)])

    def test_recreation_days_times_day_value_each_year(self, xml):
        lines = [p for p in _paragraphs(xml) if p.startswith("שנת עבודה")]
        assert lines and all(re.search(r"\* [\d,.]+ ₪(?:\)\])? = [\d,.]+ ₪;$", x) for x in lines)
        assert not any("1 ימים" in x for x in lines)


class TestFormulaPerCause:
    """User, 17.12.2026: every cause shows its wage (daily / monthly, with the hours * hourly wage
    behind it) and the formula, with the values of the Excel appendix."""

    @pytest.fixture(scope="class")
    def ps(self):
        tiers = [{"id": "st1", "start": "2020-03-01", "end": "2021-12-31", "amount": "40", "type": "hourly", "net_or_gross": "gross"},
                 {"id": "st2", "start": "2022-01-01", "end": "2023-06-30", "amount": "45", "type": "hourly", "net_or_gross": "gross"}]
        ssot = _computed_ssot(termination_reason="fired", salary_tiers=tiers,
                              employment_periods=[{"id": "ep1", "start": "2020-03-01", "end": "2023-06-30"}],
                              work_patterns=[{**create_valid_input()["work_patterns"][0], "start": "2020-03-01"}])
        return [p for p in _paragraphs(_export(ssot)) if p.strip()]

    @staticmethod
    def _value(expr: str) -> float:
        e = re.sub(r"\([\d.]+ שעות \* [\d.,]+ ₪\)", "", expr).replace("יום אחד", "1").replace("(שנה מלאה)", "")
        # the words that say where a number comes from (user, 21.12.2026)
        e = re.sub(r" בפועל בשנת \d{4}", "", e)
        e = re.sub(r"\((?:חודש אחד|\d+ חודשים) מתוך 12\)", "", e)
        # a partial vacation year: the whole days after the part of a day is dropped (user, 20.12.2026)
        e = re.sub(r"\([^()]*ובהשמטת חלק היום: ([\d.]+) ימים\)", r"\1", e).replace("÷", "/")
        e = re.sub(r"([\d.]+)%", lambda m: str(float(m[1]) / 100), e)
        return eval(re.sub(r"[^\d.*/+() ]", " ", e.replace(",", "")))

    def _check(self, line: str) -> None:
        m = re.match(r"^(?:[^:=]*: )?(.*) = ([\d,]+\.\d\d) ₪", line)
        assert m and self._value(m[1].strip("[]")) == pytest.approx(float(m[2].replace(",", "")), abs=0.05), line

    def test_severance_wage_years_scope(self, ps):
        line = next(p for p in ps if p.startswith("8,190.00 ₪ (182 שעות * 45.00 ₪) * "))
        assert re.match(r"8,190\.00 ₪ \(182 שעות \* 45\.00 ₪\) \* [\d.]+ שנים \* 100% = ", line), line
        self._check(line)
        assert "22 חוד' * 7,280.00 ₪ (182 שעות * 40.00 ₪) * 100% = 160,160.00 ₪;" in ps

    def test_pension_base_with_hourly_wage(self, ps):
        k = next(i for i, x in enumerate(ps) if re.fullmatch(MONTHLY_BASE, x))
        assert ps[k + 1:k + 3] == ["182 שעות * 40.00 ₪ = 7,280.00 ₪;", "182 שעות * 45.00 ₪ = 8,190.00 ₪;"]
        assert "22 חודשים * 7,280.00 ₪ * 100% = 160,160.00 ₪;" in ps

    def test_vacation_days_share_daily_wage(self, ps):
        lead = next(p for p in ps if p.startswith("בהתאם לחוק ובהתאם לתקופת ולהיקף עבודת התובע זכאי הוא ל-"))
        assert lead.endswith(" ימי חופשה וכדלהלן:")
        k = ps.index(lead)
        lines = ps[k + 1:k + 5]
        assert len(lines) == 4 and "שנת 2021: (12 ימים * 220 ימי עבודה בפועל בשנת 2021 ÷ 240 ימי עבודה בשנה מלאה = 11 ימים, ובהשמטת חלק היום: 11 ימים) * 378.00 ₪ (8.4 שעות * 45.00 ₪) = 4,158.00 ₪;" in lines or "שנת 2021: 12 ימים * 378.00 ₪ (8.4 שעות * 45.00 ₪) = 4,536.00 ₪;" in lines
        for line in lines:
            self._check(line)

    def test_recreation_days_share_scope_value(self, ps):
        lead = next(p for p in ps if p.startswith("אשר על כן, זכאי התובע לפדיון ימי הבראה"))
        assert lead.endswith("(ימי הבראה לפי ותק * חלק השנה * היקף משרה * ערך יום):")
        lines = [p for p in ps if p.startswith("שנת עבודה ")]
        # a whole year: no share of the year (user, 21.12.2026)
        assert "שנת עבודה 2 (01.03.2021-28.02.2022): 6 ימים * 100% * 378.00 ₪ = 2,268.00 ₪;" in lines
        for line in lines:
            self._check(line)

    def test_holidays_days_daily_wage(self, ps):
        assert "שנת 2021: 8 ימים * 336.00 ₪ (8.4 שעות * 40.00 ₪) = 2,688.00 ₪;" in ps

    @staticmethod
    def _doc(**kw):
        import xml.etree.ElementTree as ET
        ssot = _long_ssot(kw.pop("term", "fired"), kw.pop("industry", "general"))
        ssot["input"]["claim_document"] = kw or {"payslips": "fictitious"}
        z = zipfile.ZipFile(io.BytesIO(client.post("/export/claim", json={"ssot": ssot}).content))
        return ET.fromstring(z.read("word/document.xml"))

    @staticmethod
    def _walk(root):
        W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        out, n, sub, marks = [], 0, 0, {}
        for p in root.iter(W + "p"):
            num = p.find(f"{W}pPr/{W}numPr")
            lvl = None
            if num is not None and num.find(W + "numId") is not None and num.find(W + "numId").get(W + "val") == "1":
                il = num.find(W + "ilvl")
                lvl = il.get(W + "val") if il is not None else "0"
                if lvl == "0":
                    n, sub = n + 1, 0
                elif lvl == "1":
                    sub += 1
            text = "".join(t.text or "" for t in p.iter(W + "t")).strip()
            for b in p.iter(W + "bookmarkStart"):
                marks[b.get(W + "name")] = n
            refs = [(f.get(W + "instr").split()[1], "".join(t.text or "" for t in f.iter(W + "t")))
                    for f in p.iter(W + "fldSimple") if " REF " in f.get(W + "instr", "")]
            out.append((n, lvl, sub, text, refs))
        return out, marks

    @pytest.mark.parametrize("industry", ["general", "construction"])
    def test_every_ref_shows_its_targets_number(self, industry):
        rows, marks = self._walk(self._doc(industry=industry))
        refs = [r for row in rows for r in row[4]]
        assert len(refs) >= 5
        for name, shown in refs:
            assert str(marks[name]) == shown, (name, shown)

    def test_targets_by_substance(self):
        rows, _ = self._walk(self._doc())
        num = lambda pred: next(r[0] for r in rows if r[1] == "0" and pred(r[3]))
        unpaid = num(lambda t: t.startswith('מעבר לשכר הנ"ל'))
        stop = num(lambda t: t == "הפסקת העבודה:")
        texts = [r[3] for r in rows]
        assert any(t.startswith(f"כמפורט בסעיף {unpaid} לעיל, לא שילמה הנתבעת") for t in texts)
        assert any(t.startswith(f"כמפורט בסעיף {stop} לעיל, פוטר התובע") for t in texts)
        # pension: the framework item on the pension order, with its letter
        fw = num(lambda t: t.startswith("המסגרת הנורמטיבית"))
        item = next(r for r in rows if r[0] == fw and r[1] == "1" and "תגמולים" in r[3])
        from app.export.excel_appendix import hebrew_letter
        assert any(t.startswith(f"בהתאם לאמור בסעיף {fw} {hebrew_letter(item[2])} דלעיל, היה על הנתבעת") for t in texts)
        assert not any("כאמור לעיל, לא שילמה" in t for t in texts)


class TestContributionMonthsFollowEligibility:
    """The pension cause counts a month's entitled share (waiting period, age) like the pension
    module, as the severance contributions do (user's real case, 21.12.2026: 9.2258 vs 8.5806)."""

    def test_pension_and_severance_same_months(self):
        sh = [{"start_time": "07:00:00", "end_time": "16:00:00"}]
        rng = {"start": "2022-07-21", "end": "2023-10-07"}
        wp = {"id": "wp1", **rng, "work_days": [0, 1, 2, 3, 4, 5], "default_shifts": sh, "default_breaks": [], "per_day": {}}
        tiers = [{"id": "st1", **rng, "amount": "36", "type": "hourly", "net_or_gross": "net"}]
        pd = {"id_number": "1", "first_name": "a", "last_name": "b", "birth_year": 2002}
        ssot = _computed_ssot(termination_reason="resigned", employment_periods=[{"id": "ep1", **rng}],
                              work_patterns=[wp], salary_tiers=tiers, filing_date="2026-12-21",
                              personal_details=pd, right_specific_inputs={"pension": {"insured_at_start": False}})
        ps = [p for p in _paragraphs(_export(ssot)) if p.strip()]
        lines = [p for p in ps if re.match(r"[\d.]+ חודשים \* [\d,.]+ ₪ \* 100% = ", p)]
        assert len(lines) == 2 and all(p.startswith("8.5806 חודשים") for p in lines)
        pension = next(p for p in ps if re.match(r"[\d,.]+ ₪ \* 6\.5% = ", p))
        amount = float(pension.split(" = ")[1].split(" ₪")[0].replace(",", ""))
        per = next(r for r in ssot["claim_summary"]["per_right"] if r["right_id"] == "pension")
        assert abs(amount - per["after_deductions"]) < 0.01


def test_hours_full_version_paragraph():
    """צופאן (21.12.2026): the client's full version of his hours, entered on its low side, is
    stated after the hours detail; nothing else changes (and no paragraph when empty)."""
    from tests.test_claim_consistency import _calc, _paras
    from tests.qa_cases import REGRESSION_CASES
    from app.export.claim_docx import build_claim_docx_checked
    case = dict(next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"] == "employment length: two salary periods"))
    plain = _paras(build_claim_docx_checked(_calc(case))[0])
    assert not any(p.startswith("יצוין, כי לגרסת התובע") for p in plain)
    case["claim_document"] = {**case["claim_document"],
                              "hours_full_version": "לכל הפחות 1-2 ימים בשבוע עבד עד השעה 20:00-22:00."}
    paras = _paras(build_claim_docx_checked(_calc(case))[0])
    want = ("יצוין, כי לגרסת התובע, לכל הפחות 1-2 ימים בשבוע עבד עד השעה 20:00-22:00. לצרכי התביעה חושבו "
            "זכויות התובע על הצד הנמוך, על בסיס שעות העבודה המפורטות לעיל.")
    assert want in paras
    i = paras.index(want)
    assert paras[i - 1].startswith(("כך למעשה ביצע התובע", "ככלל, עבד התובע"))
    assert len(paras) == len(plain) + 1


@pytest.mark.parametrize("case", [c for c in __import__("tests.qa_cases", fromlist=["x"]).REGRESSION_CASES
                                  if c["case_metadata"]["case_name"].startswith("net wage grossed up")],
                         ids=lambda c: c["case_metadata"]["case_name"])
def test_net_gross_up_one_layout(case):
    """22.12.2026, חמאיל: one layout for a net wage grossed up by brackets, whatever the number of
    wages: the net in the facts, one sentence to the appendix, gross values per tax year."""
    ssot = client.post("/calculate", json=case).json()["ssot"]
    paras = [p for p in _paragraphs(_export(ssot)) if p.strip()]
    text = "\n".join(paras)
    # the lead in the net agreement paragraph (23.12.2026), or its own paragraph below the minimum
    assert any(p.endswith("בכל שנת מס כמפורט בתחשיב התובע.") for p in paras)
    _no_gross_steps(text)
    # a wage's tax years are not named after periods the facts never defined
    if len(case["salary_tiers"]) == 1:
        assert not any(GROSS_LINE.match(p) and p.startswith("התקופה") for p in paras)



class TestHolidayHours:
    """Hours worked on a holiday are named as such, not only "ביום המנוחה" (24.12.2026)."""

    def _text(self, work_days, on_holidays, industry="general"):
        from tests.qa_cases import _period_case
        c = _period_case("2022-03-01", "2023-12-31", wage=45, wage_type="hourly", industry=industry, worked_on_holidays=on_holidays)
        c["work_patterns"][0].update(work_days=work_days, default_shifts=[{"start_time": "07:00:00", "end_time": "18:00:00"}])
        r = client.post("/calculate", json=c)
        assert r.status_code == 200
        return "\n".join(_paragraphs(_export(r.json()["ssot"]), avgs=True))

    def test_holidays_only(self):
        text = self._text([0, 1, 2, 3, 4], True, "cleaning")
        assert re.search(r"שעות עבודתו הנוספות בחג המזכות בשכר בשיעור 175%: כ-[\d.]+;\nשעות עבודתו הנוספות בחג "
                         r"המזכות בשכר בשיעור 200%: כ-[\d.]+\.", text)
        assert "(בין היתר גם בגין עבודה בחג)" in text
        assert "תשלום בעד שעות נוספות ועבודה בחג: " in text
        assert "ביום המנוחה ובחג" not in text

    def test_rest_days_and_holidays(self):
        text = self._text([0, 1, 2, 3, 4, 6], True)
        assert "שעות עבודתו הנוספות ביום המנוחה ובחג המזכות בשכר בשיעור" in text
        assert "(בין היתר גם בגין עבודה ביום המנוחה השבועית ובחג)" in text

    def test_rest_days_only_stay_as_they_were(self):
        text = self._text([0, 1, 2, 3, 4, 6], False)
        assert "שעות עבודתו הנוספות ביום המנוחה המזכות בשכר בשיעור" in text
        assert "(בין היתר גם בגין עבודה ביום המנוחה השבועית)" in text and "ובחג" not in text


class TestFreeTextAndReferences:
    """Free text that starts like the claim's own paragraphs never becomes a reference's target, and
    every number counts it (user, 24.12.2026)."""

    TEXT = ("התובע עבד באתרי בנייה.\nשכרו של התובע שולם במזומן.\nככלל, עבד התובע גם בשטח.\n"
            "כך למעשה ביצע התובע עבודות קשות.\nמעבר לשכר הנ\"ל לא קיבל התובע ארוחות.")

    @pytest.mark.parametrize("net", ["net", "gross"])
    def test_every_reference(self, net):
        from tests.qa_cases import _period_case
        c = _period_case("2022-03-01", "2023-12-31", wage=45, wage_type="hourly", net_or_gross=net)
        c["work_patterns"][0]["default_shifts"] = [{"start_time": "07:00:00", "end_time": "18:00:00"}]
        c.setdefault("claim_document", {}).update(work_conditions=self.TEXT, additional_facts="התובע נפגע בעבודה.\nהתובע פנה לנתבעת.")
        root = ET.fromstring(_export(client.post("/calculate", json=c).json()["ssot"]))
        W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        of = lambda p: "".join(t.text or "" for t in p.iter(W + "t")).strip()
        n, at, refs = 0, {}, []
        for p in root.iter(W + "p"):
            lvl, num = p.find(f"{W}pPr/{W}numPr/{W}ilvl"), p.find(f"{W}pPr/{W}numPr/{W}numId")
            if num is not None and num.get(W + "val") == "1" and (lvl is None or lvl.get(W + "val") == "0"):
                n += 1
            at.update({b.get(W + "name"): (n, of(p)) for b in p.iter(W + "bookmarkStart")})
            refs += [(f.get(W + "instr").split()[1], of(f), of(p)) for f in p.iter(W + "fldSimple")]
        assert len(refs) > 6
        for name, shown, _ in refs:
            assert str(at[name][0]) == shown and at[name][1] not in self.TEXT.split("\n")
        hours, overtime = [at[name][1] for name, _, t in refs if t.endswith("שעות נוספות בחודש.")]
        assert hours.startswith("ככלל, עבד התובע חמישה") and overtime.startswith("כך למעשה ביצע התובע כעניין שבשגרה")
