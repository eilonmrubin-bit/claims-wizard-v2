"""Keep tests away from the user's own preferences file (some defaults come from it)."""

import pytest

from app import preferences


@pytest.fixture(autouse=True)
def _isolated_preferences(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")
