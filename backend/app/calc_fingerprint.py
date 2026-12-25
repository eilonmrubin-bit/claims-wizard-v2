"""Fingerprint of the calculation: what decides whether a saved case's results are still valid.

A saved case's results are shown as they are while the calculation that produced them
has not changed, even if the program version did (most updates touch only the screens,
the Word/Excel exports or the case list). The fingerprint is a hash of everything that
can change a result for the same input:

- the calculation code (backend/app, except the modules listed in _NOT_CALC)
- the static data and settings.json
- the frontend code that turns the form into the calculation request

The packaged EXE has no source files: its fingerprint is computed while building
(scripts/write_calc_fingerprint.py writes app/_calc_fingerprint.py) and read from there.
Without it (an older build, or the file was not generated) there is no fingerprint and
cases fall back to the program version, as before.
"""

import hashlib
import sys
from functools import lru_cache
from pathlib import Path

from . import __version__

_BACKEND = Path(__file__).resolve().parent.parent
_REPO = _BACKEND.parent

# Modules that never change a result: case files, sharing, matters, preferences, updates,
# paths, and the Word/Excel exports (they read the stored results, they don't produce them)
_NOT_CALC = {
    "__init__.py",  # program version only
    "calc_fingerprint.py",
    "_calc_fingerprint.py",
    "case_folder.py",
    "case_folder_api.py",
    "case_locks.py",
    "case_sync.py",
    "case_versions.py",
    "case_transfer.py",
    "drive_clients.py",
    "cases.py",
    "matters.py",
    "preferences.py",
    "updates.py",
    "update_crypto.py",
    "_update_key.py",
    "backup_removal.py",
    "winpaths.py",
}
_NOT_CALC_DIRS = {"export", "__pycache__"}

# Frontend files that build the /calculate request from the saved form input
_FRONTEND_FILES = ("frontend/src/app/calcRequest.ts", "frontend/src/app/helpers.ts")


def _calc_files() -> list[Path]:
    app_dir = _BACKEND / "app"
    files = [
        p for p in app_dir.rglob("*.py")
        if p.name not in _NOT_CALC
        and not _NOT_CALC_DIRS.intersection(p.relative_to(app_dir).parts[:-1])
    ]
    data_dir = _BACKEND / "data"
    files += [
        p for p in data_dir.rglob("*")
        if p.is_file() and p.suffix in (".csv", ".json") and "cases" not in p.relative_to(data_dir).parts
    ]
    files.append(_BACKEND / "settings.json")
    files += [_REPO / f for f in _FRONTEND_FILES]
    return sorted(files, key=lambda p: p.relative_to(_REPO).as_posix())


def compute_from_sources() -> str | None:
    """Hash of the calculation's source files, or None when they are not all present."""
    h = hashlib.sha256()
    for path in _calc_files():
        if not path.is_file():
            return None
        h.update(path.relative_to(_REPO).as_posix().encode("utf-8"))
        h.update(b"\0")
        # Same hash on Windows and Linux checkouts (git may convert line endings)
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
        h.update(b"\0")
    return h.hexdigest()


@lru_cache(maxsize=1)
def calc_fingerprint() -> str | None:
    """The current calculation's fingerprint, or None if it cannot be known."""
    if getattr(sys, "frozen", False):
        try:
            from ._calc_fingerprint import FINGERPRINT  # written while building the EXE
        except ImportError:
            return None
        return FINGERPRINT or None
    # Running from the sources: always from the files themselves (a generated file may be stale)
    return compute_from_sources()


def calc_stamp() -> str:
    """The calculation that produced an SSOT: its fingerprint, or the program version when the
    fingerprint cannot be known."""
    return calc_fingerprint() or f"version:{__version__}"


def input_key(inp: dict) -> str | None:
    """The input that produced an SSOT, read the way the calculation reads it. The screen
    replaces the form's descriptive parts before an export (withCurrentDetails), and some of
    them feed the calculation (claim_document: the permit deduction, the lodging place): an
    export whose input no longer has this key is calculated again from that input."""
    import json

    from .ssot_io.read_input import read_ssot_input
    from .ssot_io.serialize import serialize_dataclass
    try:
        data = serialize_dataclass(read_ssot_input(inp))
    except Exception:
        return None
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
