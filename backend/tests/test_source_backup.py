"""Weekly backup of the program's code and skills (source_backup.py).

The download is replaced by a fake that writes a ZIP shaped like GitHub's archive, so the
tests never touch the network, AppData or the user's Documents (see conftest.py).
"""

import io
import os
import types
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import source_backup
from app.main import app

NOW = datetime(2026, 12, 21, 10, 0)


def _archive_bytes(with_skills: bool = True) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        z.writestr("claims-wizard-v2-main/README.md", "x")
        if with_skills:
            z.writestr("claims-wizard-v2-main/docs/skills/ssot/SKILL.md", "# SSOT")
        z.writestr("claims-wizard-v2-main/backend/blob.bin", os.urandom(source_backup.MIN_SIZE))
    return buf.getvalue()


def fake_download(data: bytes | None = None):
    payload = _archive_bytes() if data is None else data

    def download(url, target):
        assert url == source_backup.ARCHIVE_URL
        target.write_bytes(payload)
    return download


def offline(url, target):
    raise OSError("no network")


def _files(folder):
    return sorted(p.name for p in folder.iterdir())


def test_first_backup_saves_dated_zip_readme_and_state():
    result = source_backup.run_backup(now=NOW, download=fake_download())
    folder = source_backup.default_folder()
    assert _files(folder) == sorted(["גיבוי אשף התביעות 21.12.2026.zip", source_backup.README_NAME])
    assert result["last_backup"] == "2026-12-21T10:00:00"
    assert result["last_error"] is None
    assert [c["name"] for c in result["copies"]] == ["גיבוי אשף התביעות 21.12.2026.zip"]
    with zipfile.ZipFile(folder / "גיבוי אשף התביעות 21.12.2026.zip") as z:
        assert "claims-wizard-v2-main/docs/skills/ssot/SKILL.md" in z.namelist()


def test_fixed_weekly_time_is_saturday_22():
    assert source_backup.last_scheduled_time(NOW) == datetime(2026, 12, 19, 22, 0)  # Mon -> last Sat
    assert source_backup.next_scheduled_time(NOW) == datetime(2026, 12, 26, 22, 0)
    sat_2200 = datetime(2026, 12, 26, 22, 0)
    assert source_backup.last_scheduled_time(sat_2200) == sat_2200
    assert source_backup.last_scheduled_time(sat_2200 - timedelta(minutes=1)) == datetime(2026, 12, 19, 22, 0)


def test_catch_up_only_when_saturday_was_missed():
    assert source_backup.is_due(NOW)  # never backed up
    saturday = datetime(2026, 12, 26, 22, 0)
    source_backup.run_backup(now=saturday, download=fake_download())   # the scheduled run
    assert not source_backup.is_due(saturday + timedelta(days=6, hours=23))   # Saturday 21:00
    assert source_backup.is_due(saturday + timedelta(days=7))           # next Saturday's slot passed
    assert source_backup.is_due(saturday + timedelta(days=9))           # PC was off: Monday start catches up


def test_schedule_command():
    cmd = source_backup.schedule_command(Path(r"C:\Program\ClaimsWizard.exe"))
    assert cmd[:3] == ["schtasks", "/Create", "/F"]
    assert cmd[cmd.index("/TR") + 1] == '"C:\\Program\\ClaimsWizard.exe" --backup'
    assert cmd[cmd.index("/SC") + 1:] == ["WEEKLY", "/D", "SAT", "/ST", "22:00"]


def test_register_schedule_once_per_program_path():
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return types.SimpleNamespace(returncode=0)

    exe = Path(r"C:\a\ClaimsWizard.exe")
    assert source_backup.register_schedule(exe, run=run)
    assert source_backup.register_schedule(exe, run=run)  # already registered: no second call
    assert len(calls) == 1
    assert source_backup.status()["scheduled"]
    assert source_backup.register_schedule(Path(r"C:\b\ClaimsWizard.exe"), run=run)  # moved
    assert len(calls) == 2


def test_register_schedule_failure_is_not_recorded():
    failed = lambda cmd, **kw: types.SimpleNamespace(returncode=1)  # noqa: E731
    assert not source_backup.register_schedule(Path(r"C:\a\ClaimsWizard.exe"), run=failed)
    assert not source_backup.status()["scheduled"]


def test_scheduled_run_backs_up_even_if_not_due(monkeypatch):
    monkeypatch.setattr(source_backup, "_download", fake_download())
    source_backup.run_backup(now=datetime.now(), download=fake_download())
    assert not source_backup.is_due()
    source_backup.run_scheduled()
    assert len(source_backup.status()["copies"]) == 1  # same day: replaced, still made


