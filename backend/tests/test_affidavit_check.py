"""The claim's hidden marker and the home screen's affidavit card (POST /affidavit/check)."""

import io
import zipfile

from fastapi.testclient import TestClient

from app import __version__
from app.export.claim_marker import add_marker, read_marker
from app.main import app
from tests.test_claim_export import _computed_ssot

client = TestClient(app)


def _claim(case_id: str | None = None) -> bytes:
    body = {"ssot": _computed_ssot()}
    if case_id:
        body["case_id"] = case_id
    response = client.post("/export/claim", json=body)
    assert response.status_code == 200
    return response.content


def test_claim_carries_the_marker_and_stays_a_valid_document():
    content = _claim("abc-123")
    assert read_marker(content) == {"version": __version__, "case_id": "abc-123"}
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        assert z.testzip() is None
        types = z.read("[Content_Types].xml").decode()
        rels = z.read("_rels/.rels").decode()
        assert types.count("/docProps/custom.xml") == 1
        assert rels.count("custom-properties") == 1
        # Nothing visible: the document body has no trace of it
        assert "ClaimsWizard" not in z.read("word/document.xml").decode()


def test_marker_is_replaced_not_doubled():
    once = add_marker(_claim("first"), "1.0.0", "first")
    twice = add_marker(once, "2.0.0", "second")
    assert read_marker(twice) == {"version": "2.0.0", "case_id": "second"}
    with zipfile.ZipFile(io.BytesIO(twice)) as z:
        assert z.namelist().count("docProps/custom.xml") == 1
        assert z.read("_rels/.rels").decode().count("custom-properties") == 1


def test_check_wizard_claim_of_unknown_client():
    r = client.post("/affidavit/check?name=x.docx", content=_claim("no-such-client"))
    assert r.status_code == 200
    assert r.json() == {"wizard": True, "case_id": None, "client_name": None, "worker_name": None}


def test_check_other_files_are_refused():
    # A Word file without the marker, and a file that is not Word at all
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document/>")
    assert client.post("/affidavit/check?name=other.docx", content=buf.getvalue()).json() == {"wizard": False}
    assert client.post("/affidavit/check?name=a.pdf", content=b"%PDF-1.4").json() == {"wizard": False}
    assert read_marker(b"not a zip") is None
