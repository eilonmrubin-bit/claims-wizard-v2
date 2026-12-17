"""Protection layer of the hub: who may call /hub, what each tool may read, and the access log.

Callers:
- The wizard's own screens: a page served by this server. Browsers mark its requests
  "Sec-Fetch-Site: same-origin", which no other website can produce (the server-wide guard in
  main.is_local_request already refuses other sites by Host and Origin).
- A registered tool: sends its own secret key in the X-Claims-Wizard-Key header. The wizard
  creates one key per tool (keys.json in the hub folder, never shown on screen or returned by
  the API) and hands it to the tool when it opens it (CLAIMS_WIZARD_KEY, or #key= for an
  address). Each tool may read only what its permissions allow.
- Anything else gets 401.

This guards against websites and unregistered programs reaching client data through the
wizard. It is not a guard against malware running under the same Windows user: that one can
read any file of the user. Against that: Windows sign-in, BitLocker, antivirus.

The access log (access-log.jsonl) records each tool request: time, Windows user, tool, action,
client id, number of results, allowed or refused. Never a search text or document content.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from collections import deque
from datetime import datetime
from typing import Any

from .jsonfile import read_json, write_json
from .paths import ensure_hub_dir, hub_file

KEYS_FILE = "keys.json"
LOG_FILE = "access-log.jsonl"
KEY_HEADER = "x-claims-wizard-key"
KEY_ENV = "CLAIMS_WIZARD_KEY"

# What a tool can be allowed to read. Shared office settings are open to every registered tool.
PERMISSIONS = ("clients", "library")
DEFAULT_PERMISSIONS = ["clients"]

LOG_KEEP = 5000        # entries kept in the log
LOG_TRIM_AT = 6000     # trim when the file grows past this

WIZARD = "wizard"

_lock = threading.Lock()


class AccessDenied(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


# ---- keys --------------------------------------------------------------------


def _read_keys() -> dict[str, str]:
    data = read_json(hub_file(KEYS_FILE))
    raw = data.get("tools") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str) and len(v) >= 32}


def sync_keys(tool_ids: list[str]) -> None:
    """Every registered tool has a key; a removed tool's key is dropped (it can no longer call)."""
    with _lock:
        keys = _read_keys()
        new = {tid: keys.get(tid) or secrets.token_urlsafe(32) for tid in tool_ids}
        if new != keys:
            ensure_hub_dir()
            write_json(hub_file(KEYS_FILE), {"format": 1, "tools": new})


def tool_key(tool_id: str) -> str:
    keys = _read_keys()
    if tool_id not in keys:
        sync_keys([*keys, tool_id])
        keys = _read_keys()
    return keys[tool_id]


def tool_for_key(key: str) -> str | None:
    for tid, k in _read_keys().items():
        if secrets.compare_digest(k, key):
            return tid
    return None


def clean_permissions(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return list(DEFAULT_PERMISSIONS)
    return [p for p in PERMISSIONS if p in raw]


# ---- callers -----------------------------------------------------------------


def identify(headers, tools: list[dict]) -> tuple[str, list[str]]:
    """(caller, permissions). The wizard's own screens get every permission."""
    key = headers.get(KEY_HEADER)
    if key:
        tool_id = tool_for_key(key)
        tool = next((t for t in tools if t["id"] == tool_id), None) if tool_id else None
        if tool is None:
            log(caller="unknown", action="key", allowed=False)
            raise AccessDenied(401, "מפתח הגישה אינו מוכר.")
        return tool_id, list(tool.get("permissions") or [])
    if headers.get("sec-fetch-site") == "same-origin":
        return WIZARD, list(PERMISSIONS)
    log(caller="unknown", action="no-key", allowed=False)
    raise AccessDenied(401, "נדרש מפתח גישה. כלים נפתחים מתוך אשף התביעות.")


# ---- access log --------------------------------------------------------------


def _user() -> str:
    return os.environ.get("USERNAME") or os.environ.get("USER") or ""


def log(caller: str, action: str, allowed: bool = True, client_id: str | None = None,
        results: int | None = None) -> None:
    entry = {"time": datetime.now().isoformat(timespec="seconds"), "user": _user(), "tool": caller,
             "action": action, "allowed": allowed}
    if client_id:
        entry["client_id"] = client_id
    if results is not None:
        entry["results"] = results
    path = hub_file(LOG_FILE)
    try:
        with _lock:
            ensure_hub_dir()
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            _trim(path)
    except OSError:
        pass  # the log never blocks work


def _trim(path) -> None:
    if path.stat().st_size < LOG_TRIM_AT * 80:
        return
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()
    if len(lines) > LOG_TRIM_AT:
        tmp = path.with_suffix(".tmp")
        tmp.write_text("".join(lines[-LOG_KEEP:]), encoding="utf-8")
        os.replace(tmp, path)


def read_log(limit: int = 200) -> list[dict]:
    path = hub_file(LOG_FILE)
    if not path.exists():
        return []
    with _lock, open(path, encoding="utf-8") as f:
        last = deque(f, maxlen=limit)
    out = []
    for line in reversed(last):
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out
