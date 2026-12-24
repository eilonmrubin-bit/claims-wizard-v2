"""Several defendants in the statement of claim: header, plural wording, roles, "ביחד ולחוד"."""

import re

from tests.test_claim_export import _computed_ssot, _export, _paragraphs

COMPANY_AND_OWNER = {
    "defendant_details": {"name": "א.ב. בנייה בע\"מ", "id_number": "514000000", "address": "תל אביב"},
    "additional_defendants": [{"name": "משה כהן", "id_number": "012345678", "address": "חולון", "role": "owner"}],
}


def _ps(**overrides) -> list[str]:
    return [p for p in _paragraphs(_export(_computed_ssot(**overrides))) if p.strip()]


class TestSingleDefendantUnchanged:
    def test_no_plural_and_no_role_paragraphs(self):
        ps = _ps()
        assert any(p.strip() == "הנתבעת" for p in ps)
        assert not any("ביחד ולחוד" in p for p in ps)
        assert not any(p.startswith("הנתבעת 1") for p in ps)

    def test_empty_further_defendant_is_ignored(self):
        ps = _ps(additional_defendants=[{"role": "owner"}])
        assert not any("ביחד ולחוד" in p for p in ps)


class TestCompanyAndOwner:
    def test_header_lists_each_defendant_numbered(self):
        ps = _ps(**COMPANY_AND_OWNER)
        assert any(p.strip() == '1. א.ב. בנייה בע"מ ח.פ 514000000' for p in ps)
        assert any(p.strip() == "2. משה כהן ת.ז 012345678" for p in ps)
        assert any(p.strip() == "הנתבעים" for p in ps)

    def test_roles_after_employment_paragraph(self):
        """The employment sentence belongs to the plaintiff's item in the template."""
        ps = _ps(**COMPANY_AND_OWNER)
        i = next(i for i, p in enumerate(ps) if p.startswith("התובע עבד בשירות"))
        assert ps[i + 1] == 'הנתבעת 1 הינה חברה בע"מ העוסקת ב[תחום העיסוק].'
        assert ps[i + 2] == "הנתבע 2 הינו בעל המניות ומנהלה של הנתבעת 1."

    def test_plural_body_and_joint_requests(self):
        ps = _ps(**COMPANY_AND_OWNER)
        text = "\n".join(ps)
        assert "בשירות הנתבעים" in text
        assert "לא שילמו הנתבעים" in text
        assert "שילמה הנתבעת" not in text
        assert "סך חובותיהם של הנתבעים, ביחד ולחוד, כלפי התובע הנם כדלקמן:" in ps
        assert any(p.startswith("אשר על כן") and "להזמין את הנתבעים לדין, ולחייבם לשלם לתובע, ביחד ולחוד, את מלוא חיוביהם" in p
                   for p in ps)

    def test_personal_causes_before_causes(self):
        ps = _ps(**COMPANY_AND_OWNER)
        h = ps.index("עילות תביעה אישיות כנגד הנתבע 2:")
        v = ps.index("הרמת מסך ההתאגדות של הנתבעת 1:")
        assert h < v < ps.index("העילות:")
        assert ps[h + 2].startswith("היות שהנתבע 2 היה מעסיקו הישיר של התובע")
        assert ps[h + 3].startswith("מכוח אחריותו האישית כנושא משרה בתאגיד (הנתבעת 1)")
        assert "להרים את מסך ההתאגדות של הנתבעת 1 כנגד הנתבע 2 ולחייבו" in ps[v + 1]
        assert not any("\u2060" in p for p in ps)

    def test_exemplary_damages_jointly(self):
        ps = _ps(**COMPANY_AND_OWNER, claim_document={"payslips": "none"})
        assert any("(בצירוף הצמדה וריבית כחוק) וזאת מכל הנתבעים ביחד ולחוד" in p for p in ps)


