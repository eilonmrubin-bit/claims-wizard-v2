"""Moving cases between computers, and merging exact duplicates.

- Sharing: a case is written as one file with a readable name and the .ashaf extension
  (same JSON as a saved .case file, plus its case_id), ready to send by WhatsApp or e-mail.
- Importing: a received file is added to the cases folder. A case identical to one that
  already exists is not copied again; a different version of an existing case asks
  the user whether to replace it or keep both.
- Duplicates: cases whose input is exactly the same (save times ignored) are merged
  into the most recently saved one. The others are moved, never deleted, to a
  sub-folder of the cases folder.
"""

import json
import re
import secrets
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from . import cases
from . import __version__

SHARE_EXTENSION = ".ashaf"
MAX_IMPORT_BYTES = 50 * 1024 * 1024
DUPLICATES_DIRNAME = "כפולים שהוסרו"
COPY_SUFFIX = " (עותק)"

INVALID_FILE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


# =============================================================================
# Sharing (export)
# =============================================================================


def share_file_stem(input_data: dict[str, Any]) -> str:
    """Readable file name (no extension) for a shared case."""
    case_name, worker, defendant = cases.case_display_names(input_data)
    if case_name:
        stem = case_name
    elif worker and defendant:
        stem = f"{worker} נגד {defendant}"
    else:
        stem = worker or defendant or "לקוח"
    stem = INVALID_FILE_CHARS.sub("", stem)
    stem = " ".join(stem.split()).strip(" .")
    return stem[:80].strip(" .") or "לקוח"


def _free_path(folder: Path, stem: str, suffix: str) -> Path:
    path = folder / f"{stem}{suffix}"
    n = 2
    while path.exists():
        path = folder / f"{stem} ({n}){suffix}"
        n += 1
    return path


def export_case(case_id: str, dest_dir: Path) -> Path:
    """Write the case as a shareable file in dest_dir and return its path.

    Raises FileNotFoundError if the case does not exist, ValueError on a bad id.
    """
    case_file = cases._case_path(case_id)
    if not case_file.exists():
        raise FileNotFoundError(case_id)
    with open(case_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Results stay behind: they can weigh many MB. A case that had results carries only
    # the "outdated" marker, so the receiver's program recalculates it on opening.
    cache = data.pop("cache", None)
    if isinstance(cache, dict) and cache.get("ssot"):
        data["cache"] = {"input_hash": cases.STALE_HASH, "computed_at": cache.get("computed_at")}
    data["case_id"] = case_id
    data["exported_at"] = datetime.now().isoformat()
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = _free_path(dest_dir, share_file_stem(data.get("input") or {}), SHARE_EXTENSION)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


# =============================================================================
# Importing
# =============================================================================


@dataclass
class ImportResult:
    """status: imported | exists | conflict | replaced | copied | too_new | invalid"""
    status: str
    case_id: str | None = None
    case_name: str | None = None
    message: str | None = None


def _parse(content: str) -> dict[str, Any] | None:
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("input"), dict):
        return None
    return data


def _existing_cases() -> list[tuple[str, dict[str, Any]]]:
    """(case_id, summary) for every readable case in the folder (see cases.case_summaries)."""
    return cases.case_summaries()


def _write_case(case_id: str, data: dict[str, Any]) -> None:
    data = {k: v for k, v in data.items() if k not in ("case_id", "exported_at")}
    case_file = cases._case_path(case_id)
    tmp_file = case_file.with_suffix(".case.tmp")
    with open(tmp_file, "w", encoding="utf-8") as f:
        cases.write_case_json(data, f)
    tmp_file.replace(case_file)
    cases.remember_summary(case_file, data)


