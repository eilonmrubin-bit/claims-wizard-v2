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
        assert any(f"בשיעור של {rate} כחלק המעסיק" in p for p in sec)
        # 21.01.2023 (after six months) to 07.10.2023 = 11/31 + 8 + 7/31
        assert any("לא היה מבוטח" in p and f"הפרשות ל{what} בגין תקופה של 8.5806 חודשים בלבד" in p for p in sec), sec


@pytest.mark.parametrize("wage", ["12000", "16000", "40000"])
@pytest.mark.parametrize("reason", ["resigned", "fired"])
def test_a_wage_above_the_average_wage_shows_the_ceiling_and_the_months_worked(wage, reason):
    """The ceiling of a month worked in part is the same part, with the detail (user, 24.12.2026)."""
    c = _case(wage=(wage, "monthly", "gross"))
    c["termination_reason"] = reason
    paras, _, ssot = _docs(c)
    lines = [p for p in paras if re.match(r"8\.5806 (חודשים|חוד') \* 11,870\.00 ₪ \* 100% = 101,852\.26 ₪", p)]
    assert len(lines) == 2  # pension, and severance (fired: in the alternative)
    note = ("(השכר הממוצע במשק, תקרת ההפרשה לפי צו ההרחבה; בחודש עבודה חלקי התקרה יחסית: "
            "חודש 10.2023 – 7 ימים מתוך 31)")
    assert all(note in p for p in lines)
    last = ssot["rights_results"]["pension"]["months"][-1]
    assert last["wage_ceiling"] == 11870 and last["wage_ceiling_days"] == 7
    assert last["base_value"] == pytest.approx(11870 * 7 / 31 * 0.065)
    # the Excel appendix: the month in part on a row of its own; its sums are checked in the export
    x = client.post("/export/excel", json={"ssot": ssot})
    assert x.status_code == 200, x.text
    import io

    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(x.content))
    for name in ("פנסיה", "פיצויי פיטורין") if reason == "resigned" else ("פנסיה",):
        rows = [[v for v in r if v is not None] for r in wb[name].iter_rows(values_only=True)]
        assert any(11870 in r and any(isinstance(v, float) and abs(v - 7 / 31) < 1e-9 for v in r) for r in rows), name
        assert any("10.2023 – 7 ימים מתוך 31" in str(v) for r in rows for v in r), name


def test_a_part_of_a_month_below_its_ceiling_is_not_capped():
    paras, _, ssot = _docs(_case(wage=("11000", "monthly", "gross")))
    assert not any("תקרת ההפרשה" in p for p in paras)
    assert all(m["wage_ceiling"] is None for m in ssot["rights_results"]["pension"]["months"])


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


@pytest.mark.parametrize("gender", ["female", "male"])
def test_every_unpaid_right_refers_to_its_paragraph(gender):
    """A man as the defendant: "לא שילם" kept the bare "כאמור לעיל"."""
    c = _case()
    c["claim_document"]["defendant_gender"] = gender
    lines = [p for p in _docs(c)[0] if "כל תשלום עבור" in p and not p.startswith("מעבר לשכר")]
    assert len(lines) > 4
    assert all(re.match(r"(כמפורט בסעיף \d+ לעיל|הנתבע)", p) for p in lines), lines
