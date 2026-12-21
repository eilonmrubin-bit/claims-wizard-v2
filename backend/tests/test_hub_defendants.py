"""Defendant suggestions from saved clients and earlier claims (app/hub/defendants.py).

All names, numbers and addresses here are invented.
"""

import zipfile

import pytest
from fastapi.testclient import TestClient

from app import cases
from app.hub import api as hub_api
from app.hub import defendants, library
from app.main import app

client = TestClient(app, headers={"sec-fetch-site": "same-origin"})


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    monkeypatch.setattr(hub_api, "refresh_library_in_background", lambda: False)
    return folder


def _docx(path, paragraphs):
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml",
                   '<?xml version="1.0"?><w:document xmlns:w="x"><w:body>' + body + "</w:body></w:document>")


def _claim(defendant_lines, plaintiff="סאלם עודה ת.ז 012345674"):
    return ["בבית הדין האזורי לעבודה בירושלים", f"בעניין: {plaintiff}", 'ע"י ב"כ עו"ד ישראל ישראלי',
            "רח' הדוגמה 1, ירושלים", "התובע", "נ ג ד", *defendant_lines,
            "סכום התביעה: 100,000 ₪", "כתב תביעה", "1. התובע עבד אצל הנתבעת."]


# ---- reading the defendants' lines of a claim --------------------------------------------


def test_one_company_with_address_on_its_own_line():
    text = "\n".join(_claim(['אבני הגליל בע"מ ח.פ 512345678', "רח' התעשייה 5, כרמיאל", "הנתבעת"]))
    assert defendants.is_claim(text)
    assert defendants.claim_defendants(text) == [
        {"name": 'אבני הגליל בע"מ', "id_number": "512345678", "address": "רח' התעשייה 5, כרמיאל"}]


def test_address_on_the_same_line_after_a_line_break_inside_the_paragraph():
    # <w:br/> reaches the text as a space
    text = "\n".join(_claim(['אבני הגליל בע"מ ח.פ. 51-234567-8   רח\' התעשייה 5, כרמיאל  טל: 04-1234567', "הנתבעת"]))
    [d] = defendants.claim_defendants(text)
    assert d["id_number"] == "512345678"
    assert d["address"] == "רח' התעשייה 5, כרמיאל"


def test_several_defendants_numbered_and_the_defendants_lawyer_is_skipped():
    text = "\n".join(_claim([
        '1. ברק שירותי כוח אדם בע"מ ח"פ 513333333', "שד' הנשיא 10, חיפה",
        'ע"י ב"כ עו"ד משה כהן', "רח' עורכי הדין 3, חיפה",
        "2. יוסי לוי ת.ז. 023456789", "רח' הזית 7, נצרת עילית", "הנתבעים"]))
    assert defendants.claim_defendants(text) == [
        {"name": 'ברק שירותי כוח אדם בע"מ', "id_number": "513333333", "address": "שד' הנשיא 10, חיפה"},
        {"name": "יוסי לוי", "id_number": "023456789", "address": "רח' הזית 7, נצרת עילית"},
    ]


def test_bam_is_not_read_as_osek_murshe():
    """'בע"מ' holds 'ע"מ': it must not be taken for the id marker."""
    text = "\n".join(_claim(['שיש וקרמיקה בע"מ 514444444', "הנתבעת"]))
    [d] = defendants.claim_defendants(text)
    assert d["id_number"] is None
    assert d["name"] == 'שיש וקרמיקה בע"מ 514444444'


def test_defendant_without_id_number():
    text = "\n".join(_claim(["משק הזית החקלאי", "מושב הדוגמה", "הנתבעת"]))
    assert defendants.claim_defendants(text) == [
        {"name": "משק הזית החקלאי", "id_number": None, "address": "מושב הדוגמה"}]


def test_a_document_that_is_not_a_claim():
    text = "תצהיר עדות ראשית\nאני הח\"מ אבני הגליל בע\"מ ח.פ 512345678"
    assert not defendants.is_claim(text)
    assert defendants.claim_defendants(text) == []


# ---- matching a partial name --------------------------------------------------------------


