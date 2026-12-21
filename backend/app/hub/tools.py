"""Tool registry (מדף הכלים): the office's other programs the wizard can open.

tools.json in the hub folder:
{"format": 1, "tools": [{"id", "name", "command", "args": [...], "kind"}]}

kind "program": command is a program or script on this computer (.exe / .bat / .cmd / .py /
.lnk). kind "address": command is a local address (http://127.0.0.1:... or localhost).

When the wizard opens a tool it tells it where the hub is and, if one is chosen, which
client the user is working on, through environment variables (programs) or query
parameters (addresses):
  CLAIMS_WIZARD_URL     the running wizard's address (its /hub API)
  CLAIMS_WIZARD_HUB     the hub folder
  CLAIMS_WIZARD_CLIENT  the chosen client's id (absent when none)
  CLAIMS_WIZARD_KEY     the tool's own access key (an address gets it as #key=...)

Each tool has "permissions": what it may read through /hub ("clients", "library"); see access.py.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

from . import access
from .jsonfile import read_json, write_json
from .paths import TOOLS_FILE, hub_dir, hub_file

FORMAT = 1
MAX_TOOLS = 30
KINDS = ("program", "address")
PROGRAM_SUFFIXES = (".exe", ".bat", ".cmd", ".py", ".lnk")
LOCAL_HOSTS = ("127.0.0.1", "localhost")
_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")

_lock = threading.Lock()


class ToolError(Exception):
    """A tool that cannot be saved or opened; the message is shown to the user (Hebrew)."""


def _clean_tool(raw: Any) -> dict | None:
    if not isinstance(raw, dict):
        return None
    tool_id = raw.get("id")
    name = raw.get("name")
    command = raw.get("command")
    kind = raw.get("kind", "program")
    if not (isinstance(tool_id, str) and _ID.match(tool_id)):
        return None
    if not (isinstance(name, str) and name.strip() and isinstance(command, str) and command.strip()):
        return None
    if kind not in KINDS:
        return None
    args = raw.get("args") or []
    if not (isinstance(args, list) and all(isinstance(a, str) for a in args)):
        return None
    return {"id": tool_id, "name": name.strip()[:60], "command": command.strip(),
            "args": args[:20], "kind": kind, "permissions": access.clean_permissions(raw.get("permissions"))}


def list_tools() -> list[dict]:
    data = read_json(hub_file(TOOLS_FILE))
    raw = data.get("tools") if isinstance(data, dict) else None
    tools, seen = [], set()
    for item in raw if isinstance(raw, list) else []:
        tool = _clean_tool(item)
        if tool and tool["id"] not in seen:
            seen.add(tool["id"])
            tools.append(tool)
    return tools[:MAX_TOOLS]


def validate_tool(tool: dict) -> dict:
    """Check one tool as the user entered it; raises ToolError with a Hebrew reason."""
    clean = _clean_tool(tool)
    if clean is None:
        raise ToolError("פרטי הכלי חסרים או שגויים.")
    if clean["kind"] == "address":
        parts = urlsplit(clean["command"])
        if parts.scheme not in ("http", "https") or parts.hostname not in LOCAL_HOSTS:
            raise ToolError("כתובת של כלי חייבת להיות במחשב הזה (127.0.0.1 או localhost).")
    elif Path(clean["command"]).suffix.lower() not in PROGRAM_SUFFIXES:
        raise ToolError("יש לבחור קובץ תוכנה (exe, bat, cmd, py או קיצור דרך).")
    return clean


def save_tools(tools: list) -> list[dict]:
    if not isinstance(tools, list) or len(tools) > MAX_TOOLS:
        raise ToolError("רשימת הכלים שגויה.")
    clean = [validate_tool(t) for t in tools]
    ids = [t["id"] for t in clean]
    if len(set(ids)) != len(ids):
        raise ToolError("לשני כלים אותו מזהה.")
    with _lock:
        write_json(hub_file(TOOLS_FILE), {"format": FORMAT, "tools": clean})
    access.sync_keys(ids)
    return clean


def launch_env(wizard_url: str, client_id: str | None, key: str | None = None) -> dict[str, str]:
    env = {"CLAIMS_WIZARD_URL": wizard_url, "CLAIMS_WIZARD_HUB": str(hub_dir())}
    if key:
        env[access.KEY_ENV] = key
    if client_id:
        env["CLAIMS_WIZARD_CLIENT"] = client_id
    return env


def launch_tool(tool_id: str, wizard_url: str, client_id: str | None = None) -> None:
    """Open a registered tool. Only tools in tools.json can be opened, never a path from the request."""
    tool = next((t for t in list_tools() if t["id"] == tool_id), None)
    if tool is None:
        raise ToolError("הכלי לא נמצא ברשימת הכלים.")
    tool = validate_tool(tool)
    key = access.tool_key(tool_id)
    extra = launch_env(wizard_url, client_id, key)

    if tool["kind"] == "address":
        params = {"wizard": wizard_url}
        if client_id:
            params["client"] = client_id
        sep = "&" if urlsplit(tool["command"]).query else "?"
        # The key goes after "#": the browser never sends it anywhere, only the tool's page reads it
        webbrowser.open(tool["command"] + sep + urlencode(params) + "#" + urlencode({"key": key}))
        return

    path = Path(tool["command"])
    if not path.is_file():
        raise ToolError(f"הקובץ של הכלי \"{tool['name']}\" לא נמצא: {path}")
    env = {**os.environ, **extra}
    suffix = path.suffix.lower()
    if suffix == ".lnk":
        # A shortcut cannot take environment variables: the tool reads hub.json and the
        # shared settings, but gets no key, so no client data (register the program itself)
        os.startfile(str(path))  # type: ignore[attr-defined]
        return
    if suffix == ".py":
        cmd = ["pyw" if sys.platform == "win32" else sys.executable, str(path), *tool["args"]]
    elif suffix in (".bat", ".cmd"):
        cmd = ["cmd.exe", "/c", str(path), *tool["args"]]
    else:
        cmd = [str(path), *tool["args"]]
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    try:
        subprocess.Popen(cmd, cwd=str(path.parent), env=env, creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise ToolError(f"לא הצלחתי לפתוח את \"{tool['name']}\".") from exc
