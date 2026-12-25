"""Travel allowance (דמי נסיעות) module.

Calculates travel allowance based on work days, lodging patterns, and industry rates.
See docs/skills/travel/SKILL.md for complete documentation.

Updated to use new period-based LodgingInput structure.
Formula: travel_days = max(2 * visits, work_days + visits - nights)
Floor is 2 × visits because every visit has departure + return.

Travel days are whole days placed on actual dates (SKILL Step 5b, user decision 09.12.2026):
each travel day belongs to the week and calendar month of its date and is priced at the
rate on that date. Never split fractionally between weeks or months.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Callable

from app.ssot import (
    Week,
    Shift,
    LodgingInput,
    LodgingPeriod,
    TravelData,
    TravelWeekDetail,
    TravelMonthlyBreakdown,
    total_nights,
    total_visits,
)


def find_active_lodging_period(
    period_start: date,
    period_end: date,
    lodging_input: LodgingInput | None,
) -> LodgingPeriod | None:
    """Find the lodging period that covers the given date range.

    Args:
        period_start: Start date of the period to check
        period_end: End date of the period to check
        lodging_input: The lodging input with periods

    Returns:
        The active LodgingPeriod or None if no matching period
    """
    if lodging_input is None or not lodging_input.periods:
        return None

    for period in lodging_input.periods:
        if period.start is None or period.end is None:
            continue
        # Check if the period overlaps with the date range
        if period.start <= period_end and period.end >= period_start:
            return period

    return None


def compute_block_travel_days(block_work_days: int, active_period: LodgingPeriod | None) -> int:
    """Compute travel days for a block (one or more weeks) using the corrected formula.

    Formula: travel_days = max(2 * visits, block_work_days + visits - nights)

    The floor is 2 × visits (not 0) because every visit has departure + return.

    BUG FIX: When block_work_days == 1 (e.g., start/end of employment), return 1.
    A single work day = departure only OR return only, not both.

    Args:
        block_work_days: Number of distinct work days in the block
        active_period: Active lodging period (or None for no lodging)

    Returns:
        Number of travel days
    """
    if block_work_days == 0:
        return 0

    if active_period is None or active_period.pattern_type == "none":
        return block_work_days

    if active_period.pattern_type == "weekly":
        # BUG FIX: Single work day = departure OR return only, not both
        if block_work_days == 1:
            return 1

        nights = total_nights(active_period)
        visits = total_visits(active_period)
        # Floor is 2 × visits: every visit has departure + return = 2 travel days minimum
        return max(2 * visits, block_work_days + visits - nights)

    # For monthly pattern, we compute at month level, so return block_work_days here
    # The monthly computation will handle the adjustment
    return block_work_days


def compute_weekly_travel_days(work_days: int, active_period: LodgingPeriod | None) -> int:
    """Compute travel days for a single week. Wrapper for backward compatibility.

    For cycle_weeks=1, this is the same as compute_block_travel_days.
    For cycle_weeks>1, caller should use compute_block_travel_days on the full block.
    """
    return compute_block_travel_days(work_days, active_period)


def assign_block_travel_days(
    block_dates: list[date],
    active_period: LodgingPeriod | None,
) -> dict[date, int]:
    """Place a block's travel days on actual work dates (whole days only).

    User decision 09.12.2026: a travel day is never split between weeks or months.

    - No lodging (or pattern "none"): every work date is one travel day.
    - Weekly lodging: lay the block's work dates out chronologically and place the visits
      consecutively from the first work date, in visit_groups order (each group `count`
      times). A visit of n nights spans n + 1 work dates: its departure date and its return
      date are travel days. If the block ends before the return, the block's last work
      date is the return date. Work dates after the last visit are one travel day each.
    - The block total is always compute_block_travel_days (the skill's formula). If the
      layout gives a different total (visits do not fit in the block — dense input), the
      formula's total is placed on the dates in the order first, last, second,
      second-to-last, …; if the total exceeds the number of work dates the order repeats
      (a date may then carry 2 travel days).

    Monthly lodging is not handled here (counted per calendar month).

    Returns:
        {date: travel days on that date}; dates with 0 are omitted.
    """
    return layout_block_travel_days(block_dates, active_period)[0]


def _place_visits(count: int, period: LodgingPeriod) -> tuple[list[int], int]:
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


def split_monthly_lodging(
    month_dates: dict[tuple[int, int], set[date]],
    lodging_input: LodgingInput,
    is_employed: Callable[[date], bool] | None,
) -> tuple[dict[tuple[int, int], LodgingPeriod], dict[date, bool | None]]:
    """Monthly lodging by how much of the calendar month it covers (travel/SKILL.md §Partial Month,
    user 24.12.2026: only trips actually made).

    Returns:
        ({month: period} for a month the lodging and the employment cover whole,
         {work date in the lodging part of any other month: True on a day of leaving the site or
          returning to it, False on a day travelled from home, None on a day between them}).
    """
    whole: dict[tuple[int, int], LodgingPeriod] = {}
    partial: dict[date, bool | None] = {}
    for key, dates in month_dates.items():
        first = date(key[0], key[1], 1)
        last = date(key[0], key[1], monthrange(*key)[1])
        for p in lodging_input.periods:
            if p.pattern_type != "monthly" or p.start is None or p.end is None or p.start > last or p.end < first:
                continue
            if p.start <= first and p.end >= last and (
                    is_employed is None or all(is_employed(date(*key, k)) for k in range(1, last.day + 1))):
                whole[key] = p
                break
            inside = sorted(d for d in dates if p.start <= d <= p.end and d not in partial)
            marks, cursor = _place_visits(len(inside), p)
            partial.update({d: False if i >= cursor else True if marks[i] else None for i, d in enumerate(inside)})
    return whole, partial


def layout_block_travel_days(
    block_dates: list[date],
    active_period: LodgingPeriod | None,
) -> tuple[dict[date, int], dict[date, int]]:
    """assign_block_travel_days, plus which of those travel days are daily commutes: work days
    outside the lodging visits, on which the worker travelled from home (claim wording, user
    16.12.2026). The rest are the departure / return days of the visits.

    Returns:
        ({date: travel days}, {date: commute travel days}); dates with 0 are omitted.
    """
    dates = sorted(set(block_dates))
    count = len(dates)
    if count == 0:
        return {}, {}
    if active_period is None or active_period.pattern_type != "weekly":
        every = {d: 1 for d in dates}
        return every, dict(every)

    total = compute_block_travel_days(count, active_period)

    marks, cursor = _place_visits(count, active_period)
    for i in range(cursor, count):
        marks[i] = 1
    commute = {dates[i]: 1 for i in range(cursor, count)}

    if sum(marks) != total:
        order: list[int] = []
        lo, hi = 0, count - 1
        while lo <= hi:
            order.append(lo)
            if hi != lo:
                order.append(hi)
            lo += 1
            hi -= 1
        marks = [0] * count
        for k in range(total):
            marks[order[k % count]] += 1
        # the visits did not fit: days beyond 2 × visits are commutes, on the latest marked dates
        extra = max(0, total - 2 * min(total_visits(active_period), total // 2))
        commute = {}
        for k in range(total - 1, total - 1 - extra, -1):
            d = dates[order[k % count]]
            commute[d] = commute.get(d, 0) + 1

    return {dates[i]: marks[i] for i in range(count) if marks[i] > 0}, commute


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
        marks, cursor = _place_visits(len(dates), p)
        for i, d in enumerate(dates):
            if i >= cursor:
                travel[d] = commute[d] = 1
            elif marks[i]:
                travel[d] = 1
    return travel, commute


def get_work_days_in_week(week: Week, shifts: list[Shift]) -> int:
    """Count distinct work days in a week.

    Args:
        week: Week object
        shifts: All shifts in the system

    Returns:
        Number of distinct calendar days with at least one shift in this week
    """
    week_shifts = [s for s in shifts if s.assigned_week == week.id]
    distinct_days = set(s.assigned_day for s in week_shifts if s.assigned_day is not None)
    return len(distinct_days)


def compute_travel(
    industry: str,
    travel_distance_km: Decimal | None,
    lodging_input: LodgingInput | None,
    weeks: list[Week],
    shifts: list[Shift],
    get_travel_rate: Callable[[str, Decimal | None, date], Decimal],
    right_enabled: bool,
    split_day_double: bool = False,
    get_trip_rate: Callable[[str, Decimal | None, date], Decimal] | None = None,
    is_employed: Callable[[date], bool] | None = None,
) -> TravelData:
    """Compute travel allowance.

    Args:
        industry: Industry identifier
        travel_distance_km: Distance in km (construction only)
        lodging_input: Lodging pattern input, any industry (user, 24.12.2026)
        weeks: List of Week objects from OT pipeline
        shifts: List of Shift objects from OT pipeline
        get_travel_rate: Function to look up travel rate
        right_enabled: Whether travel right is enabled
        split_day_double: The industry order pays a split work day (two separate shifts on
            the same date) twice (halls order §60, travel/SKILL.md §Split Day)
        get_trip_rate: The rate of a departure / return day of a lodging visit, one way
            (§Daily Cost); default: as any travel day
        is_employed: Whether a calendar day is in the employment (a month employed in part has a
            part of the monthly lodging too); default: every day

    Returns:
        TravelData with all calculation results
    """
    get_trip_rate = get_trip_rate or get_travel_rate
    # Initialize result
    result = TravelData(industry=industry)

    # If right is disabled, return empty result
    if not right_enabled:
        return result

    # Determine distance tier (construction only)
    if industry == "construction":
        result.distance_km = travel_distance_km
        if travel_distance_km is not None and travel_distance_km >= 40:
            result.distance_tier = "far"
        else:
            result.distance_tier = "standard"
    else:
        result.distance_tier = None

    # Handle lodging input
    # Every industry: only trips actually made are due (user, 24.12.2026)
    has_lodging = False
    lodging_periods_count = 0

    if lodging_input is not None and lodging_input.periods:
        # Count periods with pattern_type != "none"
        active_periods = [p for p in lodging_input.periods if p.pattern_type != "none"]
        lodging_periods_count = len(active_periods)
        has_lodging = lodging_periods_count > 0

    result.has_lodging = has_lodging
    result.lodging_periods_count = lodging_periods_count

    # Shifts of each week, in their original order (one pass instead of one per week)
    shifts_by_week: dict[str | None, list[Shift]] = defaultdict(list)
    for s in shifts:
        shifts_by_week[s.assigned_week].append(s)

    # The month each work day is counted in: the shift's month (a last night shift assigned to the
    # day after its period stays in the period's month); a day two periods share is in the later
    month_of: dict[date, tuple[int, int]] = {}
    for s in shifts:
        if s.assigned_day is not None:
            month_of[s.assigned_day] = max(s.month, month_of.get(s.assigned_day, s.month))

    # Filter to weeks with actual work
    work_weeks = []
    for week in weeks:
        work_days = len({s.assigned_day for s in shifts_by_week.get(week.id, ()) if s.assigned_day is not None})
        if work_days > 0:
            work_weeks.append((week, work_days))

    weekly_details: list[TravelWeekDetail] = []
    monthly_aggregates: dict[tuple[int, int], dict] = defaultdict(
        lambda: {"travel_days": 0, "value": Decimal("0"), "work_days": 0, "commute_days": 0,
                 "trip_value": Decimal("0")}
    )

    # Rate shown on the card (display only): the rate of the first actual work day. The first
    # week can start before employment did, on a date with an older rate.
    if work_weeks:
        first_week = work_weeks[0][0]
        first_days = [s.assigned_day for s in shifts_by_week.get(first_week.id, ()) if s.assigned_day is not None]
        first_day = min(first_days) if first_days else first_week.start_date
        if first_day:
            lodged = find_active_lodging_period(first_week.start_date or first_day, first_week.end_date or first_day,
                                                lodging_input if has_lodging else None)
            result.daily_rate = (get_trip_rate if lodged and lodged.pattern_type != "none" else get_travel_rate)(industry, travel_distance_km, first_day)

    # For monthly lodging patterns: count work days by calendar date, NOT by week attribution
    # Build a mapping of month -> set of distinct work days (for monthly pattern only)
    monthly_work_days_by_calendar: dict[tuple[int, int], set[date]] = defaultdict(set)
    for week, _ in work_weeks:
        if week.start_date is None:
            continue
        for shift in shifts_by_week.get(week.id, ()):
            if shift.assigned_day is not None:
                monthly_work_days_by_calendar[month_of[shift.assigned_day]].add(shift.assigned_day)

    # Whole months of monthly lodging are counted by the month's formula, the days of a month it
    # covers in part one by one (by calendar date, also in a week of two months)
    monthly_lodging_periods, partial_lodging = split_monthly_lodging(
        monthly_work_days_by_calendar, lodging_input, is_employed) if has_lodging else ({}, {})

    # Distinct work dates per week, chronological. A travel day is always a whole day on
    # an actual date (user decision 09.12.2026): never split fractionally between weeks
    # or months.
    week_dates: dict[str, list[date]] = {}
    for week, _ in work_weeks:
        week_dates[week.id] = sorted({
            s.assigned_day for s in shifts_by_week.get(week.id, ())
            if s.assigned_day is not None
        })

    # Split work days: dates with two or more separate shifts (halls order §60)
    split_dates: set[date] = set()
    if split_day_double:
        shifts_per_date: dict[date, int] = defaultdict(int)
        for s in shifts:
            if s.assigned_day is not None:
                shifts_per_date[s.assigned_day] += 1
        split_dates = {d for d, k in shifts_per_date.items() if k >= 2}

    rate_cache: dict[tuple[date, bool], Decimal] = {}

    def rate_on(d: date, trip: bool) -> Decimal:
        if (d, trip) not in rate_cache:
            rate_cache[d, trip] = (get_trip_rate if trip else get_travel_rate)(industry, travel_distance_km, d)
        return rate_cache[d, trip]

    def lodged_on(d: date) -> LodgingPeriod | None:
        """A last night shift is counted on the day after the employment: the lodging of its own day."""
        own = d if is_employed is None or is_employed(d) else d - timedelta(days=1)
        return weekly_period_on(own, lodging_input if has_lodging else None)

    # Group weeks by employment period and lodging period for block processing
    # When cycle_weeks > 1, we need to process weeks in blocks
    week_index = 0
    while week_index < len(work_weeks):
        week, work_days = work_weeks[week_index]
        if week.start_date is None:
            week_index += 1
            continue

        # Find active lodging period for this week
        active_period = None
        if has_lodging and lodging_input is not None:
            active_period = find_active_lodging_period(
                week.start_date,
                week.end_date or week.start_date,
                lodging_input
            )

        # Determine cycle_weeks for this period
        cycle_weeks = 1
        if active_period is not None and active_period.pattern_type == "weekly":
            cycle_weeks = active_period.cycle_weeks if active_period.cycle_weeks > 0 else 1

        # Collect block of weeks if cycle_weeks > 1
        block_weeks: list[tuple[Week, int]] = [(week, work_days)]
        if cycle_weeks > 1 and active_period is not None:
            # Collect up to cycle_weeks consecutive work weeks in the same lodging period
            for i in range(1, cycle_weeks):
                next_index = week_index + i
                if next_index >= len(work_weeks):
                    break
                next_week, next_work_days = work_weeks[next_index]
                if next_week.start_date is None:
                    break
                # Check if next week is in the same lodging period
                next_period = find_active_lodging_period(
                    next_week.start_date,
                    next_week.end_date or next_week.start_date,
                    lodging_input
                )
                if next_period is None or next_period.id != active_period.id:
                    break
                block_weeks.append((next_week, next_work_days))

        # Place whole travel days on actual dates of the block (not the days of monthly lodging,
        # counted per calendar month below or one by one in split_monthly_lodging).
        block_dates = sorted(d for blk_week, _ in block_weeks for d in week_dates.get(blk_week.id, [])
                             if d not in partial_lodging and month_of[d] not in monthly_lodging_periods)
        lodged_by = {d: lodged_on(d) for d in block_dates}
        ids = {p.id if p else None for p in lodged_by.values()}
        if len(ids) == 1:
            day_travel, day_commute = layout_block_travel_days(block_dates, lodged_by[block_dates[0]])
        else:
            day_travel, day_commute = layout_cut_block(block_dates, lodged_by.get)

        for blk_week, blk_work_days in block_weeks:
            if blk_week.start_date is None:
                continue

            # Determine week pattern string for display
            if active_period is None or active_period.pattern_type == "none":
                week_pattern = "no_lodging"
            elif active_period.pattern_type == "weekly":
                # the lodging can touch a week outside its work days only
                lodged = any(lodged_by.get(d) for d in week_dates.get(blk_week.id, []))
                week_pattern = "weekly_lodging" if lodged else "no_lodging"
            elif active_period.pattern_type == "monthly":
                week_pattern = "monthly_lodging"
            else:
                week_pattern = "no_lodging"

            # Rate shown for the week = rate on its start date
            daily_rate = rate_on(blk_week.start_date, trip=week_pattern != "no_lodging")

            week_travel_days = 0
            week_travel_value = Decimal("0")
            for d in week_dates.get(blk_week.id, []):
                month_key = month_of[d]
                if month_key in monthly_lodging_periods:
                    # Temporary; the whole month is counted by its formula below
                    week_travel_days += 1
                    week_travel_value += daily_rate
                    continue
                monthly_aggregates[month_key]["work_days"] += 1
                if d in partial_lodging:
                    n = 0 if partial_lodging[d] is None else 1
                    commute = 1 if partial_lodging[d] is False else 0
                else:
                    n, commute = day_travel.get(d, 0), day_commute.get(d, 0)
                if n == 0:
                    continue
                if d in split_dates and commute:
                    # only a day travelled from home: a day of leaving the site or returning
                    # to it is one way, also with two shifts
                    n += commute
                    commute *= 2
                    result.split_days += 1
                monthly_aggregates[month_key]["commute_days"] += commute
                trip_value = Decimal(n - commute) * rate_on(d, trip=True) if n > commute else Decimal("0")
                value = trip_value + (Decimal(commute) * rate_on(d, trip=False) if commute else Decimal("0"))
                monthly_aggregates[month_key]["trip_value"] += trip_value
                week_travel_days += n
                week_travel_value += value
                # Each travel day belongs to the month of its shift
                monthly_aggregates[month_key]["travel_days"] += n
                monthly_aggregates[month_key]["value"] += value

            # Get effective period from first shift of this week
            week_shifts = shifts_by_week.get(blk_week.id, [])
            effective_period_id = week_shifts[0].effective_period_id if week_shifts else ""

            weekly_details.append(TravelWeekDetail(
                week_start=blk_week.start_date,
                week_end=blk_week.end_date,
                effective_period_id=effective_period_id,
                work_days=blk_work_days,
                week_pattern=week_pattern,
                travel_days=week_travel_days,
                daily_rate=daily_rate,
                week_travel_value=week_travel_value,
            ))
            # Monthly pattern: months are registered by calendar dates (pre-populated above).
            # Registering by week.start_date would create a month with no work days when a
            # week starts in the previous month (e.g. Sun 30.6 → shifts only in July), and
            # that empty month would still get the 2 × visits floor (travel/SKILL.md
            # anti-pattern 6: do not count monthly work days by week attribution).

        # Advance index past the block
        week_index += len(block_weeks)

    # Now handle monthly pattern adjustments
    for month_key, period in monthly_lodging_periods.items():
        # CRITICAL: Use calendar-based work days, NOT week-attributed work days
        # A day belongs to month M if its calendar date falls within M, regardless of week attribution
        month_work_days = len(monthly_work_days_by_calendar.get(month_key, set()))

        # Apply monthly formula: travel_days = max(2 * visits, work_days + visits - nights)
        # Floor is 2 × visits: every visit has departure + return = 2 travel days minimum
        nights = total_nights(period)
        visits = total_visits(period)
        travel_days_month = max(2 * visits, month_work_days + visits - nights)

        # Get rate for this month (use first day of month)
        month_date = date(month_key[0], month_key[1], 1)
        trip_value = Decimal(2 * visits) * rate_on(month_date, trip=True)
        commute_days = travel_days_month - 2 * visits

        monthly_aggregates[month_key]["travel_days"] = travel_days_month
        monthly_aggregates[month_key]["commute_days"] = commute_days
        monthly_aggregates[month_key]["trip_value"] = trip_value
        monthly_aggregates[month_key]["value"] = trip_value + Decimal(commute_days) * rate_on(month_date, trip=False)

        # Update weekly details for this month to reflect adjusted values
        for detail in weekly_details:
            if detail.week_start and (detail.week_start.year, detail.week_start.month) == month_key:
                if detail.week_pattern == "monthly_lodging":
                    # Pro-rate the travel days based on work day proportion
                    if month_work_days > 0:
                        proportion = Decimal(detail.work_days) / Decimal(month_work_days)
                        detail.travel_days = int(round(travel_days_month * proportion))
                        detail.week_travel_value = Decimal(detail.travel_days) * detail.daily_rate

    # Build monthly breakdown (travel days are whole days — always int)
    monthly_breakdown = []
    for month_key in sorted(monthly_aggregates.keys()):
        agg = monthly_aggregates[month_key]
        if agg["travel_days"] > 0 or agg["value"] > 0:
            commute_days = int(agg["commute_days"])
            trip_days = int(agg["travel_days"]) - commute_days
            monthly_breakdown.append(TravelMonthlyBreakdown(
                month=month_key,
                travel_days=int(agg["travel_days"]),
                commute_days=commute_days,
                trip_rate=agg["trip_value"] / trip_days if trip_days else None,
                commute_rate=(agg["value"] - agg["trip_value"]) / commute_days if commute_days else None,
                claim_amount=agg["value"],
            ))

    grand_total_travel_days = sum(int(agg["travel_days"]) for agg in monthly_aggregates.values())
    grand_total_value = sum((agg["value"] for agg in monthly_aggregates.values()), Decimal("0"))

    result.weekly_detail = weekly_details
    result.monthly_breakdown = monthly_breakdown
    result.grand_total_travel_days = grand_total_travel_days
    result.grand_total_value = grand_total_value
    result.claim_before_deductions = grand_total_value

    return result
