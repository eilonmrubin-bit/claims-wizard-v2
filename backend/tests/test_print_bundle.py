"""Printing the claim with its exhibits as one unit (user, 25.12.2026; claim-export SKILL "הדפסה עם הנספחים")."""

import base64
import io
import zipfile
from xml.sax.saxutils import escape

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject

from app import winpaths
from app.api import exports
from app.export import office_pdf
from app.export.claim_docx import build_claim_docx_checked
from app.export.excel_appendix import MTSH_REPORT, PAYSLIPS, appendix_letters, build_appendix
from app.export.print_bundle import A4, Attached, Bundle, BundleError, Exhibit, build_pdf, cited_letters, exhibits, sheet_letters
from app.main import app
from tests.qa_cases import REGRESSION_CASES, make_case

client = TestClient(app)


def _calc(case):
    r = client.post("/calculate", json=case)
    return r.json()["ssot"] if r.status_code == 200 else None


def _docx(*paras: str) -> bytes:
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body = "".join(f"<w:p><w:r><w:t>{escape(p[:9])}</w:t></w:r><w:r><w:t>{escape(p[9:])}</w:t></w:r></w:p>" for p in paras)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f"<w:document {ns}><w:body>{body}</w:body></w:document>")
    return buf.getvalue()


def _pdf(pages: int, width: float = A4[0]) -> bytes:
    """Pages told apart by their width."""
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width, A4[1])
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def _widths(pdf: bytes) -> list[int]:
    return [round(float(p.mediabox.width)) for p in PdfReader(io.BytesIO(pdf)).pages]


# ---- which exhibits, in what order -------------------------------------------------------------

def test_letters_in_order_of_the_alphabet_not_of_citation():
    got = cited_letters(_docx('מצ"ב העתק תחשיב מתאים מסומן באות ג\'.', "כמפורט בנספח א׳ לכתב התביעה", 'מסומן באות י״א',
                              "מסומן באות ט'", "ראו גם נספח ג'"))
    assert list(got) == ["א'", "ג'", "ט'", 'י"א']


def test_lists_and_ranges_of_letters():
    assert list(cited_letters(_docx("מצ\"ב תלושי השכר מסומנים באותיות ב'-ד' וכן נספחים ו' ו-ז'"))) == ["ב'", "ג'", "ד'", "ו'", "ז'"]


def test_an_appendix_of_the_order_is_not_an_exhibit():
    assert not cited_letters(_docx("בהתאם לנספח ב' לצו ההרחבה", "כאמור בנספח א' לחוק", "בימים א' ו-ב' עבד התובע"))


def test_only_what_the_edited_claim_cites():
    """A sheet whose cause was deleted in Word is not printed; an exhibit added in Word is asked for."""
    ssot = _calc(REGRESSION_CASES[0])
    xlsx, _ = build_appendix(ssot)
    letters = list(sheet_letters(xlsx))
    assert len(letters) > 1
    items = exhibits(_docx(f"מסומן באות {letters[1]}.", "מכתב הפיטורים מצורף ומסומן באות כ'."), xlsx, ssot)
    assert [(e.letter, e.sheet is None) for e in items] == [(letters[1], False), ("כ'", True)]
    assert "מכתב הפיטורים" in items[1].title


def test_every_exhibit_of_the_produced_claim_is_found():
    """Over many cases: the letters read from the Word file are exactly those the claim was given,
    each one a sheet, or a document the office attaches (payslips, the מת"ש report)."""
    checked = attached = 0
    added = [c for c in REGRESSION_CASES if c["case_metadata"]["case_name"].startswith("only added causes")]
    cases = [*added, *REGRESSION_CASES[::24], *(make_case(i, 7) for i in range(5))]
    for case in cases:
        for extra in ({}, {"payslips": "received", "work_permit": "with"}):
            ssot = _calc({**case, "claim_document": {**(case.get("claim_document") or {}), **extra}})
            if ssot is None:
                continue
            docx, _ = build_claim_docx_checked(ssot)
            xlsx, _ = build_appendix(ssot)
            given = appendix_letters(ssot)
            items = exhibits(docx, xlsx, ssot)
            assert [e.letter for e in items] == list(given.values()), case.get("case_metadata")
            by_letter = {v: k for k, v in given.items()}
            for e in items:
                assert (e.sheet is None) == (by_letter[e.letter] in (PAYSLIPS, MTSH_REPORT))
                attached += e.sheet is None
            checked += 1
    assert checked > 12 and attached


