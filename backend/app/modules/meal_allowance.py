"""Meal allowance (אש"ל) module.

Calculates meal allowance for construction workers who sleep on site.
See docs/skills/meal-allowance/SKILL.md for complete documentation.

Key rules:
- Construction industry only
- Unit is per night, not per day
- Rates are time-varying (lookup from CSV)
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_FLOOR, Decimal
from typing import Callable

from app.ssot import (
    LodgingInput,
    EmploymentPeriod,
    MealAllowanceData,
    MealAllowanceMonthlyBreakdown,
    DailyRecord,
    total_nights,
)


def weeks_with_work(start: date, end: date, daily_records: list[DailyRecord]) -> set[date]:
    """The Sundays of the weeks with at least one work day in start..end. A home week of a cyclic
    pattern has none and gets no nights."""
    return {_sunday(r.date) for r in daily_records if start <= r.date <= end and r.is_work_day and r.shift_templates}


def _sunday(d: date) -> date:
    return d - timedelta(days=(d.weekday() + 1) % 7)


def work_weeks_in(start: date, end: date, working: set[date]) -> Decimal:
    """The part of the weeks with work that falls in start..end: seven days = one week. A week cut
    between two months is counted in both, by its days in each, so nothing of it is lost (user,
    25.12.2026)."""
    days = sum(1 for k in range((end - start).days + 1) if _sunday(start + timedelta(days=k)) in working)
    return Decimal(days) / Decimal(7)


def get_months_in_range(start: date, end: date) -> list[tuple[int, int]]:
    """Get all (year, month) tuples that overlap with the date range.

    Args:
        start: Start date
        end: End date

    Returns:
        List of (year, month) tuples in chronological order
    """
    months = []
    current = date(start.year, start.month, 1)

    while current <= end:
        months.append((current.year, current.month))
        # Move to next month
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)

    return months


def clip_period_to_month(
    period_start: date,
    period_end: date,
    year: int,
    month: int,
) -> tuple[date, date, int]:
    """Clip a period to a specific month.

    Args:
        period_start: Original period start
        period_end: Original period end
        year: Target year
        month: Target month

    Returns:
        Tuple of (clipped_start, clipped_end, days_in_clip)
    """
    _, days_in_month = monthrange(year, month)
    month_start = date(year, month, 1)
    month_end = date(year, month, days_in_month)

    clipped_start = max(period_start, month_start)
    clipped_end = min(period_end, month_end)

    if clipped_start > clipped_end:
        return clipped_start, clipped_end, 0

    days_in_clip = (clipped_end - clipped_start).days + 1
    return clipped_start, clipped_end, days_in_clip


def employed_ranges(
    start: date,
    end: date,
    employment_periods: list[EmploymentPeriod],
) -> list[tuple[date, date]]:
    """The parts of [start, end] inside the employment, in order. A break between employment
    periods counts for nothing; periods with no day between them are one part."""
    parts: list[tuple[date, date]] = []
    for ep in sorted((e for e in employment_periods if e.start and e.end), key=lambda e: e.start):
        a, b = max(start, ep.start), min(end, ep.end)
        if a > b:
            continue
        if parts and a <= parts[-1][1] + timedelta(days=1):
            parts[-1] = (parts[-1][0], max(parts[-1][1], b))
        else:
            parts.append((a, b))
    return parts


def compute_meal_allowance(
    industry: str,
    lodging_input: LodgingInput | None,
    employment_periods: list[EmploymentPeriod],
    daily_records: list[DailyRecord],
    get_rate: Callable[[date], Decimal],
    right_enabled: bool,
) -> MealAllowanceData:
    """Compute meal allowance (אש"ל).

    Args:
        industry: Industry identifier
        lodging_input: Lodging input with periods
        employment_periods: List of employment periods
        daily_records: List of daily records (for checking work days in weekly patterns)
        get_rate: Function to look up nightly rate by date
        right_enabled: Whether meal allowance right is enabled

    Returns:
        MealAllowanceData with all calculation results
    """
    # Initialize result
    result = MealAllowanceData(industry=industry)

    # Check if right is enabled
    if not right_enabled:
        result.entitled = False
        result.not_entitled_reason = "disabled"
        return result

    # Only construction workers are entitled
    if industry != "construction":
        result.entitled = False
        result.not_entitled_reason = "not_construction"
        return result

    # Check lodging input
    if lodging_input is None or not lodging_input.periods:
        result.entitled = False
        result.not_entitled_reason = "no_lodging_input"
        return result

    # Filter to active periods (pattern_type != "none")
    active_periods = [p for p in lodging_input.periods if p.pattern_type != "none"]
    if not active_periods:
        result.entitled = False
        result.not_entitled_reason = "no_lodging_input"
        return result

    if not employment_periods:
        result.entitled = False
        result.not_entitled_reason = "no_lodging_input"
        return result

    # Monthly aggregation
    monthly_nights: dict[tuple[int, int], Decimal] = defaultdict(Decimal)
    monthly_rates: dict[tuple[int, int], Decimal] = {}

    for period in active_periods:
        if period.start is None or period.end is None:
            continue

        # Only days inside the employment, month by month (user decision 24.12.2026: no nights
        # in a break between employment periods)
        clips = [
            (part_start, part_end, year, month, working)
            for part_start, part_end in employed_ranges(period.start, period.end, employment_periods)
            for working in [weeks_with_work(part_start, part_end, daily_records)]
            for year, month in get_months_in_range(part_start, part_end)
        ]
        # Whole nights (user decision 09.12.2026): fractions are carried in chronological order
        # and a night is counted in the month where it completes; the period total is rounded down.
        cumulative = Decimal("0")
        counted = 0

        for part_start, part_end, year, month, working in clips:
            clipped_start, clipped_end, days_in_clip = clip_period_to_month(
                part_start, part_end, year, month
            )

            if days_in_clip <= 0:
                continue

            _, days_in_full_month = monthrange(year, month)
            month_key = (year, month)

            # Compute nights for this month based on pattern type
            # Use total_nights() to sum all visit groups
            nights_per_unit = total_nights(period)

            if period.pattern_type == "monthly":
                # Pro-rate the monthly nights to the clipped portion
                nights_this_month = Decimal(nights_per_unit) * (
                    Decimal(days_in_clip) / Decimal(days_in_full_month)
                )
            elif period.pattern_type == "weekly":
                weeks_in_clip = work_weeks_in(clipped_start, clipped_end, working)
                # Nights are entered per cycle block of cycle_weeks work weeks (user decision 09.12.2026);
                # home weeks are not work weeks, so they get no nights
                cycle_weeks = max(1, int(getattr(period, "cycle_weeks", 1) or 1))
                nights_this_month = Decimal(nights_per_unit) / Decimal(cycle_weeks) * weeks_in_clip
            else:
                nights_this_month = Decimal("0")

            cumulative += nights_this_month
            whole = int((cumulative + Decimal("1e-9")).to_integral_value(rounding=ROUND_FLOOR))
            monthly_nights[month_key] += Decimal(whole - counted)
            counted = whole

            # Get rate for this month (use first day of lodging in this month)
            if month_key not in monthly_rates:
                try:
                    monthly_rates[month_key] = get_rate(clipped_start)
                except ValueError:
                    # No rate found, use 0
                    monthly_rates[month_key] = Decimal("0")

    # Build monthly breakdown
    monthly_breakdown: list[MealAllowanceMonthlyBreakdown] = []
    grand_total_nights = Decimal("0")
    grand_total_value = Decimal("0")

    for month_key in sorted(monthly_nights.keys()):
        nights = monthly_nights[month_key]
        rate = monthly_rates.get(month_key, Decimal("0"))
        claim_amount = nights * rate

        monthly_breakdown.append(MealAllowanceMonthlyBreakdown(
            month=month_key,
            nights=nights,
            nightly_rate=rate,
            claim_amount=claim_amount,
        ))

        grand_total_nights += nights
        grand_total_value += claim_amount

    result.entitled = True
    result.not_entitled_reason = None
    result.monthly_breakdown = monthly_breakdown
    result.grand_total_nights = grand_total_nights
    result.grand_total_value = grand_total_value
    result.claim_before_deductions = grand_total_value

    return result
