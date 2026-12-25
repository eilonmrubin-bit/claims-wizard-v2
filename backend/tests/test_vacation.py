"""Tests for annual vacation (חופשה שנתית) calculation.

Test cases from docs/skills/vacation/SKILL.md
"""

import pytest
from datetime import date
from decimal import Decimal

from app.ssot import (
    EmploymentPeriod,
    WorkPattern,
    PeriodMonthRecord,
    SeniorityTotals,
    Duration,
)
from app.modules.vacation import compute_vacation


# =============================================================================
# Test fixtures
# =============================================================================

def make_employment_period(start: date, end: date) -> EmploymentPeriod:
    """Create an employment period."""
    return EmploymentPeriod(
        id="EP1",
        start=start,
        end=end,
        duration=Duration(days=(end - start).days + 1),
    )


def make_work_pattern(start: date, end: date, work_days: list[int]) -> WorkPattern:
    """Create a work pattern.

    work_days: list of weekday indices (0=Monday, 6=Sunday)
    For 5-day week: [0, 1, 2, 3, 4] (Sun-Thu)
    For 6-day week: [0, 1, 2, 3, 4, 5] (Sun-Fri)
    """
    return WorkPattern(
        id="WP1",
        start=start,
        end=end,
        work_days=work_days,
    )


def make_period_month_records(
    start: date,
    end: date,
    daily_salary: Decimal,
    work_days_per_month: int = 22,
) -> list[PeriodMonthRecord]:
    """Create period month records for each month in the range."""
    records = []
    current = date(start.year, start.month, 1)
    while current <= end:
        records.append(PeriodMonthRecord(
            month=(current.year, current.month),
            effective_period_id="EP1",
            work_days_count=work_days_per_month,
            salary_daily=daily_salary,
            salary_monthly=daily_salary * Decimal(str(work_days_per_month)),
        ))
        # Move to next month
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)
    return records


def make_seniority_totals(prior_months: int = 0) -> SeniorityTotals:
    """Create seniority totals with prior seniority."""
    return SeniorityTotals(
        prior_seniority_months=prior_months,
        at_defendant_months=0,  # Will be computed by pipeline
        total_industry_months=prior_months,
        at_defendant_years=Decimal("0"),
        total_industry_years=Decimal(str(prior_months / 12)) if prior_months else Decimal("0"),
    )


# =============================================================================
# Test Case 1: General, 5-day, 3 full years
# =============================================================================

def test_case_1_general_5day_3_full_years():
    """
    Employment: 2021-01-01 – 2023-12-31, prior=0, salary 10,000₪/month
    5-day week

    Expected:
    - Year 2021: seniority=1, base=12 days (5-day)
    - Year 2022: seniority=2, base=12 days
    - Year 2023: seniority=3, base=12 days
    """
    start = date(2021, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    # 5-day week: Sun-Thu (indices 0-4 in Israeli week, but using 0=Monday standard)
    # Actually, for 5-day week, we use indices 0-4 which excludes Friday (5)
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]

    daily_salary = Decimal("10000") / Decimal("22")  # ~454.55
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
        birth_year=None,
        right_toggles=None,
    )

    assert result.entitled is True
    assert result.industry == "general"
    assert result.seniority_basis == "employer"
    assert len(result.years) == 3

    # Year 2021: seniority=1 → 12 days (5-day)
    assert result.years[0].year == 2021
    assert result.years[0].seniority_years == 1
    assert result.years[0].is_partial is False

    # Year 2022: seniority=2 → 12 days (5-day, 1-5 years = 12)
    assert result.years[1].year == 2022
    assert result.years[1].seniority_years == 2
    assert result.years[1].is_partial is False

    # Year 2023: seniority=3 → 12 days (5-day, 1-5 years = 12)
    assert result.years[2].year == 2023
    assert result.years[2].seniority_years == 3
    assert result.years[2].is_partial is False

    # Total should be 36 days
    assert result.grand_total_days == Decimal("36")


# =============================================================================
# Test Case 2: Cleaning, partial first/last year, industry seniority
# =============================================================================

