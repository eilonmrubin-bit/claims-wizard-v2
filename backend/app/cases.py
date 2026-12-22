"""Case management module.

Handles saving, loading, listing, and deleting case files (.case).

Each case file contains:
- version: Version of the program that saved the file (see app.__version__)
- last_modified_by: The computer that saved it last (case_locks.computer_name)
- saved_by_session: The running program that saved it last (see case_locks)
- last_modified_at: When last modified (ISO 8601)
- input: SSOT.input (source of truth)
- cache: Optional computed results for quick loading
"""

import hashlib
import json
import os
import re
import threading
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from . import __version__
from .calc_fingerprint import calc_fingerprint

# Files saved before versions were unified carry this fixed format marker instead of a
# program version. They come from the 0.8 line and open normally (recalculated).
LEGACY_CASE_VERSION = "1.0"
LEGACY_AS_APP_VERSION = (0, 8, 0)

# Directory for case files
CASES_DIR = Path(__file__).parent.parent / "data" / "cases"

# Summary of every case file (names, dates, input hash), so the case list and the
# duplicate check do not read whole files: with results stored, one file can weigh
# several MB. Each entry is trusted only while its file's size and modification time
# are unchanged; anything else is read again. Deleting the index is always safe.
INDEX_FILENAME = ".index.json"
_INDEX_FORMAT = 3  # 2: summaries hold the industry (library search by industry); 3: defendants, saved_by
_index_lock = threading.Lock()

# Marker for stored results that no longer match the input (edited after calculating)
STALE_HASH = "stale"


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
        f"הלקוח נשמר בגרסה חדשה יותר של התוכנה ({version_text(version)}). "
        f"הגרסה שלך היא {__version__}. כדי לפתוח את הלקוח יש לעדכן את התוכנה."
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
    # Every defendant's name, in order (several defendants are sued jointly)
    names = [_as_str(defendant.get("name")).strip()] + [
        _as_str(_as_dict(x).get("name")).strip() for x in (input_data.get("additional_defendants") or [])
        if isinstance(x, dict)
    ]
    defendant_name = ", ".join(n for n in names if n) or None
    case_name = _as_str(metadata.get("case_name")).strip()
    return case_name, worker, defendant_name


def ensure_cases_dir() -> None:
    """Ensure the cases directory exists.

    A shared network folder is never created here: when it can't be reached this raises
    case_folder.FolderUnavailable (its message is for the user) instead of saving elsewhere."""
    from . import case_folder
    case_folder.check_reachable()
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


def write_case_json(case_data: dict[str, Any], f) -> None:
    """Write a case as compact JSON (no indentation: results make up most of the file).

    json.dumps, not json.dump: only the one-shot call uses the fast C encoder (~5x faster)."""
    f.write(json.dumps(case_data, ensure_ascii=False, separators=(",", ":")))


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
    # True when refused so as not to overwrite another computer's work
    conflict: bool = False


