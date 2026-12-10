"""Program updates from GitHub Releases.

Every release of the program is published as a GitHub Release (tag vX.Y.Z) of the
source repository, with the packaged program attached as RELEASE_ASSET. On start the
window asks check_for_update(); "עדכן עכשיו" calls download_update() and then the
launcher swaps the files and restarts (see launcher.py).
"""

import json
import os
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__
from .cases import parse_version

REPOSITORY = "eilonmrubin-bit/claims-wizard-v2"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASE_ASSET = "ClaimsWizard.exe"
TIMEOUT_SECONDS = 8

# Set by the launcher: swaps in the downloaded program and restarts. None when running
# from source (development), where the program cannot replace itself.
restart_hook: Callable[[Path], None] | None = None


@dataclass
class UpdateInfo:
    available: bool
    current: str
    latest: str | None = None
    notes: str | None = None
    download_url: str | None = None
    size: int | None = None
    can_install: bool = False
    reachable: bool = True   # False: GitHub could not be asked (offline), so "up to date" is unknown


def _fetch_json(url: str) -> dict:
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json", "User-Agent": "ClaimsWizard-updater"}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read().decode("utf-8"))


def evaluate_release(release: dict, current: str = __version__) -> UpdateInfo:
    """Decide from a GitHub 'latest release' answer whether it is newer than us."""
    tag = str(release.get("tag_name") or "")
    asset = next(
        (a for a in release.get("assets") or [] if a.get("name") == RELEASE_ASSET), None
    )
    newer = bool(tag) and parse_version(tag) > parse_version(current)
    if release.get("draft") or release.get("prerelease") or not asset or not newer:
        return UpdateInfo(available=False, current=current, latest=tag.lstrip("vV") or None)
    return UpdateInfo(
        available=True,
        current=current,
        latest=tag.lstrip("vV"),
        notes=(release.get("body") or "").strip() or None,
        download_url=asset.get("browser_download_url"),
        size=asset.get("size"),
        can_install=restart_hook is not None,
    )


def check_for_update() -> UpdateInfo:
    """Ask GitHub for the latest release. Offline or any error: no update."""
    try:
        return evaluate_release(_fetch_json(LATEST_RELEASE_URL))
    except Exception:
        return UpdateInfo(available=False, current=__version__, reachable=False)


def program_path() -> Path:
    return Path(sys.executable)


def download_update(info: UpdateInfo) -> Path:
    """Download the new program next to the current one; returns the downloaded file.

    Raises OSError (folder not writable, network) or ValueError (incomplete download).
    """
    if not info.download_url:
        raise ValueError("אין קובץ להורדה")
    target = program_path().with_name(program_path().name + ".download")
    request = urllib.request.Request(info.download_url, headers={"User-Agent": "ClaimsWizard-updater"})
    with urllib.request.urlopen(request, timeout=60) as resp, open(target, "wb") as out:
        while chunk := resp.read(1024 * 256):
            out.write(chunk)
    if info.size and target.stat().st_size != info.size:
        target.unlink(missing_ok=True)
        raise ValueError("ההורדה לא הושלמה")
    return target


def swap_program(downloaded: Path, program: Path) -> None:
    """Put the downloaded program in place of the running one.

    Windows lets a running program be renamed (not overwritten), so the old one is
    renamed to *.old and removed on the next start (see remove_leftovers).
    """
    old = program.with_name(program.name + ".old")
    if old.exists():
        old.unlink()
    os.replace(program, old)
    try:
        os.replace(downloaded, program)
    except OSError:
        os.replace(old, program)  # put the working program back
        raise


def remove_leftovers(program: Path) -> None:
    for suffix in (".old", ".download"):
        try:
            program.with_name(program.name + suffix).unlink(missing_ok=True)
        except OSError:
            pass