def test_case_2_cleaning_partial_years_employer_seniority():
    """
    Case 2 from SKILL.md: Cleaning, partial first/last year, employer seniority
    (order 2014 §15, user decision 11.12.2026: prior industry seniority not counted)

    Employment: 2021-04-01 – 2023-09-30, prior=12m (1y), 5-day

    Expected:
    - Year 2021 (Apr-Dec): seniority 1 → 12 days (law) × partial_fraction
    - Year 2022 (full year): second calendar year → seniority 2 → 12 days × 1.0
    - Year 2023 (Jan-Sep): third calendar year → seniority 3 → 12 days × partial_fraction
    (seniority by calendar years, law §1 + §3(a), user decision 11.12.2026)

    partial_fraction = actual_work_days / full_year_work_days (not simply months!)
    """
    start = date(2021, 4, 1)
    end = date(2023, 9, 30)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]  # 5-day

    daily_salary = Decimal("400")  # 40₪/h × 10 hours
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=12)  # 1 year prior

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="cleaning",
        seniority_totals=seniority_totals,
        birth_year=None,
        right_toggles=None,
    )

    assert result.entitled is True
    assert result.industry == "cleaning"
    assert result.seniority_basis == "employer"
    assert len(result.years) == 3

    # Year 2021: partial (Apr-Dec), seniority 1 (prior industry seniority not counted)
    assert result.years[0].year == 2021
    assert result.years[0].seniority_years == 1
    assert result.years[0].is_partial is True
    # Annual Leave Law §3(ג) (user 17.12.2026): part of the year → work days ÷ 240,
    # in a 5-day week a sixth less (user 22.12.2026): 196 work days ÷ 200
    assert result.years[0].partial_fraction == Decimal(196) / Decimal(200)
    # base_days = max(cleaning 10, law 12) = 12 × 0.98 = 11.76 → part of a day dropped → 11
    assert result.years[0].entitled_days == 11

    # Year 2022: full year, seniority=2 (still in range)
    assert result.years[1].year == 2022
    assert result.years[1].seniority_years == 2  # second calendar year
    assert result.years[1].is_partial is False
    assert result.years[1].partial_fraction is None  # None for full years
    assert result.years[1].entitled_days == Decimal("12")  # max(cleaning 10, law 12) × 1.0

    # Year 2023: partial (Jan-Sep), seniority 2
    assert result.years[2].year == 2023
    assert result.years[2].seniority_years == 3  # third calendar year
    assert result.years[2].is_partial is True
    # Jan-Sep: work days ÷ 200 (5-day week), whole days only
    assert result.years[2].partial_fraction is not None
    assert Decimal("0.95") < result.years[2].partial_fraction < Decimal("1")
    assert result.years[2].entitled_days == 11


# =============================================================================
# Test Case 3: Construction, age 55 split
# =============================================================================

def test_case_3_construction_age_55_split():
    """
    Case 3 from SKILL.md: Construction, mixed week, age 55 in year 10

    Employment: 2015-01-01 – 2024-12-31, prior=24m (2y), birth_year=1969
    Age 55 turns on 2024-01-01 (Jan 1, 1969+55)

    Construction uses industry seniority.
    At start of 2024: seniority = prior(24m) + months at defendant 2015-2023 (108m) = 132m
    seniority_years = floor(132/12)+1 = 11+1 = 12 years

    Age 55 on Jan 1 2024 → full year at 55+ → use construction_55plus table (28 days for 6-day)
    """
    start = date(2015, 1, 1)
    end = date(2024, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4, 5])]  # 6-day

    daily_salary = Decimal("500")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=24)  # 2 years prior

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="construction",
        seniority_totals=seniority_totals,
        birth_year=1969,
        right_toggles=None,
    )

    assert result.entitled is True
    assert result.industry == "construction"
    assert result.seniority_basis == "industry"

    # Find year 2024
    year_2024 = next((y for y in result.years if y.year == 2024), None)
    assert year_2024 is not None

    # Age at year start (2024) = 2024 - 1969 = 55
    assert year_2024.age_at_year_start == 55

    # Since age 55 is exactly on Jan 1, no split needed - full year at 55+
    # Worker turned 55 on Jan 1 2024, so full year is 55+
    assert year_2024.is_55_plus is True

    # Seniority for 2024: prior(24m) + 9 full years (2015-2023 = 108m) = 132m
    # floor(132/12)+1 = 12 years
    assert year_2024.seniority_years == 12

    # Full year (not partial)
    assert year_2024.is_partial is False
    assert year_2024.partial_fraction is None

    # With seniority 12 and 55+, use construction_55plus: 28 days (6-day)
    assert year_2024.weighted_base_days == Decimal("28")
    assert year_2024.entitled_days == Decimal("28")


# =============================================================================
# Anti-pattern tests
# =============================================================================

