"""Annual vacation (חופשה שנתית) calculation module.

See docs/skills/vacation/SKILL.md for full specification.

Key concepts:
- Calendar year based (not employment year)
- Seniority basis differs by industry (employer vs industry)
- Week type affects base days (5-day vs 6-day)
- Partial years are prorated by actual work days
- Construction has special age-55 rules
- A worker under 18 gets at least 18 calendar days (Youth Labour Law §27)
"""

from datetime import date, timedelta
from decimal import Decimal

from ..ssot import (
    VacationResult,
    VacationYearData,
    VacationWeekTypeSegment,
    VacationSeniorityPart,
    EmploymentPeriod,
    WorkPattern,
    PeriodMonthRecord,
    SalaryType,
    SeniorityTotals,
)
from ..utils.age import date_of_age
from ..utils.employment_breaks import split_continuous
from ..utils.whole_days import whole_days
from .vacation_weeks import (
    _five_day_share, _get_pattern_for_date, _is_override_pattern, _is_pattern_work_date, _override_work_day_density,
    _week_work_days, employed_patterns, week_types,
)
from .vacation_tables import VACATION_DAYS_TABLES, _lookup_base_days  # noqa: F401  (the table is quoted by the export)


# Hebrew month names for partial_description
HEBREW_MONTHS = [
    "", "ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני",
    "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"
]


def _is_six_day_week(work_days: list[int]) -> bool:
    """Check if work pattern is 6-day (includes Friday, index 5)."""
    return 5 in work_days


def _add_days(d: date, days: int) -> date:
    """Add days to a date, handling month/year boundaries."""
    from datetime import timedelta
    return d + timedelta(days=days)


def _compute_week_type_segments(
    year: int,
    year_start: date,
    year_end: date,
    work_patterns: list[WorkPattern],
    industry: str,
    seniority_years: int,
    is_55_plus: bool,
    employer_seniority_years: int | None = None,
    is_minor: bool = False,
) -> list[VacationWeekTypeSegment]:
    """Compute week type segments.

    Each ISO week is classified as 5-day or 6-day by counting the distinct
    work days in that week across all active patterns (overtime skill §Stage 3).
    A week is included in year Y if its Sunday falls within [year_start, year_end].
    """
    from collections import defaultdict

    if not work_patterns:
        return []

    # Find first Sunday on or before year_start
    days_back = (year_start.weekday() + 1) % 7
    first_sunday = year_start - timedelta(days=days_back)

    week_counts: dict[str, int] = defaultdict(int)
    week_sundays: dict[str, list[date]] = defaultdict(list)

    for sunday, wt in week_types(year_start, year_end, work_patterns):
        week_counts[wt] += 1
        week_sundays[wt].append(sunday)

    if not week_counts:
        # The year part has no Sunday (less than a week, e.g. employment ended on a
        # Wednesday of the first week of January): classify the week it falls in, so the
        # worked days still get their share (user decision 10.12.2026).
        wt = "six_day" if _week_work_days(first_sunday, work_patterns) > 5 else "five_day"
        base_days = _lookup_base_days(
            industry, seniority_years, wt, is_55_plus, employer_seniority_years, is_minor,
        )
        return [VacationWeekTypeSegment(
            segment_start=year_start,
            segment_end=year_end,
            week_type=wt,
            weeks_count=Decimal("1"),
            weight=Decimal("1"),
            base_days=base_days,
            weighted_days=Decimal(str(base_days)),
        )]

    total_weeks = sum(week_counts.values())

    total_dec = Decimal(str(total_weeks))

    segments = []
    for wt in week_counts:
        count = week_counts[wt]
        sundays = week_sundays[wt]
        seg_start = max(sundays[0], year_start)
        seg_end = min(sundays[-1] + timedelta(days=6), year_end)
        weight = Decimal(str(count)) / total_dec
        base_days = _lookup_base_days(
            industry, seniority_years, wt, is_55_plus, employer_seniority_years, is_minor,
        )
        segments.append(VacationWeekTypeSegment(
            segment_start=seg_start,
            segment_end=seg_end,
            week_type=wt,
            weeks_count=Decimal(str(count)),
            weight=weight,
            base_days=base_days,
            weighted_days=weight * Decimal(str(base_days)),
        ))

    return segments