def locked_message(other: dict[str, Any]) -> str:
    since = other.get("since") or ""
    at = f" (מאז {since[11:16]})" if len(since) >= 16 else ""
    return (
        f"הלקוח פתוח כרגע לעריכה במחשב {other.get('computer') or 'אחר'}{at}. "
        "כאן הוא פתוח לצפייה בלבד, והשינויים לא נשמרים."
    )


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
    base_modified: str | None = None,
    guard: bool = False,
) -> SaveResult:
    """Save a case to disk.

    Args:
        case_id: Unique case identifier (UUID)
        input_data: SSOT input data
        cache: Optional cached computation results (ssot + input_hash)
        base_modified: last_modified_at of the file as the window last loaded/saved it
        guard: refuse when another computer has the client open, or saved it after
            base_modified (shared network folder: nobody's work is overwritten)

    Returns:
        SaveResult with success status and saved timestamp
    """
    from . import case_locks
    from .case_folder import FolderUnavailable

    try:
        ensure_cases_dir()
    except FolderUnavailable as e:
        return SaveResult(success=False, saved_at="", error=str(e))

    now = datetime.now()

    case_data = {
        "version": __version__,
        "last_modified_by": case_locks.computer_name(),
        "saved_by_session": case_locks.SESSION_ID,
        "last_modified_at": now.isoformat(),
        "created_at": now.isoformat(),  # Will be preserved on update
        "input": _serialize_for_json(input_data),
    }

    # If cache is provided, include it. Results of an earlier input are not stored again:
    # only a marker that they existed, so opening the case says they are outdated.
    if cache:
        input_hash = cache.get("input_hash") or compute_input_hash(input_data)
        if input_hash == STALE_HASH or not cache.get("ssot"):
            case_data["cache"] = {
                "input_hash": STALE_HASH,
                "computed_at": cache.get("computed_at", now.isoformat()),
            }
        else:
            case_data["cache"] = {
                "input_hash": input_hash,
                "computed_at": cache.get("computed_at", now.isoformat()),
                # Results are stored only while they are current: they come from this calculation
                "calc_fingerprint": calc_fingerprint(),
                # Results from before 0.17 still carry the internal daily records: not stored again
                "ssot": _serialize_for_json(
                    {k: v for k, v in cache["ssot"].items() if k != "daily_records"}
                    if isinstance(cache["ssot"], dict) else cache["ssot"]
                ),
            }

    # Check if file exists to preserve created_at
    try:
        case_file = _case_path(case_id)
    except ValueError as e:
        return SaveResult(success=False, saved_at="", error=str(e))
    if guard:
        other = case_locks.holder(case_id)
        if other:
            return SaveResult(success=False, saved_at="", error=locked_message(other), conflict=True)
    if case_file.exists():
        existing = case_summary(case_file)
        if existing and existing.get("created_at"):
            case_data["created_at"] = existing["created_at"]
        if (
            guard and existing
            and existing.get("saved_by_session") not in (None, case_locks.SESSION_ID)
            and existing.get("last_modified") != (base_modified or "")
        ):
            return SaveResult(
                success=False, saved_at="", conflict=True,
                error=(
                    f"הלקוח נשמר בינתיים במחשב {existing.get('saved_by') or 'אחר'}. "
                    "כדי לא לדרוס את השינויים שם, השמירה בוטלה. יש לסגור את הלקוח ולפתוח אותו מחדש."
                ),
            )

    try:
        # Write to a temp file, then replace: a crash mid-save never corrupts the case
        # Unique temp name: two computers on a shared folder never write the same temp file
        tmp_file = case_file.with_name(f"{case_file.name}.{case_locks.SESSION_ID}.tmp")
        with open(tmp_file, "w", encoding="utf-8") as f:
            write_case_json(case_data, f)
        os.replace(tmp_file, case_file)
        remember_summary(case_file, case_data)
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
        from . import case_folder
        if not case_folder.reachable():
            return LoadResult(success=False, error=case_folder.unreachable_message(CASES_DIR))
        return LoadResult(success=False, error=f"Case not found: {case_id}")

    try:
        with open(case_file, "r", encoding="utf-8") as f:
            case_data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        return LoadResult(success=False, error=f"Error reading case: {e}")

    # Version check (claims-wizard-spec "קובץ תיק"): a newer program's file is refused,
    # another major version warns. Stored results are recalculated only when the calculation
    # changed since they were saved (calc fingerprint); files without one go by the version.
    saved_with = file_app_version(case_data)
    current = parse_version(__version__)
    if saved_with > current:
        return LoadResult(success=False, error=too_new_message(saved_with))

    version_warning = None
    if saved_with[0] != current[0]:
        version_warning = (
            f"הלקוח נשמר בגרסה {version_text(saved_with)} של התוכנה, שאינה תואמת במלואה לגרסה הנוכחית. "
            "מומלץ לבדוק את הנתונים לפני החישוב."
        )
    cache = case_data.get("cache")
    current_fp = calc_fingerprint()
    saved_fp = cache.get("calc_fingerprint") if isinstance(cache, dict) else None
    if current_fp and saved_fp:
        version_changed = saved_fp != current_fp
    else:
        version_changed = saved_with != current

    input_data = case_data.get("input")
    if not input_data:
        return LoadResult(success=False, error="Case file has no input data")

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
    cases = [
        CaseMetaInfo(
            case_id=case_id,
            case_name=summary["case_name"],
            worker_name=summary["worker_name"],
            defendant_name=summary["defendant_name"],
            last_modified=summary["last_modified"],
            created_at=summary["created_at"],
            has_results=summary["has_results"],
        )
        for case_id, summary in case_summaries()
    ]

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