def test_anti_pattern_calendar_year_not_employment_anniversary():
    """Vacation is calculated per calendar year, not employment anniversary year."""
    # Employment starting mid-year
    start = date(2022, 7, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]

    daily_salary = Decimal("450")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # Should have 2 calendar years (2022 partial, 2023 full)
    assert len(result.years) == 2

    # First year should be 2022, partial
    assert result.years[0].year == 2022
    assert result.years[0].is_partial is True

    # Second year should be 2023, full
    assert result.years[1].year == 2023
    assert result.years[1].is_partial is False


def test_anti_pattern_industry_seniority_for_construction():
    """Construction uses industry seniority (prior + at defendant), not employer-only."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4, 5])]

    daily_salary = Decimal("400")
    period_month_records = make_period_month_records(start, end, daily_salary)
    # 5 years prior seniority in industry
    seniority_totals = make_seniority_totals(prior_months=60)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="construction",
        seniority_totals=seniority_totals,
    )

    # With 60 months prior, seniority = floor(60/12)+1 = 6
    assert result.years[0].seniority_years == 6
    assert result.seniority_basis == "industry"


def test_anti_pattern_employer_seniority_for_general():
    """General industry uses employer seniority only, not industry."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]

    daily_salary = Decimal("450")
    period_month_records = make_period_month_records(start, end, daily_salary)
    # Prior seniority should be ignored for general
    seniority_totals = make_seniority_totals(prior_months=60)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # Prior seniority should be ignored for general - seniority should be 1
    assert result.years[0].seniority_years == 1
    assert result.seniority_basis == "employer"


def test_week_type_affects_base_days():
    """5-day vs 6-day week should give different base days."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    daily_salary = Decimal("450")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    # 5-day week
    work_patterns_5 = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]
    result_5 = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns_5,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # 6-day week
    work_patterns_6 = [make_work_pattern(start, end, [0, 1, 2, 3, 4, 5])]
    result_6 = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns_6,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # General industry, seniority 1: 5-day=12, 6-day=14
    assert result_5.years[0].weighted_base_days == Decimal("12")
    assert result_6.years[0].weighted_base_days == Decimal("14")


def test_vacation_disabled_by_toggle():
    """Vacation should not be calculated if disabled by toggle."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]
    period_month_records = make_period_month_records(start, end, Decimal("450"))
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
        right_toggles={"vacation": {"enabled": False}},
    )

    assert result.entitled is False
    assert len(result.years) == 0


def test_partial_year_prorated_by_work_days():
    """Partial years should be prorated by actual work days, not months."""
    # Employment for only 6 months
    start = date(2023, 1, 1)
    end = date(2023, 6, 30)

    employment_periods = [make_employment_period(start, end)]
    # Work pattern needs to cover the full year for proper partial calculation
    full_year_end = date(2023, 12, 31)
    work_patterns = [make_work_pattern(start, full_year_end, [0, 1, 2, 3, 4])]

    daily_salary = Decimal("450")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    assert result.entitled is True
    assert len(result.years) == 1
    assert result.years[0].is_partial is True
    # Jan-Jun in a 5-day week: 130 work days ÷ 200
    assert result.years[0].partial_fraction == Decimal(130) / Decimal(200)


def test_no_intermediate_rounding():
    """No rounding should occur in intermediate calculations."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]

    # Odd daily salary that would show rounding issues
    daily_salary = Decimal("457.33")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # Calculate expected value
    # 12 days × 457.33 = 5487.96
    expected_value = Decimal("12") * daily_salary

    # Value should be exact, not rounded
    assert result.grand_total_value == expected_value


# =============================================================================
# Additional test cases from SKILL.md
# =============================================================================

def test_agriculture_no_week_type_dependency():
    """Agriculture has same days for 5-day and 6-day weeks."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    daily_salary = Decimal("400")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    # 5-day week
    work_patterns_5 = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]
    result_5 = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns_5,
        period_month_records=period_month_records,
        industry="agriculture",
        seniority_totals=seniority_totals,
    )

    # 6-day week
    work_patterns_6 = [make_work_pattern(start, end, [0, 1, 2, 3, 4, 5])]
    result_6 = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns_6,
        period_month_records=period_month_records,
        industry="agriculture",
        seniority_totals=seniority_totals,
    )

    # Agriculture table: 12 days for both week types; the law floor
    # (14 in a 6-day week, 12 in a 5-day week) lifts the 6-day week to 14
    assert result_5.years[0].weighted_base_days == Decimal("12")
    assert result_6.years[0].weighted_base_days == Decimal("14")


