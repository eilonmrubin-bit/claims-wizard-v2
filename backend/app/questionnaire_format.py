"""The file format of the intake questionnaire: the only thing the wizard and the questionnaire share.

The questionnaire is a separate project (user, 21.12.2026). It saves "<name> - שאלון קליטה.txt" in
the client's Drive folder, with a line "#שאלון:<base64url JSON>". The wizard accepts exactly the
format described in docs/skills/intake-questionnaire/SKILL.md, whose question list is
data/questionnaire_format.json (id, type, options, Hebrew wording):

- a file that is not in the format is refused, with the reason;
- a single answer that is not in the format (an unknown question, a value of the wrong type) is not
  entered in the form, and is reported so it can be completed by hand. Nothing is guessed.
"""

from __future__ import annotations

import base64
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

MARKER = "#שאלון:"
VERSION = 1
FORMAT_FILE = Path(__file__).resolve().parent.parent / "data" / "questionnaire_format.json"


class FormatError(Exception):
    """The file is not a questionnaire in the agreed format (Hebrew, shown to the user)."""


@lru_cache(maxsize=1)
def questions() -> dict:
    return json.loads(FORMAT_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def by_id() -> dict[str, dict]:
    return {q["id"]: q for s in questions()["sections"] for q in s["questions"]}


def _decode(token: str) -> Any:
    token = re.sub(r"\s+", "", token)
    try:
        return json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode("utf-8"))
    except ValueError:  # bad base64, bad UTF-8 and bad JSON are all ValueErrors
        raise FormatError("שורת הנתונים בקובץ פגומה או נחתכה. צריך לשמור את השאלון מחדש.")


def read_questionnaire(content: str) -> dict[str, Any]:
    """The payload {q, lang, staff, at, a, missing?, handover?, sleep?} of a questionnaire file."""
    if MARKER in content:
        data = _decode(content.rsplit(MARKER, 1)[1].strip().split("\n")[0])
    else:
        try:
            data = json.loads(content)
        except ValueError:
            raise FormatError("אין בקובץ את שורת הנתונים של השאלון.")
    if not isinstance(data, dict) or not isinstance(data.get("a"), dict):
        raise FormatError("אין בקובץ תשובות בתבנית של האשף.")
    if data.get("q") != VERSION:
        raise FormatError("השאלון נשמר בגרסת תבנית שהאשף לא מכיר.")
    return data


_OPTIONAL = {"break_minutes": "number", "friday_start": "time", "friday_end": "time", "friday_break_minutes": "number"}
# Tables of whole months: type → ({required column: type}, {optional column: type})
TABLES: dict[str, tuple[dict[str, str], dict[str, str]]] = {
    "hours_periods": ({"from": "month", "to": "month", "days": "days", "start": "time", "end": "time"}, _OPTIONAL),
    "salary_periods": ({"from": "month", "to": "month", "type": "salary_type", "amount": "number"}, {}),
    "month_ranges": ({"from": "month", "to": "month"}, {}),
}


def _valid_table(kind: str, rows: Any) -> bool:
    """Every row is whole, and the rows are in order without an overlap."""
    required, optional = TABLES[kind]
    if not isinstance(rows, list):
        return False
    last = ""
    for row in rows:
        if not isinstance(row, dict) or set(row) - set(required) - set(optional):
            return False
        cells = {k: v for k, v in row.items() if v is not None}
        if set(required) - set(cells) or not all(_valid({"type": {**required, **optional}[k]}, v) for k, v in cells.items()):
            return False
        if row["from"] > row["to"] or row["from"] <= last or row.get("days") == [] or row.get("amount", 1) <= 0:
            return False
        if ("friday_start" in cells) != ("friday_end" in cells):
            return False
        last = row["to"]
    return True


def _valid(q: dict, v: Any) -> bool:
    t = q["type"]
    if t == "text":
        return isinstance(v, str)
    if t == "yesno":
        return isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "choice":
        return v in [o["v"] for o in q["options"]]
    if t == "month":
        return isinstance(v, str) and bool(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", v))
    if t == "time":
        return isinstance(v, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v))
    if t == "salary_type":
        return v in ("hourly", "daily", "monthly")
    if t in TABLES:
        return _valid_table(t, v)
    if t == "days":
        return isinstance(v, list) and all(type(d) is int and 0 <= d <= 6 for d in v)
    return False


def check_answers(answers: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """(the answers that are in the format, a Hebrew line for each one that is not)."""
    good: dict[str, Any] = {}
    problems: list[str] = []
    for qid, v in answers.items():
        if v is None or v == "" or v == []:
            continue                    # not answered
        q = by_id().get(qid)
        if q is None:
            problems.append(f"שאלה שהאשף לא מכיר ({qid}): {str(v)[:200]}")
        elif not _valid(q, v) and q["type"] in TABLES:
            problems.append(f"{q['he']}: הטבלה לא תקינה (פרט חסר, חפיפה או סדר שגוי)")
        elif not _valid(q, v):
            problems.append(f"{q['he']}: {str(v)[:200]}")
        else:
            good[qid] = v
    return good, problems