class TestManpower:
    def test_placement_and_female_plaintiff(self):
        ps = _ps(
            defendant_details={"name": "מפעל", "role": "user_company"},
            additional_defendants=[{"name": "כוח אדם בע\"מ", "role": "manpower"}],
            claim_document={"plaintiff_gender": "female"},
        )
        assert ("התובעת הופנתה והושמה אצל הנתבעת 1 באמצעות הנתבעת 2, אשר אף קבעה ושילמה את שכר "
                "עבודתה מדי חודש. הנתבעת 1 ניהלה את עבודת התובעת בפועל.") in ps
        assert "התובעת תטען להעסקתה המשותפת, ביחד ולחוד, אצל הנתבעות." in ps
        assert any(p.strip() == "הנתבעות" for p in ps)
        assert "סך חובותיהן של הנתבעות, ביחד ולחוד, כלפי התובעת הנם כדלקמן:" in ps


TWO_COMPANIES = {
    "defendant_details": {"name": "א.ב. אלומיניום בע\"מ", "id_number": "515000000", "address": "חולון"},
    "additional_defendants": [
        {"name": "יוסי כהן", "id_number": "012345678", "address": "ראשון לציון", "role": "owner"},
        {"name": "ג.ד. אירועים בע\"מ", "id_number": "516000000", "address": "ראשון לציון", "role": "employer"},
        {"name": "לאון לוי", "id_number": "023456789", "address": "בת ים", "role": "owner"},
        {"name": "אלירן שמש", "id_number": "034567890", "address": "ראשון לציון", "role": "owner"},
    ],
}


class TestTwoCompaniesWithOwners:
    """The office's wording (sample claim, 15.12.2026): a section of personal causes and a
    section of piercing the veil for each company and its owners."""

    def test_sections_per_company(self):
        ps = _ps(**TWO_COMPANIES)
        order = [ps.index(h) for h in ("עילות תביעה אישיות כנגד הנתבע 2:", "הרמת מסך ההתאגדות של הנתבעת 1:",
                                        "עילות תביעה אישיות כנגד הנתבעים 4 ו-5:", "הרמת מסך ההתאגדות של הנתבעת 3:",
                                        "העילות:")]
        assert order == sorted(order)

    def test_plural_owners(self):
        ps = _ps(**TWO_COMPANIES)
        text = "\n".join(ps)
        assert "היות שהנתבעים 4 ו-5 היו מעסיקיו הישירים של התובע ומי שהתחייבו" in text
        assert "בכך נהגו הנתבעים 4 ו-5 בחוסר תום לב מובהק כלפי התובע, תוך הפרה בוטה של חובת האמון המוטלת עליהם ביחסיהם עימו" in text
        assert "כבעלי מניותיה" in text

    def test_joint_employment_sentence(self):
        ps = _ps(**TWO_COMPANIES)
        assert "התובע יטען להעסקתו במשותף על ידי הנתבעים אשר העסיקוהו ביחד ולחוד." in ps

    def test_female_plaintiff(self):
        ps = _ps(**TWO_COMPANIES, claim_document={"plaintiff_gender": "female"})
        text = "\n".join(ps)
        assert "התובעת תטען להעסקתה במשותף על ידי הנתבעים אשר העסיקוה ביחד ולחוד." in ps
        assert "היות שהנתבע 2 היה מעסיקה הישיר של התובעת" in text
        assert "ביחסיהם עימה" in text and "עימו" not in text


class TestVersusCentered:
    """"נ ג ד" sits in the middle of the page: centered, no leading spaces, with one or several defendants."""

    def _versus(self, xml: str) -> str:
        return next(p for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
                    if "".join(re.findall(r"<w:t[^>]*>([^<]*)", p)).strip() == "נ ג ד")

    def test_single_defendant(self):
        p = self._versus(_export(_computed_ssot()))
        assert re.search(r'<w:jc w:val="center"\s*/>', p)
        assert "".join(re.findall(r"<w:t[^>]*>([^<]*)", p)) == "נ ג ד"

    def test_several_defendants(self):
        p = self._versus(_export(_computed_ssot(**COMPANY_AND_OWNER)))
        assert re.search(r'<w:jc w:val="center"\s*/>', p)