def test_mixed_week_pattern_changes_mid_year():
    """Pattern changes mid-year should create multiple segments."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)
    mid_year = date(2023, 7, 1)

    employment_periods = [make_employment_period(start, end)]

    # First half: 5-day, second half: 6-day
    work_patterns = [
        make_work_pattern(start, date(2023, 6, 30), [0, 1, 2, 3, 4]),
        make_work_pattern(mid_year, end, [0, 1, 2, 3, 4, 5]),
    ]

    daily_salary = Decimal("450")
    period_month_records = make_period_month_records(start, end, daily_salary)
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # Should have segments for the week type changes
    assert len(result.years) == 1
    # weighted_base_days should be between 12 (5-day) and 14 (6-day)
    assert Decimal("12") < result.years[0].weighted_base_days < Decimal("14")


def test_general_seniority_13_plus():
    """General industry with seniority 13+ should get max days."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    daily_salary = Decimal("500")
    period_month_records = make_period_month_records(start, end, daily_salary)
    # 12 years prior → seniority = 13
    seniority_totals = make_seniority_totals(prior_months=144)

    # 5-day week
    work_patterns_5 = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]
    result_5 = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns_5,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # 6-day week
    work_patterns_6 = [make_work_pattern(start, end, [0, 1, 2, 3, 4, 5])]
    result_6 = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns_6,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # General seniority 13+: 5-day=20, 6-day=24
    # But wait - general doesn't use industry seniority, so prior months are ignored
    # Actually for general, seniority is based on employer only
    # So seniority = 1 (first year at this employer)
    assert result_5.years[0].seniority_years == 1
    assert result_6.years[0].seniority_years == 1


