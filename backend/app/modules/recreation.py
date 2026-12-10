"""Recreation pay (דמי הבראה) calculation module.

Calculates recreation pay entitlement per employment year.
See docs/skills/recreation/SKILL.md for complete documentation.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Callable

from app.ssot import (
    RecreationResult,
    RecreationYearData,
    RecreationDayValueSegment,
    EmploymentPeriod,
    MonthAggregate,
)


@dataclass
class EmploymentYear:
    """Internal representation of an employment year."""
    year_number: int
    start: date
    end: date
    is_partial: bool
    whole_months: int  # Number of whole months (for partial year)


def _add_years(d: date, years: int) -> date:
    """Add years to a date, handling leap years."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        # Feb 29 in a non-leap year -> Feb 28
        return d.replace(year=d.year + years, day=28)


def _count_whole_months(start: date, end: date, employment_start_day: int) -> int:
    """Count whole months from start to end.

    A month counts only if fully completed from the day-of-month of employment start.
    This matches the seniority module's month-counting logic.
    """
    if end < start:
        return 0

    months = 0
    cursor_year = start.year
    cursor_month = start.month

    while True:
        # The "completion date" for this month is the employment_start_day
        # If employment started on day 15, the month completes on day 15 of the next month

        # Move to next month
        if cursor_month == 12:
            next_year = cursor_year + 1
            next_month = 1
        else:
            next_year = cursor_year
            next_month = cursor_month + 1

        # Find the completion date in the next month
        try:
            completion_date = date(next_year, next_month, employment_start_day)
        except ValueError:
            # Day doesn't exist in this month (e.g., 31 in a 30-day month)
            # Use last day of month
            if next_month == 12:
                completion_date = date(next_year + 1, 1, 1) - timedelta(days=1)
            else:
                completion_date = date(next_year, next_month + 1, 1) - timedelta(days=1)

        # `end` is the last day worked (inclusive): the month is complete when the
        # worker reaches the day before the completion date (1.1–30.6 = 6 months).
        if completion_date <= end + timedelta(days=1):
            months += 1
            cursor_year = next_year
            cursor_month = next_month
        else:
            break

        # Safety check to avoid infinite loop
        if cursor_year > end.year + 1:
            break

    return months


def _add_months(d: date, months: int) -> date:
    """Add months to a date, clamping the day to the target month's length."""
    total = d.month - 1 + months
    year, month = d.year + total // 12, total % 12 + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, min(d.day, day))
        except ValueError:
            continue
    return date(year, month, 28)


def _is_fully_employed(start: date, end: date, employment_periods: list[EmploymentPeriod]) -> bool:
    """True if every day in [start, end] is inside some employment period."""
    current = start
    while current <= end:
        if not any(ep.start <= current <= ep.end for ep in employment_periods):
            return False
        current += timedelta(days=1)
    return True


def _count_employed_months(
    year_start: date,
    months_in_year: int,
    employment_periods: list[EmploymentPeriod],
) -> int:
    """Count the whole months of an employment year that were actually worked.

    A month of the employment year counts only if the worker was employed for all of it,
    so months that fall in a gap between employment periods are not counted.
    """
    count = 0
    for i in range(months_in_year):
        slot_start = _add_months(year_start, i)
        slot_end = _add_months(year_start, i + 1) - timedelta(days=1)
        if _is_fully_employed(slot_start, slot_end, employment_periods):
            count += 1
    return count


def _compute_employment_years(
    employment_start: date,
    employment_end: date,
    employment_periods: list[EmploymentPeriod] | None = None,
) -> list[EmploymentYear]:
    """Compute employment years from start to end date.

    Employment years are defined from the employment start date:
    - Year 1: [start, start + 1 year)
    - Year 2: [start + 1 year, start + 2 years)
    - ...
    - Year N: [start + (N−1) years, min(end, start + N years))

    A year that spans a gap between employment periods is partial: it counts only
    the whole months actually worked (e.g. 4 worked months → 4/12).

    Note: A partial year with 0 whole months is not included.
    """
    years = []
    year_number = 1
    current_start = employment_start

    while current_start <= employment_end:
        # Calculate the ideal end of this employment year
        year_end_ideal = _add_years(current_start, 1) - timedelta(days=1)

        # Actual end is the minimum of ideal end and employment end
        year_end_actual = min(year_end_ideal, employment_end)

        # Check if this is a partial year
        is_partial = year_end_actual < year_end_ideal

        # Count whole months for partial year
        whole_months = 12  # Full year
        if is_partial:
            whole_months = _count_whole_months(
                current_start,
                year_end_actual,
                employment_start.day
            )
            # Skip years with 0 whole months (e.g., employment ends on anniversary)
            if whole_months == 0:
                break

        # Exclude months that fall in a gap between employment periods
        if employment_periods and len(employment_periods) > 1:
            employed_months = _count_employed_months(current_start, whole_months, employment_periods)
            if employed_months < whole_months:
                is_partial = True
                whole_months = employed_months

        if whole_months > 0:
            years.append(EmploymentYear(
                year_number=year_number,
                start=current_start,
                end=year_end_actual,
                is_partial=is_partial,
                whole_months=whole_months,
            ))

        # Move to next year
        year_number += 1
        current_start = _add_years(current_start, 1)

    return years


