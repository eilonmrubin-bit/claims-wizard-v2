"""The affidavit (docs/skills/affidavit): the claim's own facts and figures in the first person."""

import io
import random
import re
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.export import affidavit_wording as A
from app.export.affidavit_docx import AffidavitBuilder, Options, build_affidavit_docx_checked, parse_options
from app.export.claim_docx import TEMPLATE_PATH, _load, doc_paragraphs, para_text, q
from app.export.claim_wording_template import DROPPED, TEMPLATE_SENTENCES
from app.main import app
from tests.qa_cases import REGRESSION_CASES, _period_case, make_case

client = TestClient(app)
DAY = date(2026, 12, 22)
LAWYER = {"name": "ישראל ישראלי", "license": "00000"}
OFFICE = {"lawyers": [LAWYER, {"name": "רות כהן", "license": "11111"}]}


def _calc(case: dict) -> dict | None:
    r = client.post("/calculate", json=case)
    return r.json()["ssot"] if r.status_code == 200 else None


def _options(**kw) -> Options:
    return Options(**{"signed_on": DAY, "lawyer": LAWYER, **kw})


def _root(data: bytes):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return _load(z.read("word/document.xml").decode("utf-8"))[0]


def _lines(data: bytes) -> list[str]:
    return [t for p in doc_paragraphs(_root(data)) if (t := para_text(p).strip())]


def _case(**claim) -> dict:
    c = _period_case("2022-07-21", "2025-10-07", birth_year=1990, industry="construction")
    c["claim_document"].update(claim)
    return c


@pytest.fixture(scope="module")
def ssot() -> dict:
    return _calc(_case())


def _varied(i: int) -> dict:
    """A generated case with the facts that change the claim's sentences (the office documents,
    further defendants, lodging, the way the work ended)."""
    c, r = make_case(i), random.Random(i)
    cd = c["claim_document"]
    if i % 4 == 1:
        c["additional_defendants"] = [{"name": "דוגמה בע\"מ", "id_number": "000000026",
                                       "role": r.choice(["owner", "manpower", "user_company", "employer"])}]
    if i % 3 == 0:
        cd["permit_deduction"] = {"monthly_amount": 1500, "start": "", "end": ""}
    if i % 5 == 0:
        cd["lodging_place"] = r.choice(["home", "sites", "employer_apartment", "own_apartment"])
    if i % 6 == 0:
        cd["work_permit"] = "bought"
    if i % 6 == 1:
        c["termination_reason"] = "resigned_as_fired"
        cd["resignation_reason"] = r.choice(["wage_withholding", "pay_cut", "no_payslips", "humiliation"])
    if i % 7 == 0:
        cd["contract_hebrew_only"] = True
    if i % 8 == 0:
        cd["manual_items"] = {"unpaid_wages": 4000, "section_26": 3000, "notice_law": 9000}
    return c


@pytest.mark.parametrize("i", range(48))
def test_generated_case_is_all_in_the_first_person_and_agrees_with_the_claim(i):
    s = _calc(_varied(i))
    if s is None:
        pytest.skip("case refused by the form's validation")
    b = AffidavitBuilder(s, _options())
    b.build()
    assert b.unvoiced == []  # a sentence of the claim without an affidavit version
    assert build_affidavit_docx_checked(s, _options())[1] == []


@pytest.mark.parametrize("case", REGRESSION_CASES, ids=[c["case_metadata"]["case_name"] for c in REGRESSION_CASES])
def test_regression_case(case):
    s = _calc(case)
    b = AffidavitBuilder(s, _options())
    b.build()
    assert b.unvoiced == []
    assert build_affidavit_docx_checked(s, _options())[1] == []


def test_a_figure_that_is_not_in_the_claim_is_caught(ssot, monkeypatch):
    monkeypatch.setattr(A, "TOPICS_EMPLOYMENT", ("עבדתי 7,777.77 שעות",))
    problems = build_affidavit_docx_checked(ssot, _options())[1]
    assert any("7,777.77" in p for p in problems)


def test_the_template_sentences_stand_in_the_word_template():
    """claim_wording_template.py repeats sentences of the Word file: one changed there must change here."""
    text = "\n".join(_lines(TEMPLATE_PATH.read_bytes()))
    # the claim writes these itself, beside or instead of a template sentence
    own = {"כששכרו השעתי", "משכך, ובהתאם להוראות צו ההרחבה זכאי התובע", "על פי סעיף", "[לבדוק: צו ההרחבה"}
    assert [s for s in (*TEMPLATE_SENTENCES, *DROPPED) if s not in own and s.rstrip(".") not in text] == []


