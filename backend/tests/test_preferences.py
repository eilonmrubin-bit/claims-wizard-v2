"""Desktop preferences: defaults, validation, persistence and launcher flags."""

import pytest
from fastapi.testclient import TestClient

from app import preferences
from app.main import app


@pytest.fixture(autouse=True)
def tmp_prefs(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")


def test_default_is_maximized():
    assert preferences.load_preferences() == {"window_mode": "maximized"}
    assert preferences.window_args(preferences.load_preferences()) == ["--start-maximized"]


def test_save_and_flags():
    preferences.save_preferences({"window_mode": "window"})
    assert preferences.load_preferences()["window_mode"] == "window"
    assert preferences.window_args({"window_mode": "window"}) == ["--window-size=1400,900"]
    assert preferences.window_args({"window_mode": "fullscreen"}) == ["--start-fullscreen"]


def test_invalid_value_rejected_and_corrupt_file_falls_back(tmp_path):
    with pytest.raises(ValueError):
        preferences.save_preferences({"window_mode": "huge"})
    preferences.PREFS_FILE.write_text("{not json", encoding="utf-8")
    assert preferences.load_preferences() == {"window_mode": "maximized"}


def test_api_roundtrip():
    client = TestClient(app)
    assert client.get("/preferences").json() == {"window_mode": "maximized"}
    assert client.put("/preferences", json={"window_mode": "fullscreen"}).json()["window_mode"] == "fullscreen"
    assert client.get("/preferences").json()["window_mode"] == "fullscreen"
    assert client.put("/preferences", json={"window_mode": "x"}).status_code == 422
