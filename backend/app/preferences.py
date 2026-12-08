"""User preferences for the desktop app (look, behaviour, window).

Stored as a small JSON file outside the case folder. The launcher reads it when it
opens the window; the UI reads and changes it through /preferences.
Every key has a fixed list of allowed values; anything else falls back to the default.
"""

import json
import os
from pathlib import Path

SCHEMA: dict[str, tuple] = {
    "theme": ("light", "dark", "system"),
    "ui_scale": (90, 100, 110, 125, 150),
    "motion": ("on", "off"),
    "start_screen": ("home", "list"),
    "help_mode": ("hover", "click"),
    "autosave": (True, False),
    "autosave_delay": (3, 10, 30),
    "confirm_unsaved": (True, False),
    "window_mode": ("maximized", "fullscreen", "window"),
}

DEFAULTS: dict = {
    "theme": "light",
    "ui_scale": 100,
    "motion": "on",
    "start_screen": "home",
    "help_mode": "hover",
    "autosave": True,
    "autosave_delay": 3,
    "confirm_unsaved": True,
    "window_mode": "maximized",
}

# Kept for callers that only need the window modes
WINDOW_MODES = SCHEMA["window_mode"]

PREFS_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "preferences.json"


def _valid(key: str, value) -> bool:
    allowed = SCHEMA[key]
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


def _write(prefs: dict) -> None:
    PREFS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = PREFS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, PREFS_FILE)


def save_preferences(changes: dict) -> dict:
    """Validate and save a partial update. Raises ValueError on an unknown key or value."""
    prefs = load_preferences()
    for key, value in changes.items():
        if key not in SCHEMA:
            raise ValueError(f"unknown preference: {key}")
        if not _valid(key, value):
            raise ValueError(f"{key} must be one of {SCHEMA[key]}")
        prefs[key] = value
    _write(prefs)
    return prefs


def reset_preferences() -> dict:
    """Restore every preference to its default."""
    prefs = dict(DEFAULTS)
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
