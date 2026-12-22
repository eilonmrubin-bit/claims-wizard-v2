"""Edit locks: a client open on one computer opens on another for viewing only.

Each open client has a small lock file in the case folder (.locks/<case_id>.json) with the
computer's name. The window renews it every minute while the client is open; a lock not
renewed for STALE_SECONDS (the computer was switched off, the program crashed) no longer
counts. Saving a client locked by another computer is refused.
Every running program is one "session"; locks of this session never block it.
"""

from __future__ import annotations

import json
import os
import socket
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from . import cases
from .hub.jsonfile import write_json

SESSION_ID = uuid.uuid4().hex
LOCKS_DIRNAME = ".locks"
STALE_SECONDS = 180

# One window per program: the session holds at most one lock (the client open in it)
_current: str | None = None


# The name chosen for this computer in Settings › רשת, instead of its Windows name (user, 22.12.2026)
NAME_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "computer_name.json"
NAME_MAX = 30


def _windows_name() -> str:
    return os.environ.get("COMPUTERNAME") or socket.gethostname() or "מחשב אחר"


def _chosen_name() -> str:
    data = _read(NAME_FILE)
    return _clean_name(data.get("name")) if data else ""


def _clean_name(name: Any) -> str:
    text = name if isinstance(name, str) else ""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def computer_name() -> str:
    """How this computer is called in the program: on saved clients, locks and versions."""
    return _chosen_name() or _windows_name()


def name_settings() -> dict[str, str]:
    return {"name": computer_name(), "windows_name": _windows_name()}


def set_computer_name(name: str | None) -> dict[str, str]:
    """Empty = back to the Windows name. Clients already saved keep the name they were saved with."""
    text = _clean_name(name)
    if len(text) > NAME_MAX:
        raise ValueError(f"שם המחשב יכול להכיל עד {NAME_MAX} תווים.")
    write_json(NAME_FILE, {"name": text})
    return name_settings()


def _lock_path(case_id: str) -> Path:
    case_file = cases._case_path(case_id)  # validates the id
    return case_file.parent / LOCKS_DIRNAME / f"{case_id}.json"


def _read(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _age_seconds(path: Path) -> float:
    try:
        return datetime.now().timestamp() - path.stat().st_mtime
    except OSError:
        return float("inf")


def holder(case_id: str) -> dict[str, Any] | None:
    """The other computer that has this client open now, or None."""
    path = _lock_path(case_id)
    data = _read(path)
    if not data or data.get("session") == SESSION_ID:
        return None
    if _age_seconds(path) > STALE_SECONDS:
        return None
    return {"computer": str(data.get("computer") or "מחשב אחר"), "since": str(data.get("since") or "")}


def acquire(case_id: str) -> dict[str, Any] | None:
    """Take (or renew) the lock. Returns the other computer's details when it holds it.

    Opening another client gives up the lock on the previous one."""
    global _current
    path = _lock_path(case_id)
    if _current and _current != case_id:
        release(_current)
    other = holder(case_id)
    if other:
        return other
    mine = _read(path)
    since = mine.get("since") if mine and mine.get("session") == SESSION_ID else None
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{case_id}.{SESSION_ID}.tmp")
    tmp.write_text(json.dumps({
        "session": SESSION_ID,
        "computer": computer_name(),
        "since": since or datetime.now().isoformat(timespec="seconds"),
    }, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
    # Two computers taking a free lock at the same moment: the last write won, the other gives way
    data = _read(path)
    if data and data.get("session") != SESSION_ID:
        return {"computer": str(data.get("computer") or "מחשב אחר"), "since": str(data.get("since") or "")}
    _current = case_id
    return None


def release(case_id: str) -> None:
    """Drop this session's lock (another computer's lock is left alone)."""
    global _current
    if _current == case_id:
        _current = None
    path = _lock_path(case_id)
    data = _read(path)
    if data and data.get("session") == SESSION_ID:
        try:
            path.unlink()
        except OSError:
            pass
