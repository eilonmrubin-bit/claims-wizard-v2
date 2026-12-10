"""Update check against GitHub Releases, and the file swap."""

import pytest

from app import updates


def _release(tag, asset="ClaimsWizard.exe", **extra):
    return {
        "tag_name": tag,
        "body": "תיקונים",
        "assets": [{"name": asset, "browser_download_url": "https://example/x.exe", "size": 10}],
        **extra,
    }


def test_newer_release_is_offered():
    info = updates.evaluate_release(_release("v0.9.1"), current="0.9.0")
    assert info.available and info.latest == "0.9.1" and info.notes == "תיקונים"
    assert info.download_url == "https://example/x.exe"


@pytest.mark.parametrize("release", [
    _release("v0.9.0"),                    # same version
    _release("v0.8.5"),                    # older
    _release("v0.9.1", asset="other.zip"), # no program attached
    _release("v0.9.1", prerelease=True),
    _release("v0.9.1", draft=True),
    {},
])
def test_no_update(release):
    assert not updates.evaluate_release(release, current="0.9.0").available


def test_offline_means_no_update(monkeypatch):
    def fail(url):
        raise OSError("offline")
    monkeypatch.setattr(updates, "_fetch_json", fail)
    info = updates.check_for_update()
    assert not info.available
    assert not info.reachable


def test_swap_program(tmp_path):
    program = tmp_path / "אשף התביעות.exe"
    program.write_text("old")
    downloaded = tmp_path / "new.download"
    downloaded.write_text("new")
    updates.swap_program(downloaded, program)
    assert program.read_text() == "new"
    assert (tmp_path / "אשף התביעות.exe.old").read_text() == "old"
    updates.remove_leftovers(program)
    assert not (tmp_path / "אשף התביעות.exe.old").exists()


def test_apply_needs_installed_program(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setattr(updates, "restart_hook", None)
    assert TestClient(app).post("/update/apply").status_code == 501
