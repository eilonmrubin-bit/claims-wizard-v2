"""Transfer clients from a laptop to the main office system (user, 21.12.2026).

The laptop saves clients on its own disk, as usual. Back in the office, on the office network,
one button ("העברה למערכת הראשית") copies to the main system's shared clients folder every
client that changed on the laptop since the last transfer. Nothing goes through the cloud.

For each client of the laptop, compared by its input (cases.compute_input_hash):
- missing on the main system           → copied ("new")
- same input on both                   → nothing to do
- changed only on the laptop           → the main system's file is replaced ("updated")
- changed on the main system as well,
  or never transferred and different   → a conflict: the user chooses
     "laptop" (laptop's version replaces), "main" (the main system's version is brought to
     the laptop), "both" (the laptop's version is added as a copy) or nothing (skipped)
- open for editing on another computer → skipped ("locked"), transferred next time

"Changed since the last transfer" = differs from the input hash recorded at that transfer
(sync_state.json, per computer). A main-system file that is replaced is first moved to the
sub-folder "גרסאות קודמות" there: nothing is ever lost.
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from . import case_folder, case_locks, cases
from .hub.jsonfile import read_json, write_json

STATE_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaimsWizard" / "sync_state.json"
PREVIOUS_DIRNAME = "גרסאות קודמות"
COPY_SUFFIX = " (עותק מהנייד)"
CHOICES = ("laptop", "main", "both")


class SyncError(ValueError):
    """A message for the user (no main system set, it can't be reached)."""


def _state() -> dict[str, Any]:
    data = read_json(STATE_FILE)
    if not isinstance(data, dict):
        data = {}
    clients = data.get("clients")
    return {
        "main": data.get("main") if isinstance(data.get("main"), str) else None,
        "clients": clients if isinstance(clients, dict) else {},
        "last_sync": data.get("last_sync") if isinstance(data.get("last_sync"), str) else None,
    }


def _save_state(state: dict[str, Any]) -> None:
    write_json(STATE_FILE, state)


def settings() -> dict[str, Any]:
    st = _state()
    return {"main": st["main"], "last_sync": st["last_sync"], "available": not case_folder.is_shared()}


def set_main(path_text: str | None) -> dict[str, Any]:
    """The main system's clients folder, as this laptop reaches it (None = no transfer button)."""
    st = _state()
    text = (path_text or "").strip().strip('"')
    if text:
        folder = Path(text)
        if not folder.is_absolute():
            raise SyncError("יש להקליד מיקום מלא, למשל \\\\שם-המחשב\\תיקייה\\אשף התביעות.")
        st["main"] = str(folder)
    else:
        st["main"] = None
    _save_state(st)
    return settings()


def _main_folder() -> Path:
    st = _state()
    if case_folder.is_shared():
        raise SyncError("המחשב הזה כבר שומר את הלקוחות בתיקייה המשותפת, ואין מה להעביר.")
    if not st["main"]:
        raise SyncError("לא נקבעה תיקיית המערכת הראשית. יש לקבוע אותה בהגדרות › לקוחות.")
    folder = Path(st["main"])
    try:
        ok = folder.is_dir()
    except OSError:
        ok = False
    if not ok:
        raise SyncError(
            f"המערכת הראשית ({folder}) לא זמינה. יש לחבר את המחשב לרשת המשרד ולנסות שוב."
        )
    return folder


def _read_case(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("input"), dict) else None


def _locked_on_main(main: Path, case_id: str) -> str | None:
    """The computer that has this client open on the main system now, or None."""
    lock = main / case_locks.LOCKS_DIRNAME / f"{case_id}.json"
    data = read_json(lock)
    if not isinstance(data, dict):
        return None
    try:
        age = datetime.now().timestamp() - lock.stat().st_mtime
    except OSError:
        return None
    if age > case_locks.STALE_SECONDS:
        return None
    return str(data.get("computer") or "מחשב אחר")


def _label(summary: dict[str, Any]) -> str:
    return summary.get("case_name") or summary.get("worker_name") or "לקוח ללא שם"


def _plan(main: Path) -> list[dict[str, Any]]:
    state = _state()
    items = []
    for case_id, summary in cases.case_summaries():
        here = summary["input_hash"]
        base = state["clients"].get(case_id)
        item = {
            "case_id": case_id,
            "name": _label(summary),
            "laptop_modified": summary.get("last_modified") or "",
        }
        there_file = main / f"{case_id}.case"
        there = _read_case(there_file) if there_file.exists() else None
        if there is None:
            if base == here:
                continue  # transferred before and deleted on the main system since: not brought back
            items.append({**item, "status": "new"})
            continue
        there_hash = cases.compute_input_hash(there["input"])
        item["main_modified"] = str(there.get("last_modified_at") or "")
        item["main_by"] = str(there.get("last_modified_by") or "")
        if there_hash == here:
            items.append({**item, "status": "same"})
            continue
        if base == here:
            continue  # changed only on the main system: nothing to transfer
        computer = _locked_on_main(main, case_id)
        if computer:
            items.append({**item, "status": "locked", "computer": computer})
        elif base is not None and base == there_hash:
            items.append({**item, "status": "updated"})
        else:
            items.append({**item, "status": "conflict"})
    return items


def preview() -> dict[str, Any]:
    """What a transfer would do, for the user to see (and to choose for conflicts) first."""
    main = _main_folder()
    items = _plan(main)
    return {
        "main": str(main),
        "items": [i for i in items if i["status"] != "same"],
        "unchanged": sum(1 for i in items if i["status"] == "same"),
    }


def _replace_on_main(main: Path, source: Path, case_id: str) -> None:
    target = main / f"{case_id}.case"
    if target.exists():
        backup_dir = main / PREVIOUS_DIRNAME
        backup_dir.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d %H-%M-%S")
        shutil.copy2(target, backup_dir / f"{case_id} {stamp}.case")
    _copy(source, target)


def _copy(source: Path, target: Path) -> None:
    tmp = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
    shutil.copy2(source, tmp)
    os.replace(tmp, target)


def _add_copy(main: Path, source: Path) -> None:
    data = _read_case(source) or {}
    inp = data.get("input") or {}
    meta = dict(inp.get("case_metadata") or {})
    case_name, worker, _ = cases.case_display_names(inp)
    meta["case_name"] = (case_name or worker or "לקוח") + COPY_SUFFIX
    data["input"] = {**inp, "case_metadata": meta}
    data.pop("cache", None)  # recalculated on opening
    target = main / f"{uuid.uuid4()}.case"
    tmp = target.with_name(f"{target.name}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, target)


def apply(choices: dict[str, str] | None = None) -> dict[str, int]:
    """Transfer. choices: case_id → "laptop" / "main" / "both" for each conflict (others skipped)."""
    main = _main_folder()
    choices = {k: v for k, v in (choices or {}).items() if v in CHOICES}
    state = _state()
    done = {"copied": 0, "updated": 0, "from_main": 0, "both": 0, "skipped": 0}
    for item in _plan(main):
        case_id, status = item["case_id"], item["status"]
        local = cases._case_path(case_id)
        there = main / f"{case_id}.case"
        choice = choices.get(case_id) if status == "conflict" else None
        if status == "new":
            _copy(local, there)
            done["copied"] += 1
        elif status == "updated" or choice == "laptop":
            _replace_on_main(main, local, case_id)
            done["updated"] += 1
        elif choice == "main":
            _copy(there, local)
            done["from_main"] += 1
        elif choice == "both":
            _add_copy(main, local)
            done["both"] += 1  # recorded below: asked again only if the laptop changes it again
        elif status != "same":
            done["skipped"] += 1
            continue
        data = _read_case(local)
        if data:
            state["clients"][case_id] = cases.compute_input_hash(data["input"])
    case_folder._merge_matters(cases.CASES_DIR / "matters.json", main / "matters.json")
    state["last_sync"] = datetime.now().isoformat(timespec="seconds")
    _save_state(state)
    return done
