"""Laying the visits of a lodging out on the work dates it covers (travel/SKILL.md Step 5b)."""

from datetime import date, timedelta
from typing import Callable

from app.ssot import LodgingInput, LodgingPeriod


def place_visits(count: int, period: LodgingPeriod) -> tuple[list[int], int]:
    """(1 for each work date that is a departure or a return day, the index after the last visit):
    the visits in order from the first of `count` work dates; the last date returns a cut visit."""
    marks, cursor = [0] * count, 0
    for vg in period.visit_groups:
        for _ in range(vg.count):
            if cursor >= count:
                break
            ret = min(cursor + vg.nights_per_visit, count - 1)
            marks[cursor] = marks[ret] = 1
            cursor = ret + 1
    return marks, cursor


def break_ends_between(before: date, after: date, is_employed: Callable[[date], bool] | None) -> bool:
    """A break in the employment ends between two work dates: the worker went home for the break and
    came back after it (user, 25.12.2026). The day after a period, on which its last night shift is
    counted, stays with the period."""
    return is_employed is not None and not all(
        is_employed(before + timedelta(days=k)) for k in range((after - before).days))


def split_at_breaks(dates: list[date], is_employed: Callable[[date], bool] | None) -> list[list[date]]:
    """Work dates in order, cut at every break in the employment."""
    parts: list[list[date]] = []
    for d in dates:
        if parts and not break_ends_between(parts[-1][-1], d, is_employed):
            parts[-1].append(d)
        else:
            parts.append([d])
    return parts


def weekly_period_on(d: date, lodging_input: LodgingInput | None) -> LodgingPeriod | None:
    """The weekly lodging period that covers a day."""
    for p in lodging_input.periods if lodging_input else ():
        if p.pattern_type == "weekly" and p.start and p.end and p.start <= d <= p.end:
            return p
    return None


def layout_cut_block(
    block_dates: list[date],
    period_of: Callable[[date], LodgingPeriod | None],
) -> tuple[dict[date, int], dict[date, int]]:
    """A block whose week the weekly lodging covers in part (travel/SKILL.md Step 5b, user 25.12.2026):
    lodging only on its own days. Inside each period only the departures and returns that fall in it;
    the days after the last visit, and the days outside the lodging, are travelled from home.
    Returns as layout_block_travel_days."""
    by_period: dict[str, tuple[LodgingPeriod, list[date]]] = {}
    travel: dict[date, int] = {}
    commute: dict[date, int] = {}
    for d in sorted(set(block_dates)):
        p = period_of(d)
        if p is None:
            travel[d] = commute[d] = 1
        else:
            by_period.setdefault(p.id, (p, []))[1].append(d)
    for p, dates in by_period.values():
        marks, cursor = place_visits(len(dates), p)
        for i, d in enumerate(dates):
            if i >= cursor:
                travel[d] = commute[d] = 1
            elif marks[i]:
                travel[d] = 1
    return travel, commute
