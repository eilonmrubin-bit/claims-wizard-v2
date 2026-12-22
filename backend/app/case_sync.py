"""Sync clients from a laptop to the office's shared folder: upload only (user, 21-22.12.2026).

The laptop saves clients on its own disk, as usual. On the office network one button ("סנכרון")
uploads every client that changed on the laptop since the last sync. Nothing goes through the
cloud, nothing is downloaded, and the laptop's clients are never changed or deleted.

For each client of the laptop, compared by its input (cases.compute_input_hash) with the hash
recorded at the last sync with this office folder (sync_state.json, per computer):
- missing in the office                → uploaded ("new"), unless it was synced and not changed
                                         since: deleted in the office, not brought back ("deleted")
- same input on both                   → nothing to do ("same")
- changed only on the laptop           → the office file is replaced ("updated")
- changed only in the office           → left alone and reported ("office_newer")
- changed on both, or never synced and
  different                            → a conflict, the user chooses: "both" (the laptop's
     version is added in the same matter, both labelled: case_versions), "laptop" (it replaces the office's) or nothing (skipped)
- open for editing in the office       → skipped ("locked")
- the office file can't be read        → not touched ("office_unreadable")
- the laptop file can't be read        → not uploaded ("laptop_unreadable")

Nothing is ever lost: a replaced office file is first copied to "גרסאות קודמות" there, every
file is read back from the office before it takes its place, and the state is recorded after
each client, so a sync cut in the middle simply continues next time.
Spec: "סנכרון עם רשת המשרד" in docs/skills/claims-wizard-spec/SKILL.md.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from . import case_folder, case_locks, case_transfer, case_versions, cases
from .hub.jsonfile import read_json, write_json

STATE_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "sync_state.json"
PREVIOUS_DIRNAME = "גרסאות קודמות"
CHOICES = ("both", "laptop")
# A network folder that doesn't answer can block for a long time: the check gives up after this
PROBE_SECONDS = 5.0

# Clients left as they are, reported in the summary (a conflict without a choice is added to them)
REPORTED = ("locked", "office_newer", "deleted", "office_unreadable", "laptop_unreadable")

_sync_lock = threading.Lock()


class SyncError(ValueError):
    """A message for the user (no office folder set, it can't be reached)."""


class _ChangedMeanwhile(Exception):
    """The office file is no longer what the check saw: not replaced."""


# ---- state -------------------------------------------------------------------


def _folder_key(folder: Path | str) -> str:
    return os.path.normcase(str(folder))


def _state() -> dict[str, Any]:
    data = read_json(STATE_FILE)
    if not isinstance(data, dict):
        data = {}
    main = data.get("main") if isinstance(data.get("main"), str) else None
    folders = data.get("folders")
    folders = {k: v for k, v in folders.items() if isinstance(v, dict)} if isinstance(folders, dict) else {}
    # Before 0.21.0 there was one record for all folders: it belongs to the folder set now
    if main and isinstance(data.get("clients"), dict):
        folders.setdefault(_folder_key(main), data["clients"])
    return {
        "main": main,
        "last_sync": data.get("last_sync") if isinstance(data.get("last_sync"), str) else None,
        "last_result": data.get("last_result") if isinstance(data.get("last_result"), dict) else None,
        "folders": folders,
    }


def settings() -> dict[str, Any]:
    st = _state()
    return {
        "main": st["main"],
        "last_sync": st["last_sync"],
        "last_result": st["last_result"],
        "available": not case_folder.is_shared(),
    }


def set_main(path_text: str | None) -> dict[str, Any]:
    """The office's clients folder, as this laptop reaches it (None = no sync button)."""
    text = (path_text or "").strip().strip('"')
    folder = Path(text) if text else None
    if folder is not None:
        if not folder.is_absolute():
            raise SyncError("יש להקליד מיקום מלא, למשל \\\\שם-המחשב\\תיקייה\\אשף התביעות.")
        if _folder_key(folder) == _folder_key(cases.CASES_DIR):
            raise SyncError("זו התיקייה של המחשב הזה. יש להקליד את התיקייה המשותפת של המשרד.")
    with _sync_lock:
        st = _state()
        new = str(folder) if folder is not None else None
        if new != st["main"]:
            st["last_sync"] = st["last_result"] = None  # they tell about the other folder
        st["main"] = new
        write_json(STATE_FILE, st)
    return settings()


# ---- connection --------------------------------------------------------------


def _probe(folder: Path, may_create: bool) -> str:
    """"connected" / "read_only" / "disconnected". Creates a missing last sub-folder."""
    try:
        if not folder.is_dir():
            if not (may_create and folder.parent != folder and folder.parent.is_dir()):
                return "disconnected"
            try:
                folder.mkdir(exist_ok=True)
            except PermissionError:
                return "read_only"
        return "connected" if case_folder._writable(folder) else "read_only"
    except OSError:
        return "disconnected"


def _probe_with_timeout(folder: Path, may_create: bool) -> str:
    result: list[str] = []
    thread = threading.Thread(target=lambda: result.append(_probe(folder, may_create)), daemon=True)
    thread.start()
    thread.join(PROBE_SECONDS)
    return result[0] if result else "disconnected"


def status() -> dict[str, Any]:
    """The connection to the office folder: not_set / connected / read_only / disconnected /
    direct (this computer itself saves its clients in the shared folder)."""
    st = _state()
    if case_folder.is_shared():
        found = _probe_with_timeout(Path(cases.CASES_DIR), may_create=False)
        return {"status": "direct" if found == "connected" else found, "path": str(cases.CASES_DIR)}
    if not st["main"]:
        return {"status": "not_set", "path": None}
    return {"status": _probe_office(st), "path": st["main"]}


def _probe_office(st: dict[str, Any]) -> str:
    # A folder already synced with is not created again: if it is gone, something is wrong there
    synced_before = bool(st["folders"].get(_folder_key(st["main"])))
    return _probe_with_timeout(Path(st["main"]), may_create=not synced_before)


def _office_folder() -> Path:
    st = _state()
    if case_folder.is_shared():
        raise SyncError("המחשב הזה כבר שומר את הלקוחות בתיקייה המשותפת, ואין מה לסנכרן.")
    if not st["main"]:
        raise SyncError("לא נקבעה תיקיית המשרד. יש לקבוע אותה בהגדרות › רשת.")
    found = _probe_office(st)
    if found == "read_only":
        raise SyncError(f"אין הרשאה לשמור בתיקיית המשרד ({st['main']}). יש לאפשר שינוי בשיתוף התיקייה.")
    if found != "connected":
        raise SyncError(f"תיקיית המשרד ({st['main']}) לא זמינה. יש לחבר את המחשב לרשת המשרד ולנסות שוב.")
    return Path(st["main"])


# ---- comparing ---------------------------------------------------------------


def _parse(raw: bytes) -> dict[str, Any] | None:
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("input"), dict) else None


