"""User preferences for the desktop app (how the window opens).

Stored as a small JSON file outside the case folder. The launcher reads it when it
opens the window; the UI reads and changes it through /preferences.
"""

import json
import os
from pathlib import Path

WINDOW_MODES = ("maximized", "fullscreen", "window")
DEFAULTS = {"window_mode": "maximized"}

PREFS_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "preferences.json"


def load_preferences() -> dict:
    """Return saved preferences merged over the defaults; unreadable or invalid values fall back."""
    prefs = dict(DEFAULTS)
    try:
        saved = json.loads(PREFS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return prefs
    if isinstance(saved, dict) and saved.get("window_mode") in WINDOW_MODES:
        prefs["window_mode"] = saved["window_mode"]
    return prefs


def save_preferences(changes: dict) -> dict:
    """Validate and save. Raises ValueError on an unknown value."""
    prefs = load_preferences()
    mode = changes.get("window_mode")
    if mode is not None:
        if mode not in WINDOW_MODES:
            raise ValueError(f"window_mode must be one of {WINDOW_MODES}")
        prefs["window_mode"] = mode
    PREFS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = PREFS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, PREFS_FILE)
    return prefs


def window_args(prefs: dict) -> list[str]:
    """Browser command-line flags for the chosen window mode."""
    mode = prefs.get("window_mode", DEFAULTS["window_mode"])
    if mode == "fullscreen":
        return ["--start-fullscreen"]
    if mode == "window":
        return ["--window-size=1400,900"]
    return ["--start-maximized"]
