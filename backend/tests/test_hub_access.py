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


