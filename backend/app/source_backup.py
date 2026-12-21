"""Weekly backup of the program's code and skills to a folder on this computer.

The program's source (code, docs/skills, data) lives in one GitHub repository. To keep a
copy that does not depend on GitHub or on any one account, the desktop program downloads
the repository's ZIP for the main branch once a week, on start, in the background, and
keeps the last KEEP_COPIES copies in a folder the user can choose (Settings › עדכונים).

Only the program's own public code is downloaded (no token). Client data is never read
or written here: the backup folder only receives files named BACKUP_PREFIX + date, and
only such files are ever removed when old copies are pruned.
"""

import json
import os
import re
import tempfile
import threading
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable
import urllib.request

from . import winpaths
from .updates import REPOSITORY

ARCHIVE_URL = f"https://codeload.github.com/{REPOSITORY}/zip/refs/heads/main"
INTERVAL = timedelta(days=7)
KEEP_COPIES = 4
TIMEOUT_SECONDS = 60
MIN_SIZE = 100_000  # a real archive is several MB; anything tiny is an error page
FOLDER_NAME = "גיבוי קוד התוכנה"
BACKUP_PREFIX = "גיבוי אשף התביעות "
README_NAME = "מה יש בתיקייה הזאת.txt"
_BACKUP_NAME = re.compile(r"^" + re.escape(BACKUP_PREFIX) + r"(\d{2})\.(\d{2})\.(\d{4})\.zip$")

STATE_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "source_backup.json"

README_TEXT = """\
בתיקייה הזאת אשף התביעות שומר פעם בשבוע עותק של קוד התוכנה ושל הסקילים (כללי החישוב והנוסח).

- כל קובץ ZIP הוא עותק מלא, והתאריך בשמו הוא יום הגיבוי.
- נשמרים {keep} העותקים האחרונים. עותק ישן יותר נמחק אוטומטית.
- הסקילים נמצאים בתוך ה-ZIP, בתיקייה docs\\skills.
- אין כאן נתוני לקוחות. הלקוחות שמורים בנפרד, בתיקיית הלקוחות.

כדי לשחזר: לפתוח את ה-ZIP (לחיצה כפולה) ולהעתיק את התוכן למקום אחר.
"""

_lock = threading.Lock()
_running = False


class BackupError(Exception):
    """A backup could not be made; the message is shown to the user as is."""


# ---- state -------------------------------------------------------------------


def default_folder() -> Path:
    return winpaths.documents_dir() / winpaths.EXPORTS_FOLDER_NAME / FOLDER_NAME


def _load_state() -> dict:
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def _save_state(changes: dict) -> dict:
    state = _load_state()
    state.update(changes)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="source_backup.", suffix=".tmp", dir=STATE_FILE.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(state, ensure_ascii=False, indent=2))
        os.replace(tmp, STATE_FILE)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return state


def backup_folder() -> Path:
    folder = _load_state().get("folder")
    return Path(folder) if isinstance(folder, str) and folder else default_folder()


def set_folder(path: str | None) -> dict:
    """Choose the backup folder; None or "" goes back to the default. Returns the status."""
    if path in (None, ""):
        _save_state({"folder": None})
        return status()
    if not isinstance(path, str):
        raise BackupError("יש לבחור תיקייה.")
    folder = Path(path.strip().strip('"'))
    if not folder.is_absolute():
        raise BackupError("יש לבחור תיקייה מלאה, למשל C:\\גיבויים.")
    if not folder.is_dir():
        raise BackupError("התיקייה לא נמצאה.")
    _save_state({"folder": str(folder)})
    return status()


def _parse_time(value) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def copies(folder: Path | None = None) -> list[tuple[date, Path]]:
    """The backup files in the folder, newest first. Other files are ignored."""
    folder = folder or backup_folder()
    found = []
    try:
        entries = list(folder.iterdir())
    except OSError:
        return []
    for entry in entries:
        match = _BACKUP_NAME.match(entry.name)
        if not match or not entry.is_file():
            continue
        day, month, year = (int(g) for g in match.groups())
        try:
            found.append((date(year, month, day), entry))
        except ValueError:
            continue
    return sorted(found, key=lambda item: item[0], reverse=True)


