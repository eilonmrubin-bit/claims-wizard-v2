"""Program updates from GitHub Releases.

Every release (tag vX.Y.Z) is published in two places (.github/workflows/release.yml):
- UPDATES_REPOSITORY, public and without code: the program encrypted, as ENCRYPTED_ASSET.
  Only an installed program can open it (update_crypto.py). This is the lasting address.
- REPOSITORY, the source: the plain program, as RELEASE_ASSET. Once the source is private
  nobody can read it without signing in, and only the first address answers.

On start the window asks check_for_update(); "עדכן עכשיו" calls download_update() and then
the launcher swaps the files and restarts (see launcher.py).
"""

import json
import os
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__, update_crypto
from .cases import parse_version

REPOSITORY = "eilonmrubin-bit/claims-wizard-v2"
UPDATES_REPOSITORY = "eilonmrubin-bit/claims-wizard-updates"
# In this order: for the same version, the encrypted copy at the lasting address wins
LATEST_RELEASE_URLS = tuple(
    f"https://api.github.com/repos/{repo}/releases/latest" for repo in (UPDATES_REPOSITORY, REPOSITORY)
)
RELEASE_ASSET = "ClaimsWizard.exe"
ENCRYPTED_ASSET = "ClaimsWizard.update"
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
    encrypted: bool = False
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
    assets = {a.get("name"): a for a in release.get("assets") or []}
    encrypted = ENCRYPTED_ASSET in assets and update_crypto.embedded_key() is not None
    asset = assets.get(ENCRYPTED_ASSET if encrypted else RELEASE_ASSET)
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
        encrypted=encrypted,
        can_install=restart_hook is not None,
    )


def check_for_update() -> UpdateInfo:
    """The newest release of both addresses. Offline or any error: no update."""
    answers = []
    for url in LATEST_RELEASE_URLS:
        try:
            answers.append(evaluate_release(_fetch_json(url)))
        except Exception:
            continue  # offline, or this address does not exist (yet, or any more)
    if not answers:
        return UpdateInfo(available=False, current=__version__, reachable=False)
    return max(answers, key=lambda i: (i.available, parse_version(i.latest or "0")))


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
    if info.encrypted:
        try:
            program = update_crypto.decrypt(target.read_bytes(), update_crypto.embedded_key(), info.latest)
        except ValueError:
            target.unlink(missing_ok=True)
            raise
        target.write_bytes(program)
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
