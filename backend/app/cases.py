"""Case management module.

Handles saving, loading, listing, and deleting case files (.case).

Each case file contains:
- version: Version of the program that saved the file (see app.__version__)
- last_modified_by: Who last modified (user/system)
- last_modified_at: When last modified (ISO 8601)
- input: SSOT.input (source of truth)
- cache: Optional computed results for quick loading
"""

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from . import __version__

# Files saved before versions were unified carry this fixed format marker instead of a
# program version. They come from the 0.8 line and open normally (recalculated).
LEGACY_CASE_VERSION = "1.0"
LEGACY_AS_APP_VERSION = (0, 8, 0)

# Directory for case files
CASES_DIR = Path(__file__).parent.parent / "data" / "cases"


_CASE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


def _case_path(case_id: str) -> Path:
    """Return the case file path, rejecting ids that could escape CASES_DIR."""
    if not isinstance(case_id, str) or not _CASE_ID_PATTERN.match(case_id):
        raise ValueError(f"Invalid case id: {case_id!r}")
    return CASES_DIR / f"{case_id}.case"


def parse_version(text: str) -> tuple[int, ...]:
    """'0.9.1' -> (0, 9, 1). Anything unreadable counts as (0,)."""
    parts = []
    for piece in str(text).strip().lstrip("vV").split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts) if parts else (0,)


def file_app_version(case_data: dict[str, Any]) -> tuple[int, ...]:
    """The program version that saved a case file."""
    raw = case_data.get("version", "0.0")
    if raw == LEGACY_CASE_VERSION:
        return LEGACY_AS_APP_VERSION
    return parse_version(raw)


def version_text(version: tuple[int, ...]) -> str:
    return ".".join(str(n) for n in version)


def too_new_message(version: tuple[int, ...]) -> str:
    return (
        f"התיק נשמר בגרסה חדשה יותר של התוכנה ({version_text(version)}). "
        f"הגרסה שלך היא {__version__}. עדכנו את התוכנה כדי לפתוח את התיק."
    )


def case_display_names(input_data: dict[str, Any]) -> tuple[str, str | None, str | None]:
    """(case name, worker name, defendant name) as shown to the user. Tolerates null/garbage values."""
    input_data = _as_dict(input_data)
    metadata = _as_dict(input_data.get("case_metadata"))
    personal = _as_dict(input_data.get("personal_details"))
    defendant = _as_dict(input_data.get("defendant_details"))
    worker = " ".join(
        part.strip() for part in (_as_str(personal.get("first_name")), _as_str(personal.get("last_name"))) if part.strip()
    ) or None
    defendant_name = _as_str(defendant.get("name")).strip() or None
    case_name = _as_str(metadata.get("case_name")).strip()
    return case_name, worker, defendant_name


def ensure_cases_dir() -> None:
    """Ensure the cases directory exists."""
    CASES_DIR.mkdir(parents=True, exist_ok=True)


def _serialize_for_json(obj: Any) -> Any:
    """Recursively serialize objects for JSON."""
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, datetime):
        return obj.isoformat()
    elif hasattr(obj, "isoformat"):  # date, time
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: _serialize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_serialize_for_json(item) for item in obj]
    elif hasattr(obj, "__dataclass_fields__"):
        return {k: _serialize_for_json(getattr(obj, k)) for k in obj.__dataclass_fields__}
    elif hasattr(obj, "value"):  # Enum
        return obj.value
    return obj


