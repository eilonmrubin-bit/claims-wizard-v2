"""The hub answers only the wizard's own screens (docs/skills/hub/SKILL.md; user 21.12.2026:
no other program reads the wizard's clients or library)."""

import pytest
from fastapi.testclient import TestClient

from app import cases
from app.main import app

wizard = TestClient(app, headers={"sec-fetch-site": "same-origin"})
outsider = TestClient(app)


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "cases")


def test_only_the_wizard_screens_get_an_answer():
    for path in ("/hub/search?q=abc", "/hub/settings", "/hub/library/status", "/hub/industries"):
        assert outsider.get(path).status_code == 401, path
        assert wizard.get(path).status_code == 200, path


def test_a_key_header_opens_nothing():
    keyed = TestClient(app, headers={"x-claims-wizard-key": "x" * 43})
    assert keyed.get("/hub/settings").status_code == 401


@pytest.mark.parametrize("path", ["/hub/tools", "/hub/clients", "/hub/clients/abc_1", "/hub/access-log", "/hub/info"])
def test_tool_shelf_and_client_export_are_gone(path):
    assert wizard.get(path).status_code == 404


def test_office_tools_open_only_listed_links_and_only_from_the_wizard(monkeypatch):
    from app.hub import office_tools
    opened: list[str] = []
    monkeypatch.setattr(office_tools.webbrowser, "open", opened.append)
    assert wizard.post("/hub/office-tools/affidavit-editor/open").status_code == 200
    assert opened == [office_tools.OFFICE_TOOLS["affidavit-editor"]]
    assert all(u.startswith("https://claude.ai/") for u in office_tools.OFFICE_TOOLS.values())
    assert wizard.post("/hub/office-tools/https%3A%2F%2Fevil.example/open").status_code == 404
    assert outsider.post("/hub/office-tools/affidavit-editor/open").status_code == 401
