"""The hub: shared settings, tool registry, local library + search (docs/skills/hub/SKILL.md)."""

import json
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

from app import cases
from app.hub import api as hub_api
from app.hub import library, shared_settings, tools
from app.hub.paths import hub_dir
from app.hub.text_extract import extract_text
from app.main import app

# The wizard's own screens: a page of this server (browsers mark its requests same-origin)
client = TestClient(app, headers={"sec-fetch-site": "same-origin"})


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    return folder


@pytest.fixture(autouse=True)
def no_background_indexing(monkeypatch):
    """Tests run the indexing themselves, so its counts are known."""
    monkeypatch.setattr(hub_api, "refresh_library_in_background", lambda: False)


def _docx(path, paragraphs):
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml",
                   '<?xml version="1.0"?><w:document xmlns:w="x"><w:body>' + body + "</w:body></w:document>")


def _input(first, last="חסן", defendant="אבן ובניין בע\"מ"):
    return {
        "case_metadata": {"case_name": f"{first} {last}"},
        "personal_details": {"first_name": first, "last_name": last},
        "defendant_details": {"name": defendant},
    }


# ---- shared settings ---------------------------------------------------------


def test_settings_defaults_are_the_users_document_style():
    s = shared_settings.load_settings()
    assert s["documents"] == {"font": "David", "font_size": 12, "line_spacing": 1.5,
                              "align": "justify", "headings_bold": True}
    assert s["office"]["lawyers"] == []
    assert s["wording_rules"]


def test_settings_partial_update_keeps_the_rest_and_ignores_bad_values():
    r = client.put("/hub/settings", json={"office": {"name": "משרד רובין", "phone": "04-1234567"},
                                          "documents": {"font_size": 99, "line_spacing": 2.0}})
    assert r.status_code == 200
    s = client.get("/hub/settings").json()
    assert s["office"]["name"] == "משרד רובין"
    assert s["documents"]["font_size"] == 12      # 99 is not allowed: old value stays
    assert s["documents"]["line_spacing"] == 2.0
    # The file other tools read holds the same
    on_disk = json.loads((hub_dir() / "office.json").read_text(encoding="utf-8"))
    assert on_disk["office"]["phone"] == "04-1234567"


def test_settings_unknown_section_is_refused():
    assert client.put("/hub/settings", json={"colour": "red"}).status_code == 400


def test_settings_file_written_on_first_run():
    shared_settings.ensure_settings_file()
    assert (hub_dir() / "office.json").exists()


# ---- tools -------------------------------------------------------------------


def test_tools_registry_round_trip(tmp_path):
    exe = tmp_path / "affidavits.exe"
    exe.write_bytes(b"")
    r = client.put("/hub/tools", json={"tools": [
        {"id": "affidavits", "name": "מחולל תצהירים", "command": str(exe)},
        {"id": "analyzer", "name": "מנתח תיקים", "command": "http://127.0.0.1:9000/", "kind": "address"},
    ]})
    assert r.status_code == 200
    assert [t["id"] for t in client.get("/hub/tools").json()["tools"]] == ["affidavits", "analyzer"]


@pytest.mark.parametrize("tool", [
    {"id": "x", "name": "x", "command": "https://example.com/", "kind": "address"},  # not on this PC
    {"id": "x", "name": "x", "command": "C:/docs/letter.docx"},                     # not a program
    {"id": "X Y", "name": "x", "command": "C:/a.exe"},                              # bad id
])
def test_tools_refuses_unsafe_entries(tool):
    assert client.put("/hub/tools", json={"tools": [tool]}).status_code == 400


def test_open_tool_passes_hub_and_client(tmp_path, monkeypatch):
    exe = tmp_path / "affidavits.exe"
    exe.write_bytes(b"")
    tools.save_tools([{"id": "affidavits", "name": "מחולל תצהירים", "command": str(exe)}])
    calls = []
    monkeypatch.setattr(tools.subprocess, "Popen", lambda cmd, **kw: calls.append((cmd, kw["env"])))
    r = client.post("/hub/tools/affidavits/open", json={"client_id": "abc_1"})
    assert r.status_code == 200
    cmd, env = calls[0]
    assert cmd == [str(exe)]
    assert env["CLAIMS_WIZARD_CLIENT"] == "abc_1"
    assert env["CLAIMS_WIZARD_HUB"] == str(hub_dir())
    assert env["CLAIMS_WIZARD_URL"].startswith("http")
    assert len(env["CLAIMS_WIZARD_KEY"]) >= 32