def compute_input_hash(input_data: dict[str, Any]) -> str:
    """Compute SHA256 hash of input data for cache validation."""
    # Serialize to canonical JSON
    serialized = json.dumps(
        _serialize_for_json(input_data),
        sort_keys=True,
        ensure_ascii=False
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


@dataclass
class CaseMetaInfo:
    """Metadata about a case for listing."""
    case_id: str
    case_name: str
    worker_name: str | None
    defendant_name: str | None
    last_modified: str  # ISO datetime
    created_at: str  # ISO datetime
    has_results: bool


@dataclass
class SaveResult:
    """Result of saving a case."""
    success: bool
    saved_at: str  # ISO datetime
    error: str | None = None


@dataclass
class LoadResult:
    """Result of loading a case."""
    success: bool
    input: dict[str, Any] | None = None
    cache: dict[str, Any] | None = None
    needs_recalculation: bool = True
    error: str | None = None
    version_warning: str | None = None
    last_modified: str | None = None  # ISO datetime of the last save
    # True when the file held results from another program version (they are dropped)
    version_changed: bool = False
    # True when the file held results of an earlier input (edited after the calculation; they are dropped)
    results_outdated: bool = False


def save_case(
    case_id: str,
    input_data: dict[str, Any],
    cache: dict[str, Any] | None = None,
) -> SaveResult:
    """Save a case to disk.

    Args:
        case_id: Unique case identifier (UUID)
        input_data: SSOT input data
        cache: Optional cached computation results (ssot + input_hash)

    Returns:
        SaveResult with success status and saved timestamp
    """
    ensure_cases_dir()

    now = datetime.now()

    case_data = {
        "version": __version__,
        "last_modified_by": "user",
        "last_modified_at": now.isoformat(),
        "created_at": now.isoformat(),  # Will be preserved on update
        "input": _serialize_for_json(input_data),
    }

    # If cache is provided, include it
    if cache:
        case_data["cache"] = {
            "input_hash": cache.get("input_hash") or compute_input_hash(input_data),
            "computed_at": cache.get("computed_at", now.isoformat()),
            "ssot": _serialize_for_json(cache.get("ssot", {})),
        }

    # Check if file exists to preserve created_at
    try:
        case_file = _case_path(case_id)
    except ValueError as e:
        return SaveResult(success=False, saved_at="", error=str(e))
    if case_file.exists():
        try:
            with open(case_file, "r", encoding="utf-8") as f:
                existing = json.load(f)
                case_data["created_at"] = existing.get("created_at", now.isoformat())
        except (json.JSONDecodeError, IOError):
            pass  # Keep new created_at

    try:
        # Write to a temp file, then replace: a crash mid-save never corrupts the case
        tmp_file = case_file.with_suffix(".case.tmp")
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(case_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, case_file)
        return SaveResult(success=True, saved_at=now.isoformat())
    except IOError as e:
        return SaveResult(success=False, saved_at="", error=str(e))


def load_case(case_id: str) -> LoadResult:
    """Load a case from disk.

    Args:
        case_id: Case identifier

    Returns:
        LoadResult with input, optional cache, and recalculation status
    """
    try:
        case_file = _case_path(case_id)
    except ValueError as e:
        return LoadResult(success=False, error=str(e))

    if not case_file.exists():
        return LoadResult(success=False, error=f"Case not found: {case_id}")

    try:
        with open(case_file, "r", encoding="utf-8") as f:
            case_data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        return LoadResult(success=False, error=f"Error reading case: {e}")

    # Version check (claims-wizard-spec "קובץ תיק"): a newer program's file is refused,
    # another major version warns, and any other version difference recalculates.
    saved_with = file_app_version(case_data)
    current = parse_version(__version__)
    if saved_with > current:
        return LoadResult(success=False, error=too_new_message(saved_with))

    version_warning = None
    if saved_with[0] != current[0]:
        version_warning = (
            f"התיק נשמר בגרסה {version_text(saved_with)} של התוכנה, שאינה תואמת במלואה לגרסה הנוכחית. "
            "בדקו את הנתונים לפני החישוב."
        )
    version_changed = saved_with != current

    input_data = case_data.get("input")
    if not input_data:
        return LoadResult(success=False, error="Case file has no input data")

    cache = case_data.get("cache")
    needs_recalculation = True

    if cache and not version_changed:
        # Check if cache is still valid
        stored_hash = cache.get("input_hash")
        current_hash = compute_input_hash(input_data)

        if stored_hash == current_hash:
            needs_recalculation = False

    return LoadResult(
        success=True,
        input=input_data,
        cache=cache if not needs_recalculation else None,
        needs_recalculation=needs_recalculation,
        version_warning=version_warning,
        last_modified=case_data.get("last_modified_at") or None,
        version_changed=version_changed and bool(cache),
        results_outdated=bool(cache) and not version_changed and needs_recalculation,
    )


def _as_dict(value) -> dict:
    """Return value if it is a dict, else an empty dict (tolerates null/garbage in case files)."""
    return value if isinstance(value, dict) else {}


def _as_str(value) -> str:
    """Return value if it is a string, else an empty string."""
    return value if isinstance(value, str) else ""


def list_cases() -> list[CaseMetaInfo]:
    """List all cases with metadata.

    Returns:
        List of CaseMetaInfo objects sorted by last_modified (newest first)
    """
    ensure_cases_dir()
    cases = []

    for case_file in CASES_DIR.glob("*.case"):
        case_id = case_file.stem

        try:
            with open(case_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            continue

        if not isinstance(data, dict):
            continue
        input_data = _as_dict(data.get("input"))
        case_name, worker_name, defendant_name = case_display_names(input_data)

        cases.append(CaseMetaInfo(
            case_id=case_id,
            case_name=case_name,
            worker_name=worker_name,
            defendant_name=defendant_name,
            last_modified=_as_str(data.get("last_modified_at")),
            created_at=_as_str(data.get("created_at")),
            has_results=bool(_as_dict(data.get("cache")).get("ssot")),
        ))

    # Sort by last_modified descending
    cases.sort(key=lambda c: c.last_modified, reverse=True)
    return cases


def delete_case(case_id: str) -> bool:
    """Delete a case file.

    Args:
        case_id: Case identifier

    Returns:
        True if deleted, False if not found
    """
    try:
        case_file = _case_path(case_id)
    except ValueError:
        return False

    if not case_file.exists():
        return False

    try:
        case_file.unlink()
        return True
    except IOError:
        return False


def search_cases(query: str) -> list[CaseMetaInfo]:
    """Search cases by name, worker name, or defendant name.

    Args:
        query: Search query (case insensitive)

    Returns:
        Matching cases sorted by last_modified
    """
    query_lower = query.lower()
    all_cases = list_cases()

    matches = []
    for case in all_cases:
        if (
            query_lower in (case.case_name or "").lower()
            or (case.worker_name and query_lower in case.worker_name.lower())
            or (case.defendant_name and query_lower in case.defendant_name.lower())
        ):
            matches.append(case)

    return matches
