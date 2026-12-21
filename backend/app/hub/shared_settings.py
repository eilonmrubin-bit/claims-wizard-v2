"""Shared settings (הגדרות משותפות): the office details and document style the wizard keeps.

office.json in the hub folder:
{
  "format": 1,
  "office":    {"name", "address", "phone", "fax", "email", "lawyers": [{"name", "license"}]},
  "documents": {"font", "font_size", "line_spacing", "align", "headings_bold"},
  "wording_rules": ["...", ...]
}

With a shared clients folder on the office network (case_folder), office.json lives there, in
the sub-folder ".office", so every office computer uses the same settings (user, 21.12.2026).
Each computer keeps a copy in its own hub folder: read when the shared folder can't be reached.

Only the keys below are kept; a missing or invalid value falls back to its default, so a
tool can always rely on every key being there. The document style defaults are the
user's (David 12, 1.5 spacing, justified, bold headings).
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
MAX_RULES = 50
MAX_RULE_TEXT = 500

FONTS = ("David", "Frank Ruehl", "Arial", "Times New Roman", "Miriam", "Narkisim")
FONT_SIZES = (10, 11, 12, 13, 14)
LINE_SPACINGS = (1.0, 1.15, 1.5, 2.0)
ALIGNS = ("justify", "right")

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
    "documents": {
        "font": "David",
        "font_size": 12,
        "line_spacing": 1.5,
        "align": "justify",
        "headings_bold": True,
    },
    # The user's standing rules for documents the tools write (from their decisions in the
    # Claims Wizard project, 8.12-16.12.2026). Editable; a tool shows or follows them.
    "wording_rules": [
        "עברית רהוטה במשפטים מלאים, בלי קטעי משפט ובלי הסברים מיותרים.",
        "מקורות משפטיים נכתבים בטקסט ההסבר בלבד, לא בתוך טבלאות.",
        "תרגיל חישוב נכתב בשורה אחת, עם הסימן ÷ והסימן = בסופו.",
        "הסימן ₪ נכתב משמאל לסכום.",
        "תאריכים בתצוגה: DD.MM.YYYY.",
    ],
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


def _choice(value: Any, allowed: tuple) -> Any:
    for a in allowed:
        # bool is an int subclass, and 12 == 12.0: compare type families explicitly
        if isinstance(value, bool) != isinstance(a, bool):
            continue
        if isinstance(value, (int, float)) and isinstance(a, (int, float)) and value == a:
            return a
        if value == a:
            return a
    return None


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


def _clean_documents(raw: Any, base: dict) -> dict:
    docs = copy.deepcopy(base)
    if not isinstance(raw, dict):
        return docs
    for key, allowed in (("font", FONTS), ("font_size", FONT_SIZES),
                         ("line_spacing", LINE_SPACINGS), ("align", ALIGNS),
                         ("headings_bold", (True, False))):
        if key in raw:
            value = _choice(raw[key], allowed)
            if value is not None:
                docs[key] = value
    return docs


def _clean_rules(raw: Any, base: list) -> list:
    if not isinstance(raw, list):
        return list(base)
    rules = []
    for item in raw[:MAX_RULES]:
        text = _text(item, MAX_RULE_TEXT)
        if text:
            rules.append(text)
    return rules


def _clean(raw: Any, base: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    return {
        "format": FORMAT,
        "office": _clean_office(raw.get("office"), base["office"]),
        "documents": _clean_documents(raw.get("documents"), base["documents"]),
        "wording_rules": _clean_rules(raw.get("wording_rules"), base["wording_rules"])
        if "wording_rules" in raw else list(base["wording_rules"]),
    }


def load_settings() -> dict:
    """The shared settings, every key present (defaults where the file is missing or invalid)."""
    return _clean(read_json(settings_path()), DEFAULTS)


def save_settings(changes: dict) -> dict:
    """Merge a partial update (whole sections: office / documents / wording_rules) and save.

    Unknown top-level keys raise ValueError; invalid values inside a section are ignored
    (the old value stays), so one bad field never wipes the rest.
    """
    if not isinstance(changes, dict):
        raise ValueError("settings must be an object")
    unknown = set(changes) - {"office", "documents", "wording_rules", "format"}
    if unknown:
        raise ValueError(f"unknown settings: {sorted(unknown)}")
    with _lock:
        current = load_settings()
        merged = dict(current)
        if "office" in changes:
            merged["office"] = _clean_office(changes["office"], current["office"])
        if "documents" in changes:
            merged["documents"] = _clean_documents(changes["documents"], current["documents"])
        if "wording_rules" in changes:
            merged["wording_rules"] = _clean_rules(changes["wording_rules"], current["wording_rules"])
        _write_settings(merged)
    return merged


def ensure_settings_file() -> None:
    """Write the file with its defaults the first time, so other tools find it even before any edit."""
    path = settings_path()
    if not path.exists():
        with _lock:
            if not path.exists():
                write_json(path, load_settings())