def _calendar_year_index(months_before_year: int) -> int:
    """Which work year this calendar year is (law §1: a work year starts on 1 January; §3(a)
    counts "the first year", "the sixth year"…). The calendar year in which work began, even
    partly, is year 1, and every later calendar year with work adds one (user decision
    11.12.2026, Nevo: started 1.6.2020 → 2025 is the sixth year, all of it). With months
    worked before the year counted once each: any part of a year before → one more year.
    A break counts for nothing, as in seniority generally (user 12.12.2026): months worked on
    both sides of a break up to 6 months add up, so a seasonal worker gains by months worked.
    """
    return -(-months_before_year // 12) + 1


def _seniority_starts(
    year_start: date,
    year_end: date,
    months: list[tuple[int, int]],
    industry_months: int,
    employer_months: int,
    reset: date | None,
    uses_industry_seniority: bool,
) -> list[tuple[date, int, int]]:
    """Where the seniority changes inside a calendar year.

    months: the months worked in the year (sorted). industry_months / employer_months: months
    worked before the year (industry incl. prior seniority; employer since the last reset).
    The seniority is counted in calendar years (law §1, §3(a); user decision 11.12.2026), so it
    never rises inside a year. reset: a break longer than 6 months restarts employer seniority
    on that date (the only split).
    Answers [(part start, seniority years, employer seniority years)], the first at year_start;
    only dates where one of the two values changes.
    """
    def years(ind: int, emp: int) -> tuple[int, int]:
        return (_calendar_year_index(ind if uses_industry_seniority else emp), _calendar_year_index(emp))

    out = [(year_start, *years(industry_months, employer_months))]
    ind, emp = industry_months, employer_months
    for y, m in months:
        if reset is not None and (y, m) == (reset.year, reset.month):
            emp = 0
            if reset > year_start:
                out.append((reset, *years(ind, 0)))
        ind += 1
        emp += 1
    merged: list[tuple[date, int, int]] = []
    for st in out:  # same date: the later state wins; no change: no new part
        if merged and merged[-1][0] == st[0]:
            merged[-1] = st
        elif not merged or merged[-1][1:] != st[1:]:
            merged.append(st)
    return merged


def _days_text(days: Decimal) -> str:
    """For display only: 200, 166.67."""
    return f"{days:.2f}".rstrip("0").rstrip(".")


def _compute_partial_description(year: int, year_start: date, year_end: date) -> str:
    """Generate Hebrew description for partial year."""
    jan1 = date(year, 1, 1)
    dec31 = date(year, 12, 31)

    start_month = year_start.month
    end_month = year_end.month

    if year_start == jan1 and year_end == dec31:
        return ""  # Full year

    months_count = end_month - start_month + 1
    start_name = HEBREW_MONTHS[start_month]
    end_name = HEBREW_MONTHS[end_month]

    if start_month == end_month:
        return f"חודש {start_name}"
    else:
        return f"{months_count} חודשים ({start_name}–{end_name})"


def _get_pattern_for_full_year(
    d: date,
    work_patterns: list[WorkPattern],
) -> WorkPattern | None:
    """Find work pattern for a date, extrapolating outside employment.

    For full-year calculations, we need to determine what pattern would apply
    even for dates outside the actual employment period:
    - If date is before all patterns: use the earliest pattern
    - If date is after all patterns: use the latest pattern
    - If date is within a pattern: use that pattern
    """
    if not work_patterns:
        return None

    # First, check if date falls within any pattern
    for wp in work_patterns:
        if wp.start and wp.end and wp.start <= d <= wp.end:
            return wp

    # Sort patterns by start date
    sorted_patterns = sorted(
        [wp for wp in work_patterns if wp.start],
        key=lambda wp: wp.start
    )

    if not sorted_patterns:
        return None

    earliest = sorted_patterns[0]
    latest = sorted_patterns[-1]

    # Date is before all patterns - use earliest
    if earliest.start and d < earliest.start:
        return earliest

    # Date is after all patterns - use latest
    if latest.end and d > latest.end:
        return latest

    # Date falls in a gap between patterns - use the pattern that ends before this date
    for wp in reversed(sorted_patterns):
        if wp.end and wp.end < d:
            return wp

    return earliest


def _is_employed(d: date, employment_periods: list[EmploymentPeriod]) -> bool:
    return any(ep.start and ep.end and ep.start <= d <= ep.end for ep in employment_periods)


def _has_gap_in_range(start: date, end: date, employment_periods: list[EmploymentPeriod]) -> bool:
    """True if some day in [start, end] falls outside every employment period."""
    current = start
    while current <= end:
        if not _is_employed(current, employment_periods):
            return True
        current = _add_days(current, 1)
    return False


def _count_work_days_in_year(
    year: int,
    year_start: date,
    year_end: date,
    work_patterns: list[WorkPattern],
    employment_periods: list[EmploymentPeriod],
) -> tuple[int, int]:
    """Count actual work days and theoretical full-year work days.

    Returns:
        (actual_work_days, full_year_work_days)

    The numerator (actual_days) counts work days within the employment periods
    (gaps between periods are not counted).
    The denominator (full_year_days) counts work days for the entire calendar year,
    extrapolating patterns to dates outside employment.
    """
    actual_days = 0
    full_year_days = 0

    jan1 = date(year, 1, 1)
    dec31 = date(year, 12, 31)

    current = jan1
    while current <= dec31:
        # For full_year_days: extrapolate patterns to cover entire year
        pattern = _get_pattern_for_full_year(current, work_patterns)
        if (pattern and _is_override_pattern(pattern)
                and not (pattern.start <= current <= pattern.end)):
            # outside a cyclic/statistical pattern's span: its average share of work days
            full_year_days += _override_work_day_density(pattern)
        # work_days use 0=Sunday; Python weekday() uses 0=Monday
        elif pattern and _is_pattern_work_date(pattern, current):
            full_year_days += 1
            # For actual_days: only count within an employment period
            if year_start <= current <= year_end and _is_employed(current, employment_periods):
                actual_days += 1
        current = _add_days(current, 1)

    return actual_days, full_year_days


def _months_worked(
    year: int,
    period_month_records: list[PeriodMonthRecord],
    work_patterns: list[WorkPattern],
    employment_periods: list[EmploymentPeriod],
) -> set[tuple[int, int]]:
    """The year's months with a work day of the pattern (a holiday that removed it counts), as the
    seniority module counts them."""
    worked = set()
    for month in {pmr.month for pmr in period_month_records if pmr.month[0] == year}:
        day = date(*month, 1)
        while (day.year, day.month) == month and month not in worked:
            pattern = _get_pattern_for_date(day, work_patterns)
            if pattern and _is_pattern_work_date(pattern, day) and _is_employed(day, employment_periods):
                worked.add(month)
            day = _add_days(day, 1)
    return worked


# Annual Leave Law §3(ב)-(ג): work days that give the full vacation of a year
LAW_FULL_YEAR_DAYS = 200   # the relationship lasted the whole year
LAW_PART_YEAR_DAYS = 240   # the relationship lasted part of the year
# Both thresholds assume a six-day week: a five-day week takes off a sixth (user decision
# 22.12.2026; ע"ע 44382-04-13). A shorter work week keeps them as they are.


def _full_year_threshold(whole_year: bool, five_day_share: Decimal) -> Decimal:
    """Work days that give the full vacation of the year. Never rounded (200 less a sixth = 166.67)."""
    days = Decimal(LAW_FULL_YEAR_DAYS if whole_year else LAW_PART_YEAR_DAYS)
    return days * (6 - five_day_share) / 6


def _termination_daily_salary(period_month_records: list[PeriodMonthRecord]) -> Decimal:
    """The daily vacation pay had the worker gone on vacation on his last day (§13 → §10):
    a monthly-paid worker = the daily salary of the last month (§10(ב)(1)); any other = the
    average daily salary of the last three months worked (the quarter before, §10(ב)(2)),
    weighted by work days."""
    worked = [p for p in period_month_records if p.salary_daily and (p.work_days_count or 0) > 0]
    if not worked:
        return Decimal("0")
    months = sorted({p.month for p in worked})
    last = months[-1]
    last_recs = [p for p in worked if p.month == last]
    if all(p.salary_input_type == SalaryType.MONTHLY for p in last_recs):
        use = last_recs
    else:
        use = [p for p in worked if p.month in months[-3:]]
    days = sum((Decimal(str(p.work_days_count)) for p in use), Decimal("0"))
    return sum((p.salary_daily * Decimal(str(p.work_days_count)) for p in use), Decimal("0")) / days


def compute_vacation(
    employment_periods: list[EmploymentPeriod],
    work_patterns: list[WorkPattern],
    period_month_records: list[PeriodMonthRecord],
    industry: str,
    seniority_totals: SeniorityTotals,
    birth_year: int | None = None,
    right_toggles: dict | None = None,
    employer_resets: list[date] | None = None,
    birthday: date | None = None,
) -> VacationResult:
    """Compute annual vacation entitlement.

    See docs/skills/vacation/SKILL.md for full specification.
    """
    # Check if vacation is enabled
    if right_toggles and right_toggles.get("vacation", {}).get("enabled") is False:
        return VacationResult(entitled=False)

    # Determine seniority basis
    # Cleaning: seniority "at the employer or at the workplace" (order 2014 §15, user
    # decision 11.12.2026) → employer; construction only by industry seniority
    uses_industry_seniority = industry == "construction"
    seniority_basis = "industry" if uses_industry_seniority else "employer"

    # Find employment date range
    if not employment_periods:
        return VacationResult(entitled=False)

    emp_start = min(ep.start for ep in employment_periods if ep.start)
    emp_end = max(ep.end for ep in employment_periods if ep.end)

    if not emp_start or not emp_end:
        return VacationResult(entitled=False)

    # Get prior seniority for industry-based calculation
    prior_months = seniority_totals.prior_seniority_months if seniority_totals else 0

    # Compute years
    years: list[VacationYearData] = []
    grand_total_days = Decimal("0")
    grand_total_value = Decimal("0")

    # Track months worked at the defendant: in total (industry seniority, never reset) and
    # since the last reset (employer seniority: a break longer than 6 months restarts it,
    # user decision 10.12.2026, seniority/SKILL.md)
    defendant_months_before_year = 0
    employer_months_before_year = 0
    resets = sorted(employer_resets or [])
    employments = split_continuous(employment_periods)
    termination_daily = _termination_daily_salary(period_month_records)
    adult_from = date_of_age(birthday, 18)
    # The weeks are counted inside the employment only: a pattern may run on over a break in it
    week_patterns = employed_patterns(work_patterns, employment_periods)

    for year in range(emp_start.year, emp_end.year + 1):
        jan1 = date(year, 1, 1)
        dec31 = date(year, 12, 31)

        # Determine effective year boundaries
        year_start = max(jan1, emp_start)
        year_end = min(dec31, emp_end)

        if year_start > year_end:
            continue

        # Check if partial year (late start, early end, or a gap inside the year)
        is_partial = (
            year_start != jan1 or year_end != dec31
            or _has_gap_in_range(year_start, year_end, employment_periods)
        )

        # Break longer than 6 months: employer seniority restarts at the reset date. With no
        # work earlier in the year, the whole year starts from employer seniority 1.
        reset_in_year = max((r for r in resets if year_start <= r <= year_end), default=None)
        split_at_reset = False
        if reset_in_year is not None:
            if reset_in_year > year_start and _count_work_days_in_year(
                year, year_start, _add_days(reset_in_year, -1), work_patterns, employment_periods,
            )[0] > 0:
                split_at_reset = True
            else:
                employer_months_before_year = 0

        # Compute seniority at start of year
        if uses_industry_seniority:
            # Industry seniority: prior + months worked at defendant before this year
            seniority_months = prior_months + defendant_months_before_year
        else:
            # Employer seniority: just months worked at defendant before this year
            seniority_months = employer_months_before_year

        seniority_years = _calendar_year_index(seniority_months)
        # Seniority at this employer, for the statutory floor (general table)
        employer_seniority_years = _calendar_year_index(employer_months_before_year)

        # Construction: check age 55
        age_at_year_start = None
        age_55_split = False
        is_55_plus = False

        if industry == "construction" and birth_year:
            age_at_year_start = year - birth_year
            age_55_date = date(birth_year + 55, 1, 1)

            if age_55_date <= jan1:
                # Already 55+ at start of year
                is_55_plus = True
            elif jan1 < age_55_date <= dec31:
                # Turns 55 during this year
                age_55_split = True
                # For simplicity, if turning 55 on Jan 1, use 55+ for full year
                if age_55_date == jan1:
                    is_55_plus = True
                    age_55_split = False

        # Under 18 (§Under 18): the higher of the youth days and the ordinary days, until the day
        # the worker turns 18; a year with that day inside it is split there (seniority_parts)
        is_minor = adult_from is not None and year_start < adult_from

        # Compute week type segments
        week_type_segments = _compute_week_type_segments(
            year, year_start, year_end, week_patterns,
            industry, seniority_years, is_55_plus, employer_seniority_years, is_minor,
        )
        youth_days_apply = is_minor and any(
            seg.base_days > _lookup_base_days(
                industry, seniority_years, seg.week_type, is_55_plus, employer_seniority_years)
            for seg in week_type_segments
        )

        # Compute weighted base days
        weighted_base_days = sum(
            seg.weighted_days for seg in week_type_segments
        )

        # Handle age 55 split for construction
        if age_55_split and birth_year:
            age_55_date = date(birth_year + 55, 1, 1)
            days_before = (age_55_date - year_start).days
            days_after = (year_end - age_55_date).days + 1
            total_days = days_before + days_after

            if total_days > 0:
                # Recompute with split
                # Under 55 portion
                segments_under = _compute_week_type_segments(
                    year, year_start, _add_days(age_55_date, -1), week_patterns,
                    industry, seniority_years, False, employer_seniority_years,
                )
                weighted_under = sum(seg.weighted_days for seg in segments_under)

                # 55+ portion
                segments_over = _compute_week_type_segments(
                    year, age_55_date, year_end, week_patterns,
                    industry, seniority_years, True, employer_seniority_years,
                )
                weighted_over = sum(seg.weighted_days for seg in segments_over)

                weight_before = Decimal(str(days_before)) / Decimal(str(total_days))
                weight_after = Decimal(str(days_after)) / Decimal(str(total_days))

                weighted_base_days = weight_before * weighted_under + weight_after * weighted_over

        # Compute partial fraction
        actual_days, full_year_days = _count_work_days_in_year(
            year, year_start, year_end, work_patterns, employment_periods
        )

        # Annual Leave Law §3(ב)-(ג) (user decision 17.12.2026, "לפי החוק"): the employment
        # relationship lasted the whole year (a break of up to 6 months inside it is unpaid leave, a
        # longer one ended it, 25.12.2026) → 200 work days
        # give the full days, fewer a share of days ÷ 200; only part of the year → 240.
        # In a five-day week a sixth less (user decision 22.12.2026), by the share of such weeks.
        five_day_share = _five_day_share(year_start, year_end, week_patterns)
        threshold = _full_year_threshold(
            any(g[0].start <= jan1 and max(p.end for p in g) >= dec31 for g in employments), five_day_share)
        law_fraction = (Decimal("1") if actual_days >= threshold
                        else Decimal(actual_days) / threshold)
        partial_fraction = law_fraction if (is_partial or law_fraction < 1) else None
        if partial_fraction is not None:
            is_partial = True

        # Seniority change inside the year (user decision 11.12.2026, §Seniority Change Within a
        # Year): the year is split where the seniority rises (12 more months worked) or restarts
        # (break longer than 6 months, after work earlier in the year); each part takes the days
        # of its own seniority, the parts weighted by their actual work days.
        # Distinct months: a month split into several PMRs counts once. A month of the employment
        # without a single work day (it began on a day off, on the 31st) is not a month worked
        year_months = sorted(_months_worked(year, period_month_records, work_patterns, employment_periods))
        starts = _seniority_starts(
            year_start, year_end, year_months, prior_months + defendant_months_before_year,
            employer_months_before_year, reset_in_year if split_at_reset else None, uses_industry_seniority,
        )
        turns_18 = adult_from if is_minor and adult_from <= year_end else None
        if turns_18 and youth_days_apply and all(st[0] != turns_18 for st in starts):
            active = max((st for st in starts if st[0] <= turns_18), key=lambda st: st[0])
            starts = sorted(starts + [(turns_18, active[1], active[2])], key=lambda st: st[0])
        seniority_parts: list[VacationSeniorityPart] = []
        if len(starts) > 1:
            age_55_date = date(birth_year + 55, 1, 1) if age_55_split and birth_year else None
            if age_55_date and all(st[0] != age_55_date for st in starts):
                active = max((st for st in starts if st[0] <= age_55_date), key=lambda st: st[0])
                starts = sorted(starts + [(age_55_date, active[1], active[2])], key=lambda st: st[0])
            share = partial_fraction if partial_fraction is not None else Decimal("1")
            rows = []
            for i, (p_start, sen, emp_sen) in enumerate(starts):
                p_end = _add_days(starts[i + 1][0], -1) if i + 1 < len(starts) else year_end
                wd = _count_work_days_in_year(year, p_start, p_end, work_patterns, employment_periods)[0]
                p55 = is_55_plus or bool(age_55_date and p_start >= age_55_date)
                base = sum((g.weighted_days for g in _compute_week_type_segments(
                    year, p_start, p_end, week_patterns, industry, sen, p55, emp_sen,
                    adult_from is not None and p_start < adult_from)), Decimal("0"))
                rows.append((p_start, p_end, sen, wd, base))
            total_wd = sum(r[3] for r in rows)
            if total_wd > 0:
                weighted_base_days = Decimal("0")
                for p_start, p_end, sen, wd, base in rows:
                    w = Decimal(wd) / Decimal(total_wd)
                    weighted_base_days += w * base
                    seniority_parts.append(VacationSeniorityPart(
                        part_start=p_start, part_end=p_end, seniority_years=sen, work_days=wd,
                        fraction=w * share, weighted_base_days=base, entitled_days=base * w * share,
                    ))

        # Compute entitled days; a proportional share drops the part of a day (§3(ב)(2), (ג)(2):
        # "חלק של יום חופשה לא יובא במנין")
        entitled_days = weighted_base_days * (partial_fraction if partial_fraction is not None else Decimal("1"))
        if partial_fraction is not None and partial_fraction < 1:
            entitled_days = whole_days(entitled_days)

        # Redemption (§13, user decision 17.12.2026): every unused day is worth the vacation pay
        # due had the worker gone on vacation on the day he stopped working: the daily salary at
        # termination, for every year
        avg_daily_salary = termination_daily

        # Compute year value
        year_value = entitled_days * avg_daily_salary

        # Build year data
        year_data = VacationYearData(
            year=year,
            year_start=year_start,
            year_end=year_end,
            is_partial=is_partial,
            partial_fraction=partial_fraction,
            work_days=actual_days,
            full_year_threshold=threshold,
            five_day_share=five_day_share,
            partial_description=(
                f"{_compute_partial_description(year, year_start, year_end)}: "
                f"{actual_days} ימי עבודה (מלוא החופשה מ-{_days_text(threshold)} ימים)"
                if is_partial else ""
            ),
            seniority_years=seniority_years,
            age_at_year_start=age_at_year_start,
            age_55_split=age_55_split,
            is_55_plus=is_55_plus,
            youth_days=youth_days_apply,
            turned_18=turns_18 if youth_days_apply else None,
            week_type_segments=week_type_segments,
            seniority_parts=seniority_parts,
            weighted_base_days=weighted_base_days,
            entitled_days=entitled_days,
            avg_daily_salary=avg_daily_salary,
            year_value=year_value,
        )

        years.append(year_data)
        grand_total_days += entitled_days
        grand_total_value += year_value

        # Update employer months for next year
        # Count months worked in this year at defendant
        defendant_months_before_year += len(year_months)
        if reset_in_year is not None:
            # Employer seniority restarts at the reset: only the months from it on count
            r = reset_in_year
            employer_months_before_year = sum(1 for m in year_months if m >= (r.year, r.month))
        else:
            employer_months_before_year += len(year_months)

    return VacationResult(
        entitled=True,
        industry=industry,
        seniority_basis=seniority_basis,
        years=years,
        grand_total_days=grand_total_days,
        grand_total_value=grand_total_value,
    )


# =============================================================================
# §Used Days — optional deduction of days already used (Phase 3)
# =============================================================================

USED_DAYS_ORDERS = ("claim_period_only", "oldest_first")  # first = default


def apply_used_days(
    vacation: VacationResult,
    used_days_total: Decimal | None,
    order: str = "claim_period_only",
) -> VacationResult:
    """Deduct a total number of used vacation days and fill claimable days/values.

    Runs after the limitation step has set claimable_fraction on every year.
    Each year is split into two buckets, in time order:
      barred part    = entitled_days × (1 − claimable_fraction)
      claimable part = entitled_days × claimable_fraction
    Used days consume buckets from the oldest:
      "claim_period_only" — claimable buckets only (default)
      "oldest_first"      — all buckets (time-barred ones included)
    used_days_total None = deduction off: every entitled day is claimed.
    See docs/skills/vacation/SKILL.md §Used Days.
    """
    if order not in USED_DAYS_ORDERS:
        order = "claim_period_only"
    deduct = used_days_total is not None
    remaining = max(Decimal("0"), used_days_total) if deduct else Decimal("0")

    vacation.deduct_used_days = deduct
    vacation.used_days_order = order if deduct else ""
    vacation.used_days_input = remaining

    total_used = Decimal("0")
    total_used_value = Decimal("0")
    total_net_days = Decimal("0")
    total_net_value = Decimal("0")
    total_claimable_days = Decimal("0")

    for y in sorted(vacation.years, key=lambda yd: yd.year):
        fraction = y.claimable_fraction if y.claimable_fraction is not None else Decimal("1")
        claimable_part = y.entitled_days * fraction
        barred_part = y.entitled_days - claimable_part

        used_from_barred = Decimal("0")
        if order == "oldest_first":
            used_from_barred = min(remaining, barred_part)
            remaining -= used_from_barred
        used_from_claimable = min(remaining, claimable_part)
        remaining -= used_from_claimable

        y.used_days_applied = used_from_barred + used_from_claimable
        y.used_days_value = y.used_days_applied * y.avg_daily_salary
        y.net_days = y.entitled_days - y.used_days_applied
        y.net_value = y.net_days * y.avg_daily_salary
        y.claimable_days = claimable_part - used_from_claimable
        y.claimable_value = y.claimable_days * y.avg_daily_salary

        total_used += y.used_days_applied
        total_used_value += y.used_days_value
        total_net_days += y.net_days
        total_net_value += y.net_value
        total_claimable_days += y.claimable_days

    vacation.grand_total_used_days = total_used
    vacation.grand_total_used_value = total_used_value
    vacation.used_days_unallocated = remaining
    vacation.grand_total_net_days = total_net_days
    vacation.grand_total_net_value = total_net_value
    vacation.claimable_total_days = total_claimable_days
    return vacation