def _compute_avg_scope_for_year(
    year_start: date,
    year_end: date,
    month_aggregates: list[MonthAggregate],
    employment_periods: list[EmploymentPeriod] | None = None,
) -> Decimal:
    """Compute weighted average job scope for an employment year.

    Uses month_aggregates to get job_scope per month, weighted by the
    fraction of each month that falls within the employment year.

    Only months in which the worker was employed every day count (user decision
    10.12.2026, recreation/SKILL.md §Step 5): a first or last partial month, or a
    month cut by a break, has a diluted job scope and is left out. If no month is
    whole, all months with employment are used.
    """
    if not month_aggregates:
        return Decimal("1")  # Default to full scope if no data

    def month_bounds(ym: tuple[int, int]) -> tuple[date, date]:
        y, m = ym
        end = date(y + 1, 1, 1) if m == 12 else date(y, m + 1, 1)
        return date(y, m, 1), end - timedelta(days=1)

    candidates = month_aggregates
    if employment_periods:
        employed = [ma for ma in month_aggregates
                    if any(ep.start <= month_bounds(ma.month)[1] and ep.end >= month_bounds(ma.month)[0]
                           for ep in employment_periods)]
        whole = [ma for ma in employed if _is_fully_employed(*month_bounds(ma.month), employment_periods)]
        candidates = whole or employed or month_aggregates

    total_weight = Decimal("0")
    weighted_sum = Decimal("0")

    for ma in candidates:
        year, month = ma.month

        # Calculate month boundaries
        month_start = date(year, month, 1)
        if month == 12:
            month_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            month_end = date(year, month + 1, 1) - timedelta(days=1)

        # Calculate overlap with employment year
        overlap_start = max(month_start, year_start)
        overlap_end = min(month_end, year_end)

        if overlap_start <= overlap_end:
            # Calculate weight (days of overlap / days in month)
            overlap_days = (overlap_end - overlap_start).days + 1
            month_days = (month_end - month_start).days + 1
            weight = Decimal(overlap_days) / Decimal(month_days)

            total_weight += weight
            weighted_sum += weight * ma.job_scope

    if total_weight == 0:
        return Decimal("1")  # Default to full scope if no overlap

    return weighted_sum / total_weight


def _compute_segments(
    year_start: date,
    year_end: date,
    entitled_days: Decimal,
    industry: str,
    all_effective_dates: list[date],
    get_recreation_day_value: Callable[[date, str], tuple[Decimal, date]],
    employment_periods: list[EmploymentPeriod] | None = None,
) -> list[RecreationDayValueSegment]:
    """Compute day value segments for an employment year.

    Segments split the year at each effective_date change point. Each segment is weighted
    by the days the worker was EMPLOYED in it: a break in employment (unpaid leave) does not
    count toward the value split (user decision 09.12.2026).
    """
    # Find effective_dates that fall within (year_start, year_end]
    # We use > year_start because the year_start value is already covered
    split_dates = [d for d in all_effective_dates if year_start < d <= year_end]

    # Build segment boundaries: [year_start] + split_dates + [year_end + 1 day]
    # We use year_end + 1 to make the last segment inclusive of year_end
    boundaries = [year_start] + sorted(split_dates) + [year_end + timedelta(days=1)]

    total_days_in_year = (year_end - year_start).days + 1
    if total_days_in_year <= 0:
        return []

    def employed_days(a: date, b: date) -> int:
        if not employment_periods:
            return (b - a).days + 1
        return sum(
            max(0, (min(b, ep.end) - max(a, ep.start)).days + 1)
            for ep in employment_periods
        )

    total_employed = employed_days(year_start, year_end)

    segments = []
    for i in range(len(boundaries) - 1):
        seg_start = boundaries[i]
        seg_end_exclusive = boundaries[i + 1]
        # seg_end is inclusive (the day before seg_end_exclusive)
        seg_end = seg_end_exclusive - timedelta(days=1)

        # Get day value for this segment (lookup by segment start date)
        day_value, effective_date = get_recreation_day_value(seg_start, industry)

        # Calculate weight
        if total_employed > 0:
            weight = Decimal(employed_days(seg_start, seg_end)) / Decimal(total_employed)
        else:
            weight = Decimal((seg_end - seg_start).days + 1) / Decimal(total_days_in_year)

        # Calculate segment value
        segment_value = weight * entitled_days * day_value

        segments.append(RecreationDayValueSegment(
            segment_start=seg_start,
            segment_end=seg_end,
            day_value=day_value,
            day_value_effective_date=effective_date,
            weight=weight,
            segment_value=segment_value,
        ))

    # Merge consecutive segments with same day_value
    merged = []
    for seg in segments:
        if merged and merged[-1].day_value == seg.day_value:
            prev = merged[-1]
            merged[-1] = RecreationDayValueSegment(
                segment_start=prev.segment_start,
                segment_end=seg.segment_end,
                day_value=prev.day_value,
                day_value_effective_date=prev.day_value_effective_date,
                weight=prev.weight + seg.weight,
                segment_value=prev.segment_value + seg.segment_value,
            )
        else:
            merged.append(seg)
    return merged


