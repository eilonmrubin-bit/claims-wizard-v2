"""Laptop → main system transfer (user, 21.12.2026): new, updated, conflicts, locks; nothing lost."""

import json

import pytest
from fastapi.testclient import TestClient

from app import case_folder, case_sync, cases
from app.main import app


@pytest.fixture
def setup(tmp_path, monkeypatch):
    laptop, main = tmp_path / "laptop", tmp_path / "main"
    laptop.mkdir()
    main.mkdir()
    monkeypatch.setattr(case_folder, "SETTINGS_FILE", tmp_path / "cases_folder.json")
    monkeypatch.setattr(case_folder, "DEFAULT_DIR", laptop)
    monkeypatch.setattr(cases, "CASES_DIR", laptop)
    monkeypatch.setattr(case_sync, "STATE_FILE", tmp_path / "sync_state.json")
    case_sync.set_main(str(main))
    return laptop, main


def _inp(name, salary=1):
    return {"case_metadata": {"case_name": name}, "personal_details": {"first_name": name}, "x": salary}


def _main_edit(main, case_id, name, salary):
    data = json.loads((main / f"{case_id}.case").read_text(encoding="utf-8"))
    data["input"] = _inp(name, salary)
    data["last_modified_by"] = "OFFICE"
    (main / f"{case_id}.case").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _statuses(preview):
    return {i["case_id"]: i["status"] for i in preview["items"]}


def test_new_clients_are_copied_and_then_unchanged(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    assert _statuses(case_sync.preview()) == {"a1": "new"}
    assert case_sync.apply()["copied"] == 1
    assert (main / "a1.case").exists()
    p = case_sync.preview()
    assert p["items"] == [] and p["unchanged"] == 1


def test_change_on_laptop_only_replaces_and_keeps_old_version(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    assert _statuses(case_sync.preview()) == {"a1": "updated"}
    assert case_sync.apply()["updated"] == 1
    assert json.loads((main / "a1.case").read_text(encoding="utf-8"))["input"]["x"] == 2
    assert len(list((main / case_sync.PREVIOUS_DIRNAME).glob("a1 *.case"))) == 1


def test_change_on_main_only_is_left_alone(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    _main_edit(main, "a1", "אחמד", 5)
    assert case_sync.preview()["items"] == []
    case_sync.apply()
    assert json.loads((main / "a1.case").read_text(encoding="utf-8"))["input"]["x"] == 5


def test_changed_on_both_is_a_conflict_the_user_decides(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    _main_edit(main, "a1", "אחמד", 5)
    item = case_sync.preview()["items"][0]
    assert item["status"] == "conflict" and item["main_by"] == "OFFICE"
    # no choice: skipped, nothing changes
    assert case_sync.apply()["skipped"] == 1
    assert json.loads((main / "a1.case").read_text(encoding="utf-8"))["input"]["x"] == 5
    # "main": the main system's version comes to the laptop
    assert case_sync.apply({"a1": "main"})["from_main"] == 1
    assert cases.load_case("a1").input["x"] == 5
    assert case_sync.preview()["items"] == []


def test_conflict_keep_both_adds_a_copy(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    _main_edit(main, "a1", "אחמד", 5)
    assert case_sync.apply({"a1": "both"})["both"] == 1
    files = sorted(p.name for p in main.glob("*.case"))
    assert len(files) == 2
    copy = [json.loads(p.read_text(encoding="utf-8")) for p in main.glob("*.case") if p.name != "a1.case"][0]
    assert copy["input"]["case_metadata"]["case_name"] == "אחמד" + case_sync.COPY_SUFFIX
    assert case_sync.preview()["items"] == []  # not asked again until the laptop changes it


def test_never_transferred_and_different_is_a_conflict(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    (main / "a1.case").write_text(json.dumps({"input": _inp("אחמד", 9)}), encoding="utf-8")
    assert _statuses(case_sync.preview()) == {"a1": "conflict"}
    assert case_sync.apply({"a1": "laptop"})["updated"] == 1


def test_client_open_on_main_is_skipped(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    (main / ".locks").mkdir()
    (main / ".locks" / "a1.json").write_text(json.dumps({"session": "x", "computer": "OFFICE"}), encoding="utf-8")
    item = case_sync.preview()["items"][0]
    assert item["status"] == "locked" and item["computer"] == "OFFICE"
    assert case_sync.apply()["skipped"] == 1


def test_matters_are_merged(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    (laptop / "matters.json").write_text(json.dumps({"format": 1, "matters": [
        {"id": "m1", "name": "אחים", "client_ids": ["a1"], "created_at": ""}]}), encoding="utf-8")
    case_sync.apply()
    assert json.loads((main / "matters.json").read_text(encoding="utf-8"))["matters"][0]["client_ids"] == ["a1"]


def test_main_unreachable_or_not_set(setup, tmp_path):
    laptop, main = setup
    case_sync.set_main(str(tmp_path / "gone"))
    with pytest.raises(case_sync.SyncError, match="לא זמינה"):
        case_sync.preview()
    case_sync.set_main(None)
    with pytest.raises(case_sync.SyncError, match="לא נקבעה"):
        case_sync.preview()


def test_not_offered_on_a_computer_using_the_shared_folder(setup):
    laptop, main = setup
    case_folder.choose(str(main), copy_existing=False)
    assert case_sync.settings()["available"] is False
    with pytest.raises(case_sync.SyncError, match="כבר שומר"):
        case_sync.preview()


def test_api(setup):
    laptop, main = setup
    client = TestClient(app)
    cases.save_case("a1", _inp("אחמד"))
    assert client.get("/cases/sync").json()["main"] == str(main)
    assert client.post("/cases/sync/preview").json()["items"][0]["status"] == "new"
    assert client.post("/cases/sync/apply", json={"choices": {}}).json()["copied"] == 1
    client.put("/cases/sync", json={"path": None})
    res = client.post("/cases/sync/preview")
    assert res.status_code == 409 and "לא נקבעה" in res.json()["detail"]
