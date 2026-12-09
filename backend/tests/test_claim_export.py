"""Tests for the statement-of-claim export (POST /export/claim)."""

import io
import re
import zipfile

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


class TestFramework:
    """Normative framework: construction text only for construction (user, 09.12.2026)."""

    def test_other_industry_gets_placeholder(self):
        text = _text(_export(_computed_ssot(termination_reason="fired", industry="general")))
        assert "[המסגרת הנורמטיבית]" in text
        assert "צווי ההרחבה בענף הבניה" not in text
        assert "שכר נטו" not in text

    def test_construction_keeps_text_without_net_salary_paragraphs(self):
        ssot = _computed_ssot(termination_reason="fired", industry="construction")
        text = _text(_export(ssot))
        assert "[המסגרת הנורמטיבית]" not in text
        assert "צווי ההרחבה בענף הבניה ועבודות ציבוריות" in text
        assert "משסוכם על דרך תשלום של שכר נטו" not in text
        assert "בשיעור כולל 12% עבור פנסיה" not in text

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


class TestNetSalaryParagraphs:
    """Net-salary paragraphs only when the case claims the employee share (user, 09.12.2026)."""

    def _framework(self, industry):
        data = create_valid_input()
        toggles = dict(data.get("right_toggles") or {})
        toggles["pension"] = {**toggles.get("pension", {}), "net_salary": True}
        ssot = _computed_ssot(termination_reason="fired", industry=industry, right_toggles=toggles)
        return _paragraphs(_export(ssot))

    def test_construction_net_salary_rate(self):
        paras = self._framework("construction")
        assert any(p.startswith("התובע יטען כי משסוכם על דרך תשלום של שכר נטו") for p in paras)
        line = next(p for p in paras if p.startswith("משכך, זכאי היה התובע להפרשה בשיעור כולל"))
        assert "13.1% עבור פנסיה ו-2.5% עבור קרן השתלמות" in line

    def test_other_industry_net_salary_without_training_fund(self):
        paras = self._framework("general")
        assert "[המסגרת הנורמטיבית]" in paras
        line = next(p for p in paras if p.startswith("משכך, זכאי היה התובע להפרשה בשיעור כולל"))
        assert line.strip() == "משכך, זכאי היה התובע להפרשה בשיעור כולל 12.5% עבור פנסיה."