@pytest.mark.parametrize("typed", ["גליל", "אבני", "אבני גליל", "הגליל", 'אבני הגליל בע"מ', "אב"])
def test_partial_names_match(typed):
    assert defendants.name_matches(typed, 'אבני הגליל בע"מ')


@pytest.mark.parametrize("typed", ["כרמל", "אבני כרמל", 'בע"מ', "בל"])
def test_other_names_do_not_match(typed):
    assert not defendants.name_matches(typed, 'אבני הגליל בע"מ')


def test_final_letters_do_not_matter():
    assert defendants.name_matches("ברדריאנ", "ברדריאן")


# ---- the search (integration: saved clients + library) ------------------------------------


def _save(case_id, name, id_number=None, address=None, worker="אחמד"):
    cases.save_case(case_id, {
        "case_metadata": {"case_name": worker},
        "personal_details": {"first_name": worker, "last_name": "חסן"},
        "defendant_details": {"name": name, "id_number": id_number, "address": address},
    })


def _index(tmp_path, files):
    root = tmp_path / "office"
    for rel, lines in files.items():
        _docx(root / rel, lines)
    assert client.put("/hub/library/roots", json={"roots": [str(root)]}).status_code == 200
    library.refresh(hub_api._summaries, hub_api._matters)


def test_partial_name_finds_full_details_from_clients_and_claims(tmp_path):
    _save("c1", 'ברדריאן בנייה בע"מ', "515555555", "רח' האומן 4, באר שבע")
    _index(tmp_path, {
        # named after the plaintiff only: found by its text
        "DOC00012/G/00001/סאלם עודה.docx": _claim(['ברדריאן בנייה בע"מ ח.פ 515555555', "רח' האומן 4, באר שבע", "הנתבעת"]),
        "DOC00013/G/00001/מחמוד.docx": _claim(['ברדריאן בנייה בע"מ ח.פ 515555555', "רח' האומן 4 באר שבע", "הנתבעת"]),
        "DOC00014/G/00001/אחר.docx": _claim(['אבני הגליל בע"מ ח.פ 512345678', "כרמיאל", "הנתבעת"]),
    })
    [s] = client.get("/hub/defendants", params={"q": "ברדריאן"}).json()["suggestions"]
    assert s["name"] == 'ברדריאן בנייה בע"מ'
    assert s["id_number"] == "515555555"
    assert s["address"] == "רח' האומן 4, באר שבע"
    assert (s["count"], s["clients"], s["claims"]) == (3, 1, 2)
    assert {x["kind"] for x in s["sources"]} == {"client", "claim"}


def test_the_client_being_edited_is_not_its_own_source():
    _save("c1", 'ברדריאן בנייה בע"מ', "515555555")
    assert client.get("/hub/defendants", params={"q": "ברדריאן", "exclude": "c1"}).json()["suggestions"] == []


def test_different_id_numbers_for_the_same_name_are_offered_separately(tmp_path):
    _save("c1", 'ברדריאן בנייה בע"מ', "515555555", worker="אחמד")
    _save("c2", 'ברדריאן בנייה בע"מ', "515555555", worker="מחמד")
    _save("c3", "ברדריאן שיווק", "516666666", worker="סאמי")
    found = client.get("/hub/defendants", params={"q": "ברדריאן"}).json()["suggestions"]
    assert [s["id_number"] for s in found] == ["515555555", "516666666"]  # most sources first


def test_record_without_id_joins_the_defendant_with_the_same_name(tmp_path):
    _save("c1", 'ברדריאן בנייה בע"מ', "515555555", worker="אחמד")
    _save("c2", "ברדריאן בנייה", None, "רח' האומן 4, באר שבע", worker="מחמד")
    [s] = client.get("/hub/defendants", params={"q": "ברדריאן"}).json()["suggestions"]
    assert s["id_number"] == "515555555"
    assert s["address"] == "רח' האומן 4, באר שבע"
    assert s["count"] == 2


def test_too_short_or_unknown_name_gives_nothing():
    _save("c1", 'ברדריאן בנייה בע"מ', "515555555")
    assert client.get("/hub/defendants", params={"q": "בר"}).json()["suggestions"] == []
    assert client.get("/hub/defendants", params={"q": "כרמלית"}).json()["suggestions"] == []


