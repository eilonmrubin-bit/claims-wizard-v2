"""Joint statement of claim for several plaintiffs of a matter (כתב תביעה משותף)."""

import io
import zipfile

from fastapi.testclient import TestClient

from app.export.claim_docx import Ctx, money
from app.main import app
from tests.test_claim_export import _computed_ssot, _paragraphs

client = TestClient(app)

DANA = dict(
    termination_reason="resigned",
    personal_details={"id_number": "222333444", "first_name": "דנה", "last_name": "לוי", "birth_year": 1990},
    employment_periods=[{"id": "ep1", "start": "2021-03-01", "end": "2023-06-30"}],
    work_patterns=[{"id": "wp1", "start": "2021-03-01", "end": "2023-06-30", "work_days": [0, 1, 2, 3, 4],
                    "default_shifts": [{"start_time": "07:00:00", "end_time": "16:00:00"}],
                    "default_breaks": [{"start_time": "12:00:00", "end_time": "12:30:00"}]}],
    salary_tiers=[{"id": "st1", "start": "2021-03-01", "end": "2023-06-30", "amount": "45", "type": "hourly",
                   "net_or_gross": "gross"}],
    claim_document={"plaintiff_gender": "female"},
)
COMPANY_AND_OWNER = {
    "defendant_details": {"name": "א.ב. בנייה בע\"מ", "id_number": "514000000", "address": "תל אביב"},
    "additional_defendants": [{"name": "משה כהן", "id_number": "012345678", "address": "חולון", "role": "owner"}],
}


def _joint(*ssots) -> tuple[list[str], str]:
    r = client.post("/export/claim/joint", json={"ssots": list(ssots)})
    assert r.status_code == 200, r.text
    xml = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode("utf-8")
    return [p for p in _paragraphs(xml) if p.strip()], xml


def _two(**common):
    a = _computed_ssot(termination_reason="fired", **common)
    b = _computed_ssot(**{**DANA, **common})
    return a, b


class TestJointClaim:
    def test_needs_two_plaintiffs(self):
        a = _computed_ssot()
        r = client.post("/export/claim/joint", json={"ssots": [a]})
        assert r.status_code == 400

    def test_header_lists_every_plaintiff_and_the_total(self):
        a, b = _two()
        ps, _ = _joint(a, b)
        assert any(p.strip().endswith("1. John Doe ת.ז 123456789") for p in ps)
        assert any(p.strip() == "2. דנה לוי ת.ז 222333444" for p in ps)
        assert any(p.strip().endswith("התובעים") for p in ps)

    def test_a_chapter_per_plaintiff_in_their_own_gender(self):
        a, b = _two()
        ps, _ = _joint(a, b)
        assert "התובע 1 – John Doe:" in ps
        assert "התובעת 2 – דנה לוי:" in ps
        i, j = ps.index("התובע 1 – John Doe:"), ps.index("התובעת 2 – דנה לוי:")
        assert ps[i + 1].startswith('התובע 1 (להלן בפרק זה: "התובע"), יליד 1980')
        assert ps[j + 1].startswith('התובעת 2 (להלן בפרק זה: "התובעת"), ילידת 1990')
        # each chapter has its own causes and own remedies list
        assert ps.index("סעדים כספיים – התובע 1:") < j < ps.index("סעדים כספיים – התובעת 2:")
        assert ps[i:j].count("העילות:") == 1

    def test_shared_parts_in_the_plural(self):
        a, b = _two()
        ps, _ = _joint(a, b)
        text = "\n".join(ps)
        assert text.count("המסגרת הנורמטיבית") == 1
        fw = ps[ps.index("המסגרת הנורמטיבית:"): ps.index("התובע 1 – John Doe:")]
        assert not any("התובע " in p or "התובעת " in p for p in fw)
        assert any("כל אחד מהתובעים" in p for p in fw)
        assert not any("משכרה" in p or "לוותקה" in p for p in fw)  # the woman's framework, not her gender
        assert ps[ps.index("כתב תביעה") + 1].startswith("התובעים יהיו מיוצגים")
        assert any("לשלם לכל אחד מהתובעים את מלוא חיוביה כלפיו" in p for p in ps)
        assert any(p.strip() == 'ב"כ התובעים' for p in ps)

    def test_final_remedies_one_line_per_plaintiff(self):
        a, b = _two()
        ps, _ = _joint(a, b)
        k = ps.index("סך חובותיה של הנתבעת לתובעים הנם כדלקמן:")
        assert ps[k + 1].startswith("לתובע 1 (John Doe): ")
        assert ps[k + 2].startswith("לתובעת 2 (דנה לוי): ")
        assert ps[k + 3].strip().startswith('ובסה"כ:')

    def test_references_follow_the_joint_numbering(self):
        """"כמפורט בסעיף N לעיל" in each chapter points at that chapter's salary item."""
        a, b = _two()
        _, xml = _joint(a, b)
        assert xml.count("REF _RefSalaryParagraph_1 ") == 1
        assert xml.count("REF _RefSalaryParagraph_2 ") == 1
        assert xml.count('w:name="_RefSalaryParagraph_1"') == 1
        assert xml.count('w:name="_RefSalaryParagraph_2"') == 1
        ps = [p for p in _paragraphs(xml) if p.strip()]
        refs = [p for p in ps if p.startswith("כמפורט בסעיף")]
        assert len(refs) == 2 and refs[0] != refs[1]

    def test_several_defendants_written_once_for_all(self):
        a, b = _two(**COMPANY_AND_OWNER)
        ps, _ = _joint(a, b)
        assert ps.count('הנתבעת 1 הינה חברה בע"מ העוסקת ב[תחום העיסוק].') == 1
        assert ps.count("עילות תביעה אישיות כנגד הנתבע 2:") == 1
        h = ps.index("עילות תביעה אישיות כנגד הנתבע 2:")
        assert ps[h + 1].startswith("התובעים יעתרו")
        assert any(p.startswith("סך חובותיהם של הנתבעים, ביחד ולחוד, כלפי התובעים") for p in ps)
        assert not any("⁠" in p for p in ps)

    def test_amounts_are_each_plaintiffs_own_and_add_up(self):
        a, b = _two()
        ps, _ = _joint(a, b)
        ta, tb = Ctx(a).total(), Ctx(b).total()
        assert next(p for p in ps if p.startswith("לתובע 1 (")) == f"לתובע 1 (John Doe): {money(ta)} ₪;"
        assert next(p for p in ps if p.startswith("לתובעת 2 (")) == f"לתובעת 2 (דנה לוי): {money(tb)} ₪;"
        assert f"סכום התביעה: {money(ta + tb)} ₪" in "\n".join(ps)
        assert any(p.strip() == f'ובסה"כ: {money(ta + tb)} ₪.' for p in ps)