def _read_office(office: Path, case_id: str) -> tuple[str, bytes, dict[str, Any]]:
    """("missing" / "unreadable" / "ok", the file's bytes, its content)."""
    try:
        raw = (office / f"{case_id}.case").read_bytes()
    except FileNotFoundError:
        # Windows says "not found" also when the network dropped: that is not a missing client
        if not office.is_dir():
            raise OSError("office folder is gone")
        return "missing", b"", {}
    except PermissionError:
        return "unreadable", b"", {}
    data = _parse(raw)
    return ("unreadable", raw, {}) if data is None else ("ok", raw, data)


def _locked_in_office(office: Path, case_id: str) -> str | None:
    """The computer that has this client open in the office now, or None."""
    lock = office / case_locks.LOCKS_DIRNAME / f"{case_id}.json"
    data = read_json(lock)
    if not isinstance(data, dict) or case_locks._age_seconds(lock) > case_locks.STALE_SECONDS:
        return None
    return str(data.get("computer") or "מחשב אחר")


def _label(summary: dict[str, Any]) -> str:
    return summary.get("case_name") or summary.get("worker_name") or "לקוח ללא שם"


def _compare(office: Path, case_id: str, here: str, base: str | None) -> dict[str, Any]:
    """This client's status, with the hash found in the office (used again before replacing)."""
    found, _, data = _read_office(office, case_id)
    if found == "missing":
        return {"status": "deleted" if base == here else "new"}
    if found == "unreadable":
        return {"status": "office_unreadable"}
    there = cases.compute_input_hash(data["input"])
    item = {
        "there": there,
        "main_modified": str(data.get("last_modified_at") or ""),
        "main_by": str(data.get("last_modified_by") or ""),
    }
    if there == here:
        return {**item, "status": "same"}
    if base == here:
        return {**item, "status": "office_newer"}
    computer = _locked_in_office(office, case_id)
    if computer:
        return {**item, "status": "locked", "computer": computer}
    return {**item, "status": "updated" if base == there else "conflict"}


def _plan(office: Path, synced: dict[str, str]) -> list[dict[str, Any]]:
    items = []
    readable = set()
    for case_id, summary in cases.case_summaries():
        readable.add(case_id)
        here = summary["input_hash"]
        items.append({
            "case_id": case_id,
            "name": _label(summary),
            "laptop_modified": summary.get("last_modified") or "",
            **_compare(office, case_id, here, synced.get(case_id)),
        })
    for case_file in sorted(Path(cases.CASES_DIR).glob("*.case")):
        if case_file.stem not in readable:
            items.append({"case_id": case_file.stem, "name": case_file.name, "status": "laptop_unreadable"})
    return items


def preview() -> dict[str, Any]:
    """The gaps, for the user to choose in conflicts first."""
    office = _office_folder()
    synced = _state()["folders"].get(_folder_key(office), {})
    items = _plan(office, synced)
    return {
        "main": str(office),
        "computer": case_locks.computer_name(),
        "items": [{k: v for k, v in i.items() if k != "there"} for i in items if i["status"] != "same"],
        "unchanged": sum(1 for i in items if i["status"] == "same"),
    }


# ---- uploading ---------------------------------------------------------------


def _write_checked(target: Path, raw: bytes) -> Path:
    """Write raw next to target under a temporary name and read it back. Returns the temp file."""
    tmp = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_bytes(raw)
        if tmp.read_bytes() != raw:
            raise OSError("the uploaded file differs from the source")
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    return tmp


