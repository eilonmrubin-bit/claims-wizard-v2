"""Two versions of one client, kept when it was changed on two computers (user, 22.12.2026).

When a sync finds a client that changed both on the laptop and in the office, both versions
stay: two clients in the same matter, each labelled with the computer it was written on.
The labels are kept in versions.json next to matters.json, so the client files (and the
claim made from them) are not touched:
{"format": 1, "groups": [{"id", "clients": {case_id: {"computer", "saved_at"}}}]}
A label shows only while at least two versions of the group still exist.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

VERSIONS_FILENAME = "versions.json"
UNKNOWN_COMPUTER = "לא ידוע"


def _load(path: Path) -> dict[str, Any] | None:
    """The file's content, an empty one when there is no file, None when it is damaged."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"format": 1, "groups": []}
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list):
        return None
    return data


def _groups(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [g for g in data["groups"]
            if isinstance(g, dict) and isinstance(g.get("id"), str) and isinstance(g.get("clients"), dict)]


def readable(folder: Path) -> bool:
    return _load(folder / VERSIONS_FILENAME) is not None


def _label(data: dict[str, Any]) -> dict[str, str]:
    return {"computer": str(data.get("last_modified_by") or UNKNOWN_COMPUTER),
            "saved_at": str(data.get("last_modified_at") or "")}


def record(folder: Path, original_id: str, original: dict[str, Any], copy_id: str, copy: dict[str, Any]) -> None:
    """Label two versions. A third version joins the same group; existing labels are kept."""
    path = folder / VERSIONS_FILENAME
    data = _load(path)
    if data is None:
        raise ValueError("versions.json is damaged")
    group = next((g for g in _groups(data) if original_id in g["clients"]), None)
    if group is None:
        group = {"id": uuid.uuid4().hex, "clients": {}}
        data["groups"].append(group)
    group["clients"].setdefault(original_id, _label(original))
    group["clients"][copy_id] = _label(copy)
    group["changed_at"] = datetime.now().isoformat(timespec="seconds")
    tmp = path.with_name(f"versions.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def list_groups(folder: Path) -> list[dict[str, Any]]:
    """Groups with at least two versions that still exist, for the clients list."""
    out = []
    for g in _groups(_load(folder / VERSIONS_FILENAME) or {"groups": []}):
        clients = [{"case_id": c, "computer": str(v.get("computer") or UNKNOWN_COMPUTER),
                    "saved_at": str(v.get("saved_at") or "")}
                   for c, v in g["clients"].items()
                   if isinstance(v, dict) and (folder / f"{c}.case").exists()]
        if len(clients) >= 2:
            out.append({"id": g["id"], "clients": clients})
    return out
