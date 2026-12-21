"""The hub's protection layer: keys, per-tool permissions, access log (docs/skills/hub/SKILL.md)."""

import json

import pytest
from fastapi.testclient import TestClient

from app import cases
from app.hub import access, tools
from app.hub.paths import hub_dir
from app.main import app

wizard = TestClient(app, headers={"sec-fetch-site": "same-origin"})
outsider = TestClient(app)


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "cases")


@pytest.fixture
def registered(tmp_path):
    exe = tmp_path / "tool.exe"
    exe.write_bytes(b"")
    tools.save_tools([
        {"id": "affidavits", "name": "מחולל תצהירים", "command": str(exe)},  # default: clients only
        {"id": "analyzer", "name": "מנתח תיקים", "command": str(exe), "permissions": ["clients", "library"]},
    ])
    return {tid: TestClient(app, headers={access.KEY_HEADER: access.tool_key(tid)})
            for tid in ("affidavits", "analyzer")}


def test_no_key_no_data():
    for path in ("/hub/clients", "/hub/search?q=abc", "/hub/settings", "/hub/tools", "/hub/access-log"):
        assert outsider.get(path).status_code == 401, path
    assert outsider.get("/hub/info").status_code == 200  # only where the files are


def test_unknown_key_refused(registered):
    bad = TestClient(app, headers={access.KEY_HEADER: "x" * 43})
    assert bad.get("/hub/clients").status_code == 401


def test_permissions_per_tool(registered):
    aff, ana = registered["affidavits"], registered["analyzer"]
    assert aff.get("/hub/settings").status_code == 200
    assert aff.get("/hub/clients").status_code == 200
    assert aff.get("/hub/search?q=abc").status_code == 403       # no library permission
    assert ana.get("/hub/search?q=abc").status_code == 200
    for c in (aff, ana):                                         # never the wizard's own actions
        assert c.get("/hub/tools").status_code == 403
        assert c.put("/hub/settings", json={"office": {"name": "x"}}).status_code == 403
        assert c.put("/hub/library/roots", json={"roots": []}).status_code == 403
        assert c.get("/hub/access-log").status_code == 403


def test_keys_never_shown_and_dropped_with_the_tool(registered):
    body = wizard.get("/hub/tools").json()
    shown = json.dumps(body)
    assert access.tool_key("affidavits") not in shown and access.tool_key("analyzer") not in shown
    assert body["tools"][0]["permissions"] == ["clients"]
    old = registered["analyzer"]
    wizard.put("/hub/tools", json={"tools": [t for t in body["tools"] if t["id"] != "analyzer"]})
    assert old.get("/hub/clients").status_code == 401


def test_access_log_records_who_what_not_content(registered):
    registered["analyzer"].get("/hub/search?q=סודי-ביותר")
    registered["affidavits"].get("/hub/search?q=abc")
    entries = wizard.get("/hub/access-log").json()["entries"]
    assert entries[0]["tool"] == "affidavits" and entries[0]["allowed"] is False
    assert entries[1]["tool"] == "analyzer" and entries[1]["action"] == "search:all"
    assert "סודי" not in (hub_dir() / access.LOG_FILE).read_text(encoding="utf-8")


def test_wizard_screens_are_not_logged():
    wizard.get("/hub/clients")
    assert wizard.get("/hub/access-log").json()["entries"] == []


def test_log_trimmed(monkeypatch):
    monkeypatch.setattr(access, "LOG_TRIM_AT", 30)
    monkeypatch.setattr(access, "LOG_KEEP", 10)
    for _ in range(40):
        access.log("t", "x")
    lines = (hub_dir() / access.LOG_FILE).read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 30


def test_office_tools_open_only_listed_links_and_only_from_the_wizard(registered, monkeypatch):
    from app.hub import office_tools
    opened: list[str] = []
    monkeypatch.setattr(office_tools.webbrowser, "open", opened.append)
    assert wizard.post("/hub/office-tools/affidavit-editor/open").status_code == 200
    assert opened == [office_tools.OFFICE_TOOLS["affidavit-editor"]]
    assert all(u.startswith("https://claude.ai/") for u in office_tools.OFFICE_TOOLS.values())
    assert wizard.post("/hub/office-tools/https%3A%2F%2Fevil.example/open").status_code == 404
    assert outsider.post("/hub/office-tools/affidavit-editor/open").status_code == 401
    assert registered["analyzer"].post("/hub/office-tools/affidavit-editor/open").status_code == 403
    assert len(opened) == 1
