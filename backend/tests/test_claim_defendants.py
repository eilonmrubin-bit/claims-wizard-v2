"""Several defendants in the statement of claim: header, plural wording, roles, "ביחד ולחוד"."""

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
        assert ps.index("העילות:") > h
        assert "להרים את מסך ההתאגדות של הנתבעת 1 כנגד הנתבע 2 ולחייבו" in ps[h + 4]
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
