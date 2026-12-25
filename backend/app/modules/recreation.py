"""Recreation pay (דמי הבראה) calculation module.

Calculates recreation pay entitlement per employment year.
See docs/skills/recreation/SKILL.md for complete documentation.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Callable

from app.utils.employment_breaks import split_continuous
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
    completes_waiting: bool = False  # the entitlement arises only when this year is completed


def payment_due(year: EmploymentYear, payment_months: tuple[int, int], ends_employment: bool) -> date:
    """The last day the year's recreation was to be paid on (SKILL §Payment Date): the end of the
    order's payment season (June-September) that began inside the year. A waiting year: not before it is
    completed. The end of the employment, when it came first or when no season began in the year."""
    first, last = payment_months
    seasons = [date(y, last, monthrange(y, last)[1]) for y in range(year.start.year, year.end.year + 1)
               if year.start <= date(y, first, 1) <= year.end]
    due = seasons[-1] if seasons else year.end
    if year.completes_waiting:
        due = max(due, year.end)
    return min(due, year.end) if ends_employment else due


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


def _employed_day_map(periods: list[EmploymentPeriod]) -> list[date]:
    """All employed dates of the periods, in order (each date once)."""
    days: set[date] = set()
    for ep in periods:
        d = ep.start
        while d <= ep.end:
            days.add(d)
            d += timedelta(days=1)
    return sorted(days)


def _years_by_continuous_employment(
    employment_periods: list[EmploymentPeriod],
    waiting_period: bool,
    seniority_basis: str,
    prior_industry_years: Decimal,
    waive_last: bool = False,
    full_last: bool = False,
) -> tuple[list[EmploymentYear], list[int], list[str]]:
    """Employment years of every continuous employment, with their table rows.

    Inside a continuous employment the break days are removed (a break counts for
    nothing): the years run on a "virtual" calendar that has only employed days, and
    each year is mapped back to its real first and last employed date. A partial last
    year = whole months of the virtual calendar ÷ 12. full_last: a last employment that did not
    complete its waiting year counts as a whole year (waive_last only).
    """
    years: list[EmploymentYear] = []
    rows: list[int] = []
    reasons: list[str] = []
    industry_months_before = 0  # whole months of earlier continuous employments
    number = 0
    groups = split_continuous(employment_periods)
    for gi, group in enumerate(groups):
        employed = _employed_day_map(group)
        v_start = employed[0]
        v_end = v_start + timedelta(days=len(employed) - 1)

        def real(v: date) -> date:
            return employed[(v - v_start).days]

        completed_year = v_end >= _add_years(v_start, 1) - timedelta(days=1)
        # waive_last: fired after 11+ months, the year presumed completed (§3 presumption,
        # user decision 17.12.2026, per-case toggle)
        if waiting_period and not completed_year and not (waive_last and gi == len(groups) - 1):
            reasons.append("תקופת העסקה פחות משנה")
        else:
            if seniority_basis == "industry":
                base_row = int(prior_industry_years + Decimal(industry_months_before) / Decimal("12"))
            else:
                base_row = 0
            y = 1
            cur = v_start
            while cur <= v_end:
                ideal_end = _add_years(cur, 1) - timedelta(days=1)
                actual_end = min(ideal_end, v_end)
                is_partial = actual_end < ideal_end and (completed_year or not full_last or gi < len(groups) - 1)
                whole = _count_whole_months(cur, actual_end, cur.day) if is_partial else 12  # from the year's own first day
                if whole == 0:
                    break
                number += 1
                years.append(EmploymentYear(
                    year_number=number,
                    start=real(cur),
                    end=real(actual_end),
                    is_partial=is_partial,
                    whole_months=whole,
                    completes_waiting=waiting_period and y == 1,
                ))
                rows.append(base_row + y)
                y += 1
                cur = _add_years(cur, 1)
        # Industry seniority keeps the earlier employment (never reset), not the break
        industry_months_before += _count_whole_months(v_start, v_end, v_start.day)
    return years, rows, reasons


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
    month cut by a break, has a diluted job scope and is left out. If no month of the
    year is whole, its months with employment are used, each month's scope ÷ the part of it in
    which the worker was employed (user decision 25.12.2026: always by the actual scope).
    """
    if not month_aggregates:
        return Decimal("1")  # Default to full scope if no data

    def month_bounds(ym: tuple[int, int]) -> tuple[date, date]:
        y, m = ym
        end = date(y + 1, 1, 1) if m == 12 else date(y, m + 1, 1)
        return date(y, m, 1), end - timedelta(days=1)

    def employed_part(ym: tuple[int, int]) -> Decimal:
        first, last = month_bounds(ym)
        days = {n for ep in employment_periods
                for n in range(max(ep.start, first).toordinal(), min(ep.end, last).toordinal() + 1)}
        return Decimal(len(days)) / Decimal(last.day)

    candidates, scopes = month_aggregates, {}
    if employment_periods:
        employed = [ma for ma in month_aggregates
                    if any(ep.start <= month_bounds(ma.month)[1] and ep.end >= month_bounds(ma.month)[0]
                           for ep in employment_periods)]
        whole = [ma for ma in employed if _is_fully_employed(*month_bounds(ma.month), employment_periods)]
        in_year = [ma for ma in whole if month_bounds(ma.month)[0] <= year_end and month_bounds(ma.month)[1] >= year_start]
        candidates = in_year or employed or month_aggregates
        if not in_year:
            scopes = {ma.month: min(ma.job_scope / employed_part(ma.month), Decimal("1")) for ma in employed}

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
            weighted_sum += weight * scopes.get(ma.month, ma.job_scope)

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