# =============================================================================
# Case summaries (index)
# =============================================================================


def _summarize(data: dict[str, Any]) -> dict[str, Any]:
    input_data = _as_dict(data.get("input"))
    case_name, worker_name, defendant_name = case_display_names(input_data)
    return {
        "case_name": case_name,
        "worker_name": worker_name,
        "defendant_name": defendant_name,
        "last_modified": _as_str(data.get("last_modified_at")),
        "created_at": _as_str(data.get("created_at")),
        "has_results": bool(_as_dict(data.get("cache")).get("ssot")),
        "input_hash": compute_input_hash(input_data),
        "industry": _as_str(input_data.get("industry")) or None,
        "defendants": _defendants(input_data),
        "saved_by": _as_str(data.get("last_modified_by")) or None,
        "saved_by_session": _as_str(data.get("saved_by_session")) or None,
    }


def _defendants(input_data: dict[str, Any]) -> list[dict[str, str]]:
    """Name, id number and address of every defendant (for suggestions in other clients)."""
    out = []
    more = input_data.get("additional_defendants")
    for d in [input_data.get("defendant_details"), *(more if isinstance(more, list) else [])]:
        d = _as_dict(d)
        row = {k: _as_str(d.get(k)).strip() for k in ("name", "id_number", "address")}
        if row["name"]:
            out.append(row)
    return out


def _read_summary(case_file: Path) -> dict[str, Any] | None:
    """Summary of one case file, read in full. None if it is unreadable or not a case."""
    try:
        with open(case_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("input"), dict):
        return None
    return _summarize(data)


def _file_key(case_file: Path) -> list[int] | None:
    try:
        st = case_file.stat()
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns]


def _load_index() -> dict[str, Any]:
    try:
        index = json.loads((CASES_DIR / INDEX_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(index, dict) or index.get("format") != _INDEX_FORMAT:
        return {}
    entries = index.get("cases")
    return entries if isinstance(entries, dict) else {}


def _save_index(entries: dict[str, Any]) -> None:
    path = CASES_DIR / INDEX_FILENAME
    tmp = path.with_name(f"{INDEX_FILENAME}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(
            json.dumps({"format": _INDEX_FORMAT, "cases": entries}, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp, path)
    except OSError:
        pass  # the index is only a shortcut; next time the files are read again


def remember_summary(case_file: Path, data: dict[str, Any]) -> None:
    """Record the summary of a case file just written, so listing need not read it."""
    key = _file_key(case_file)
    if key is None:
        return
    with _index_lock:
        entries = _load_index()
        entries[case_file.stem] = {"key": key, "summary": _summarize(data)}
        _save_index(entries)


def case_summary(case_file: Path) -> dict[str, Any] | None:
    """Summary of one case file (from the index when it is up to date)."""
    with _index_lock:
        entry = _load_index().get(case_file.stem)
    key = _file_key(case_file)
    if key and isinstance(entry, dict) and entry.get("key") == key:
        return entry.get("summary")
    return _read_summary(case_file)


def case_summaries() -> list[tuple[str, dict[str, Any]]]:
    """(case_id, summary) for every readable case in the folder, sorted by id.

    A summary holds case_name, worker_name, defendant_name, last_modified, created_at,
    has_results and input_hash. Only files that changed since the last call are read.
    """
    ensure_cases_dir()
    with _index_lock:
        old = _load_index()
        entries: dict[str, Any] = {}
        found = []
        for case_file in sorted(CASES_DIR.glob("*.case")):
            key = _file_key(case_file)
            if key is None:
                continue
            entry = old.get(case_file.stem)
            if isinstance(entry, dict) and entry.get("key") == key and isinstance(entry.get("summary"), dict):
                summary = entry["summary"]
            else:
                summary = _read_summary(case_file)
                if summary is None:
                    continue
            entries[case_file.stem] = {"key": key, "summary": summary}
            found.append((case_file.stem, summary))
        if entries != old:
            _save_index(entries)
    return found