def compute_recreation(
    employment_periods: list[EmploymentPeriod],
    total_seniority_years: Decimal,
    month_aggregates: list[MonthAggregate],
    industry: str,
    get_recreation_days: Callable[[str, int], int],
    get_recreation_day_value: Callable[[date, str], tuple[Decimal, date]],
    get_all_effective_dates: Callable[[str], list[date]] | None = None,
    waiting_period: bool = True,
    seniority_basis: str = "industry",
) -> RecreationResult:
    """Compute recreation pay entitlement.

    Args:
        employment_periods: List of employment periods
        total_seniority_years: Total industry seniority at employment start (decimal)
        month_aggregates: Monthly aggregates with job_scope
        industry: Industry identifier
        get_recreation_days: Function to look up recreation days by industry + seniority
        get_recreation_day_value: Function to look up day value by date + industry
        get_all_effective_dates: Function to get all effective dates for an industry
        waiting_period: Industry toggle. False → no 1-year waiting period (e.g. cleaning)
        seniority_basis: "industry" → prior industry seniority counts toward the table row;
            "employer" → only seniority at this employer (prior seniority ignored)

    Returns:
        RecreationResult with all calculation details
    """
    result = RecreationResult(industry=industry, seniority_basis=seniority_basis)

    if not employment_periods:
        result.entitled = False
        result.not_entitled_reason = "אין תקופות העסקה"
        return result

    # Get employment boundaries
    employment_start = min(ep.start for ep in employment_periods)
    employment_end = max(ep.end for ep in employment_periods)

    # Step 1: Check waiting period (1 full year) — only where the industry has one
    # A full year = 12 whole months fully employed, counted from the start date; a break
    # between periods counts nowhere (user decision 10.12.2026). Not a fixed 365 days:
    # 01.01–30.12 of a leap year is 365 days but not a full year.
    whole_months = 0
    slot = 0
    while _add_months(employment_start, slot) <= employment_end and whole_months < 12:
        slot_start = _add_months(employment_start, slot)
        slot_end = _add_months(employment_start, slot + 1) - timedelta(days=1)
        if slot_end <= employment_end and _is_fully_employed(slot_start, slot_end, employment_periods):
            whole_months += 1
        slot += 1
    if waiting_period and whole_months < 12:
        result.entitled = False
        result.not_entitled_reason = "תקופת העסקה פחות משנה"
        return result

    result.entitled = True

    # Step 2: Define employment years
    employment_years = _compute_employment_years(employment_start, employment_end, employment_periods)

    # Get all effective dates for segments computation
    all_effective_dates = get_all_effective_dates(industry) if get_all_effective_dates else []

    # Step 3-8: Calculate for each employment year
    grand_total_days = Decimal("0")
    grand_total_value = Decimal("0")

    # Seniority at employment start (floored to integer)
    seniority_at_start = int(total_seniority_years) if seniority_basis == "industry" else 0

    # Track if we fell back to general industry
    industry_fallback_used = False

    for emp_year in employment_years:
        # Step 3: Seniority for this year
        # Worker completing year Y has seniority Y (not Y-1)
        seniority_for_year = seniority_at_start + emp_year.year_number

        # Step 4: Table lookup for recreation days
        try:
            base_days = get_recreation_days(industry, seniority_for_year)
        except ValueError:
            # Fall back to general
            base_days = get_recreation_days("general", seniority_for_year)
            industry_fallback_used = True

        # Step 5: Calculate average scope for this year
        avg_scope = _compute_avg_scope_for_year(
            emp_year.start,
            emp_year.end,
            month_aggregates,
            employment_periods,
        )

        # Step 7: Calculate entitled days
        if emp_year.is_partial:
            partial_fraction = Decimal(emp_year.whole_months) / Decimal("12")
        else:
            partial_fraction = Decimal("1")

        entitled_days = Decimal(base_days) * partial_fraction * avg_scope

        # Step 6: Compute segments for day value
        segments = _compute_segments(
            emp_year.start,
            emp_year.end,
            entitled_days,
            industry,
            all_effective_dates,
            get_recreation_day_value,
            employment_periods,
        )

        # Calculate entitled_value as sum of segment values
        entitled_value = sum((seg.segment_value for seg in segments), Decimal("0"))

        # Add to totals
        grand_total_days += entitled_days
        grand_total_value += entitled_value

        # Create year data
        year_data = RecreationYearData(
            year_number=emp_year.year_number,
            year_start=emp_year.start,
            year_end=emp_year.end,
            is_partial=emp_year.is_partial,
            partial_fraction=partial_fraction if emp_year.is_partial else None,
            seniority_years=seniority_for_year,
            base_days=base_days,
            avg_scope=avg_scope,
            entitled_days=entitled_days,
            segments=segments,
            entitled_value=entitled_value,
        )
        result.years.append(year_data)

    result.industry_fallback_used = industry_fallback_used
    result.grand_total_days = grand_total_days
    result.grand_total_value = grand_total_value

    return result