# ---- the PDF -----------------------------------------------------------------------------------

def _convert(word, workbook, sheets):
    """Stands in for Word and Excel: the claim is 3 pages wide 500, a sheet is 1 page wide 400."""
    out = {k: _pdf(3, 500) if k == "claim" else _pdf(1) for k in word}
    if "labels" in word:
        with zipfile.ZipFile(io.BytesIO(word["labels"][1])) as z:
            out["labels"] = _pdf(z.read("word/document.xml").decode().count("<w:p>"))
    return out | {s: _pdf(1, 400 + i) for i, s in enumerate(sheets)}


EXHIBITS = [Exhibit("א'", "תלושי שכר", None), Exhibit("ב'", "שעות", "שעות"), Exhibit("ג'", "פנסיה", "פנסיה")]


def test_claim_first_then_the_exhibits_in_order():
    b = Bundle(b"", b"x", EXHIBITS, {"א'": [Attached("a.pdf", _pdf(2, 300))]})
    assert _widths(build_pdf(b, _convert)) == [500, 500, 500, 595, 595, 400, 401]


def test_two_sided_every_exhibit_starts_on_a_new_sheet():
    b = Bundle(b"", b"x", EXHIBITS, {"א'": [Attached("a.pdf", _pdf(1, 300))]}, duplex=True)
    assert _widths(build_pdf(b, _convert)) == [500, 500, 500, 595, 595, 595, 400, 595, 401]


def test_an_exhibit_without_a_file_is_left_out():
    assert _widths(build_pdf(Bundle(b"", b"x", EXHIBITS), _convert)) == [500, 500, 500, 400, 401]


def test_pictures_and_landscape_pages_fit_a4():
    buf = io.BytesIO()
    Image.new("RGBA", (3000, 1000), (255, 0, 0, 128)).save(buf, "PNG")
    pdf = build_pdf(Bundle(b"", None, EXHIBITS[:1], {"א'": [Attached("צילום.PNG", buf.getvalue())]}), _convert)
    page = PdfReader(io.BytesIO(pdf)).pages[-1]
    assert (round(float(page.mediabox.width)), round(float(page.mediabox.height))) == (842, 595)


def test_a_stamp_or_signature_on_an_attached_pdf_is_printed():
    w = PdfWriter()
    page = w.add_blank_page(*A4)
    look = DecodedStreamObject()
    look.set_data(b"0 0 10 10 re f % signed")
    look.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
                 NameObject("/BBox"): ArrayObject(map(FloatObject, (0, 0, 10, 10)))})
    page[NameObject("/Annots")] = ArrayObject([w._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Stamp"),
        NameObject("/Rect"): ArrayObject(map(FloatObject, (100, 100, 200, 150))),
        NameObject("/AP"): DictionaryObject({NameObject("/N"): w._add_object(look)})}))])
    buf = io.BytesIO()
    w.write(buf)
    pdf = build_pdf(Bundle(b"", None, EXHIBITS[:1], {"א'": [Attached("a.pdf", buf.getvalue())]}), _convert)
    last = PdfReader(io.BytesIO(pdf)).pages[-1]
    assert any(b"signed" in x.get_object().get_data() for x in last["/Resources"]["/XObject"].values())
    assert b"Do" in last.get_contents().get_data()


@pytest.mark.parametrize("name, data, said", [
    ("a.pdf", b"not a pdf", "אינו נקרא"), ("a.jpg", b"nothing", "אינה נקראת"), ("a.txt", b"x", "אי אפשר לצרף")])
def test_a_bad_file_is_named(name, data, said):
    with pytest.raises(BundleError, match=said) as e:
        build_pdf(Bundle(b"", None, EXHIBITS[:1], {"א'": [Attached(name, data)]}), _convert)
    assert name in str(e.value)


def test_a_locked_pdf_is_refused():
    w = PdfWriter()
    w.add_blank_page(*A4)
    w.encrypt("secret", algorithm="RC4-128")
    buf = io.BytesIO()
    w.write(buf)
    with pytest.raises(BundleError, match="מוגן בסיסמה"):
        build_pdf(Bundle(b"", None, EXHIBITS[:1], {"א'": [Attached("a.pdf", buf.getvalue())]}), _convert)