def is_due(now: datetime | None = None) -> bool:
    last = _parse_time(_load_state().get("last_backup"))
    now = now or datetime.now()
    return last is None or now - last >= INTERVAL


def status() -> dict:
    state = _load_state()
    folder = backup_folder()
    last = _parse_time(state.get("last_backup"))
    return {
        "folder": str(folder),
        "is_default": folder == default_folder(),
        "folder_exists": folder.is_dir(),
        "last_backup": last.isoformat(timespec="seconds") if last else None,
        "next_backup": (last + INTERVAL).isoformat(timespec="seconds") if last else None,
        "last_error": state.get("last_error"),
        "copies": [{"date": d.isoformat(), "name": p.name} for d, p in copies(folder)],
        "keep": KEEP_COPIES,
        "running": _running,
    }


# ---- backup ------------------------------------------------------------------


def _download(url: str, target: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "ClaimsWizard-backup"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp, open(target, "wb") as out:
        while chunk := resp.read(1024 * 256):
            out.write(chunk)


def _check_archive(path: Path) -> None:
    """A complete ZIP of the repository, with the skills in it."""
    if path.stat().st_size < MIN_SIZE or not zipfile.is_zipfile(path):
        raise BackupError("הקובץ שהתקבל אינו גיבוי תקין.")
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise BackupError("הקובץ שהתקבל פגום.")
        names = archive.namelist()
    if not any("/docs/skills/" in n and n.endswith("SKILL.md") for n in names):
        raise BackupError("הקובץ שהתקבל אינו כולל את הסקילים.")


def _prune(folder: Path) -> None:
    for _, path in copies(folder)[KEEP_COPIES:]:
        try:
            path.unlink()
        except OSError:
            pass  # open in another program; removed next time


def run_backup(
    now: datetime | None = None,
    download: Callable[[str, Path], None] | None = None,
) -> dict:
    """Download the code now and keep it in the backup folder. Returns the status.

    Raises BackupError (with a message for the user) when it fails; the failure is also
    recorded, and the next start tries again.
    """
    global _running
    if not _lock.acquire(blocking=False):
        return status()  # a backup is already running
    _running = True
    now = now or datetime.now()
    folder = backup_folder()
    tmp: Path | None = None
    try:
        try:
            if folder == default_folder():
                folder.mkdir(parents=True, exist_ok=True)
            if not folder.is_dir():
                raise BackupError("תיקיית הגיבוי לא נמצאה. אפשר לבחור תיקייה אחרת.")
            fd, tmp_name = tempfile.mkstemp(prefix=".גיבוי.", suffix=".part", dir=folder)
            os.close(fd)
            tmp = Path(tmp_name)
            try:
                (download or _download)(ARCHIVE_URL, tmp)
            except OSError:
                raise BackupError("אין חיבור לאינטרנט, ולכן לא ניתן לגבות כעת.")
            _check_archive(tmp)
            target = folder / f"{BACKUP_PREFIX}{now:%d.%m.%Y}.zip"
            os.replace(tmp, target)
            tmp = None
            readme = folder / README_NAME
            if not readme.exists():
                readme.write_text(README_TEXT.format(keep=KEEP_COPIES), encoding="utf-8-sig")
            _prune(folder)
        except OSError:
            raise BackupError("לא ניתן לשמור בתיקיית הגיבוי. אפשר לבחור תיקייה אחרת.")
    except BackupError as exc:
        _save_state({"last_error": str(exc), "last_attempt": now.isoformat(timespec="seconds")})
        raise
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        _running = False
        _lock.release()
    _save_state({
        "last_backup": now.isoformat(timespec="seconds"),
        "last_attempt": now.isoformat(timespec="seconds"),
        "last_error": None,
    })
    return status()


def run_if_due() -> None:
    """On start: back up when a week has passed. Silent; any failure waits for the next start."""
    try:
        if is_due():
            run_backup()
    except Exception:
        pass


def run_in_background() -> None:
    threading.Thread(target=run_if_due, daemon=True, name="source-backup").start()
