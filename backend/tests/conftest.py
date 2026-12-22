"""Test isolation: no real preferences file, and no window ever opens on the user's PC.

Some tests export files and "open" them or show them in File Explorer (winpaths); on
Windows that opened real Explorer / Word windows during every test run (user, 11.12.2026).
"""

import os
import types

import pytest

from app import backup_removal, preferences, winpaths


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
def _isolated_backup_marker(tmp_path, monkeypatch):
    """The removed code backup's cleanup marker lives in a temp folder, never in AppData."""
    monkeypatch.setattr(backup_removal, "MARKER", tmp_path / "backup_task_removed")
