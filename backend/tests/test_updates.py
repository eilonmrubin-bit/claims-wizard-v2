"""Update check against GitHub Releases, and the file swap."""

import base64
import io
import re
from pathlib import Path

import pytest

from app import update_crypto, updates

KEY = base64.b64encode(bytes(range(32))).decode()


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


# The encrypted copy at the public update address (the source repository becomes private)

@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setattr(update_crypto, "embedded_key", lambda: update_crypto.parse_key(KEY))


def _serve(monkeypatch, answers):
    """answers: repository -> release, or an exception (no such address, private, offline)."""
    def fetch(url):
        answer = answers[re.search(r"repos/(.+)/releases", url).group(1)]
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(updates, "_fetch_json", fetch)


def test_private_source_updates_from_the_public_address(monkeypatch, with_key):
    _serve(monkeypatch, {updates.UPDATES_REPOSITORY: _release("v99.0.0", asset="ClaimsWizard.update"),
                         updates.REPOSITORY: OSError("404")})
    info = updates.check_for_update()
    assert info.available and info.encrypted and info.latest == "99.0.0"


def test_public_address_not_created_yet(monkeypatch, with_key):
    _serve(monkeypatch, {updates.UPDATES_REPOSITORY: OSError("404"), updates.REPOSITORY: _release("v99.0.0")})
    info = updates.check_for_update()
    assert info.available and not info.encrypted


def test_newest_of_both_addresses_and_public_first_when_equal(monkeypatch, with_key):
    encrypted = _release("v99.0.0", asset="ClaimsWizard.update")
    _serve(monkeypatch, {updates.UPDATES_REPOSITORY: encrypted, updates.REPOSITORY: _release("v99.0.0")})
    assert updates.check_for_update().encrypted
    _serve(monkeypatch, {updates.UPDATES_REPOSITORY: encrypted, updates.REPOSITORY: _release("v99.0.10")})
    assert updates.check_for_update().latest == "99.0.10"


def test_build_without_key_ignores_the_encrypted_file(monkeypatch):
    monkeypatch.setattr(update_crypto, "embedded_key", lambda: None)
    assert not updates.evaluate_release(_release("v99.0.0", asset="ClaimsWizard.update")).available


@pytest.mark.parametrize("damage", ["none", "changed", "other version", "other key"])
def test_download_opens_only_the_right_file(monkeypatch, tmp_path, with_key, damage):
    key = bytes(32) if damage == "other key" else update_crypto.parse_key(KEY)
    blob = update_crypto.encrypt(b"MZ program", key, "98.0.0" if damage == "other version" else "99.0.0")
    assert b"program" not in blob
    if damage == "changed":
        blob = blob[:-1] + bytes([blob[-1] ^ 1])
    monkeypatch.setattr(updates, "program_path", lambda: tmp_path / "ClaimsWizard.exe")
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(blob))
    info = updates.UpdateInfo(available=True, current="1", latest="99.0.0", download_url="https://example/x",
                              size=len(blob), encrypted=True)
    if damage == "none":
        assert updates.download_update(info).read_bytes() == b"MZ program"
    else:
        with pytest.raises(ValueError):
            updates.download_update(info)
        assert list(tmp_path.iterdir()) == []


def test_key_must_be_32_bytes():
    for bad in ("", "abc", base64.b64encode(b"short").decode()):
        with pytest.raises(ValueError):
            update_crypto.parse_key(bad)


def test_release_publishes_where_the_program_looks():
    root = Path(__file__).resolve().parents[2]
    workflow = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert f"UPDATES_REPOSITORY: {updates.UPDATES_REPOSITORY}" in workflow
    assert f"release/{updates.ENCRYPTED_ASSET}" in workflow
    assert "backend/app/_update_key.py" in (root / ".gitignore").read_text(encoding="utf-8")