def test_open_unknown_tool_is_refused():
    assert client.post("/hub/tools/nothing/open", json={}).status_code == 400


# ---- library -----------------------------------------------------------------


def test_text_extract_docx_and_xlsx(tmp_path):
    from openpyxl import Workbook

    _docx(tmp_path / "a.docx", ["כתב תביעה", "שעות נוספות &amp; חגים"])
    assert extract_text(tmp_path / "a.docx") == "כתב תביעה\nשעות נוספות & חגים\n"
    wb = Workbook()
    wb.active.append(["נספח", 123])
    wb.save(tmp_path / "b.xlsx")
    assert "נספח 123" in extract_text(tmp_path / "b.xlsx")
    (tmp_path / "broken.docx").write_bytes(b"not a zip")
    assert extract_text(tmp_path / "broken.docx") == ""


def test_index_and_search_documents_and_clients(tmp_path):
    docs = tmp_path / "office" / "אחמד חסן"
    docs.mkdir(parents=True)
    _docx(docs / "תצהיר.docx", ["התובע עבד אצל הנתבעת כטייח"])
    (docs / "~$תצהיר.docx").write_bytes(b"lock")      # Office lock file: skipped
    (docs / "סריקה.pdf").write_bytes(b"%PDF")          # listed by name only
    hidden = tmp_path / "office" / ".git"
    hidden.mkdir()
    (hidden / "x.txt").write_text("טייח", encoding="utf-8")
    cases.save_case("c1", _input("אחמד"))

    assert client.put("/hub/library/roots", json={"roots": [str(tmp_path / "office")]}).status_code == 200
    result = library.refresh(hub_api._summaries, hub_api._matters)
    assert result["updated"] == 2

    hits = client.get("/hub/search", params={"q": "טייח"}).json()["results"]
    assert [h["title"] for h in hits] == ["תצהיר.docx"]
    # A word inside a longer word ("לטייח"/"כטייח") is found, and the match is marked
    assert "[[טייח]]" in hits[0]["snippet"]
    # The document sits in a folder named after the client: tied to that client
    assert hits[0]["client_id"] == "c1"

    names = [h["title"] for h in client.get("/hub/search", params={"q": "סריקה"}).json()["results"]]
    assert names == ["סריקה.pdf"]
    clients = client.get("/hub/search", params={"q": "אחמד", "kind": "clients"}).json()["results"]
    assert [(c["kind"], c["case_id"]) for c in clients] == [("client", "c1")]

    one = client.get("/hub/clients/c1").json()
    assert one["worker_name"] == "אחמד חסן"
    assert sorted(d["name"] for d in one["documents"]) == ["סריקה.pdf", "תצהיר.docx"]


def test_reindex_reads_only_changed_files_and_drops_deleted(tmp_path):
    root = tmp_path / "office"
    root.mkdir()
    (root / "a.txt").write_text("ראשון", encoding="utf-8")
    (root / "b.txt").write_text("שני", encoding="utf-8")
    library.set_roots([str(root)])
    assert library.index_documents()["updated"] == 2
    assert library.index_documents()["updated"] == 0
    (root / "b.txt").unlink()
    assert library.index_documents()["removed"] == 1
    assert library.status()["documents"] == 1


def test_missing_folder_keeps_its_documents(tmp_path, monkeypatch):
    root = tmp_path / "drive"
    root.mkdir()
    (root / "a.txt").write_text("מסמך", encoding="utf-8")
    library.set_roots([str(root)])
    library.index_documents()
    (root / "a.txt").unlink()
    root.rmdir()                       # e.g. a disconnected drive
    assert library.index_documents()["removed"] == 0
    assert library.status()["documents"] == 1


