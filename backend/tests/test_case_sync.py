"""Laptop → office sync, upload only (user, 21-22.12.2026): new, updated, conflicts, locks; nothing lost."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app import case_folder, case_locks, case_sync, case_transfer, case_versions, cases, matters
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
    monkeypatch.setattr(case_locks, "NAME_FILE", tmp_path / "computer_name.json")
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
    assert case_sync.apply()["new"] == 1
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
    assert len(list((main / case_sync.PREVIOUS_DIRNAME).glob("אחמד *.case"))) == 1


def test_change_on_main_only_is_left_alone(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    _main_edit(main, "a1", "אחמד", 5)
    assert _statuses(case_sync.preview()) == {"a1": "office_newer"}
    done = case_sync.apply()
    assert done["uploaded"] == 0 and done["left"][0]["status"] == "office_newer"
    assert json.loads((main / "a1.case").read_text(encoding="utf-8"))["input"]["x"] == 5
    assert cases.load_case("a1").input["x"] == 1  # upload only: the laptop is not changed


def test_changed_on_both_is_a_conflict_the_user_decides(setup, monkeypatch):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    _main_edit(main, "a1", "אחמד", 5)
    item = case_sync.preview()["items"][0]
    assert item["status"] == "conflict" and item["main_by"] == "OFFICE"
    # no choice (or the old "main" choice, a download): nothing changes on either side
    for choices in ({}, {"a1": "main"}):
        assert [i["status"] for i in case_sync.apply(choices)["left"]] == ["conflict"]
        assert json.loads((main / "a1.case").read_text(encoding="utf-8"))["input"]["x"] == 5
        assert cases.load_case("a1").input["x"] == 2
    # "laptop": replaces, and the office's version is kept
    assert case_sync.apply({"a1": "laptop"})["updated"] == 1
    kept = list((main / case_sync.PREVIOUS_DIRNAME).glob("אחמד *.case"))
    assert [json.loads(p.read_text(encoding="utf-8"))["input"]["x"] for p in kept] == [5]
    # it is not in the clients list, and "פתיחת לקוח מקובץ" brings it back beside the new version
    monkeypatch.setattr(cases, "CASES_DIR", main)
    assert [c.case_id for c in cases.list_cases()] == ["a1"]
    back = case_transfer.import_case(kept[0].read_text(encoding="utf-8"))
    assert back.status == "imported" and back.case_id != "a1"
    assert cases.load_case(back.case_id).input["x"] == 5 and cases.load_case("a1").input["x"] == 2


def _conflict(main, monkeypatch):
    monkeypatch.setenv("COMPUTERNAME", "LAPTOP")
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    _main_edit(main, "a1", "אחמד", 5)


def _in_office(main, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", main)
    return matters.list_matters(), TestClient(app).get("/cases/versions").json()["groups"]


def test_both_versions_in_one_matter_labelled_by_computer(setup, monkeypatch):
    laptop, main = setup
    _conflict(main, monkeypatch)
    assert case_sync.apply({"a1": "both"})["both"] == 1
    assert _statuses(case_sync.preview()) == {"a1": "office_newer"}  # not asked again
    files = {p.stem: json.loads(p.read_text(encoding="utf-8"))["input"] for p in main.glob("*.case")}
    assert files["a1"]["x"] == 5 and sorted(i["x"] for i in files.values()) == [2, 5]
    assert {i["case_metadata"]["case_name"] for i in files.values()} == {"אחמד"}  # the name is not touched
    found, groups = _in_office(main, monkeypatch)
    assert [m["name"] for m in found] == ["אחמד"] and set(found[0]["client_ids"]) == set(files)
    labels = {c["case_id"]: c["computer"] for c in groups[0]["clients"]}
    copy_id = next(c for c in files if c != "a1")
    assert labels == {"a1": "OFFICE", copy_id: "LAPTOP"}
    # one version deleted: no label any more
    (main / f"{copy_id}.case").unlink()
    assert case_versions.list_groups(main) == []


def test_second_version_joins_the_existing_matter(setup, monkeypatch):
    laptop, main = setup
    _conflict(main, monkeypatch)
    (main / "matters.json").write_text(json.dumps({"format": 1, "matters": [
        {"id": "m1", "name": "אחים", "client_ids": ["a1"], "created_at": ""}]}), encoding="utf-8")
    case_sync.apply({"a1": "both"})
    found, _ = _in_office(main, monkeypatch)
    assert len(found) == 1 and found[0]["name"] == "אחים" and len(found[0]["client_ids"]) == 2


@pytest.mark.parametrize("damaged", ["matters.json", "versions.json"])
def test_damaged_grouping_files_are_not_overwritten(setup, monkeypatch, damaged):
    laptop, main = setup
    _conflict(main, monkeypatch)
    (laptop / "matters.json").write_text(json.dumps({"format": 1, "matters": [
        {"id": "m9", "name": "x", "client_ids": ["a1"], "created_at": ""}]}), encoding="utf-8")
    (main / damaged).write_text("{half", encoding="utf-8")
    done = case_sync.apply({"a1": "both"})
    assert [i["status"] for i in done["left"]] == ["conflict"]
    assert done["matters_unreadable"] is (damaged == "matters.json")
    assert (main / damaged).read_text(encoding="utf-8") == "{half"
    assert len(list(main.glob("*.case"))) == 1


def test_damaged_office_file_is_not_overwritten(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    (main / "a1.case").write_text('{"input": {"half', encoding="utf-8")
    assert [i["status"] for i in case_sync.apply()["left"]] == ["office_unreadable"]
    assert (main / "a1.case").read_text(encoding="utf-8") == '{"input": {"half'


def test_damaged_laptop_file_is_reported(setup):
    laptop, main = setup
    (laptop / "bad.case").write_text("{half", encoding="utf-8")
    assert [i["status"] for i in case_sync.apply()["left"]] == ["laptop_unreadable"]
    assert not (main / "bad.case").exists()


def test_another_office_folder_starts_from_the_beginning(setup, tmp_path):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    case_sync.set_main(str(tmp_path / "other"))
    assert case_sync.status()["status"] == "connected"  # the missing last sub-folder was created
    assert case_sync.apply()["new"] == 1
    # back to the first folder: its record is still there
    case_sync.set_main(str(main))
    assert case_sync.preview()["items"] == []


def test_state_of_the_previous_version_is_read(setup, tmp_path):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    here = cases.case_summaries()[0][1]["input_hash"]
    case_sync.STATE_FILE.write_text(json.dumps({"main": str(main), "last_sync": None, "clients": {"a1": here}}),
                                    encoding="utf-8")
    assert _statuses(case_sync.preview()) == {"a1": "deleted"}
    assert case_sync.apply()["uploaded"] == 0 and not (main / "a1.case").exists()


def test_office_file_changed_after_the_check_is_not_replaced(setup, monkeypatch):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    plan = case_sync._plan

    def plan_then_edit(*args):
        items = plan(*args)
        _main_edit(main, "a1", "אחמד", 7)
        return items

    monkeypatch.setattr(case_sync, "_plan", plan_then_edit)
    assert [i["status"] for i in case_sync.apply()["left"]] == ["conflict"]
    assert json.loads((main / "a1.case").read_text(encoding="utf-8"))["input"]["x"] == 7
    assert list(main.glob("*.tmp")) == []


def test_cut_in_the_middle_continues_without_doubles(setup, monkeypatch):
    laptop, main = setup
    _conflict(main, monkeypatch)
    cases.save_case("b2", _inp("סמיר"))
    upload = case_sync._upload
    monkeypatch.setattr(case_sync, "_upload", lambda *a: (_ for _ in ()).throw(OSError("network")))
    with pytest.raises(case_sync.SyncError, match="הועלו 1 לקוחות"):
        case_sync.apply({"a1": "both"})
    monkeypatch.setattr(case_sync, "_upload", upload)
    done = case_sync.apply({"a1": "both"})
    assert done["both"] == 0 and done["new"] == 1
    assert len(list(main.glob("*.case"))) == 3


def test_connection_status(setup, tmp_path, monkeypatch):
    laptop, main = setup
    assert case_sync.status()["status"] == "connected"
    monkeypatch.setattr(case_folder, "_writable", lambda _f: False)
    assert case_sync.status()["status"] == "read_only"
    monkeypatch.setattr(case_sync, "PROBE_SECONDS", 0.05)
    monkeypatch.setattr(case_folder, "_writable", lambda _f: time.sleep(0.5) or True)
    assert case_sync.status()["status"] == "disconnected"  # a folder that doesn't answer
    case_sync.set_main(None)
    assert case_sync.status()["status"] == "not_set"


def test_chosen_computer_name_is_used_everywhere(setup, monkeypatch):
    laptop, main = setup
    client = TestClient(app)
    monkeypatch.setenv("COMPUTERNAME", "DESKTOP-7Q2")
    assert client.get("/cases/computer-name").json() == {"name": "DESKTOP-7Q2", "windows_name": "DESKTOP-7Q2"}
    assert client.put("/cases/computer-name", json={"name": "  הנייד \n של אילון "}).json()["name"] == "הנייד של אילון"
    assert client.put("/cases/computer-name", json={"name": "x" * 31}).status_code == 422
    cases.save_case("a1", _inp("אחמד"))
    case_sync.apply()
    cases.save_case("a1", _inp("אחמד", 2))
    _main_edit(main, "a1", "אחמד", 5)
    assert case_sync.preview()["computer"] == "הנייד של אילון"
    case_sync.apply({"a1": "both"})
    assert {c["computer"] for c in case_versions.list_groups(main)[0]["clients"]} == {"הנייד של אילון", "OFFICE"}
    assert client.put("/cases/computer-name", json={"name": ""}).json()["name"] == "DESKTOP-7Q2"


def test_own_folder_is_refused(setup):
    laptop, main = setup
    with pytest.raises(case_sync.SyncError, match="של המחשב הזה"):
        case_sync.set_main(str(laptop))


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
    assert [i["computer"] for i in case_sync.apply()["left"]] == ["OFFICE"]


def test_matters_are_merged(setup):
    laptop, main = setup
    cases.save_case("a1", _inp("אחמד"))
    (laptop / "matters.json").write_text(json.dumps({"format": 1, "matters": [
        {"id": "m1", "name": "אחים", "client_ids": ["a1"], "created_at": ""}]}), encoding="utf-8")
    case_sync.apply()
    assert json.loads((main / "matters.json").read_text(encoding="utf-8"))["matters"][0]["client_ids"] == ["a1"]


def test_main_unreachable_or_not_set(setup, tmp_path):
    laptop, main = setup
    case_sync.set_main(str(tmp_path / "gone" / "sub"))
    with pytest.raises(case_sync.SyncError, match="לא זמינה"):
        case_sync.preview()
    case_sync.set_main(None)
    with pytest.raises(case_sync.SyncError, match="לא נקבעה"):
        case_sync.preview()


def test_not_offered_on_a_computer_using_the_shared_folder(setup):
    laptop, main = setup
    case_folder.choose(str(main), copy_existing=False)
    assert case_sync.settings()["available"] is False
    assert case_sync.status()["status"] == "direct"
    with pytest.raises(case_sync.SyncError, match="כבר שומר"):
        case_sync.preview()


def test_api(setup):
    laptop, main = setup
    client = TestClient(app)
    cases.save_case("a1", _inp("אחמד"))
    assert client.get("/cases/sync").json()["main"] == str(main)
    assert client.get("/cases/sync/status").json()["status"] == "connected"
    assert client.post("/cases/sync/preview").json()["items"][0]["status"] == "new"
    assert client.post("/cases/sync/apply", json={"choices": {}}).json()["new"] == 1
    client.put("/cases/sync", json={"path": None})
    res = client.post("/cases/sync/preview")
    assert res.status_code == 409 and "לא נקבעה" in res.json()["detail"]