def test_keeps_last_copies_and_never_touches_other_files():
    folder = source_backup.default_folder()
    folder.mkdir(parents=True)
    other = ["לקוח.case", "גיבוי אשף התביעות הערות.txt", "גיבוי אשף התביעות 31.02.2026.zip"]
    for name in other:
        (folder / name).write_text("keep me", encoding="utf-8")
    for week in range(6):
        source_backup.run_backup(now=NOW + timedelta(days=7 * week), download=fake_download())
    zips = [c["name"] for c in source_backup.status()["copies"]]
    assert zips == [
        "גיבוי אשף התביעות 25.01.2027.zip",
        "גיבוי אשף התביעות 18.01.2027.zip",
        "גיבוי אשף התביעות 11.01.2027.zip",
        "גיבוי אשף התביעות 04.01.2027.zip",
    ]
    for name in other:
        assert (folder / name).read_text(encoding="utf-8") == "keep me"


def test_same_day_replaces_that_days_copy():
    source_backup.run_backup(now=NOW, download=fake_download())
    source_backup.run_backup(now=NOW + timedelta(hours=3), download=fake_download())
    assert len(source_backup.status()["copies"]) == 1


def test_offline_records_error_keeps_old_copies_and_leaves_no_partial_file():
    source_backup.run_backup(now=NOW, download=fake_download())
    later = NOW + timedelta(days=8)
    with pytest.raises(source_backup.BackupError, match="אין חיבור לאינטרנט"):
        source_backup.run_backup(now=later, download=offline)
    status = source_backup.status()
    assert status["last_error"].startswith("אין חיבור")
    assert status["last_backup"] == "2026-12-21T10:00:00"  # still due: next start tries again
    assert source_backup.is_due(later)
    assert _files(source_backup.default_folder()) == sorted(
        ["גיבוי אשף התביעות 21.12.2026.zip", source_backup.README_NAME]
    )


@pytest.mark.parametrize(
    "data", [b"<html>rate limited</html>", _archive_bytes(with_skills=False)], ids=["html-page", "no-skills"]
)
def test_rejects_archive_that_is_not_a_full_backup(data):
    with pytest.raises(source_backup.BackupError):
        source_backup.run_backup(now=NOW, download=fake_download(data))
    folder = source_backup.default_folder()
    assert [p for p in folder.iterdir() if p.suffix in (".zip", ".part")] == []
    assert source_backup.status()["last_backup"] is None


def test_success_after_failure_clears_error():
    with pytest.raises(source_backup.BackupError):
        source_backup.run_backup(now=NOW, download=offline)
    assert source_backup.run_backup(now=NOW, download=fake_download())["last_error"] is None


def test_chosen_folder(tmp_path):
    chosen = tmp_path / "Google Drive" / "גיבויים"
    with pytest.raises(source_backup.BackupError, match="לא נמצאה"):
        source_backup.set_folder(str(chosen))
    with pytest.raises(source_backup.BackupError, match="מלאה"):
        source_backup.set_folder("גיבויים")
    chosen.mkdir(parents=True)
    status = source_backup.set_folder(str(chosen))
    assert status["folder"] == str(chosen) and not status["is_default"]
    source_backup.run_backup(now=NOW, download=fake_download())
    assert (chosen / "גיבוי אשף התביעות 21.12.2026.zip").is_file()
    assert source_backup.set_folder(None)["is_default"]


def test_chosen_folder_removed_later_is_an_error_not_recreated(tmp_path):
    chosen = tmp_path / "usb"
    chosen.mkdir()
    source_backup.set_folder(str(chosen))
    chosen.rmdir()
    with pytest.raises(source_backup.BackupError, match="לא נמצאה"):
        source_backup.run_backup(now=NOW, download=fake_download())
    assert not chosen.exists()


def test_run_if_due_is_silent(monkeypatch):
    monkeypatch.setattr(source_backup, "_download", offline)
    source_backup.run_if_due()  # no exception
    assert source_backup.status()["last_error"]


def test_api(monkeypatch, tmp_path):
    monkeypatch.setattr(source_backup, "_download", fake_download())
    client = TestClient(app)
    assert client.get("/source-backup").json()["last_backup"] is None
    body = client.post("/source-backup/run").json()
    assert len(body["copies"]) == 1
    assert client.put("/source-backup/folder", json={"path": str(tmp_path / "missing")}).status_code == 400
    monkeypatch.setattr(source_backup, "_download", offline)
    resp = client.post("/source-backup/run")
    assert resp.status_code == 502 and "אינטרנט" in resp.json()["detail"]
