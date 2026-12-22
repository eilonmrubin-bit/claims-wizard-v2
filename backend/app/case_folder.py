"""Where saved clients live: this computer's own folder, or a shared folder on the office network.

The choice is per computer (kept in %LOCALAPPDATA%\\ClaimsWizard\\cases_folder.json), so the
main office computer can use its own folder (e.g. C:\\...) and the second computer the same
folder through the network (\\\\COMPUTER\\share\\...). Both then see the same clients.
Nothing is ever sent outside the office network (user, 21.12.2026).

When the shared folder can't be reached (the main computer is off, the network is down) the
program does NOT fall back to a local folder: saving elsewhere would split the clients into two
places. It says so and waits until the folder is back.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from . import cases

SETTINGS_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "cases_folder.json"

# This computer's own folder; the launcher sets it to Documents\אשף התביעות\תיקים
DEFAULT_DIR: Path = cases.CASES_DIR

_lock = threading.Lock()


def unreachable_message(path: Path | str) -> str:
    return (
        f"תיקיית הלקוחות המשותפת ({path}) לא זמינה כרגע. "
        "יש לבדוק שהמחשב הראשי דלוק ומחובר לרשת, ולנסות שוב."
    )


def chosen_path() -> str | None:
    """The folder chosen in the settings, or None for this computer's own folder."""
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    path = data.get("path") if isinstance(data, dict) else None
    return path.strip() if isinstance(path, str) and path.strip() else None


def apply() -> Path:
    """Point the case folder at the chosen folder (or the default). Returns it."""
    path = chosen_path()
    cases.CASES_DIR = Path(path) if path else DEFAULT_DIR
    return cases.CASES_DIR


def is_shared() -> bool:
    return chosen_path() is not None


def reachable() -> bool:
    """True when the case folder can be used now. The default folder is created when missing."""
    if not is_shared():
        return True
    try:
        return Path(cases.CASES_DIR).is_dir()
    except OSError:
        return False


def check_reachable() -> None:
    """Raise FolderUnavailable when the shared folder can't be reached."""
    if not reachable():
        raise FolderUnavailable(unreachable_message(cases.CASES_DIR))


class FolderUnavailable(OSError):
    """The shared case folder can't be reached; the message is shown to the user."""


def status() -> dict[str, Any]:
    return {
        "path": str(cases.CASES_DIR),
        "default_path": str(DEFAULT_DIR),
        "shared": is_shared(),
        "reachable": reachable(),
    }


def _writable(folder: Path) -> bool:
    probe = folder / f".write-test-{uuid.uuid4().hex}"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def validate(path_text: str) -> Path:
    """The folder the user typed, checked. Raises ValueError with a message for the user."""
    text = (path_text or "").strip().strip('"')
    if not text:
        raise ValueError("יש להקליד את מיקום התיקייה.")
    folder = Path(text)
    if not folder.is_absolute():
        raise ValueError("יש להקליד מיקום מלא, למשל \\\\שם-המחשב\\תיקייה או C:\\תיקייה.")
    try:
        exists = folder.is_dir()
        # A new sub-folder inside a reachable folder is created (e.g. "אשף התביעות" in the office share)
        if not exists and folder.parent != folder and folder.parent.is_dir():
            folder.mkdir()
            exists = True
    except OSError:
        exists = False
    if not exists:
        raise ValueError(f"התיקייה {text} לא נמצאה. יש לבדוק שהיא קיימת ושהמחשב שבו היא נמצאת דלוק.")
    if not _writable(folder):
        raise ValueError(f"אין הרשאה לשמור בתיקייה {text}. יש לאפשר שינוי בשיתוף התיקייה.")
    return folder


def _write_settings(path: str | None) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="cases_folder.", suffix=".tmp", dir=SETTINGS_FILE.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps({"path": path}, ensure_ascii=False))
        os.replace(tmp, SETTINGS_FILE)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def copy_clients(source: Path, target: Path) -> dict[str, int]:
    """Copy the clients (and their matters) from source to target. Nothing is overwritten or deleted.

    A client that already exists in the target (same id) is left as it is there.
    Matters missing from the target are added; a matter both have keeps the target's version,
    with the clients it lists here added to it.
    """
    copied = skipped = 0
    try:
        same = source.resolve() == target.resolve()
    except OSError:
        same = False
    if same or not source.is_dir():
        return {"copied": 0, "skipped": 0}
    for case_file in sorted(source.glob("*.case")):
        dest = target / case_file.name
        if dest.exists():
            skipped += 1
            continue
        tmp = target / f"{case_file.name}.{uuid.uuid4().hex}.tmp"
        shutil.copy2(case_file, tmp)
        os.replace(tmp, dest)
        copied += 1
    _merge_matters(source / "matters.json", target / "matters.json")
    return {"copied": copied, "skipped": skipped}


def _read_matters(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = data.get("matters") if isinstance(data, dict) else None
    return [m for m in items or [] if isinstance(m, dict) and isinstance(m.get("id"), str)]


def _matters_readable(path: Path) -> bool:
    """False when the file is there but damaged: writing over it would lose its matters."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return True
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and isinstance(data.get("matters"), list)


def _merge_matters(source: Path, target: Path) -> bool:
    """Add source's matters to target's. False = target is damaged and was not touched."""
    if not _matters_readable(target):
        return False
    incoming = _read_matters(source)
    if not incoming:
        return True
    existing = _read_matters(target)
    by_id = {m["id"]: m for m in existing}
    placed = {c for m in existing for c in m.get("client_ids") or []}
    for m in incoming:
        mine = by_id.get(m["id"])
        new_clients = [c for c in m.get("client_ids") or [] if isinstance(c, str) and c not in placed]
        placed.update(new_clients)
        if mine is None:
            existing.append({**m, "client_ids": new_clients})
        else:
            mine["client_ids"] = list(mine.get("client_ids") or []) + new_clients
    _write_matters(target, existing)
    return True


def _write_matters(target: Path, matters: list[dict[str, Any]]) -> None:
    tmp = target.with_name(f"matters.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps({"format": 1, "matters": matters}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, target)


def group_with(target: Path, case_id: str, new_id: str, name: str) -> None:
    """Put a new client in the matter of an existing one (a new matter when it has none)."""
    matters = _read_matters(target)
    for m in matters:
        if case_id in (m.get("client_ids") or []):
            m["client_ids"].append(new_id)
            break
    else:
        matters.append({"id": uuid.uuid4().hex, "name": name, "client_ids": [case_id, new_id],
                        "created_at": datetime.now().isoformat()})
    _write_matters(target, matters)


def choose(path_text: str | None, copy_existing: bool) -> dict[str, Any]:
    """Switch to another folder (None = this computer's own folder).

    copy_existing: copy the clients from the folder used until now into the new one.
    Raises ValueError (message for the user) when the folder can't be used.
    """
    with _lock:
        old = Path(cases.CASES_DIR)
        if path_text is None or not str(path_text).strip():
            target, stored = DEFAULT_DIR, None
            target.mkdir(parents=True, exist_ok=True)
        else:
            target = validate(str(path_text))
            stored = str(target)
        result = {"copied": 0, "skipped": 0}
        if copy_existing:
            try:
                result = copy_clients(old, target)
            except OSError as e:
                raise ValueError(f"העתקת הלקוחות נכשלה: {e}") from e
        _write_settings(stored)
        apply()
    return {**status(), **result}
