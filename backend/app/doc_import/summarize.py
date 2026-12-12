"""Averages, splits and a form proposal from a read attendance report.

docs/skills/document-import/SKILL.md §סיכום וממוצעים, §ההצעה לטופס.
Counting and averaging only: no shift classification (the engine does that from the hours).
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from .attendance import AttendanceDay, TimeRange

REST_DAY_INT = {"sunday": 0, "friday": 5, "saturday": 6}   # 0=Sunday..6=Saturday
DEFAULT_START = time(7, 0)   # pattern-translator deriveShiftTemplate: day shifts start 07:00


def _dow(d: date) -> int:
    return (d.weekday() + 1) % 7


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def shift_minutes(s: TimeRange) -> int:
    m = _minutes(s.end_time) - _minutes(s.start_time)
    return m if m > 0 else m + 24 * 60


def day_net_hours(day: AttendanceDay) -> Decimal:
    if day.shifts:
        total = sum(shift_minutes(s) for s in day.shifts) - day.break_minutes
        return Decimal(max(total, 0)) / 60
    return day.hours_only or Decimal(0)


def fmt(n: Decimal | int, places: int = 1) -> str:
    """Display only (explanation text). The stored values are never rounded."""
    q = Decimal(n).quantize(Decimal(1).scaleb(-places))
    s = f"{q:f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


@dataclass
class Stats:
    covered_from: date
    covered_to: date
    work_days: int = 0
    hours: Decimal = Decimal(0)
    rest_day_days: int = 0
    eve_of_rest_days: int = 0
    covered_days: int = 0
    weeks: Decimal = Decimal(0)
    avg_days_per_week: Decimal = Decimal(0)
    avg_hours_per_day: Decimal = Decimal(0)
    avg_hours_per_week: Decimal = Decimal(0)
    explain: dict[str, str] = field(default_factory=dict)


@dataclass
class MonthSummary(Stats):
    month: str = ""          # YYYY-MM


@dataclass
class SpanSummary(Stats):
    label: str = ""
    months: list[str] = field(default_factory=list)


@dataclass
class AttendanceSummary:
    first_day: date | None
    last_day: date | None
    months: list[MonthSummary]
    missing_months: list[str]          # inside the range, no documented day
    segments: list[SpanSummary]        # runs of months without a missing month
    years: list[SpanSummary]
    total: SpanSummary | None


def _finish(st: Stats, scope: str) -> None:
    """Fill the averages and their "?" explanations. `scope` = "בחודש זה" / "בתקופה זו"."""
    st.weeks = Decimal(st.covered_days) / 7
    if st.weeks:
        st.avg_days_per_week = Decimal(st.work_days) / st.weeks
        st.avg_hours_per_week = st.hours / st.weeks
    if st.work_days:
        st.avg_hours_per_day = st.hours / st.work_days
    span = f"מ-{st.covered_from:%d.%m.%Y} עד {st.covered_to:%d.%m.%Y}"
    st.explain = {
        "avg_days_per_week": (
            f"{scope} תועדו {st.work_days} ימי עבודה. הדוח מכסה {st.covered_days} ימים ({span}), "
            f"שהם {fmt(st.weeks, 2)} שבועות, ולכן הממוצע הוא {fmt(st.avg_days_per_week)} ימים בשבוע."
        ),
        "avg_hours_per_day": (
            f"{scope} תועדו {fmt(st.hours, 2)} שעות עבודה נטו, אחרי הפסקות, ב-{st.work_days} ימים, "
            f"ולכן הממוצע הוא {fmt(st.avg_hours_per_day, 2)} שעות ליום."
        ),
        "avg_hours_per_week": (
            f"{fmt(st.hours, 2)} שעות נטו ב-{fmt(st.weeks, 2)} שבועות, "
            f"ולכן הממוצע הוא {fmt(st.avg_hours_per_week, 2)} שעות בשבוע."
        ),
        "rest_day_days": "ימים מתועדים שחלו ביום המנוחה של העובד. ספירה בלבד: הסיווג לצורך החישוב נעשה במנוע.",
    }


def _add_day(st: Stats, d: AttendanceDay, rest: int) -> None:
    st.work_days += 1
    st.hours += day_net_hours(d)
    dow = _dow(d.date)
    if dow == rest:
        st.rest_day_days += 1
    elif dow == (rest - 1) % 7:
        st.eve_of_rest_days += 1


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _month_bounds(key: str) -> tuple[date, date]:
    y, m = int(key[:4]), int(key[5:])
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def _span(label: str, months: list[MonthSummary], scope: str) -> SpanSummary:
    sp = SpanSummary(covered_from=months[0].covered_from, covered_to=months[-1].covered_to,
                     label=label, months=[m.month for m in months])
    for m in months:
        sp.work_days += m.work_days
        sp.hours += m.hours
        sp.rest_day_days += m.rest_day_days
        sp.eve_of_rest_days += m.eve_of_rest_days
        sp.covered_days += m.covered_days
    _finish(sp, scope)
    return sp


def summarize_attendance(days: list[AttendanceDay], rest_day: str = "saturday") -> AttendanceSummary:
    if not days:
        return AttendanceSummary(None, None, [], [], [], [], None)
    rest = REST_DAY_INT.get(rest_day, 6)
    days = sorted(days, key=lambda x: x.date)
    first, last = days[0].date, days[-1].date

    by_month: dict[str, list[AttendanceDay]] = {}
    for d in days:
        by_month.setdefault(_month_key(d.date), []).append(d)

    months: list[MonthSummary] = []
    missing: list[str] = []
    segments_raw: list[list[MonthSummary]] = [[]]
    cur = date(first.year, first.month, 1)
    while cur <= last:
        key = _month_key(cur)
        m_start, m_end = _month_bounds(key)
        if key in by_month:
            frm, to = max(m_start, first), min(m_end, last)
            ms = MonthSummary(covered_from=frm, covered_to=to, month=key,
                              covered_days=(to - frm).days + 1)
            for d in by_month[key]:
                _add_day(ms, d, rest)
            _finish(ms, "בחודש זה")
            months.append(ms)
            segments_raw[-1].append(ms)
        else:
            missing.append(key)
            if segments_raw[-1]:
                segments_raw.append([])
        cur = m_end + timedelta(days=1)

    segments = [
        _span(f"{seg[0].covered_from:%d.%m.%Y}–{seg[-1].covered_to:%d.%m.%Y}", seg, "בתקופה זו")
        for seg in segments_raw if seg
    ]
    years_map: dict[str, list[MonthSummary]] = {}
    for m in months:
        years_map.setdefault(m.month[:4], []).append(m)
    years = [_span(y, ms, "בשנה זו") for y, ms in years_map.items()]
    total = _span("כל הדוח", months, "בכל הדוח")
    return AttendanceSummary(first, last, months, missing, segments, years, total)


# ─── proposal for the form (input layer only; applied by the user) ───

def _t(t: time) -> str:
    return t.strftime("%H:%M:%S")


def _day_entry(d: AttendanceDay) -> dict:
    """One documented day as daily_overrides entry (backend format)."""
    if d.shifts:
        shifts = [{"start_time": _t(s.start_time), "end_time": _t(s.end_time)} for s in d.shifts]
        breaks = []
        if d.break_minutes > 0:
            # No break times in the report: centred in the longest shift (pattern-translator rule)
            longest = max(d.shifts, key=shift_minutes)
            mid = _minutes(longest.start_time) + (shift_minutes(longest) - d.break_minutes) // 2
            b_start = datetime(2000, 1, 1) + timedelta(minutes=mid)
            b_end = b_start + timedelta(minutes=d.break_minutes)
            breaks = [{"start_time": _t(b_start.time()), "end_time": _t(b_end.time())}]
        return {"shifts": shifts, "breaks": breaks}
    end = datetime.combine(date(2000, 1, 1), DEFAULT_START) + timedelta(minutes=int(d.hours_only * 60))
    return {"shifts": [{"start_time": _t(DEFAULT_START), "end_time": _t(end.time())}], "breaks": []}


def propose_exact_patterns(days: list[AttendanceDay], summary: AttendanceSummary,
                           file_name: str) -> list[dict]:
    """One weekly_simple pattern per documented segment, every documented day as is.

    work_days = all days; the weaver treats daily_overrides as the only source of work days,
    so a day that is not in the report is a day without work.
    """
    out = []
    by_date = {d.date: d for d in days}
    for i, seg in enumerate(summary.segments):
        s_from, _ = _month_bounds(seg.months[0])
        _, s_to = _month_bounds(seg.months[-1])
        s_from, s_to = max(s_from, summary.first_day), min(s_to, summary.last_day)
        overrides = {
            dt.isoformat(): _day_entry(d) for dt, d in by_date.items() if s_from <= dt <= s_to
        }
        out.append({
            "id": f"doc-{s_from.isoformat()}-{i + 1}",
            "start": s_from.isoformat(),
            "end": s_to.isoformat(),
            "pattern_type": "weekly_simple",
            "work_days": [0, 1, 2, 3, 4, 5, 6],
            "default_shifts": [],
            "default_breaks": [],
            "daily_overrides": overrides,
            "source": {"kind": "attendance", "file_name": file_name, "days": len(overrides)},
        })
    return out