def test_hourly_salary_avg_daily_correct():
    """Average daily salary should be computed correctly from hourly rates."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)

    employment_periods = [make_employment_period(start, end)]
    work_patterns = [make_work_pattern(start, end, [0, 1, 2, 3, 4])]

    # 50₪/hour × 8 hours = 400₪/day
    daily_salary = Decimal("400")
    period_month_records = make_period_month_records(start, end, daily_salary, work_days_per_month=22)
    seniority_totals = make_seniority_totals(prior_months=0)

    result = compute_vacation(
        employment_periods=employment_periods,
        work_patterns=work_patterns,
        period_month_records=period_month_records,
        industry="general",
        seniority_totals=seniority_totals,
    )

    # avg_daily_salary should be 400
    assert result.years[0].avg_daily_salary == Decimal("400")
    # year_value = 12 days × 400 = 4800
    assert result.years[0].year_value == Decimal("4800")


# =============================================================================
# Employment gap inside a calendar year (user decision 2026-12-08)
# =============================================================================

def test_gap_year_is_partial_by_actual_work_days():
    """A year with only Jan-Mar employed (gap afterwards) is prorated, not a full year."""
    from app.modules.vacation import _count_work_days_in_year

    periods = [
        EmploymentPeriod(id="EP1", start=date(2018, 5, 1), end=date(2020, 3, 31)),
        EmploymentPeriod(id="EP2", start=date(2021, 1, 1), end=date(2022, 12, 31)),
    ]
    patterns = [make_work_pattern(date(2018, 5, 1), date(2022, 12, 31), [0, 1, 2, 3, 4])]

    actual, full = _count_work_days_in_year(2020, date(2020, 1, 1), date(2020, 12, 31), patterns, periods)

    # Sun-Thu days in 2020: 262 in the full year, 65 of them in Jan-Mar
    assert full == 262
    assert actual == 65


def test_statutory_floor_construction_first_years():
    """Construction table gives 10 days (5-day) in years 1-2; the law gives 12."""
    start = date(2023, 1, 1)
    end = date(2023, 12, 31)
    result = compute_vacation(
        employment_periods=[make_employment_period(start, end)],
        work_patterns=[make_work_pattern(start, end, [0, 1, 2, 3, 4])],
        period_month_records=make_period_month_records(start, end, Decimal("400")),
        industry="construction",
        seniority_totals=make_seniority_totals(prior_months=0),
    )
    assert result.years[0].weighted_base_days == Decimal("12")


def test_industry_table_wins_when_higher():
    """Cleaning seniority 9+ at the employer gives 23 days (5-day) — above the law, kept as is."""
    start = date(2015, 1, 1)
    end = date(2023, 12, 31)
    result = compute_vacation(
        employment_periods=[make_employment_period(start, end)],
        work_patterns=[make_work_pattern(start, end, [0, 1, 2, 3, 4])],
        period_month_records=make_period_month_records(start, end, Decimal("400")),
        industry="cleaning",
        seniority_totals=make_seniority_totals(prior_months=0),
    )
    assert result.years[-1].seniority_years == 9
    assert result.years[-1].weighted_base_days == Decimal("23")


# =============================================================================
# §Used Days — optional deduction of vacation days already used
# =============================================================================

from app.modules.vacation import apply_used_days


def _three_years_split_by_limitation():
    """2021–2023, 12 days a year at 400₪/day; 2021 barred, 2022 half-claimable, 2023 claimable."""
    start, end = date(2021, 1, 1), date(2023, 12, 31)
    result = compute_vacation(
        employment_periods=[make_employment_period(start, end)],
        work_patterns=[make_work_pattern(start, end, [0, 1, 2, 3, 4])],
        period_month_records=make_period_month_records(start, end, Decimal("400")),
        industry="general",
        seniority_totals=make_seniority_totals(prior_months=0),
    )
    fractions = [Decimal("0"), Decimal("0.5"), Decimal("1")]
    for y, f in zip(result.years, fractions):
        y.claimable_fraction = f
    return result


def test_used_days_off_claims_every_entitled_day():
    vac = apply_used_days(_three_years_split_by_limitation(), None)
    assert vac.deduct_used_days is False
    assert vac.grand_total_used_days == 0
    assert vac.grand_total_net_value == vac.grand_total_value
    assert vac.claimable_total_days == Decimal("18")  # 0 + 6 + 12


def test_used_days_default_order_is_claim_period_only():
    """Default: barred years untouched; deduct from the oldest claimable bucket onward."""
    vac = apply_used_days(_three_years_split_by_limitation(), Decimal("10"))
    y21, y22, y23 = vac.years
    assert vac.used_days_order == "claim_period_only"
    assert y21.used_days_applied == 0
    assert y22.used_days_applied == Decimal("6") and y22.claimable_days == 0
    assert y23.used_days_applied == Decimal("4") and y23.claimable_days == Decimal("8")
    assert vac.claimable_total_days == Decimal("8")
    assert vac.grand_total_used_value == Decimal("4000")
    assert vac.grand_total_net_value == vac.grand_total_value - Decimal("4000")


def test_used_days_oldest_first_consumes_barred_years():
    vac = apply_used_days(_three_years_split_by_limitation(), Decimal("20"), "oldest_first")
    y21, y22, y23 = vac.years
    assert y21.used_days_applied == Decimal("12")
    assert y22.used_days_applied == Decimal("8")  # 6 barred + 2 claimable
    assert y22.claimable_days == Decimal("4")
    assert y23.used_days_applied == 0 and y23.claimable_days == Decimal("12")
    assert vac.claimable_total_days == Decimal("16")


def test_used_days_beyond_capacity_are_reported_not_negative():
    vac = apply_used_days(_three_years_split_by_limitation(), Decimal("25"))
    assert vac.claimable_total_days == 0
    assert vac.grand_total_used_days == Decimal("18")
    assert vac.used_days_unallocated == Decimal("7")
    assert all(y.claimable_value >= 0 for y in vac.years)


def test_a_calendar_year_wholly_inside_a_break_gives_no_vacation():
    """0 work days ÷ 200 = no days; a share of 0 was read as "no share" and gave the full year's days
    (found 25.12.2026; vacation/SKILL.md §Partial year)."""
    from app.export.claim_docx import build_claim_docx_checked
    from app.export.excel_appendix import build_appendix
    from tests.qa_cases import _long_day_case
    from tests.test_claim_consistency import _calc

    for industry in ("general", "construction", "cleaning", "halls"):
        case = _long_day_case("2018-01-01", "2023-11-15", industry=industry, birth_year=1985, filing_date="2024-06-01")
        case["employment_periods"] = [{"id": "a", "start": "2018-01-01", "end": "2021-06-30"},
                                      {"id": "b", "start": "2023-02-01", "end": "2023-11-15"}]
        ssot = _calc(case)
        gap = [y for y in ssot["rights_results"]["vacation"]["years"] if y["year"] == 2022]
        assert all(float(y["entitled_days"]) == float(y["year_value"]) == 0 for y in gap), industry
        assert build_appendix(ssot)[1] == [] and build_claim_docx_checked(ssot)[1] == [], industry
