"""Shared clients folder on the office network + edit locks (user, 21.12.2026)."""

import json
import os
import time

import pytest
from fastapi.testclient import TestClient

from app import case_folder, case_locks, cases
from app.main import app


@pytest.fixture
def folders(tmp_path, monkeypatch):
    local = tmp_path / "local"
    shared = tmp_path / "shared"
    local.mkdir()
    shared.mkdir()
    monkeypatch.setattr(case_folder, "SETTINGS_FILE", tmp_path / "appdata" / "cases_folder.json")
    monkeypatch.setattr(case_folder, "DEFAULT_DIR", local)
    monkeypatch.setattr(cases, "CASES_DIR", local)
    monkeypatch.setattr(case_locks, "_current", None)
    return local, shared


def _input(name="לקוח"):
    return {"case_metadata": {"case_name": name}, "personal_details": {"first_name": name}}


def test_default_is_this_computer(folders):
    local, _ = folders
    st = case_folder.status()
    assert st["shared"] is False and st["reachable"] is True
    assert st["path"] == str(local)


def test_choose_shared_copies_existing_clients(folders):
    local, shared = folders
    assert cases.save_case("a1", _input("א")).success
    (local / "matters.json").write_text(json.dumps({"format": 1, "matters": [
        {"id": "m1", "name": "אחים", "client_ids": ["a1"], "created_at": ""}]}), encoding="utf-8")
    result = case_folder.choose(str(shared), copy_existing=True)
    assert result["copied"] == 1 and result["shared"] is True
    assert cases.CASES_DIR == shared
    assert (shared / "a1.case").exists() and (local / "a1.case").exists()  # copy, never move
    assert json.loads((shared / "matters.json").read_text(encoding="utf-8"))["matters"][0]["client_ids"] == ["a1"]
    # the choice survives a restart
    cases.CASES_DIR = local
    case_folder.apply()
    assert cases.CASES_DIR == shared


def test_new_subfolder_is_created(folders):
    _, shared = folders
    case_folder.choose(str(shared / "אשף התביעות"), copy_existing=False)
    assert (shared / "אשף התביעות").is_dir() and cases.CASES_DIR == shared / "אשף התביעות"


def test_copy_never_overwrites(folders):
    local, shared = folders
    cases.save_case("a1", _input("כאן"))
    (shared / "a1.case").write_text("{}", encoding="utf-8")
    result = case_folder.choose(str(shared), copy_existing=True)
    assert result == {**result, "copied": 0, "skipped": 1}
    assert (shared / "a1.case").read_text(encoding="utf-8") == "{}"


def test_missing_folder_is_refused(folders, tmp_path):
    with pytest.raises(ValueError, match="לא נמצאה"):
        case_folder.choose(str(tmp_path / "nope" / "deeper"), copy_existing=False)
    with pytest.raises(ValueError, match="מיקום מלא"):
        case_folder.choose("relative\\path", copy_existing=False)
    assert case_folder.status()["shared"] is False


def test_back_to_this_computer(folders):
    local, shared = folders
    case_folder.choose(str(shared), copy_existing=False)
    case_folder.choose(None, copy_existing=False)
    assert cases.CASES_DIR == local and case_folder.status()["shared"] is False


def test_unreachable_shared_folder_never_saves_elsewhere(folders, tmp_path):
    local, _ = folders
    gone = tmp_path / "gone"
    gone.mkdir()
    case_folder.choose(str(gone), copy_existing=False)
    gone.rmdir()  # the main computer was switched off
    r = cases.save_case("a1", _input())
    assert not r.success and "לא זמינה" in r.error
    assert not gone.exists() and not (local / "a1.case").exists()
    assert "לא זמינה" in cases.load_case("a1").error
    client = TestClient(app)
    res = client.get("/cases/list")
    assert res.status_code == 503 and "המחשב הראשי" in res.json()["detail"]


def test_lock_blocks_another_computer(folders, monkeypatch):
    cases.save_case("a1", _input())
    lock = cases.CASES_DIR / ".locks" / "a1.json"
    lock.parent.mkdir()
    lock.write_text(json.dumps({"session": "other", "computer": "OFFICE-2", "since": "2026-12-21T10:30:00"}),
                    encoding="utf-8")
    assert case_locks.acquire("a1")["computer"] == "OFFICE-2"
    r = cases.save_case("a1", _input("שינוי"), guard=True)
    assert not r.success and r.conflict and "OFFICE-2" in r.error and "10:30" in r.error
    # a lock not renewed for 3 minutes (computer off, program closed) no longer counts
    old = time.time() - case_locks.STALE_SECONDS - 5
    os.utime(lock, (old, old))
    assert case_locks.acquire("a1") is None
    assert cases.save_case("a1", _input("שינוי"), guard=True).success


