"""Read an attendance report (Excel / CSV) into a raw day table.

docs/skills/document-import/SKILL.md §דוח נוכחות. Reading only: no classification, no guessing.
A row that cannot be read is reported in `issues`, never filled in.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation

HEADER_SCAN_ROWS = 30

# Header words per column role (compared after normalising: lower case, no quotes/punctuation)
_DATE_WORDS = ("תאריך", "date")
_IN_WORDS = ("כניסה", "שעתכניסה", "התחלה", "in", "start")
_OUT_WORDS = ("יציאה", "שעתיציאה", "סיום", "out", "end")
_BREAK_WORDS = ("הפסקה", "break")
_TOTAL_WORDS = ("סהכ", "סהכשעות", "שעות", "total", "hours", "שעותעבודה")


@dataclass
class TimeRange:
    start_time: time
    end_time: time


@dataclass
class AttendanceDay:
    date: date
    shifts: list[TimeRange] = field(default_factory=list)
    break_minutes: int = 0
    hours_only: Decimal | None = None
    source_rows: list[int] = field(default_factory=list)


@dataclass
class ReadIssue:
    row: int
    message: str


@dataclass
class AttendanceReport:
    file_name: str
    sheet: str = ""
    header_row: int = 0
    columns: dict[str, str] = field(default_factory=dict)
    days: list[AttendanceDay] = field(default_factory=list)
    issues: list[ReadIssue] = field(default_factory=list)
    error: str | None = None   # the whole file could not be read (Hebrew, for the UI)


# ─── cell parsing ───

def _norm(text: object) -> str:
    s = str(text or "").strip().lower()
    return re.sub(r"[\s\"'״׳.:\-_()]", "", s)


def _strip_digits(s: str) -> str:
    return re.sub(r"\d+$", "", s)


_DATE_RE = re.compile(r"^\s*(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})\s*$")
_ISO_RE = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})")
_TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$")


def parse_date_cell(v: object) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if not isinstance(v, str):
        return None
    m = _ISO_RE.match(v)
    if m:
        y, mo, d = (int(x) for x in m.groups())
    else:
        m = _DATE_RE.match(v)
        if not m:
            return None
        d, mo, y = (int(x) for x in m.groups())
        if y < 100:
            y += 2000
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def parse_time_cell(v: object) -> time | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.time().replace(microsecond=0)
    if isinstance(v, time):
        return v.replace(microsecond=0)
    if isinstance(v, timedelta):
        minutes = int(round(v.total_seconds() / 60)) % (24 * 60)
        return time(minutes // 60, minutes % 60)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 0 <= v < 1:   # Excel time stored as a fraction of a day
            minutes = int(round(v * 24 * 60)) % (24 * 60)
            return time(minutes // 60, minutes % 60)
        return None
    if isinstance(v, str):
        m = _TIME_RE.match(v)
        if m:
            h, mi = int(m.group(1)), int(m.group(2))
            if h == 24 and mi == 0:
                return time(0, 0)
            if h < 24 and mi < 60:
                return time(h, mi)
    return None


def parse_hours_cell(v: object) -> Decimal | None:
    """A duration in hours: a number (8.5), H:MM text, or an Excel time / fraction."""
    if v is None or v == "":
        return None
    if isinstance(v, timedelta):
        return Decimal(int(round(v.total_seconds() / 60))) / 60
    if isinstance(v, time):
        return Decimal(v.hour) + Decimal(v.minute) / 60
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        d = Decimal(str(v))
        return d if d >= 0 else None
    if isinstance(v, str):
        m = _TIME_RE.match(v)
        if m:
            return Decimal(int(m.group(1))) + Decimal(int(m.group(2))) / 60
        try:
            d = Decimal(v.strip().replace(",", "."))
            return d if d >= 0 else None
        except InvalidOperation:
            return None
    return None


def parse_break_cell(v: object) -> int | None:
    """Break length in minutes: a whole number of minutes, or H:MM / an Excel time."""
    if v is None or v == "":
        return 0
    if isinstance(v, (time, timedelta)) or (isinstance(v, str) and ":" in v):
        h = parse_hours_cell(v)
        return int(h * 60) if h is not None else None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 0 < v < 1:   # fraction of a day
            return int(round(v * 24 * 60))
        return int(v) if v >= 0 else None
    if isinstance(v, str):
        try:
            return int(Decimal(v.strip()))
        except InvalidOperation:
            return None
    return None


# ─── header detection ───

def _role(header: object) -> str | None:
    n = _norm(header)
    if not n:
        return None
    base = _strip_digits(n)
    if base in _DATE_WORDS or n in _DATE_WORDS:
        return "date"
    if base in _IN_WORDS:
        return "in"
    if base in _OUT_WORDS:
        return "out"
    if base in _BREAK_WORDS:
        return "break"
    if base in _TOTAL_WORDS:
        return "total"
    return None


def _find_header(rows: list[list[object]]) -> tuple[int, dict[str, int | list[int]], dict[str, str]] | None:
    for r, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        cols: dict[str, int | list[int]] = {"in": [], "out": []}
        names: dict[str, str] = {}
        for c, cell in enumerate(row):
            role = _role(cell)
            if role in ("in", "out"):
                cols[role].append(c)  # type: ignore[union-attr]
                names.setdefault(role, str(cell).strip())
            elif role and role not in cols:
                cols[role] = c
                names[role] = str(cell).strip()
        has_pairs = bool(cols["in"]) and len(cols["in"]) == len(cols["out"])  # type: ignore[arg-type]
        if "date" in cols and (has_pairs or "total" in cols):
            if not has_pairs:
                cols["in"], cols["out"] = [], []
            return r, cols, names
    return None


# ─── file reading ───

def _sheets(content: bytes, file_name: str) -> list[tuple[str, list[list[object]]]]:
    name = file_name.lower()
    if name.endswith(".csv"):
        text = None
        for enc in ("utf-8-sig", "cp1255"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError("קובץ ה-CSV לא בקידוד מוכר.")
        return [("CSV", [list(r) for r in csv.reader(io.StringIO(text))])]
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        out.append((ws.title, [list(r) for r in ws.iter_rows(values_only=True)]))
    wb.close()
    return out


def read_attendance(content: bytes, file_name: str) -> AttendanceReport:
    report = AttendanceReport(file_name=file_name)
    try:
        sheets = _sheets(content, file_name)
    except Exception:  # noqa: BLE001 - any unreadable file gets the same plain message
        report.error = "לא ניתן לפתוח את הקובץ. יש לבחור קובץ אקסל (xlsx) או CSV."
        return report

    for sheet_name, rows in sheets:
        found = _find_header(rows)
        if not found:
            continue
        header_idx, cols, names = found
        report.sheet = sheet_name
        report.header_row = header_idx + 1
        report.columns = names
        _read_rows(rows, header_idx, cols, report)
        return report

    report.error = ('לא נמצאה בקובץ שורת כותרת עם עמודת "תאריך" ועמודות "כניסה" ו"יציאה" '
                    '(או עמודת סה"כ שעות).')
    return report


def _cell(row: list[object], c: int | None) -> object:
    if c is None or c >= len(row):
        return None
    v = row[c]
    return v.strip() if isinstance(v, str) else v


def _read_rows(rows: list[list[object]], header_idx: int,
               cols: dict[str, int | list[int]], report: AttendanceReport) -> None:
    by_date: dict[date, AttendanceDay] = {}
    ins: list[int] = cols["in"]  # type: ignore[assignment]
    outs: list[int] = cols["out"]  # type: ignore[assignment]
    for i in range(header_idx + 1, len(rows)):
        row = rows[i]
        row_no = i + 1
        d = parse_date_cell(_cell(row, cols["date"]))  # type: ignore[arg-type]
        if d is None:
            continue   # totals, sub-headers, blank lines

        shifts: list[TimeRange] = []
        bad = False
        for ci, co in zip(ins, outs):
            raw_in, raw_out = _cell(row, ci), _cell(row, co)
            t_in, t_out = parse_time_cell(raw_in), parse_time_cell(raw_out)
            if raw_in in (None, "") and raw_out in (None, ""):
                continue
            if t_in is None or t_out is None:
                what = "כניסה בלי יציאה" if t_out is None and t_in is not None else (
                    "יציאה בלי כניסה" if t_in is None and t_out is not None else "שעה שלא ניתן לקרוא")
                report.issues.append(ReadIssue(row_no, f"{d:%d.%m.%Y}: {what}. היום לא נקלט."))
                bad = True
                break
            if t_in == t_out:
                report.issues.append(ReadIssue(row_no, f"{d:%d.%m.%Y}: שעת הכניסה זהה לשעת היציאה. היום לא נקלט."))
                bad = True
                break
            shifts.append(TimeRange(t_in, t_out))
        if bad:
            continue

        hours_only = None
        if not shifts and "total" in cols:
            raw = _cell(row, cols["total"])  # type: ignore[arg-type]
            h = parse_hours_cell(raw)
            if raw not in (None, "") and h is None:
                report.issues.append(ReadIssue(row_no, f"{d:%d.%m.%Y}: לא ניתן לקרוא את סה\"כ השעות. היום לא נקלט."))
                continue
            if h:
                if h > 24:
                    report.issues.append(ReadIssue(row_no, f"{d:%d.%m.%Y}: יותר מ-24 שעות ביום. היום לא נקלט."))
                    continue
                hours_only = h
        if not shifts and hours_only is None:
            continue   # a listed day without work

        brk = 0
        if "break" in cols:
            b = parse_break_cell(_cell(row, cols["break"]))  # type: ignore[arg-type]
            if b is None:
                report.issues.append(ReadIssue(row_no, f"{d:%d.%m.%Y}: לא ניתן לקרוא את ההפסקה. נקלט בלי הפסקה."))
                b = 0
            brk = b

        day = by_date.get(d)
        if day is None:
            day = by_date[d] = AttendanceDay(date=d)
        day.shifts.extend(shifts)
        day.break_minutes += brk
        if hours_only is not None:
            day.hours_only = (day.hours_only or Decimal(0)) + hours_only
        day.source_rows.append(row_no)

    report.days = sorted(by_date.values(), key=lambda x: x.date)
