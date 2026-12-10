"""Breaks between employment periods at the defendant (user decisions 10.12.2026).

A break counts for nothing. A break longer than 6 months (6 months and a day or more)
resets seniority at this employer; industry seniority is never reset.
See docs/skills/seniority/SKILL.md §Break Between Employment Periods.
"""

from datetime import date, timedelta
from typing import Sequence, TypeVar

T = TypeVar("T")


def add_months(d: date, months: int) -> date:
    """Add months to a date, clamping the day to the target month's length."""
    total = d.month - 1 + months
    year, month = d.year + total // 12, total % 12 + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, min(d.day, day))
        except ValueError:
            continue
    return date(year, month, 28)


def is_reset(previous_end: date, next_start: date) -> bool:
    """True when the break between two periods is longer than 6 months.

    break_start = previous_end + 1 day; reset when next_start > add_months(break_start, 6).
    End 31.01 → return 01.08 continues, 02.08 resets; end 30.06 → return 01.01 continues.
    """
    return next_start > add_months(previous_end + timedelta(days=1), 6)


def split_continuous(periods: Sequence[T]) -> list[list[T]]:
    """Group periods (objects with .start/.end) into continuous employments."""
    groups: list[list[T]] = []
    last_end: date | None = None
    for p in sorted(periods, key=lambda e: e.start):  # type: ignore[attr-defined]
        if groups and last_end is not None and not is_reset(last_end, p.start):  # type: ignore[attr-defined]
            groups[-1].append(p)
        else:
            groups.append([p])
        last_end = p.end if last_end is None else max(last_end, p.end)  # type: ignore[attr-defined]
    return groups


def reset_dates(periods: Sequence[T]) -> list[date]:
    """First day of every continuous employment that started from 0 (not the first one)."""
    return [g[0].start for g in split_continuous(periods)[1:]]  # type: ignore[attr-defined]