def _last_group_short(employment_periods: list[EmploymentPeriod]) -> bool:
    """The last continuous employment is shorter than a year (the waiver was used)."""
    group = split_continuous(employment_periods)[-1]
    employed = _employed_day_map(group)
    v_start = employed[0]
    v_end = v_start + timedelta(days=len(employed) - 1)
    return v_end < _add_years(v_start, 1) - timedelta(days=1)


def _temp_periods(employment_periods: list[EmploymentPeriod], temp_months: int) -> list[list[date]]:
    """Agriculture/gardening §32(ד): [first day, first permanent day] of every continuous employment.

    By the definition of a break (seniority/SKILL.md §Break Between Employment Periods): the months are
    employed time, so a break of up to 6 months is not counted in them, and a longer one starts them again."""
    out = []
    for group in split_continuous(employment_periods):
        employed = _employed_day_map(group)
        n = (_add_months(employed[0], temp_months) - employed[0]).days
        out.append([employed[0], employed[n] if n < len(employed) else employed[-1] + timedelta(days=1)])
    return out


def _drop_temp_months(
    years: list[EmploymentYear], rows: list[int], temp_months: int, temp_periods: list[list[date]],
) -> tuple[list[EmploymentYear], list[int]]:
    """The first year of every continuous employment loses its temporary months; the rest of it is a
    partial year (nothing when it has no more than those months)."""
    permanent_from = {start: end for start, end in temp_periods}
    kept_years, kept_rows = [], []
    for year, row in zip(years, rows):
        if year.start in permanent_from:
            whole = year.whole_months - temp_months
            if whole <= 0:
                continue
            year = EmploymentYear(year_number=year.year_number, start=permanent_from[year.start], end=year.end,
                                  is_partial=True, whole_months=whole)
        kept_years.append(year)
        kept_rows.append(row)
    return kept_years, kept_rows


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
    waive_last_waiting: bool = False,
    full_waived_year: bool = False,
    temp_months: int = 0,
    payment_months: tuple[int, int] = (6, 9),
    paid_monthly: Callable[[date, date], bool] | None = None,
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
        waive_last_waiting: the last continuous employment needs no waiting year (fired
            after 11+ months, the §3 presumption; per-case toggle, SKILL §Dismissal Near a Year)
        full_waived_year: with waive_last_waiting, that first year is a whole year: fired without
            notice in kind (compensation, user decision 25.12.2026); else its whole months ÷ 12
        temp_months: agriculture/gardening §32(ד): the first N months are temporary work (paid
            as a share of the wage by the pipeline), recreation days start after them
        payment_months: the order's payment season, first and last month
        paid_monthly: whether a year (start, end) was paid with every wage (cleaning, hourly)

    Returns:
        RecreationResult with all calculation details
    """
    result = RecreationResult(industry=industry, seniority_basis=seniority_basis)

    if not employment_periods:
        result.entitled = False
        result.not_entitled_reason = "אין תקופות העסקה"
        return result

    # Steps 1–3 per continuous employment (recreation/SKILL.md §Breaks, user decisions
    # 10.12.2026): a break counts for nothing, so years are measured in employed time;
    # a break longer than 6 months resets seniority at this employer (new waiting year,
    # table row from 1). Industry seniority is never reset.
    employment_years, seniority_rows, reasons = _years_by_continuous_employment(
        employment_periods, waiting_period, seniority_basis, total_seniority_years,
        waive_last=waive_last_waiting, full_last=waive_last_waiting and waiting_period and full_waived_year,
    )
    result.near_year_presumption = bool(waive_last_waiting and waiting_period
                                        and _last_group_short(employment_periods))
    if temp_months:  # also in an employment of less than a month: 3% for every month that starts in it
        result.temp_periods = _temp_periods(employment_periods, temp_months)
        employment_years, seniority_rows = _drop_temp_months(
            employment_years, seniority_rows, temp_months, result.temp_periods)
    if not employment_years:
        result.entitled = False
        result.not_entitled_reason = reasons[0] if reasons else "תקופת העסקה פחות משנה"
        return result

    result.entitled = True

    # Get all effective dates for segments computation
    all_effective_dates = get_all_effective_dates(industry) if get_all_effective_dates else []

    last_days = {max(p.end for p in group) for group in split_continuous(employment_periods)}

    # Step 3-8: Calculate for each employment year
    grand_total_days = Decimal("0")
    grand_total_value = Decimal("0")

    # Track if we fell back to general industry
    industry_fallback_used = False

    for emp_year, seniority_for_year in zip(employment_years, seniority_rows):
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
            payment_due=None if paid_monthly and paid_monthly(emp_year.start, emp_year.end)
            else payment_due(emp_year, payment_months, emp_year.end in last_days),
        )
        result.years.append(year_data)

    result.industry_fallback_used = industry_fallback_used
    result.grand_total_days = grand_total_days
    result.grand_total_value = grand_total_value

    return result
