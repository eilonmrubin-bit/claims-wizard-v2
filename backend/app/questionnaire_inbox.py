"""Questionnaires waiting in the office Drive folder ("לקוח חדש").

The questionnaire (a separate project) saves each client's answers as "<name> - שאלון קליטה.txt"
in that client's sub-folder of the office intake folder in Google Drive; a group of workers has one
more folder level. Google Drive for desktop keeps a copy of the folder on this computer; the wizard
only reads that local copy: it writes nothing there and sends nothing anywhere.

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
from .questionnaire_format import FormatError, by_id, check_answers, read_questionnaire
from .questionnaire_waiting import state

SETTINGS_FILE = "questionnaire_inbox.json"
FILE_SUFFIX = "שאלון קליטה.txt"
MAX_DEPTH = 2            # intake folder / client folder / file, or intake folder / group / client / file
MAX_FILE_BYTES = 200_000
MAX_ITEMS = 500


class InboxError(Exception):
    """Shown to the user (Hebrew)."""


def get_path() -> str:
    data = read_json(hub_file(SETTINGS_FILE))
    path = data.get("path") if isinstance(data, dict) else None
    return path.strip() if isinstance(path, str) else ""


FOLDER_NAME = "תיקים חדשים להכנה"
# where Google Drive for desktop shows the office Drive on Windows (a drive letter, usually G:),
# and the older "Google Drive" folder in the user's home
_DRIVE_TOPS = ("האחסון שלי", "My Drive", "תיקיות אחסון שיתופי", "Shared drives", "")
_SEARCH_DEPTH = 3
_detect_tried = False


def _drive_roots() -> list[Path]:
    roots: list[Path] = []
    if os.name == "nt":
        for letter in "GHIJKLMNOPQRSTUVWXYZDEF":
            base = Path(f"{letter}:\\")
            for top in _DRIVE_TOPS:
                candidate = base / top if top else base
                if top and candidate.is_dir():
                    roots.append(candidate)
    home = Path.home()
    for name in ("Google Drive", "My Drive", "GoogleDrive"):
        if (home / name).is_dir():
            roots.append(home / name)
    return roots


def _find_named(root: Path, name: str, depth: int) -> Path | None:
    if (root / name).is_dir():
        return root / name
    if depth <= 0:
        return None
    try:
        children = sorted(c for c in root.iterdir() if c.is_dir() and not c.name.startswith("."))
    except OSError:
        return None
    for child in children[:200]:
        found = _find_named(child, name, depth - 1)
        if found:
            return found
    return None


def detect(roots: list[Path] | None = None) -> str:
    """The intake folder in the synced Drive, found by its name; "" when not found.
    User 21.12.2026: no trip to Settings; the wizard finds the folder by itself."""
    for root in roots if roots is not None else _drive_roots():
        found = _find_named(root, FOLDER_NAME, _SEARCH_DEPTH)
        if found:
            return str(found)
    return ""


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


def _saved() -> list[tuple[str, str, str, dict]]:
    """(case id, ID number, worker name, input) of every client saved in the wizard."""
    clients = []
    for case_id, summary in cases.case_summaries():
        name = _name_key(summary.get("worker_name"))
        try:
            data = json.loads(cases._case_path(case_id).read_text(encoding="utf-8"))
            input_data = data.get("input") or {}
            personal = input_data.get("personal_details") or {}
        except (OSError, ValueError, AttributeError):
            input_data, personal = {}, {}
        clients.append((case_id, _digits(personal.get("id_number")), name, input_data))
    return clients


def _match(id_number: str, name: str, saved: list[tuple[str, str, str, dict]]) -> tuple[str, dict] | None:
    """The saved client of a questionnaire (same rule as is_known)."""
    for case_id, client_id, client_name, input_data in saved:
        if is_known(id_number, name, [(client_id, client_name)]):
            return case_id, input_data
    return None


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


def scan(path: str | None = None) -> dict[str, Any]:
    """The questionnaires in the folder, newest first, each marked new or already a client."""
    folder = path if path is not None else get_path()
    global _detect_tried
    if not folder and path is None and not _detect_tried:
        _detect_tried = True             # once per run: a Drive search can be slow
        folder = detect()
        if folder:
            set_path(folder)
    if not folder:
        return {"path": "", "exists": False, "items": [], "invalid": []}
    root = Path(folder)
    if not root.is_dir():
        return {"path": folder, "exists": False, "items": [], "invalid": []}

    saved = _saved()
    clients = [(i, n) for _, i, n, _ in saved]
    lp_clients = _lawpalace_clients()
    items: list[dict] = []
    invalid: list[dict] = []
    for file in _questionnaire_files(root):
        relative = str(file.relative_to(root))
        try:
            data = _parse(file)
        except InboxError as exc:
            invalid.append({"file": relative, "reason": str(exc)})
            continue
        answers = data.get("a") or {}
        name = _name_key(answers.get("full_name"))
        id_number = _digits(answers.get("id_number"))
        items.append({
            "file": relative,
            "name": name or file.stem,
            "id_number": id_number,
            "filled_at": data.get("at") if isinstance(data.get("at"), str) else None,
            "modified": file.stat().st_mtime,
            "staff": bool(data.get("staff")),
            "handover": bool(data.get("handover")),
            "missing": len(data.get("missing") or []),
            "brief": brief(answers),
            "in_wizard": is_known(id_number, name, clients),
            **_sync_state(data, id_number, name, saved),
            "in_lawpalace": in_lawpalace(id_number, name, lp_clients),
            "bad_answers": check_answers(answers)[1],
            **state(data, file.stat().st_mtime),
        })
    items.sort(key=lambda x: x["modified"], reverse=True)
    return {"path": folder, "exists": True, "items": items, "invalid": invalid}


def brief(answers: dict[str, Any]) -> str:
    """One line to tell clients apart in a list: industry and years of work."""
    def year(key: str) -> str:
        v = answers.get(key)
        return v[:4] if isinstance(v, str) and len(v) >= 4 else ""
    parts = []
    industry = answers.get("industry")
    parts += [o["he"] for o in by_id()["industry"]["options"] if o["v"] == industry]
    start = year("start_month")
    if start:
        end = "היום" if answers.get("still_working") is True else year("end_month")
        parts.append(f"{start} עד {end}" if end else f"מ-{start}")
    return ", ".join(parts)


def _sync_state(data: dict, id_number: str, name: str, saved: list) -> dict[str, Any]:
    """The client already made from this questionnaire, and whether the file has news for it."""
    from .questionnaire_sync import has_update
    found = _match(id_number, name, saved)
    return {"update": bool(found) and has_update(found[1], data)}


def _parse(file: Path) -> dict[str, Any]:
    try:
        if file.stat().st_size > MAX_FILE_BYTES:
            raise InboxError("הקובץ גדול מדי.")
        return read_questionnaire(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        raise InboxError("לא ניתן לקרוא את הקובץ.")
    except FormatError as exc:
        raise InboxError(str(exc))


def _target(relative: str) -> Path:
    """One questionnaire file in the folder (refuses anything outside it)."""
    folder = get_path()
    if not folder or not isinstance(relative, str):
        raise InboxError("לא הוגדרה תיקיית שאלונים.")
    root = Path(folder).resolve()
    target = (root / relative).resolve()
    if root not in target.parents or not target.name.endswith(FILE_SUFFIX):
        raise InboxError("הקובץ אינו שאלון בתיקיית השאלונים.")
    return target


def read_data(relative: str) -> dict[str, Any]:
    """The payload of one questionnaire file in the folder."""
    return _parse(_target(relative))


def read_file(relative: str) -> str:
    """The text of one questionnaire file in the folder, checked to be in the format."""
    target = _target(relative)
    _parse(target)
    return target.read_text(encoding="utf-8")