def _backup(office: Path, raw: bytes, data: dict[str, Any]) -> None:
    """Keep the replaced file for good, named so that a person can find it: "<client> <when>.case"."""
    folder = office / PREVIOUS_DIRNAME
    folder.mkdir(exist_ok=True)
    stem = f"{case_transfer.share_file_stem(data['input'])} {datetime.now():%d.%m.%Y %H-%M}"
    target = case_transfer._free_path(folder, stem, ".case")
    os.replace(_write_checked(target, raw), target)


def _upload(office: Path, case_id: str, raw: bytes, expected: str | None) -> None:
    """Put the laptop's file in the office. expected: hash of the office file the check saw
    (None = there was none). Anything else there now → not replaced."""
    target = office / f"{case_id}.case"
    tmp = _write_checked(target, raw)
    try:
        found, office_raw, data = _read_office(office, case_id)
        if expected is None:
            unchanged = found == "missing"
        else:
            unchanged = found == "ok" and cases.compute_input_hash(data["input"]) == expected
        if not unchanged or _locked_in_office(office, case_id):
            raise _ChangedMeanwhile
        if expected is not None:
            _backup(office, office_raw, data)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def _upload_copy(office: Path, case_id: str, data: dict[str, Any]) -> bool:
    """Add the laptop's version beside the office's: same name, same matter, labelled with
    its computer. False when the office's matters can't be read (nothing is written then)."""
    found, _, original = _read_office(office, case_id)
    if found != "ok" or not case_folder._matters_readable(office / "matters.json") or not case_versions.readable(office):
        return False
    copy_id = str(uuid.uuid4())
    case_name, worker, _ = cases.case_display_names(data["input"])
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    target = office / f"{copy_id}.case"
    tmp = _write_checked(target, raw)
    try:
        # Grouped before the file appears: a client listed there without a file is not shown
        case_folder.group_with(office / "matters.json", case_id, copy_id, case_name or worker or "")
        case_versions.record(office, case_id, original, copy_id,
                             {**data, "last_modified_by": case_locks.computer_name()})
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def apply(choices: dict[str, str] | None = None) -> dict[str, Any]:
    """Sync. choices: case_id → "both" / "laptop" for each conflict (others are skipped)."""
    if not _sync_lock.acquire(blocking=False):
        raise SyncError("סנכרון אחר עדיין פועל. יש להמתין לסיומו.")
    try:
        return _apply({k: v for k, v in (choices or {}).items() if v in CHOICES})
    finally:
        _sync_lock.release()


def _apply(choices: dict[str, str]) -> dict[str, Any]:
    office = _office_folder()
    state = _state()
    synced = state["folders"].setdefault(_folder_key(office), {})
    done = {"new": 0, "updated": 0, "both": 0}
    left: list[dict[str, Any]] = []
    try:
        matters_ok = case_folder._merge_matters(cases.CASES_DIR / "matters.json", office / "matters.json")
        for item in _plan(office, synced):
            outcome = _sync_client(office, item, choices.get(item["case_id"]), synced)
            if outcome in done:
                done[outcome] += 1
                write_json(STATE_FILE, state)
            elif outcome != "same":
                left.append({"case_id": item["case_id"], "name": item["name"], "status": outcome,
                             "computer": item.get("computer"), "main_by": item.get("main_by")})
    except OSError as e:
        raise SyncError(
            f"הסנכרון נעצר באמצע. עד העצירה הועלו {sum(done.values())} לקוחות, ושום דבר לא אבד. "
            "יש לבדוק את החיבור לרשת המשרד וללחוץ שוב על סנכרון."
        ) from e
    state["last_sync"] = datetime.now().isoformat(timespec="seconds")
    state["last_result"] = {"uploaded": sum(done.values()), "left": len(left)}
    write_json(STATE_FILE, state)
    return {**done, "uploaded": sum(done.values()), "left": left,
            "computer": case_locks.computer_name(), "matters_unreadable": not matters_ok}


def _sync_client(office: Path, item: dict[str, Any], choice: str | None, synced: dict[str, str]) -> str:
    """Upload one client if needed. Returns "new"/"updated"/"both"/"same", or why it was left."""
    case_id, found = item["case_id"], item["status"]
    if found in REPORTED or (found == "conflict" and choice is None):
        return found
    try:
        raw = cases._case_path(case_id).read_bytes()
    except OSError:
        return "laptop_unreadable"
    data = _parse(raw)
    if data is None:
        return "laptop_unreadable"
    if found == "conflict" and choice == "both":
        if not _upload_copy(office, case_id, data):
            return "conflict"
        found = "both"  # recorded below: asked again only if the laptop changes it again
    elif found != "same":
        try:
            _upload(office, case_id, raw, item.get("there"))
        except _ChangedMeanwhile:
            return "conflict"
        found = "new" if found == "new" else "updated"
    # The hash of what was uploaded, also if the client was saved again since the check
    synced[case_id] = item["there"] if found == "same" else cases.compute_input_hash(data["input"])
    return found
