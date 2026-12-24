"""User preferences for the desktop app (look, behaviour, window).

Stored as a small JSON file outside the case folder. The launcher reads it when it
opens the window; the UI reads and changes it through /preferences.
Every key has a fixed list of allowed values; anything else falls back to the default.
"""

import json
import os
import tempfile
import threading
from pathlib import Path

from .modules.holidays import HOLIDAY_NAMES

SCHEMA: dict[str, tuple] = {
    "theme": ("light", "dark", "system"),
    "ui_scale": tuple(range(80, 155, 5)),   # 80%–150% in steps of 5 (slider, Ctrl + wheel)
    "motion": ("on", "off"),
    # Font of the program's screens (the exported claim keeps David)
    "ui_font": ("frank", "david", "arial", "segoe", "heebo", "assistant", "rubik", "alef", "noto_serif"),
    "start_screen": ("home", "list"),
    "help_mode": ("hover", "click"),
    "autosave": (True, False),
    "autosave_delay": (3, 10, 30),
    "confirm_unsaved": (True, False),
    "window_mode": ("maximized", "fullscreen", "window"),
    # Results display: details that usually add nothing, hidden unless switched on
    "show_all_totals": (True, False),
    "show_empty_columns": (True, False),
    "show_base_limitation": (True, False),
    "show_unaffected_limitation": (True, False),
    # The "(למפתחים)" JSON tab and export buttons, hidden from regular users (user, 12.12.2026)
    "show_dev_tools": (True, False),
    # Statement of claim: the amount claimed under the employee-notice law that a NEW client
    # starts with, up to the 15,000 ₪ ceiling (user, 11.12.2026: a higher claim means a higher
    # court fee). Saved in the client when it is created and changed only there (user, 21.12.2026).
    "notice_law_default": tuple(range(500, 15001, 500)),
    # New clients: net wage grossed up by the tax brackets or by a fixed 12% (user, 13.12.2026)
    "net_to_gross_default": ("brackets", "fixed_12"),
    # New clients: the holidays the worker worked on (user, 24.12.2026). A list of any of these
    "worked_holidays_default": tuple(HOLIDAY_NAMES),
}

# Keys whose value is a list of any of the allowed values, without repeats
LIST_KEYS = {"worked_holidays_default"}

DEFAULTS: dict = {
    "theme": "light",
    "ui_scale": 100,
    "motion": "on",
    "ui_font": "frank",
    "start_screen": "home",
    "help_mode": "hover",
    "autosave": True,
    "autosave_delay": 3,
    "confirm_unsaved": True,
    "window_mode": "maximized",
    "show_all_totals": False,
    "show_empty_columns": False,
    "show_base_limitation": False,
    "show_unaffected_limitation": False,
    "show_dev_tools": False,
    "notice_law_default": 15000,
    "net_to_gross_default": "brackets",
    "worked_holidays_default": [],
}

# Kept for callers that only need the window modes
WINDOW_MODES = SCHEMA["window_mode"]

PREFS_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "preferences.json"


def _valid(key: str, value) -> bool:
    allowed = SCHEMA[key]
    if key in LIST_KEYS:
        return isinstance(value, list) and all(v in allowed for v in value) and len(set(value)) == len(value)
    # bool is an int subclass: keep True/1 apart
    return any(value == a and type(value) is type(a) for a in allowed)


def load_preferences() -> dict:
    """Return saved preferences merged over the defaults; unreadable or invalid values fall back."""
    prefs = dict(DEFAULTS)
    try:
        saved = json.loads(PREFS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return prefs
    if isinstance(saved, dict):
        for key in SCHEMA:
            if key in saved and _valid(key, saved[key]):
                prefs[key] = saved[key]
    return prefs


# Serialises read-modify-write so parallel requests don't lose each other's changes
_LOCK = threading.Lock()


def _write(prefs: dict) -> None:
    """Write atomically: a unique temp file in the same folder, then replace."""
    PREFS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix="preferences.", suffix=".tmp", dir=PREFS_FILE.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(prefs, ensure_ascii=False, indent=2))
        os.replace(tmp_name, PREFS_FILE)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def save_preferences(changes: dict) -> dict:
    """Validate and save a partial update. Raises ValueError on an unknown key or value."""
    for key, value in changes.items():
        if key not in SCHEMA:
            raise ValueError(f"unknown preference: {key}")
        if not _valid(key, value):
            raise ValueError(f"{key} must be one of {SCHEMA[key]}")
    with _LOCK:
        prefs = load_preferences()
        prefs.update(changes)
        _write(prefs)
    return prefs


def seed_new_client(input_data: dict) -> dict:
    """Write this computer's defaults for a new client into its input (user, 21.12.2026).

    The settings only seed a client when it is created; from then on the value belongs to the
    client, so the same client gives the same claim on every computer and at every later date.
    A value the client already has is kept. Same defaults as createEmptyInput in the screens, except
    worked_holidays_default: a questionnaire client is seeded here, and its own answer decides that.
    """
    prefs = load_preferences()
    personal = input_data.setdefault("personal_details", {})
    personal.setdefault("net_to_gross_method", prefs["net_to_gross_default"])
    claim = input_data.setdefault("claim_document", {})
    # claimed unless the lawyer states that a contract or a notice was given (user, 24.12.2026)
    claim.setdefault("no_employment_notice", claim.get("contract_hebrew_only") is not True)
    items = claim.get("manual_items")
    if not isinstance(items, dict):
        items = claim["manual_items"] = {}
    items.setdefault("notice_law", prefs["notice_law_default"])
    return input_data


def reset_preferences() -> dict:
    """Restore every preference to its default."""
    prefs = dict(DEFAULTS)
    with _LOCK:
        _write(prefs)
    return prefs


def window_args(prefs: dict) -> list[str]:
    """Browser command-line flags for the chosen window mode."""
    mode = prefs.get("window_mode", DEFAULTS["window_mode"])
    if mode == "fullscreen":
        return ["--start-fullscreen"]
    if mode == "window":
        return ["--window-size=1400,900"]
    return ["--start-maximized"]
