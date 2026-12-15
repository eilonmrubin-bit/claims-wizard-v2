"""The defendant in the statement of claim: a company, a man or a woman (user, 15.12.2026).

Detected from the name and the id number unless chosen by hand in the form; the whole claim
follows (נתבעת/נתבע, every verb and pronoun), and the header says ח.פ or ת.ז.
"""

import pytest
from fastapi.testclient import TestClient

from app.export.defendant_type import detect, resolve
from app.main import app
from tests.test_claim_export import _computed_ssot, _export, _paragraphs

client = TestClient(app)


@pytest.mark.parametrize("name,id_number,kind", [
    ('א.ב. בנייה בע"מ', "", "company"),
    ("חברת השמירה הצפונית", "", "company"),
    ("עמותת עזר", "", "company"),
    ("ש.ב. שיפוצים (2008)", "", "company"),
    ("משק השרון", "514000000", "company"),        # registrar number
    ("דור סמבל", "", "male"),
    ("דור סמבל", "034567891", "male"),
    ("סמבל דור", "", "male"),                    # surname first
    ("יעל כהן", "", "female"),
    ("מוחמד חלבי", "", "male"),
    ("טל לוי", "", "person"),                    # used for both genders
    ("זקוקו", "034567891", "person"),            # ת.ז, unknown first name
    ("זקוקו", "", None),
])
def test_detect(name, id_number, kind):
    assert detect(name, id_number).kind == kind


def test_resolve_choice_beats_detection():
    t = resolve({"name": "דור סמבל", "kind": "company"})
    assert t.company and t.female
    t = resolve({"name": 'א.ב. בע"מ', "kind": "female"})
    assert not t.company and t.female


def test_resolve_older_files():
    """A gender chosen by hand in an older version still counts."""
    assert not resolve({"name": 'א.ב. בע"מ'}, "male").female
    t = resolve({"name": "יעל כהן"}, "female")
    assert t.female and not t.company
    t = resolve({"name": "זקוקו"}, "female")
    assert t.female and t.company


def test_resolve_undetected():
    assert resolve({"name": "זקוקו"}).company                         # the template's default
    assert not resolve({"name": "זקוקו"}, role="owner").female         # shareholder/manager
    assert not resolve({"name": "טל לוי"}).female and not resolve({"name": "טל לוי"}).company


def test_detect_endpoint():
    r = client.post("/defendant/detect", json={"name": "דור סמבל", "id_number": ""})
    assert r.json() == {"kind": "male", "basis": "first_name"}
    assert client.post("/defendant/detect", json={}).json() == {"kind": None, "basis": None}


def _claim(defendant: dict, **cd) -> list[str]:
    ssot = _computed_ssot(termination_reason="fired", defendant_details=defendant,
                          claim_document={"payslips": "fictitious", "work_permit": "with", **cd})
    return [p for p in _paragraphs(_export(ssot)) if p.strip()]


# Feminine forms of the defendant anywhere in the claim (verbs, pronouns, the noun itself)
FEMININE = ("הנתבעת", "שילמה", "הפרישה", "פיטרה", "העסיקה", "הנפיקה", "מסרה", "דיווחה", "רשמה",
            "בשירותה", "חובותיה", "לחייבה", "חיוביה", "מטעמה", "נטלה", "עצמה", "הפחיתה")


class TestPrivateMan:
    """Screenshot 15.12.2026: "דור סמבל" came out "פיטרה הנתבעת"."""

    def test_whole_claim_masculine(self):
        ps = _claim({"name": "דור סמבל", "id_number": "034567891", "address": "חיפה"})
        text = "\n".join(ps)
        assert "אז פיטר הנתבע את התובע" in text
        assert "בשירות הנתבע" in text
        assert any(p.strip() == "הנתבע" for p in ps)
        for p in ps:
            for w in FEMININE:
                assert f" {w} " not in f" {p} ".replace(".", " ").replace(",", " "), (w, p)

    def test_header_says_id_number(self):
        ps = _claim({"name": "דור סמבל", "id_number": "034567891"})
        assert any(p.strip() == "דור סמבל ת.ז 034567891" for p in ps)

    def test_unfilled_id_placeholder(self):
        ps = _claim({"name": "דור סמבל"})
        assert any(p.strip() == "דור סמבל ת.ז [ת.ז הנתבע]" for p in ps)


class TestPrivateWoman:
    def test_feminine_with_id_number(self):
        ps = _claim({"name": "יעל כהן", "id_number": "034567891"})
        assert any(p.strip() == "יעל כהן ת.ז 034567891" for p in ps)
        assert "אז פיטרה הנתבעת את התובע" in "\n".join(ps)


class TestCompany:
    def test_company_unchanged(self):
        ps = _claim({"name": 'א.ב. בנייה בע"מ', "id_number": "514000000"})
        assert any(p.strip() == 'א.ב. בנייה בע"מ ח.פ 514000000' for p in ps)
        assert "אז פיטרה הנתבעת את התובע" in "\n".join(ps)

    def test_choice_in_form_wins(self):
        ps = _claim({"name": "דור סמבל", "kind": "company"})
        assert "אז פיטרה הנתבעת את התובע" in "\n".join(ps)


class TestSeveral:
    def test_private_employer_and_woman_manager(self):
        ssot = _computed_ssot(termination_reason="fired",
                              defendant_details={"name": "דור סמבל", "id_number": "034567891"},
                              additional_defendants=[{"name": "יעל סמבל", "id_number": "023456789", "role": "owner"}])
        ps = [p.strip() for p in _paragraphs(_export(ssot)) if p.strip()]
        assert "1. דור סמבל ת.ז 034567891" in ps
        assert "2. יעל סמבל ת.ז 023456789" in ps
        assert "הנתבע 1 עוסק ב[תחום העיסוק]." in ps
        assert "הנתבעת 2 הינה בעלת העסק ומנהלתו של הנתבע 1." in ps
        assert "הנתבעים" in ps