def test_own_lock_and_release(folders):
    cases.save_case("a1", _input())
    cases.save_case("b2", _input())
    assert case_locks.acquire("a1") is None
    assert case_locks.holder("a1") is None  # our own lock never blocks us
    assert case_locks.acquire("b2") is None
    assert not (cases.CASES_DIR / ".locks" / "a1.json").exists()  # opening another client releases
    case_locks.release("b2")
    assert not (cases.CASES_DIR / ".locks" / "b2.json").exists()


def test_save_after_another_computer_saved_is_refused(folders, monkeypatch):
    first = cases.save_case("a1", _input())
    base = first.saved_at
    # another computer (another session) saved the client meanwhile
    with monkeypatch.context() as m:
        m.setattr(case_locks, "SESSION_ID", "other-session")
        m.setattr(case_locks, "computer_name", lambda: "OFFICE-2")
        time.sleep(0.01)
        assert cases.save_case("a1", _input("שם")).success
    r = cases.save_case("a1", _input("שלי"), base_modified=base, guard=True)
    assert not r.success and r.conflict and "OFFICE-2" in r.error


def test_save_from_same_base_passes(folders, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(case_locks, "SESSION_ID", "other-session")
        first = cases.save_case("a1", _input())
    # this computer opened the client after the other computer's save: no conflict
    assert cases.save_case("a1", _input("שלי"), base_modified=first.saved_at, guard=True).success
    data = json.loads((cases.CASES_DIR / "a1.case").read_text(encoding="utf-8"))
    assert data["saved_by_session"] == case_locks.SESSION_ID and data["last_modified_by"]


def test_api_folder_and_load_read_only(folders):
    _, shared = folders
    client = TestClient(app)
    assert client.get("/cases/folder").json()["shared"] is False
    res = client.post("/cases/folder", json={"path": str(shared), "copy_existing": True})
    assert res.status_code == 200 and res.json()["shared"] is True
    assert client.post("/cases/folder", json={"path": str(shared / "x" / "y")}).status_code == 422
    cases.save_case("a1", _input())
    lock = shared / ".locks" / "a1.json"
    lock.parent.mkdir(exist_ok=True)
    lock.write_text(json.dumps({"session": "other", "computer": "OFFICE-2"}), encoding="utf-8")
    body = client.post("/cases/load", json={"case_id": "a1"}).json()
    assert body["success"] and body["read_only"] and "OFFICE-2" in body["read_only_message"]
    save = client.post("/cases/save", json={"case_id": "a1", "input": _input("x")}).json()
    assert save["success"] is False and save["conflict"] is True
    lock.unlink()
    assert client.post("/cases/a1/lock").json()["read_only"] is False
    assert client.post("/cases/a1/unlock").json()["released"] is True


# --- Office settings (office.json) shared through the same folder (user, 21.12.2026) ---

@pytest.fixture
def hub(tmp_path, monkeypatch):
    folder = tmp_path / "hub"
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(folder))
    return folder


def test_office_settings_follow_the_shared_folder(folders, hub):
    from app.hub import shared_settings
    _, shared = folders
    shared_settings.save_settings({"office": {"lawyers": [{"name": "משרד רובין"}]}})
    assert (hub / "office.json").exists()
    case_folder.choose(str(shared), copy_existing=True)
    # this computer's settings are copied to the shared folder the first time
    assert shared_settings.load_settings()["office"]["lawyers"][0]["name"] == "משרד רובין"
    assert (shared / ".office" / "office.json").exists()
    # the other computer changed them: this one sees the change
    other = json.loads((shared / ".office" / "office.json").read_text(encoding="utf-8"))
    other["office"]["lawyers"][0]["name"] = "משרד רובין ושות'"
    (shared / ".office" / "office.json").write_text(json.dumps(other, ensure_ascii=False), encoding="utf-8")
    assert shared_settings.load_settings()["office"]["lawyers"][0]["name"] == "משרד רובין ושות'"
    # a change here is saved there and in this computer's copy
    shared_settings.save_settings({"office": {"lawyers": [{"name": "חדש"}]}})
    for path in (shared / ".office" / "office.json", hub / "office.json"):
        assert json.loads(path.read_text(encoding="utf-8"))["office"]["lawyers"][0]["name"] == "חדש"


def test_office_settings_when_the_shared_folder_is_down(folders, hub, tmp_path):
    from app.hub import shared_settings
    gone = tmp_path / "gone"
    gone.mkdir()
    case_folder.choose(str(gone), copy_existing=False)
    shared_settings.save_settings({"office": {"lawyers": [{"name": "משרד"}]}})
    import shutil
    shutil.rmtree(gone)
    # reading falls back to this computer's copy; a change is refused (it would be lost for the others)
    assert shared_settings.load_settings()["office"]["lawyers"][0]["name"] == "משרד"
    with pytest.raises(case_folder.FolderUnavailable):
        shared_settings.save_settings({"office": {"lawyers": [{"name": "אחר"}]}})
