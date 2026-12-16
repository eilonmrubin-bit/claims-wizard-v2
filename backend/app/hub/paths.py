"""Where the hub's files live: one fixed folder per Windows user, outside OneDrive.

%LOCALAPPDATA%\\ClaimsWizard\\hub (tests and other tools may point CLAIMS_WIZARD_HUB_DIR
elsewhere). Local AppData is never synced to the cloud, which matters for the search
index: it holds text read from client documents.
"""

import os
from pathlib import Path

ENV_HUB_DIR = "CLAIMS_WIZARD_HUB_DIR"

DISCOVERY_FILE = "hub.json"
SETTINGS_FILE = "office.json"
TOOLS_FILE = "tools.json"
LIBRARY_FILE = "library.sqlite"


def hub_dir() -> Path:
    override = os.environ.get(ENV_HUB_DIR)
    if override:
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "hub"


def hub_file(name: str) -> Path:
    return hub_dir() / name


def ensure_hub_dir() -> Path:
    path = hub_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path