def test_other_websites_and_tools_cannot_ask():
    other = TestClient(app)
    assert other.get("/hub/defendants", params={"q": "ברדריאן"}).status_code in (401, 403)


def test_the_wizards_own_exported_claim_is_read_back(tmp_path):
    """A claim made by the wizard, with two defendants, gives back their exact details."""
    import io

    from app.hub.text_extract import extract_text
    from tests.test_api import create_valid_input

    data = create_valid_input()
    data["defendant_details"] = {"name": 'אבני הגליל בע"מ', "id_number": "512345678",
                                 "address": "רח' התעשייה 5, כרמיאל", "kind": "company"}
    data["additional_defendants"] = [{"name": "יוסי לוי", "id_number": "023456789",
                                      "address": "רח' הזית 7, נצרת עילית", "role": "owner", "kind": "male"}]
    plain = TestClient(app)
    ssot = plain.post("/calculate", json=data).json()["ssot"]
    response = plain.post("/export/claim", json={"ssot": ssot})
    assert response.status_code == 200
    path = tmp_path / "תביעה.docx"
    path.write_bytes(io.BytesIO(response.content).getvalue())
    text = extract_text(path)
    assert defendants.is_claim(text)
    assert defendants.claim_defendants(text) == [
        {"name": 'אבני הגליל בע"מ', "id_number": "512345678", "address": "רח' התעשייה 5, כרמיאל"},
        {"name": "יוסי לוי", "id_number": "023456789", "address": "רח' הזית 7, נצרת עילית"},
    ]


# ---- old Word documents (.doc) -------------------------------------------------------------

FIXTURE_DOC = __import__("pathlib").Path(__file__).parent / "fixtures" / "claim_invented.doc"


def test_old_word_doc_text_is_read():
    """An invented claim saved as Word 97-2003 (.doc): its header is read like a .docx."""
    from app.hub.text_extract import extract_text

    text = extract_text(FIXTURE_DOC)
    assert defendants.is_claim(text)
    assert defendants.claim_defendants(text) == [
        {"name": 'ברק שירותי כוח אדם בע"מ', "id_number": "513333333", "address": "שד' הנשיא 10, חיפה"},
        {"name": "יוסי לוי", "id_number": "023456789", "address": "רח' הזית 7, נצרת עילית"},
    ]


def test_old_doc_claims_are_found_and_libraries_built_before_are_read_again(tmp_path, monkeypatch):
    import shutil
    import sqlite3

    root = tmp_path / "office" / "DOC00020" / "G"
    root.mkdir(parents=True)
    shutil.copy(FIXTURE_DOC, root / "סאלם.doc")
    assert client.put("/hub/library/roots", json={"roots": [str(tmp_path / "office")]}).status_code == 200
    # A library built by an older version: the .doc listed by name only, without text
    real = library.extract_text
    monkeypatch.setattr(library, "extract_text", lambda p: "" if p.suffix == ".doc" else real(p))
    library.refresh(hub_api._summaries, hub_api._matters)
    with sqlite3.connect(library.db_path()) as conn:
        conn.execute("DELETE FROM meta WHERE key='text_readers'")
    assert client.get("/hub/defendants", params={"q": "ברק"}).json()["suggestions"] == []

    monkeypatch.setattr(library, "extract_text", real)
    library.refresh(hub_api._summaries, hub_api._matters)  # same file, unchanged: read once more
    [s] = client.get("/hub/defendants", params={"q": "ברק כוח אדם"}).json()["suggestions"]
    assert (s["name"], s["id_number"], s["address"]) == ('ברק שירותי כוח אדם בע"מ', "513333333", "שד' הנשיא 10, חיפה")
    assert s["sources"][0]["title"] == "סאלם.doc"


def test_a_broken_doc_is_listed_by_name_only(tmp_path):
    from app.hub.text_extract import extract_text

    bad = tmp_path / "x.doc"
    bad.write_bytes(b"not a word file" * 100)
    assert extract_text(bad) == ""
