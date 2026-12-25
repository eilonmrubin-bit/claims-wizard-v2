"""Stage 7.5: hours an industry order pays above the law (SKILL §Industry Overrides): a Friday worked
in a five-day workplace, and overtime in the rest window where the order pays every hour there at 200%.

The agriculture order (§17(ג), gardening too) pays 150% for every hour of a Friday on which a
worker of a five-day workplace had to work. Runs only when the industry's config has the rate.
"""

from collections import defaultdict
from decimal import Decimal

from ...ssot import RestDay, Shift
from .config import OTConfig

FRIDAY = 4  # date.weekday()
FIVE_DAYS = 5
REST_TIER1_RATE = Decimal("1.75")  # the law's rate of the first two overtime hours in the rest window


def five_day_periods(shifts: list[Shift]) -> set[str]:
    """The effective periods of a five-day workplace: in more than half of the weeks worked in the
    period the worker worked exactly five days, none of them a Friday."""
    days: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for sh in shifts:
        if sh.assigned_day is not None:
            days[sh.effective_period_id][sh.assigned_week].add(sh.assigned_day)
    out = set()
    for period, weeks in days.items():
        regular = sum(1 for d in weeks.values() if len(d) == FIVE_DAYS and all(x.weekday() != FRIDAY for x in d))
        if regular * 2 > len(weeks):
            out.add(period)
    return out


def mark_order_fridays(shifts: list[Shift], rest_day: RestDay, config: OTConfig) -> list[Shift]:
    """Mark the shifts of such Fridays. Their overtime outside the rest window all moves to tier 2:
    the order's rate for every hour is not below 150%. The regular hours stay regular (tier 0), and
    stage 8 prices them at the order's rate."""
    if config.friday_5day_rate is None or rest_day == RestDay.FRIDAY:
        return shifts
    periods = five_day_periods(shifts)
    for sh in shifts:
        if sh.effective_period_id not in periods or sh.assigned_day is None or sh.assigned_day.weekday() != FRIDAY:
            continue
        sh.order_friday = True
        moved = sh.non_rest_ot_tier1_hours
        sh.non_rest_ot_tier1_hours = Decimal("0")
        sh.non_rest_ot_tier2_hours += moved
        sh.ot_tier1_hours -= moved
        sh.ot_tier2_hours += moved
    return shifts


def raise_rest_overtime(shifts: list[Shift], config: OTConfig) -> list[Shift]:
    """The order pays a regular hour in the rest window more than the law pays the first two overtime
    hours there (metal over 20 workers: 200%). Those move to tier 2 (200%), so that an overtime hour
    is never paid less than a regular one."""
    if config.rest_regular_rate <= REST_TIER1_RATE:
        return shifts
    for sh in shifts:
        moved = sh.rest_window_ot_tier1_hours
        sh.rest_window_ot_tier1_hours = Decimal("0")
        sh.rest_window_ot_tier2_hours += moved
        sh.ot_tier1_hours -= moved
        sh.ot_tier2_hours += moved
    return shifts