# ---- the endpoints -----------------------------------------------------------------------------

@pytest.fixture
def office(tmp_path, monkeypatch):
    """The Windows program: exports folder, its index, and Word/Excel."""
    folder = tmp_path / "אשף התביעות"
    monkeypatch.setattr(winpaths, "_exports_index_file", lambda: tmp_path / "exports.json")
    monkeypatch.setattr(winpaths, "save_and_open",
                        lambda content, name, fp, owner=None: winpaths.save_export(content, name, fp, folder, owner))
    monkeypatch.setattr(exports, "_saved_export", lambda name: folder / name if (folder / name).is_file() else None)
    monkeypatch.setattr(office_pdf, "convert", _convert)
    ssot = _calc(REGRESSION_CASES[0])
    body = {"ssot": ssot, "case_id": "c1", "open": True}

    def export(what, name, **change):
        r = client.post(f"/export/{what}", json={**body, "file_name": name, **change})
        assert r.status_code == 200, r.text
    return folder, body, export


def _plan(body, name="ת.docx", **change):
    return client.post("/export/print/plan", json={**body, "file_name": name, **change})


def test_the_final_claim_prints_with_the_edited_appendix(office, monkeypatch):
    folder, body, export = office
    export("claim", "ת.docx")
    export("excel", "נ.xlsx")
    seen = {}
    monkeypatch.setattr(office_pdf, "convert", lambda w, x, s: seen.update(claim=w["claim"][1], book=x) or _convert(w, x, s))
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    plan = _plan(body).json()
    assert plan["warnings"] == [] and plan["exhibits"]
    r = client.post("/export/print", json={**body, "file_name": "ת.docx"})
    assert r.headers["content-type"] == "application/pdf"
    assert seen == {"claim": before["ת.docx"], "book": before["נ.xlsx"]}
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before  # the user's files are only read


def test_works_without_an_appendix_file(office):
    folder, body, export = office
    export("claim", "ת.docx")
    assert any(e["from_appendix"] for e in _plan(body).json()["exhibits"])
    assert [p.name for p in folder.iterdir()] == ["ת.docx"]


def test_warns_when_the_data_changed_after_the_claim(office):
    _, body, export = office
    export("claim", "ת.docx")
    ssot = _calc({**REGRESSION_CASES[0], "filing_date": "2025-06-01"})
    assert "השתנו" in _plan(body, ssot=ssot).json()["warnings"][0]


def test_warns_when_the_claim_is_open_in_word(office):
    folder, body, export = office
    export("claim", "כתב תביעה.docx")
    (folder / "~$ב תביעה.docx").write_bytes(b"")
    assert "פתוח בוורד" in _plan(body, "כתב תביעה.docx").json()["warnings"][0]


def test_no_claim_file(office):
    assert _plan(office[1]).status_code == 404


def test_attached_files_reach_the_print(office, monkeypatch):
    folder, body, export = office
    export("claim", "ת.docx")
    (folder / "ת.docx").write_bytes(_docx("מכתב מסומן באות כ'"))
    sent = {"כ'": [{"name": "m.pdf", "data": base64.b64encode(_pdf(2, 300)).decode()}]}
    r = client.post("/export/print", json={**body, "file_name": "ת.docx", "files": sent})
    assert _widths(r.content) == [500, 500, 500, 595, 595]
    bad = client.post("/export/print", json={**body, "file_name": "ת.docx", "files": {"כ'": [{"name": "m.pdf", "data": "@"}]}})
    assert bad.status_code == 400


def test_only_the_chosen_exhibits_are_printed(office, monkeypatch):
    """The window lists the exhibits, all of them marked; the user may remove some or all (user, 25.12.2026)."""
    _, body, export = office
    export("claim", "ת.docx")
    items = [e for e in _plan(body).json()["exhibits"] if e["from_appendix"]]
    assert len(items) > 2
    seen = []
    monkeypatch.setattr(office_pdf, "convert", lambda w, x, s: seen.append((sorted(w), len(s))) or _convert(w, x, s))
    for letters in (None, [e["letter"] for e in items[1:]], []):
        r = client.post("/export/print", json={**body, "file_name": "ת.docx", "letters": letters})
        assert r.status_code == 200, r.text
    assert seen == [(["claim"], len(items)), (["claim"], len(items) - 1), (["claim"], 0)]