def import_case(content: str, mode: str = "ask", questionnaire_file: str | None = None,
                details: dict | None = None) -> ImportResult:
    """Add a received case file to the cases folder.

    mode: "ask" (report a conflict), "replace" (overwrite the existing case with the
    same id) or "copy" (keep both; the new one is saved as a copy).
    """
    if len(content.encode("utf-8")) > MAX_IMPORT_BYTES:
        return ImportResult("invalid", message="הקובץ גדול מדי ואינו לקוח של אשף התביעות.")
    data = None if questionnaire_file else _parse(content)
    if questionnaire_file:
        # A questionnaire file in the Drive folder becomes a new client
        from .preferences import seed_new_client
        from .questionnaire_format import FormatError
        from .questionnaire_import import apply_details, questionnaire_case
        try:
            data = questionnaire_case(content, questionnaire_file)
        except FormatError as exc:
            return ImportResult("invalid", message=str(exc))
        # a new client: it starts with this computer's defaults (as one opened by "לקוח חדש")
        seed_new_client(data["input"])
        apply_details(data["input"], details or {})
    if data is None:
        return ImportResult("invalid", message="הקובץ אינו לקוח של אשף התביעות, או שהוא פגום.")

    saved_with = cases.file_app_version(data)
    if saved_with > cases.parse_version(__version__):
        return ImportResult("too_new", message=cases.too_new_message(saved_with))

    input_data = data["input"]
    incoming_hash = cases.compute_input_hash(input_data)
    incoming_name = cases.case_display_names(input_data)[0]
    existing = _existing_cases()

    # Exactly the same case already exists: open it, don't copy it again
    for case_id, existing_data in existing:
        if existing_data["input_hash"] == incoming_hash:
            return ImportResult("exists", case_id=case_id, case_name=existing_data["case_name"])

    incoming_id = data.get("case_id")
    try:
        cases._case_path(incoming_id)
    except ValueError:
        incoming_id = None
    existing_ids = {case_id: d for case_id, d in existing}

    if incoming_id and incoming_id in existing_ids:
        if mode == "replace":
            _write_case(incoming_id, data)
            return ImportResult("replaced", case_id=incoming_id, case_name=incoming_name)
        if mode == "copy":
            new_id = str(uuid.uuid4())
            copy = json.loads(json.dumps(data))
            metadata = copy["input"].setdefault("case_metadata", {})
            metadata["case_name"] = (incoming_name or "לקוח") + COPY_SUFFIX
            _write_case(new_id, copy)
            return ImportResult("copied", case_id=new_id, case_name=metadata["case_name"])
        return ImportResult(
            "conflict", case_id=incoming_id,
            case_name=existing_ids[incoming_id]["case_name"],
        )

    new_id = incoming_id or str(uuid.uuid4())
    _write_case(new_id, data)
    return ImportResult("imported", case_id=new_id, case_name=incoming_name)


# A file opened by double-click is handed over by the launcher and picked up by the window
_staged: dict[str, str] = {}


def stage_import(content: str) -> str:
    token = secrets.token_urlsafe(12)
    _staged[token] = content
    return token


# Files opened while the program's window is already open: that window picks them up
_pending_open: list[str] = []


def request_open(token: str) -> None:
    _pending_open.append(token)


def take_pending_open() -> list[str]:
    tokens = list(_pending_open)
    _pending_open.clear()
    return tokens


def staged_content(token: str) -> str | None:
    return _staged.get(token)


def drop_staged(token: str) -> None:
    _staged.pop(token, None)


# =============================================================================
# Exact duplicates
# =============================================================================


def merge_duplicates() -> int:
    """Keep the most recently saved case of each group of identical cases.

    The others are moved to the DUPLICATES_DIRNAME sub-folder. Returns how many moved.
    """
    groups: dict[str, list[tuple[str, str]]] = {}
    for case_id, summary in _existing_cases():
        groups.setdefault(summary["input_hash"], []).append((summary["last_modified"], case_id))

    moved = 0
    for members in groups.values():
        if len(members) < 2:
            continue
        members.sort(reverse=True)  # newest first; ties by id, so the choice is fixed
        for _, case_id in members[1:]:
            target_dir = cases.CASES_DIR / DUPLICATES_DIRNAME
            target_dir.mkdir(parents=True, exist_ok=True)
            source = cases._case_path(case_id)
            try:
                shutil.move(str(source), str(_free_path(target_dir, case_id, ".case")))
                moved += 1
            except OSError:
                pass  # left in place; tried again next start
    return moved
