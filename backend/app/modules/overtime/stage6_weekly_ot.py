"""Stage 6: Weekly Overtime Detection.

Detects weekly OT when sum of regular hours > 42 (40 for a worker under 18).
Attributes weekly OT to shifts chronologically.
Applies unified tier assignment per shift.
"""

from decimal import Decimal
from collections import defaultdict

from ...ssot import Shift, Week
from .config import OTConfig, DEFAULT_CONFIG


def detect_weekly_ot(
    shifts: list[Shift],
    weeks: list[Week],
    config: OTConfig | None = None,
) -> tuple[list[Shift], list[Week]]:
    """Detect weekly overtime.

    Rules:
    1. Sum regular hours (Tier 0 only) across all shifts in week
    2. If sum > 42 -> excess = weekly overtime
    3. Attribute weekly OT to shifts chronologically
    4. Combine daily + weekly OT, then apply tier assignment:
       - First 2 hours OT = Tier 1
       - Rest = Tier 2

    Args:
        shifts: List of shifts with daily OT populated
        weeks: List of classified weeks
        config: OT configuration (uses default if None)

    Returns:
        (shifts, weeks) with weekly OT populated
    """
    if config is None:
        config = DEFAULT_CONFIG

    # Group shifts by week
    shifts_by_week: dict[str, list[Shift]] = defaultdict(list)
    for shift in shifts:
        shifts_by_week[shift.assigned_week].append(shift)

    # Build week lookup
    week_lookup = {w.id: w for w in weeks}

    for week_id, week_shifts in shifts_by_week.items():
        # Sort by start time (chronological order)
        week_shifts.sort(key=lambda s: s.start or s.date)

        # Sum regular hours
        total_regular = sum(s.regular_hours for s in week_shifts)

        week = week_lookup.get(week_id)
        if week:
            week.total_regular_hours = total_regular

        # Attribute to shifts chronologically: once the week's regular hours reach the cap, the
        # rest are weekly OT. The cap is the one of the shift's day (40 before the 18th
        # birthday, SKILL §Under 18), so in the birthday's week it can rise from 40 to 42.
        kept_regular = Decimal("0")
        weekly_ot_total = Decimal("0")
        for shift in week_shifts:
            cap = config.on(shift.assigned_day).weekly_cap
            regular = min(shift.regular_hours, max(cap - kept_regular, Decimal("0")))
            shift.weekly_ot_hours = shift.regular_hours - regular
            shift.regular_hours = regular
            kept_regular += regular
            weekly_ot_total += shift.weekly_ot_hours
        if week:
            week.weekly_ot_hours = weekly_ot_total
            week.weekly_threshold = config.on(week_shifts[-1].assigned_day).weekly_cap
        if weekly_ot_total == 0:
            continue

        # Now apply unified tier assignment per shift
        # Total OT = daily_ot + weekly_ot
        # First 2h = Tier 1, rest = Tier 2
        for shift in week_shifts:
            total_ot = shift.daily_ot_hours + shift.weekly_ot_hours

            # Reset tiers and recalculate
            tier1 = min(total_ot, config.tier1_max_hours)
            tier2 = total_ot - tier1

            shift.ot_tier1_hours = tier1
            shift.ot_tier2_hours = tier2

    return shifts, weeks