def test_roots_must_exist():
    r = client.put("/hub/library/roots", json={"roots": ["Z:/no/such/folder"]})
    assert r.status_code == 400


def test_removing_a_root_drops_its_documents(tmp_path):
    root = tmp_path / "office"
    root.mkdir()
    (root / "a.txt").write_text("מסמך", encoding="utf-8")
    library.set_roots([str(root)])
    library.index_documents()
    library.set_roots([])
    assert library.status()["documents"] == 0


def test_library_never_changes_the_files(tmp_path):
    root = tmp_path / "office"
    root.mkdir()
    _docx(root / "a.docx", ["טקסט"])
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in root.iterdir()}
    library.set_roots([str(root)])
    library.index_documents()
    assert {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in root.iterdir()} == before


def test_open_document_only_from_the_library(tmp_path):
    other = tmp_path / "secret.txt"
    other.write_text("x", encoding="utf-8")
    assert client.post("/hub/documents/open", json={"path": str(other)}).status_code == 404


def test_other_tools_can_read_the_library_file(tmp_path):
    root = tmp_path / "office"
    root.mkdir()
    (root / "a.txt").write_text("מסמך", encoding="utf-8")
    library.set_roots([str(root)])
    library.index_documents()
    uri = "file:" + str(library.db_path()).replace("\\", "/") + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as conn:
        assert conn.execute("SELECT name FROM documents").fetchall() == [("a.txt",)]


def test_short_words_still_search():
    cases.save_case("c2", _input("עלי", "גד"))
    hits = client.get("/hub/search", params={"q": "גד", "kind": "clients"}).json()["results"]
    assert [h["case_id"] for h in hits] == ["c2"]


# ---- discovery ---------------------------------------------------------------


def test_discovery_file_tells_tools_where_everything_is():
    hub_api.write_discovery("http://127.0.0.1:8765")
    data = json.loads((hub_dir() / "hub.json").read_text(encoding="utf-8"))
    assert data["hub_api"] == 1
    assert data["url"] == "http://127.0.0.1:8765"
    assert data["files"]["settings"].endswith("office.json")
    assert (hub_dir() / "office.json").exists()
    assert client.get("/hub/info").json()["hub_api"] == 1


