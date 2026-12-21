"""Questionnaires waiting in the office Drive folder (שאלונים חדשים).

The questionnaire page saves each client's answers as "<name> - שאלון קליטה.txt" in that
client's sub-folder of the office intake folder in Google Drive (questionnaire/drive/Code.gs).
Google Drive for desktop keeps a copy of the folder on this computer; the wizard only reads
that local copy. Nothing is sent anywhere.

A questionnaire is "new" until a client matches it: a client saved in the wizard, or a client
in היכל המשפט (every client whose claim the office prepared has one there). Same ID number;
or, when either side has no ID number, the same worker name (in היכל המשפט: the same words in
any order). See docs/skills/intake-questionnaire.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from . import cases
from .hub import lawpalace
from .hub.jsonfile import read_json, write_json
from .hub.paths import hub_file
from .questionnaire_import import read_questionnaire

SETTINGS_FILE = "questionnaire_inbox.json"
FILE_SUFFIX = "שאלון קליטה.txt"
MAX_DEPTH = 2            # intake folder / client folder / file
MAX_FILE_BYTES = 200_000
MAX_ITEMS = 500


class InboxError(Exception):
    """Shown to the user (Hebrew)."""


def get_path() -> str:
    data = read_json(hub_file(SETTINGS_FILE))
    path = data.get("path") if isinstance(data, dict) else None
    return path.strip() if isinstance(path, str) else ""


def set_path(path: Any) -> str:
    if not isinstance(path, str) or len(path) > 400:
        raise InboxError("נתיב התיקייה שגוי.")
    write_json(hub_file(SETTINGS_FILE), {"format": 1, "path": path.strip()})
    return path.strip()


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", value) if isinstance(value, str) else ""


def _name_key(value: Any) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _questionnaire_files(root: Path) -> list[Path]:
    found: list[Path] = []
    base_depth = len(root.parts)
    for folder, dirs, files in os.walk(root):
        depth = len(Path(folder).parts) - base_depth
        if depth >= MAX_DEPTH:
            dirs[:] = []
        for name in files:
            if name.endswith(FILE_SUFFIX):
                found.append(Path(folder) / name)
        if len(found) >= MAX_ITEMS:
            break
    return found[:MAX_ITEMS]


def _saved_clients() -> list[tuple[str, str]]:
    """(ID number, worker name) of every client saved in the wizard."""
    clients = []
    for case_id, summary in cases.case_summaries():
        name = _name_key(summary.get("worker_name"))
        try:
            data = json.loads(cases._case_path(case_id).read_text(encoding="utf-8"))
            personal = (data.get("input") or {}).get("personal_details") or {}
        except (OSError, ValueError, AttributeError):
            personal = {}
        clients.append((_digits(personal.get("id_number")), name))
    return clients


def is_known(id_number: str, name: str, clients: list[tuple[str, str]]) -> bool:
    """Same ID number; or, when either side has none, the same name."""
    for client_id, client_name in clients:
        if id_number and client_id:
            if id_number == client_id:
                return True
        elif name and name == client_name:
            return True
    return False


def _lawpalace_clients() -> list[tuple[frozenset[str], frozenset[str]]]:
    try:
        return lawpalace.clients()
    except Exception:  # never let היכל המשפט block the list
        return []


def in_lawpalace(id_number: str, name: str,
                 clients: list[tuple[frozenset[str], frozenset[str]]]) -> bool:
    """Same ID number (leading zeros ignored); or, when either side has none, every word of
    the questionnaire name (at least two words) appears in the client's names."""
    own_id = id_number.lstrip("0")
    words = lawpalace.name_tokens(name)
    for ids, client_words in clients:
        if own_id and ids:
            if own_id in ids:
                return True
        elif len(words) >= 2 and words <= client_words:
            return True
    return False


def _read(path: Path) -> dict[str, Any] | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return read_questionnaire(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None


def scan(path: str | None = None) -> dict[str, Any]:
    """The questionnaires in the folder, newest first, each marked new or already a client."""
    folder = path if path is not None else get_path()
    if not folder:
        return {"path": "", "exists": False, "items": []}
    root = Path(folder)
    if not root.is_dir():
        return {"path": folder, "exists": False, "items": []}

    clients = _saved_clients()
    lp_clients = _lawpalace_clients()
    items = []
    for file in _questionnaire_files(root):
        data = _read(file)
        if data is None:
            continue
        answers = data.get("a") or {}
        name = _name_key(answers.get("full_name"))
        id_number = _digits(answers.get("id_number"))
        items.append({
            "file": str(file.relative_to(root)),
            "name": name or file.stem,
            "id_number": id_number,
            "filled_at": data.get("at") if isinstance(data.get("at"), str) else None,
            "modified": file.stat().st_mtime,
            "staff": bool(data.get("staff")),
            "handover": bool(data.get("handover")),
            "missing": len(data.get("missing") or []),
            "in_wizard": is_known(id_number, name, clients),
            "in_lawpalace": in_lawpalace(id_number, name, lp_clients),
        })
    items.sort(key=lambda x: x["modified"], reverse=True)
    return {"path": folder, "exists": True, "items": items}


def read_file(relative: str) -> str:
    """Text of one questionnaire file in the folder (refuses anything outside it)."""
    folder = get_path()
    if not folder or not isinstance(relative, str):
        raise InboxError("לא הוגדרה תיקיית שאלונים.")
    root = Path(folder).resolve()
    target = (root / relative).resolve()
    if root not in target.parents or not target.name.endswith(FILE_SUFFIX):
        raise InboxError("הקובץ אינו שאלון בתיקיית השאלונים.")
    try:
        if target.stat().st_size > MAX_FILE_BYTES:
            raise InboxError("הקובץ גדול מדי.")
        return target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise InboxError("לא ניתן לקרוא את הקובץ.")
