"""The client's folder in Google Drive: the claim and the Excel appendix are copied there on request.

The office keeps one folder per client in the synced Drive folder (user, 22.12.2026), the same
folder the intake questionnaires come from (questionnaire_inbox.get_path()):

    <questionnaires folder>\\<client>\\
        שאלון        written only by the questionnaire project; the wizard only reads it
        כתב תביעה    the claim (Word), written by the wizard
        תחשיב        the calculation appendix (Excel), written by the wizard
        ...          the office's other folders: never touched

Nothing is copied unless the user presses "שמור בדרייב". The local file in Documents\\אשף התביעות
is copied as is, with any edits made in it in Word or Excel. A file already in the Drive folder
is never deleted: it moves to "גרסאות קודמות" first. See docs/skills/hub/SKILL.md.
"""

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from . import questionnaire_inbox
from .hub.jsonfile import read_json, write_json
from .hub.paths import hub_file

SETTINGS_FILE = "drive_clients.json"  # {"format": 1, "folders": {case_id: folder relative to the root}}
SUBFOLDERS = {".docx": "כתב תביעה", ".xlsx": "תחשיב"}
QUESTIONNAIRE_SUBFOLDER = "שאלון"
PREVIOUS_SUBFOLDER = "גרסאות קודמות"


class DriveError(Exception):
    """Shown to the user (Hebrew)."""


def root() -> Path | None:
    """The Drive folder that holds the client folders, or None when it is not on this computer."""
    path = questionnaire_inbox.get_path()
    if not path:
        return None
    folder = Path(path)
    return folder if folder.is_dir() else None


def _clean(text: Any) -> str:
    """A folder name made of the client's details: no characters Windows refuses, one space."""
    text = str(text or "")
    kept = "".join(c for c in text if c >= " " and c not in '\\/:*?"<>|')
    return " ".join(kept.split()).strip(" .")[:120]


def _remembered() -> dict[str, str]:
    data = read_json(hub_file(SETTINGS_FILE))
    folders = data.get("folders") if isinstance(data, dict) else None
    return {str(k): str(v) for k, v in folders.items() if isinstance(v, str)} if isinstance(folders, dict) else {}


def _remember(case_id: str, relative: str) -> None:
    folders = _remembered()
    folders[case_id] = relative
    write_json(hub_file(SETTINGS_FILE), {"format": 1, "folders": folders})


def _inside(base: Path, relative: str) -> Path | None:
    """base / relative, only when it stays inside base and is a folder."""
    try:
        target = (base / relative).resolve()
    except (OSError, ValueError):
        return None
    base = base.resolve()
    return target if target != base and base in target.parents and target.is_dir() else None


def _from_questionnaire(base: Path, input_data: dict[str, Any]) -> Path | None:
    """The client folder the client's questionnaire was taken from (an exact match, not a guess)."""
    snap = ((input_data.get("intake") or {}).get("questionnaire")) if isinstance(input_data, dict) else None
    relative = snap.get("file") if isinstance(snap, dict) else None
    if not isinstance(relative, str) or not relative:
        return None
    parent = Path(relative).parent
    if parent.name == QUESTIONNAIRE_SUBFOLDER:
        parent = parent.parent
    if str(parent) in ("", "."):
        return None  # the questionnaire lies loose in the root: there is no client folder
    return _inside(base, str(parent))


def new_folder_name(input_data: dict[str, Any]) -> str:
    """"<first name> <last name> <ID>" for a client that has no folder yet."""
    personal = (input_data.get("personal_details") or {}) if isinstance(input_data, dict) else {}
    name = _clean(" ".join(str(personal.get(k) or "") for k in ("first_name", "last_name")))
    id_number = "".join(c for c in str(personal.get("id_number") or "") if c.isdigit())
    return _clean(f"{name} {id_number}")


def client_folder(base: Path, case_id: str, input_data: dict[str, Any]) -> Path:
    """The client's folder in Drive: the one used before, else the questionnaire's, else a new one."""
    remembered = _remembered().get(case_id)
    folder = _inside(base, remembered) if remembered else None
    if folder is None:
        folder = _from_questionnaire(base, input_data)
    if folder is None:
        name = new_folder_name(input_data)
        if not name:
            raise DriveError("כדי לשמור בדרייב צריך למלא את שם הלקוח.")
        folder = base / name
        folder.mkdir(exist_ok=True)
    _remember(case_id, str(folder.resolve().relative_to(base.resolve())))
    return folder


def _same_bytes(a: Path, b: Path) -> bool:
    if a.stat().st_size != b.stat().st_size:
        return False
    return a.read_bytes() == b.read_bytes()


def save(source: Path, case_id: str, input_data: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Copy an exported file into the client's Drive folder. Answers {"path", "status"}.

    status: "same" (the file there is identical, nothing done), "replaced" (the previous file moved
    to "גרסאות קודמות"), "created".
    """
    sub = SUBFOLDERS.get(source.suffix.lower())
    if sub is None or not source.is_file():
        raise DriveError("הקובץ לא נמצא בתיקייה מסמכים › אשף התביעות. יש להפיק אותו קודם.")
    base = root()
    if base is None:
        raise DriveError("תיקיית הלקוחות בדרייב לא נמצאת במחשב. יש לבדוק ש-Google Drive פועל, "
                         "ושתיקיית השאלונים מוגדרת בהגדרות › מאגר מקומי.")
    target_dir = client_folder(base, case_id, input_data) / sub
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / source.name
    try:
        return _copy(source, target, target_dir, now)
    except PermissionError:
        raise DriveError("הקובץ שבדרייב פתוח כרגע ב-Word או ב-Excel. יש לסגור אותו ולנסות שוב.")


def _copy(source: Path, target: Path, target_dir: Path, now: datetime | None) -> dict[str, Any]:
    status = "created"
    if target.exists():
        if _same_bytes(source, target):
            return {"path": str(target), "status": "same"}
        stamp = (now or datetime.now()).strftime("%d.%m.%Y %H-%M-%S")
        previous = target_dir / PREVIOUS_SUBFOLDER
        previous.mkdir(exist_ok=True)
        os.replace(target, previous / f"{source.stem} {stamp}{source.suffix}")
        status = "replaced"
    tmp = target_dir / f"~{os.getpid()}-{source.name}.tmp"
    shutil.copyfile(source, tmp)
    os.replace(tmp, target)
    return {"path": str(target), "status": status}