def test_hub_refuses_other_websites():
    r = client.get("/hub/search", params={"q": "x"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_search_by_case_folder_name_only(tmp_path, monkeypatch):
    """Folder search finds the case folder once, never matches document text."""
    root = tmp_path / "LP"
    case = root / "2024" / "אחמד חסן נגד אבן ובניין"
    (case / "תצהירים").mkdir(parents=True)
    (case / "כתב תביעה.txt").write_text("טקסט", encoding="utf-8")
    (case / "תצהירים" / "תצהיר.txt").write_text("טקסט", encoding="utf-8")
    other = root / "2024" / "מוחמד עלי"
    other.mkdir(parents=True)
    (other / "מכתב.txt").write_text("אחמד חסן העיד", encoding="utf-8")   # name only in the text
    library.set_roots([str(root)])
    library.index_documents()

    hits = client.get("/hub/search", params={"q": "אחמד חסן", "kind": "folders"}).json()["results"]
    assert [(h["kind"], h["title"], h["documents"]) for h in hits] == [("folder", "אחמד חסן נגד אבן ובניין", 2)]
    # The text search still finds the letter
    assert any(h.get("title") == "מכתב.txt"
               for h in client.get("/hub/search", params={"q": "אחמד חסן"}).json()["results"])

    monkeypatch.setattr(hub_api.sys, "platform", "win32")
    assert client.post("/hub/folders/open", json={"path": hits[0]["path"]}).status_code == 200
    assert client.post("/hub/folders/open", json={"path": str(tmp_path)}).status_code == 404


def test_search_by_industry_lists_cases(tmp_path):
    root = tmp_path / "LP"
    halls1 = root / "2023" / "סמיר כהן נגד אולמי הדקל"
    halls2 = root / "2024" / "ראמי עודה"
    build = root / "2024" / "יוסף לוי"
    for d in (halls1, halls2, build):
        d.mkdir(parents=True)
    (halls1 / "כתב תביעה.txt").write_text("התובע עבד כמלצר באולם האירועים", encoding="utf-8")
    (halls1 / "תצהיר.txt").write_text("עבודה בגן אירועים", encoding="utf-8")
    (halls2 / "מכתב.txt").write_text("קייטרינג ואירועים", encoding="utf-8")
    (build / "כתב תביעה.txt").write_text("התובע עבד כטפסן באתר בנייה", encoding="utf-8")
    library.set_roots([str(root)])
    library.index_documents()
    case = _input("עלי", "חסן")
    case["industry"] = "halls"
    cases.save_case("h1", case)

    hits = client.get("/hub/search/industry", params={"industry": "halls"}).json()["results"]
    assert [(h["kind"], h.get("case_id") or h["title"]) for h in hits] == [
        ("client", "h1"), ("folder", "סמיר כהן נגד אולמי הדקל"), ("folder", "ראמי עודה")]
    assert hits[1]["documents"] == 2
    assert "מלצר" in hits[1]["terms"]
    built = client.get("/hub/search/industry", params={"industry": "construction"}).json()["results"]
    assert [h["title"] for h in built] == ["יוסף לוי"]
    assert client.get("/hub/search/industry", params={"industry": "nothing"}).status_code == 400
    names = [i["name"] for i in client.get("/hub/industries").json()["industries"]]
    assert "אולמות וגני אירועים" in names


# ---- היכל המשפט in the search -----------------------------------------------------

from pathlib import Path  # noqa: E402

DATA = Path(__file__).parent / "data" / "hub"


def test_text_readers_are_installed():
    """The .doc and PDF readers need olefile and pypdf (pyproject.toml). When they are missing
    the reader gives '' and the documents are found by name only, so check them first, with a
    clear message (21.12.2026: an environment without "poetry install" failed only on .doc)."""
    import importlib

    for module in ("olefile", "pypdf"):
        try:
            importlib.import_module(module)
        except ImportError:
            pytest.fail(f"{module} is not installed: run 'poetry install' in backend/")


def test_text_extract_old_word_and_pdf():
    assert extract_text(DATA / "תצהיר-ישן.doc") == "תצהיר עדות ראשית של התובע\nהתובע עבד כטייח אצל הנתבעת\n"
    assert extract_text(DATA / "english.doc") == "Plain English only file\nsecond line\n"
    assert "התובע עבד כטייח" in extract_text(DATA / "תצהיר.pdf")


def test_text_extract_broken_old_word_and_pdf(tmp_path):
    (tmp_path / "a.doc").write_bytes(b"not a word file")
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4 broken")
    assert extract_text(tmp_path / "a.doc") == ""
    assert extract_text(tmp_path / "a.pdf") == ""


def test_pdf_hebrew_in_visual_order_is_turned_back():
    from app.hub.text_extract import _logical_order
    assert _logical_order("ןסח דמחא דבע םוקמב") == "חסן אחמד עבד במקום"
    assert _logical_order("אחמד חסן עבד במקום") == "אחמד חסן עבד במקום"   # already right


def _lp_office(tmp_path):
    docs = tmp_path / "lp" / "Docs"
    case = docs / "DOC00001" / "27" / "00003"
    case.mkdir(parents=True)
    (docs / "DOC00001" / "הודעה.txt").write_text("מכתב ללקוח", encoding="utf-8")
    (case / "כתב תביעה.txt").write_text("התובע עבד כטייח", encoding="utf-8")
    (docs / "DOC00001" / "סל מחזור").mkdir()
    (docs / "DOC00001" / "סל מחזור" / "נמחק.txt").write_text("טייח", encoding="utf-8")
    labels = [
        {"path": str(docs / "DOC00001"), "client": "אחמד חסן", "client_number": "00001",
         "case": "", "case_type": "", "court_case": ""},
        {"path": str(case), "client": "אחמד חסן", "client_number": "00001",
         "case": "נ' אבן ובניין", "case_type": "דיני עבודה", "court_case": "12345-01-24"},
    ]
    return docs, case, labels


def test_lawpalace_folders_found_by_client_name(tmp_path):
    docs, case, labels = _lp_office(tmp_path)
    cases.save_case("c1", _input("אחמד"))
    assert library.add_lawpalace_root(docs) is True
    library.refresh(hub_api._summaries, hub_api._matters, lambda: labels)

    hits = client.get("/hub/search", params={"q": "חסן אחמד", "kind": "folders"}).json()["results"]
    folders = [h for h in hits if h["kind"] == "folder"]
    assert [(h["title"], h["subtitle"], h["documents"]) for h in folders] == [
        ("אחמד חסן", "לקוח מספר 00001", 2),
        ("אחמד חסן", "דיני עבודה · נ' אבן ובניין · 12345-01-24", 1),
    ]
    # by court number too
    hits = client.get("/hub/search", params={"q": "12345-01-24", "kind": "folders"}).json()["results"]
    assert [h["path"] for h in hits] == [str(case)]
    # a document found by its text shows the client and the case it belongs to
    doc = client.get("/hub/search", params={"q": "טייח"}).json()["results"]
    assert [(d["title"], d["case"]) for d in doc] == [
        ("כתב תביעה.txt", "אחמד חסן · דיני עבודה · נ' אבן ובניין · 12345-01-24")]   # not the recycle bin
    # the documents of the client's folder are tied to the wizard client of the same name
    assert sorted(d["name"] for d in client.get("/hub/clients/c1").json()["documents"]) == ["הודעה.txt", "כתב תביעה.txt"]
    status = client.get("/hub/library/status").json()
    assert (status["lawpalace_clients"], status["lawpalace_cases"]) == (1, 1)


def test_lawpalace_root_added_once(tmp_path):
    docs, _, _ = _lp_office(tmp_path)
    assert library.add_lawpalace_root(docs) is True
    assert [r["label"] for r in library.list_roots()] == ["היכל המשפט"]
    library.set_roots([])                     # the user removed it in Settings
    assert library.add_lawpalace_root(docs) is False
    assert library.list_roots() == []
    assert library.add_lawpalace_root(None) is False


def test_lawpalace_read_failure_keeps_the_last_names(tmp_path):
    docs, _, labels = _lp_office(tmp_path)
    library.set_roots([str(docs)])
    library.refresh(hub_api._summaries, hub_api._matters, lambda: labels)

    def broken():
        raise OSError("locked")
    library.refresh(hub_api._summaries, hub_api._matters, broken)
    library.refresh(hub_api._summaries, hub_api._matters, lambda: [])
    assert library.status()["lawpalace_clients"] == 1


def test_old_library_keeps_folders_and_reads_doc_and_pdf_again(tmp_path):
    """A library made before 0.20.8 (schema 2): the chosen folders stay, and its .doc/.pdf files,
    listed then by name only, are read on the next run."""
    import shutil
    root = tmp_path / "office"
    root.mkdir()
    shutil.copy(DATA / "תצהיר-ישן.doc", root / "ישן.doc")
    (root / "a.txt").write_text("מסמך", encoding="utf-8")
    library.set_roots([str(root)])
    library.index_documents()
    with sqlite3.connect(library.db_path()) as conn:           # make it look like 0.20.7
        conn.execute("UPDATE documents SET has_text=0 WHERE ext='doc'")
        conn.execute("DELETE FROM documents_fts WHERE rowid IN (SELECT id FROM documents WHERE ext='doc')")
        conn.execute("INSERT INTO documents_fts (rowid, name, folder, body) SELECT id, 'ישן', '', '' FROM documents WHERE ext='doc'")
        conn.execute("DELETE FROM meta WHERE key='text_suffixes'")
        conn.execute("DROP TABLE lp_folders")
        conn.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
    assert [r["path"] for r in library.list_roots()] == [str(root)]
    assert library.index_documents()["updated"] == 1            # only the .doc
    assert [h["title"] for h in client.get("/hub/search", params={"q": "כטייח"}).json()["results"]] == ["ישן.doc"]
