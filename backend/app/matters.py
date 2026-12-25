"""Matters (תיקים): a named group of clients (לקוחות), e.g. sibling workers of one employer.

A client is a .case file as before. Which clients belong to which matter is kept in one
file next to them, matters.json, so the client files are never rewritten and their
results stay valid. A client belongs to at most one matter. A client that belongs to
none is shown in the list on its own, as before (user's choice, 11.12.2026).

matters.json: {"format": 1, "matters": [{"id", "name", "client_ids": [...], "created_at"}]}
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime
from typing import Any

from . import cases
from .new_client import right_toggles

MATTERS_FILENAME = "matters.json"
_FORMAT = 1
_lock = threading.Lock()

# Fields a new client in a matter takes from the matter's latest client: the defendants and
# where/how they worked. Everything about the worker himself starts empty.
SHARED_FIELDS = ("defendant_details", "additional_defendants", "industry", "district", "rest_day")


def _path():
    return cases.CASES_DIR / MATTERS_FILENAME


def _read() -> list[dict[str, Any]]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for m in data.get("matters") or [] if isinstance(data, dict) else []:
        if isinstance(m, dict) and isinstance(m.get("id"), str):
            out.append({
                "id": m["id"],
                "name": str(m.get("name") or "").strip(),
                "client_ids": [c for c in m.get("client_ids") or [] if isinstance(c, str)],
                "created_at": str(m.get("created_at") or ""),
            })
    return out


def _write(matters: list[dict[str, Any]]) -> None:
    cases.ensure_cases_dir()
    tmp = _path().with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"format": _FORMAT, "matters": matters}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, _path())


def _existing_ids() -> set[str]:
    return {c.case_id for c in cases.list_cases()}


def list_matters() -> list[dict[str, Any]]:
    """Every matter, newest first, with only the clients whose files still exist."""
    with _lock:
        matters = _read()
    have = _existing_ids()
    for m in matters:
        m["client_ids"] = [c for c in m["client_ids"] if c in have]
    return sorted(matters, key=lambda m: m["created_at"], reverse=True)


def _find(matters: list[dict[str, Any]], matter_id: str) -> dict[str, Any]:
    for m in matters:
        if m["id"] == matter_id:
            return m
    raise KeyError(matter_id)


def create_matter(name: str, client_ids: list[str] | None = None) -> dict[str, Any]:
    with _lock:
        matters = _read()
        ids = [c for c in client_ids or [] if isinstance(c, str)]
        for m in matters:  # a client is in one matter only
            m["client_ids"] = [c for c in m["client_ids"] if c not in ids]
        m = {"id": uuid.uuid4().hex, "name": (name or "").strip(), "client_ids": ids,
             "created_at": datetime.now().isoformat()}
        matters.append(m)
        _write(matters)
        return m


def rename_matter(matter_id: str, name: str) -> None:
    with _lock:
        matters = _read()
        _find(matters, matter_id)["name"] = (name or "").strip()
        _write(matters)


def delete_matter(matter_id: str) -> None:
    """Ungroup: the matter goes, its clients stay (on their own)."""
    with _lock:
        matters = _read()
        _find(matters, matter_id)
        _write([m for m in matters if m["id"] != matter_id])


def add_client(matter_id: str, case_id: str) -> None:
    """Put a client in a matter (taking it out of any other)."""
    with _lock:
        matters = _read()
        target = _find(matters, matter_id)
        for m in matters:
            m["client_ids"] = [c for c in m["client_ids"] if c != case_id]
        target["client_ids"].append(case_id)
        _write(matters)


def remove_client(case_id: str) -> None:
    """Take a client out of its matter (if any). Also used when a client is deleted."""
    with _lock:
        matters = _read()
        changed = False
        for m in matters:
            if case_id in m["client_ids"]:
                m["client_ids"] = [c for c in m["client_ids"] if c != case_id]
                changed = True
        if changed:
            _write(matters)


def new_client_input(matter_id: str) -> dict[str, Any]:
    """Starting data for a new client in a matter: the shared fields of its latest client."""
    matters = list_matters()
    m = _find(matters, matter_id)
    latest = None
    for c in cases.list_cases():  # newest first
        if c.case_id in m["client_ids"]:
            latest = c.case_id
            break
    if latest is None:
        return {}
    loaded = cases.load_case(latest)
    src = loaded.input if loaded.success and isinstance(loaded.input, dict) else {}
    out = {k: src[k] for k in SHARED_FIELDS if k in src}
    # the size of the workplace decides the metal order's rates, as wood's own industry does
    if size := ((src.get("right_specific_inputs") or {}).get("industry") or {}).get("employer_size"):
        out["right_specific_inputs"] = {"industry": {"employer_size": size}}
    if out.get("industry"):
        out["right_toggles"] = right_toggles(out["industry"])
    gender = (src.get("claim_document") or {}).get("defendant_gender")
    if gender:
        out["claim_document"] = {"defendant_gender": gender}
    return out
