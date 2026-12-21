"""Shared settings (הגדרות משותפות): the office details the wizard keeps.

office.json in the hub folder:
{
  "format": 1,
  "office":    {"name", "address", "phone", "fax", "email", "lawyers": [{"name", "license"}]}
}

The document style and wording rules sections were removed (user, 21.12.2026: nothing read
them). Old files that still have them are read without them and lose them on the next save.

With a shared clients folder on the office network (case_folder), office.json lives there, in
the sub-folder ".office", so every office computer uses the same settings (user, 21.12.2026).
Each computer keeps a copy in its own hub folder: read when the shared folder can't be reached.

Only the keys below are kept; a missing or invalid value falls back to its default, so every
key is always there.
"""

from __future__ import annotations

import copy
import shutil
import threading
from pathlib import Path
from typing import Any

from .jsonfile import read_json, write_json
from .paths import SETTINGS_FILE, hub_file

FORMAT = 1

OFFICE_TEXT_FIELDS = ("name", "address", "phone", "fax", "email")
MAX_TEXT = 300
MAX_LAWYERS = 20

DEFAULTS: dict[str, Any] = {
    "format": FORMAT,
    "office": {
        "name": "",
        "address": "",
        "phone": "",
        "fax": "",
        "email": "",
        "lawyers": [],
    },
}

_lock = threading.Lock()

SHARED_SUBDIR = ".office"


def _shared_path() -> Path | None:
    """office.json in the shared clients folder, or None when clients are saved on this computer only."""
    from .. import case_folder, cases
    if not case_folder.is_shared():
        return None
    return Path(cases.CASES_DIR) / SHARED_SUBDIR / SETTINGS_FILE


def settings_path() -> Path:
    """Where office.json is read from now: the shared folder when it is used and reachable, else this computer.

    The first time a shared folder is used, this computer's settings are copied there (if it has none yet)."""
    from .. import case_folder
    shared = _shared_path()
    local = hub_file(SETTINGS_FILE)
    if shared is None or not case_folder.reachable():
        return local
    if not shared.exists() and local.exists():
        try:
            shared.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(local, shared)
        except OSError:
            return local
    return shared


def _write_settings(data: dict) -> None:
    """Save to the shared folder (when used) and to this computer's copy.

    A shared folder that can't be reached refuses the change (case_folder.FolderUnavailable):
    a change kept only here would be lost for the other computers."""
    from .. import case_folder
    shared = _shared_path()
    if shared is not None:
        case_folder.check_reachable()
        write_json(shared, data)
    write_json(hub_file(SETTINGS_FILE), data)


def _text(value: Any, limit: int = MAX_TEXT) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:limit]


def _clean_office(raw: Any, base: dict) -> dict:
    office = copy.deepcopy(base)
    if not isinstance(raw, dict):
        return office
    for key in OFFICE_TEXT_FIELDS:
        if key in raw:
            text = _text(raw[key])
            if text is not None:
                office[key] = text
    if isinstance(raw.get("lawyers"), list):
        lawyers = []
        for item in raw["lawyers"][:MAX_LAWYERS]:
            if not isinstance(item, dict):
                continue
            name = _text(item.get("name")) or ""
            if not name:
                continue
            lawyers.append({"name": name, "license": _text(item.get("license")) or ""})
        office["lawyers"] = lawyers
    return office


def _clean(raw: Any, base: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    return {
        "format": FORMAT,
        "office": _clean_office(raw.get("office"), base["office"]),
    }


def load_settings() -> dict:
    """The shared settings, every key present (defaults where the file is missing or invalid)."""
    return _clean(read_json(settings_path()), DEFAULTS)


def save_settings(changes: dict) -> dict:
    """Merge a partial update (the office section) and save.

    Unknown top-level keys raise ValueError; invalid values inside a section are ignored
    (the old value stays), so one bad field never wipes the rest.
    """
    if not isinstance(changes, dict):
        raise ValueError("settings must be an object")
    unknown = set(changes) - {"office", "format"}
    if unknown:
        raise ValueError(f"unknown settings: {sorted(unknown)}")
    with _lock:
        current = load_settings()
        merged = dict(current)
        if "office" in changes:
            merged["office"] = _clean_office(changes["office"], current["office"])
        _write_settings(merged)
    return merged


def ensure_settings_file() -> None:
    """Write the file with its defaults the first time, so other tools find it even before any edit."""
    path = settings_path()
    if not path.exists():
        with _lock:
            if not path.exists():
                write_json(path, load_settings())