def test_same_calculation_and_choices_same_document(ssot):
    first, second = (build_affidavit_docx_checked(ssot, _options())[0] for _ in range(2))
    assert _lines(first) == _lines(second)


@pytest.mark.parametrize("gender,words,language", [
    ("male", ("צפוי לעונשים", "מצהיר בזה", "אני התובע ", "איני בקיא ", "אינני קורא "), "arabic"),
    ("female", ("צפויה לעונשים", "מצהירה בזה", "אני התובעת ", "איני בקיאה ", "אינני קוראת "), "arabic"),
    ("male", ("קראתי את תוכנו במלואו",), "hebrew"),
])
def test_opening_by_gender_and_language(gender, words, language):
    s = _calc(_case(plaintiff_gender=gender))
    text = "\n".join(_lines(build_affidavit_docx_checked(s, _options(language=language))[0])[:5])
    assert all(w in text for w in words)
    assert ("באמצעות מתורגמנית" in text) == (language == "arabic")


@pytest.mark.parametrize("defendant_gender,word", [("male", "הנתבע"), ("female", "הנתבעת")])
def test_the_defendant_is_named_as_in_the_claim(defendant_gender, word):
    s = _calc(_case(defendant_gender=defendant_gender))
    text = "\n".join(AffidavitBuilder(s, _options()).build() and _lines(AffidavitBuilder(s, _options()).build()))
    assert {m for m in re.findall(r"(?<![א-ת])הנתבעת?(?![א-ת])", text)} == {word}


def test_the_facts_missing_from_the_claim_are_yellow_topics(ssot):
    root = _root(build_affidavit_docx_checked(ssot, _options())[0])
    for topic in (*A.TOPICS_EMPLOYMENT, *A.TOPICS_CONDITIONS, A.MORE_ANNEXES):
        p = next(p for p in doc_paragraphs(root) if para_text(p).strip() == f"[להשלמה: {topic}]")
        assert all(r.find(f"{q('rPr')}/{q('highlight')}") is not None for r in p.iter(q("r")) if r.findtext(q("t")))


def test_free_text_is_wholly_yellow_with_a_note():
    s = _calc(_case(additional_facts="התובע עבד גם בימי גשם"))
    root = _root(build_affidavit_docx_checked(s, _options())[0])
    p = next(p for p in doc_paragraphs(root) if "בימי גשם" in para_text(p))
    assert A.FREE_TEXT_NOTE in para_text(p)
    assert all(r.find(f"{q('rPr')}/{q('highlight')}") is not None for r in p.iter(q("r")) if r.findtext(q("t")))


def test_law_and_remedies_do_not_enter(ssot):
    text = "\n".join(_lines(build_affidavit_docx_checked(ssot, _options())[0]))
    for words in ("המסגרת הנורמטיבית", "אשר על כן", "סעדים כספיים", "נטל ההוכחה", "סמכות"):
        assert words not in text


def test_annex_letters_run_in_the_order_they_are_cited(ssot):
    text = "\n".join(_lines(build_affidavit_docx_checked(ssot, _options())[0]))
    letters = list(dict.fromkeys(re.findall(r"מסומן באות ([א-ת])'", text)))
    assert letters and letters == list("אבגדהוזחט")[:len(letters)]


@pytest.mark.parametrize("document", ["main", "discovery"])
@pytest.mark.parametrize("verification", ["physical", "remote"])
@pytest.mark.parametrize("gender", ["male", "female"])
def test_four_combinations(document, verification, gender):
    s = _calc(_case(plaintiff_gender=gender, payslips="none", no_employment_notice=True))
    data, problems = build_affidavit_docx_checked(s, _options(document=document, verification=verification))
    text = "\n".join(_lines(data))
    assert problems == []
    assert text.startswith(A.TITLES[document]) and A.LAST_ITEM in text and LAWYER["name"] in text
    assert ("היוועדות חזותית" in text) == (verification == "remote")
    if document == "discovery":
        assert A.MEDIA_FILES in text and A.THEIR_PAYSLIPS in text and A.THEIR_CONTRACT in text


