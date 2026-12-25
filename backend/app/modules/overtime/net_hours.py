"""Hours actually worked inside a time range: the shifts' overlap with it, without their breaks."""

from datetime import datetime
from decimal import Decimal

from ...ssot import Shift


def _seconds(a0: datetime, a1: datetime, b0: datetime, b1: datetime) -> Decimal:
    return max(Decimal(str((min(a1, b1) - max(a0, b0)).total_seconds())), Decimal("0"))


def net_hours_between(shifts: list[Shift], start: datetime, end: datetime) -> Decimal:
    total = Decimal("0")
    for shift in shifts:
        if shift.start is None or shift.end is None:
            continue
        a, b = max(shift.start, start), min(shift.end, end)
        if b <= a:
            continue
        total += _seconds(a, b, a, b)
        total -= sum((_seconds(x.start, x.end, a, b) for x in shift.breaks or []), Decimal("0"))
    return total / Decimal("3600")
