"""The claim and the Excel appendix copied to the client's folder in Drive (user, 22.12.2026, hub/SKILL.md)."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import drive_clients, questionnaire_inbox
from app.main import app

client = TestClient(app)

WORKER = {"personal_details": {"first_name": "אחמד", "last_name": "חסן", "id_number": "123456782"}}


@pytest.fixture
def drive(tmp_path, monkeypatch):
    root = tmp_path / "תיקים חדשים להכנה"
    root.mkdir()
    monkeypatch.setattr(questionnaire_inbox, "get_path", lambda: str(root))
    return root


@pytest.fixture
def exported(tmp_path):
    folder = tmp_path / "exports"
    folder.mkdir()
    claim = folder / "כתב תביעה - אחמד חסן.docx"
    claim.write_bytes(b"claim v1")
    excel = folder / "אחמד חסן.xlsx"
    excel.write_bytes(b"excel v1")
    return claim, excel


def with_questionnaire(relative: str) -> dict:
    return {**WORKER, "intake": {"questionnaire": {"data": {}, "seen": {}, "file": relative}}}


def test_files_go_next_to_the_questionnaire_in_the_client_folder(drive, exported):
    (drive / "אחמד חסן" / "שאלון").mkdir(parents=True)
    (drive / "אחמד חסן" / "מסמכים").mkdir()
    data = with_questionnaire("אחמד חסן/שאלון/אחמד חסן - שאלון קליטה.txt")
    claim, excel = exported
    assert drive_clients.save(claim, "c1", data)["status"] == "created"
    assert drive_clients.save(excel, "c1", data)["status"] == "created"
    assert (drive / "אחמד חסן" / "כתב תביעה" / claim.name).read_bytes() == b"claim v1"
    assert (drive / "אחמד חסן" / "תחשיב" / excel.name).read_bytes() == b"excel v1"
    # the questionnaire folder and the office's folders are not touched
    assert list((drive / "אחמד חסן" / "שאלון").iterdir()) == []
    assert list((drive / "אחמד חסן" / "מסמכים").iterdir()) == []


def test_questionnaire_straight_in_the_client_folder(drive, exported):
    (drive / "אחמד חסן").mkdir()
    data = with_questionnaire("אחמד חסן/אחמד חסן - שאלון קליטה.txt")
    drive_clients.save(exported[0], "c1", data)
    assert (drive / "אחמד חסן" / "כתב תביעה" / exported[0].name).is_file()


def test_client_without_questionnaire_gets_a_new_folder_and_keeps_it(drive, exported):
    drive_clients.save(exported[0], "c1", WORKER)
    folder = drive / "אחמד חסן 123456782"
    assert (folder / "כתב תביעה" / exported[0].name).is_file()
    # a name changed later: the same folder is used
    renamed = {"personal_details": {"first_name": "אחמד", "last_name": "חסן-עלי", "id_number": "123456782"}}
    drive_clients.save(exported[1], "c1", renamed)
    assert (folder / "תחשיב" / exported[1].name).is_file()
    assert sorted(p.name for p in drive.iterdir()) == ["אחמד חסן 123456782"]


def test_previous_file_kept_not_deleted(drive, exported):
    claim = exported[0]
    drive_clients.save(claim, "c1", WORKER)
    assert drive_clients.save(claim, "c1", WORKER)["status"] == "same"
    claim.write_bytes(b"claim v2, edited in Word")
    result = drive_clients.save(claim, "c1", WORKER, now=datetime(2026, 12, 22, 11, 30, 5))
    assert result["status"] == "replaced"
    sub = drive / "אחמד חסן 123456782" / "כתב תביעה"
    assert (sub / claim.name).read_bytes() == b"claim v2, edited in Word"
    old = sub / "גרסאות קודמות" / f"{claim.stem} 22.12.2026 11-30-05.docx"
    assert old.read_bytes() == b"claim v1"


def test_questionnaire_path_outside_the_folder_is_not_followed(drive, tmp_path, exported):
    (tmp_path / "outside").mkdir()
    data = with_questionnaire("../outside/שאלון/x - שאלון קליטה.txt")
    drive_clients.save(exported[0], "c1", data)
    assert not (tmp_path / "outside" / "כתב תביעה").exists()
    assert (drive / "אחמד חסן 123456782" / "כתב תביעה").is_dir()


def test_no_drive_folder_or_no_name_is_refused(tmp_path, monkeypatch, exported):
    monkeypatch.setattr(questionnaire_inbox, "get_path", lambda: str(tmp_path / "missing"))
    with pytest.raises(drive_clients.DriveError):
        drive_clients.save(exported[0], "c1", WORKER)
    monkeypatch.setattr(questionnaire_inbox, "get_path", lambda: str(tmp_path))
    with pytest.raises(drive_clients.DriveError):
        drive_clients.save(exported[0], "c2", {"personal_details": {}})


def test_only_word_and_excel_files(drive, tmp_path):
    other = tmp_path / "x.bat"
    other.write_text("echo")
    with pytest.raises(drive_clients.DriveError):
        drive_clients.save(other, "c1", WORKER)


def test_endpoints(drive, exported, monkeypatch):
    from app import cases, winpaths
    from app.api import exports
    monkeypatch.setattr(exports.sys, "platform", "win32")
    monkeypatch.setattr(winpaths, "exports_dir", lambda: exported[0].parent)
    monkeypatch.setattr(cases, "load_case", lambda case_id: SimpleNamespace(success=True, input=WORKER))
    assert client.get("/export/drive").json() == {"available": True}
    r = client.post("/export/drive", json={"file_name": exported[0].name, "case_id": "c1"})
    assert r.status_code == 200 and r.json()["status"] == "created"
    assert client.post("/export/drive", json={"file_name": "../x.docx", "case_id": "c1"}).status_code == 404
    assert client.post("/export/drive", json={"file_name": exported[0].name}).status_code == 400
