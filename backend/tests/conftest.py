"""Test isolation: no real preferences file, and no window ever opens on the user's PC.

Some tests export files and "open" them or show them in File Explorer (winpaths); on
Windows that opened real Explorer / Word windows during every test run (user, 11.12.2026).
"""

import os
import types

import pytest

from app import preferences, source_backup, winpaths


@pytest.fixture(autouse=True)
def _isolated_preferences(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")


@pytest.fixture(autouse=True)
def _no_windows(monkeypatch):
    monkeypatch.setattr(os, "startfile", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(winpaths, "subprocess", types.SimpleNamespace(Popen=lambda *a, **k: None))
    monkeypatch.setattr(winpaths, "_place_window", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _isolated_hub(tmp_path, monkeypatch):
    """The hub's files (shared settings, tools, library) go to a temp folder, never to AppData."""
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))


@pytest.fixture(autouse=True)
def _isolated_source_backup(tmp_path, monkeypatch):
    """The weekly code backup keeps its state and copies in a temp folder, never in AppData/Documents."""
    monkeypatch.setattr(source_backup, "STATE_FILE", tmp_path / "source_backup.json")
    monkeypatch.setattr(source_backup, "default_folder", lambda: tmp_path / "code-backup")
