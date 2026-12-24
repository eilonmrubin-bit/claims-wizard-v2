"""The user's section-by-section wording of 24.12.2026, on several kinds of workers and defendants."""

import re

import pytest
from fastapi.testclient import TestClient

from app import preferences
from app.main import app
from tests.qa_cases import _period_case
from tests.test_claim_export import _paragraphs

client = TestClient(app)


def _case(claim=None, wage=("45", "hourly", "gross"), **over) -> dict:
    data = _period_case("2022-07-21", "2023-10-07", termination_reason="other_stop", filing_date="2026-12-24")
    amount, kind, net = wage
    data["salary_tiers"] = [{"id": "s", "start": "2022-07-21", "end": "2023-10-07", "amount": amount, "type": kind,
                             "net_or_gross": net}]
    data["claim_document"].update({"payslips": "none", **(claim or {})})
    data.update(over)
    return data


def _docs(data: dict) -> tuple[list[str], str, dict]:
    r = client.post("/calculate", json=data)
    assert r.status_code == 200, r.text
    ssot = r.json()["ssot"]
    import io
    import zipfile
    x = client.post("/export/claim", json={"ssot": ssot})
    assert x.status_code == 200, x.text
    xml = zipfile.ZipFile(io.BytesIO(x.content)).read("word/document.xml").decode()
    return _paragraphs(xml), xml, ssot


def _section(paras: list[str], start: str) -> list[str]:
    i = next(k for k, p in enumerate(paras) if p.startswith(start) and len(p) < 40 and "₪" not in p)
    return paras[i:next(k for k in range(i + 1, len(paras)) if paras[k].startswith('מצ"ב'))]


def test_uninsured_worker_contributions_for_the_months_the_order_covers():
    paras, _, _ = _docs(_case())
    for head, what, rate in (("הפרשות לפיצויים:", "פיצויים", "6%"), ("חלף הפרשות לפנסיה:", "פנסיה", "6.5%")):
        sec = _section(paras, head)
        assert sum("להפקיד לקרן פנסיה" in p for p in sec) == 1
        assert any(f"בשיעור של {rate} כחלק מעביד" in p for p in sec)
        # 21.01.2023 (after six months) to 07.10.2023 = 11/31 + 8 + 7/31
        assert any("לא היה מבוטח" in p and f"הפרשות ל{what} בגין תקופה של 8.5806 חודשים בלבד" in p for p in sec), sec


def test_a_wage_above_the_average_wage_shows_the_ceiling_and_the_months_worked():
    paras, _, _ = _docs(_case(wage=("16000", "monthly", "gross")))
    for head in ("הפרשות לפיצויים:", "חלף הפרשות לפנסיה:"):
        sec = _section(paras, head)
        lines = [p for p in sec if re.match(r"[\d.]+ חודשים \*", p)]
        # the last month, a part of a month, is below the ceiling
        assert len(lines) == 2 and "(השכר הממוצע במשק, תקרת ההפרשה לפי צו ההרחבה)" in lines[0]
        assert abs(sum(float(p.split()[0]) for p in lines) - 8.5806) < 0.001
        assert any("8.5806 חודשים בלבד" in p for p in sec)


@pytest.mark.parametrize("industry", ["construction", "agriculture"])
def test_industry_order_writes_the_deposit_duty_once_and_refers_to_its_own_rule(industry):
    paras, _, _ = _docs(_case(industry=industry))
    rules = paras[paras.index("המסגרת הנורמטיבית:") + 1:]
    letter = {what: "אבגדהוזחט"[next(k for k, p in enumerate(rules) if key in p and "היה על הנתבעת להפריש" in p)]
              for what, key in (("sev", "לרכיב הפיצויים"), ("pen", "לתגמולים"))}
    duty = [p for p in paras if "להפקיד לקרן פנסיה" in p]
    assert len(duty) == 2
    assert f" {letter['sev']}' דלעיל" in duty[0] and f" {letter['pen']}' דלעיל" in duty[1]


@pytest.mark.parametrize("payslips, ground", [
    ("none", "[הנתבעת לא מסרה לתובע תלושי שכר במהלך כל תקופת עבודתו]"),
    ("fictitious", "[הנתבעת מסרה לתובע תלושי שכר פיקטיביים אשר לא שיקפו את שכרו ו/או את תקופת עבודתו בשירותה]"),
])
def test_section_26_ground_is_yellow(payslips, ground):
    paras, xml, _ = _docs(_case({"payslips": payslips}))
    assert any(re.fullmatch(rf"כמפורט בסעיף \d+ לעיל, {re.escape(ground)}, בניגוד להוראות סעיף 24\(א\) לחוק\.", p)
               for p in paras)
    run = next(r for r in re.findall(r"<w:r[ >].*?</w:r>", xml, re.S) if ground in r)
    assert 'w:highlight w:val="yellow"' in run


def test_male_defendant_and_female_plaintiff():
    """User, 24.12.2026: "אם מדובר בנתבע אז להתאים את הגוף בהתייחס לזכר"."""
    lodging = {"periods": [{"id": "l", "start": "2022-07-21", "end": "2023-10-07", "pattern_type": "weekly",
                            "cycle_weeks": 9, "visit_groups": [{"id": "g", "nights_per_visit": 40, "count": 1}]}]}
    paras, _, _ = _docs(_case({"defendant_gender": "male", "plaintiff_gender": "female", "lodging_place": "sites",
                               "payslips": "fictitious", "no_employment_notice": True},
                              industry="agriculture", lodging_input=lodging))
    text = "\n".join(paras)
    assert not re.search(r"נתבעת|(?<![א-ת])(?:שילמה|מסרה|העסיקה|בשירותה)(?![א-ת])", text)
    assert "[הנתבע מסר לתובעת תלושי שכר פיקטיביים אשר לא שיקפו את שכרה ו/או את תקופת עבודתה בשירותו]" in text
    assert "התובעת הולנה [בחצרי הנתבע / במדור אשר ניתן לה על ידי הנתבע] והייתה שבה לביתה" in text
    assert "יצאה התובעת לביתה" in text and "תלויות בתובעת או בנתבע" in text
    assert "(שכרו הרגיל בתקופה זו)" not in text


def test_new_client_claims_the_notice_law_unless_a_notice_was_given():
    seed = lambda claim: preferences.seed_new_client({"claim_document": claim})["claim_document"]  # noqa: E731
    assert seed({})["no_employment_notice"] is True
    assert seed({"no_employment_notice": False})["no_employment_notice"] is False
    assert seed({"contract_hebrew_only": True})["no_employment_notice"] is False


def test_yearly_lines_brackets_only_for_two_calculations_and_the_year_underlined():
    paras, xml, _ = _docs(_case())
    years = [p for p in paras if p.startswith("שנת עבודה ")]
    assert years and all(("): [(" in p) == (p.count("ימים *") > 1) for p in years)
    label = next(r for r in re.findall(r"<w:r[ >].*?</w:r>", xml, re.S) if "שנת עבודה 2 (" in r)
    assert "<w:u " in label