@pytest.mark.parametrize("gender", ["male", "female"])
def test_remote_abroad_is_produced_without_the_two_lines(ssot, gender):
    """User, 22.12.2026: the document is produced; it does not say the worker is in Israel, nor that
    the government's identification system identified them."""
    s = _calc(_case(plaintiff_gender=gender))
    at_home, abroad = ("\n".join(_lines(build_affidavit_docx_checked(
        s, _options(verification="remote", in_israel=x))[0])) for x in (True, False))
    for words in ("במדינת-ישראל בזמן החתימה", "ההזדהות הממשלתית"):
        assert words in at_home and words not in abroad
    assert "היוועדות חזותית" in abroad


def test_blank_date_and_no_lawyer(ssot):
    text = "\n".join(_lines(build_affidavit_docx_checked(ssot, Options())[0]))
    assert A.BLANK_DATE in text and "[להשלמה: שם עורך הדין]" in text


# ---------------------------------------------------------------- the choices
def test_choices_not_made_come_from_the_form():
    s = {"input": {"claim_document": {"deponent_language": "hebrew"}}}
    o = parse_options({"verification": "remote", "in_israel": False}, s, OFFICE)
    assert (o.language, o.in_israel, o.lawyer, o.signed_on) == ("hebrew", False, LAWYER, None)
    o = parse_options({"verification": "remote", "language": "arabic", "in_israel": True, "lawyer": "רות כהן",
                       "signed_on": "2026-12-22"}, s, OFFICE)
    assert (o.language, o.in_israel, o.lawyer["license"], o.signed_on) == ("arabic", True, "11111", DAY)


def test_endpoint(ssot):
    r = client.post("/export/affidavit", json={"ssot": ssot, "options": {"language": "arabic"}})
    assert r.status_code == 200 and _lines(r.content)[0] == A.TITLES["main"]
    r = client.post("/export/affidavit", json={"ssot": ssot, "options": {}})
    assert r.status_code == 400 and "לא נבחרה שפת העובד" in r.json()["detail"]
    r = client.post("/export/affidavit", json={"ssot": ssot, "options": {"language": "arabic", "verification": "remote"}})
    assert r.status_code == 400 and "בישראל" in r.json()["detail"]
    r = client.post("/export/affidavit", json={"ssot": {**ssot, "input": {**ssot["input"], "alternative": {"x": 1}}},
                                               "options": {"language": "arabic"}})
    assert r.status_code == 400


def test_endpoint_refuses_a_document_that_does_not_match(ssot, monkeypatch):
    import app.export.affidavit_docx as ad
    monkeypatch.setattr(ad, "build_affidavit_docx_checked", lambda s, o: (b"docx", ["המספר 5 בתצהיר אינו בכתב התביעה"]))
    r = client.post("/export/affidavit", json={"ssot": ssot, "options": {"language": "arabic"}})
    assert r.status_code == 500 and "תקלה פנימית" in r.json()["detail"]


# ---------------------------------------------------------------- the templates in the guide
@pytest.mark.parametrize("kind,title", [
    ("main", A.TITLES["main"]), ("discovery", A.TITLES["discovery"]),
    ("remote_in_israel", A.TITLES["main"]), ("remote_abroad", A.TITLES["main"]), ("claim", None)])
def test_document_templates(kind, title):
    r = client.post("/export/template", json={"kind": kind})
    assert r.status_code == 200
    lines = _lines(r.content)
    assert title is None or lines[0] == title
    if kind == "remote_in_israel":
        assert "[להשלמה: כתובת המשרד]" not in "\n".join(lines)  # the claim's own address line
    text = "\n".join(lines)
    assert "[שם התובע]" in text
    assert client.post("/export/template", json={"kind": "x"}).status_code == 404
    # empty (user, 22.12.2026): no detail of the internal case. What may stay is the law's (years,
    # sections, rates, hours), a cross-reference and the office's own lines.
    text = re.sub(r"(?m)^(מרח'|טל:).*$", "", text)
    text = re.sub(r"(?:סעיף|תקנה) \d+", "", text)
    text = re.sub(r"התש[א-ת]*\"[א-ת]-\d{4}", "", text)
    left = set(re.findall(r"\d[\d.,:]*\d|\d", text))
    assert left <= {"25", "125", "150", "6", "6.5", "42", "182", "8.4", "8", "200", "240", "166.67", "9", "15,000", "1", "2"}, left
    for detail in ("חמישה ימים בשבוע,", "חצי שעה", "וחצי", "בימים א'", "ראש השנה", "יום כיפור", "ספטמבר", "מרץ",
                   "ימי שישי", "לעבודה בירושלים"):
        assert detail not in text, detail
