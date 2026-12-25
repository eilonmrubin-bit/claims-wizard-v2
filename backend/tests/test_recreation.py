"""Tests for recreation pay (דמי הבראה) calculation.

Test cases from docs/skills/recreation/SKILL.md
"""

import pytest
from datetime import date
from decimal import Decimal

from app.ssot import EmploymentPeriod, MonthAggregate, Duration
from app.modules.recreation import compute_recreation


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


def make_month_aggregates(start: date, end: date, job_scope: Decimal = Decimal("1.0")) -> list[MonthAggregate]:
    """Create month aggregates for each month in the range with given job_scope."""
    aggregates = []
    current = date(start.year, start.month, 1)
    while current <= end:
        aggregates.append(MonthAggregate(
            month=(current.year, current.month),
            job_scope=job_scope,
            raw_scope=job_scope,
        ))
        # Move to next month
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)
    return aggregates


def mock_get_recreation_days(industry: str, seniority_years: int) -> int:
    """Mock function for recreation days lookup.

    Tables start from 1 (seniority after completing first year).
    """
    tables = {
        "general": [
            (1, 1, 5),
            (2, 3, 6),
            (4, 10, 7),
            (11, 15, 8),
            (16, 19, 9),
            (20, 999, 10),
        ],
        "construction": [
            (1, 2, 6),
            (3, 4, 8),
            (5, 10, 9),
            (11, 15, 10),
            (16, 19, 11),
            (20, 999, 12),
        ],
        "agriculture": [
            (1, 7, 7),
            (8, 8, 8),
            (9, 9, 9),
            (10, 999, 10),
        ],
        "cleaning": [
            (1, 3, 7),
            (4, 10, 9),
            (11, 15, 10),
            (16, 19, 11),
            (20, 24, 12),
            (25, 999, 13),
        ],
    }

    table = tables.get(industry, tables["general"])
    for min_y, max_y, days in table:
        if min_y <= seniority_years <= max_y:
            return days

    # Fallback to general
    for min_y, max_y, days in tables["general"]:
        if min_y <= seniority_years <= max_y:
            return days

    raise ValueError(f"No recreation days for {industry}, {seniority_years}")


def mock_get_recreation_day_value(target_date: date, industry: str) -> tuple[Decimal, date]:
    """Mock function for recreation day value lookup."""
    # Cleaning has fixed value of 423
    if industry == "cleaning":
        return Decimal("423.00"), date(2018, 7, 1)

    # Others: 378 before 2023-07-01, 418 after
    if target_date >= date(2023, 7, 1):
        return Decimal("418.00"), date(2023, 7, 1)
    else:
        return Decimal("378.00"), date(2018, 7, 1)


def mock_get_all_effective_dates(industry: str) -> list[date]:
    """Mock function for getting all effective dates."""
    # Cleaning has only one effective date
    if industry == "cleaning":
        return [date(2018, 7, 1)]

    # Others have two effective dates: 2018-07-01 and 2023-07-01
    return [date(2018, 7, 1), date(2023, 7, 1)]


# =============================================================================
# Test Case 1: 3 full years, general industry
# =============================================================================

def test_case_1_three_full_years_general():
    """
    employment: 01.01.2021 – 01.01.2024 (3 שנים מלאות)
    industry: general
    seniority at start: 0
    scope: 1.0 כל התקופה

    year 1: seniority=1 → days=5, fraction=1.0, scope=1.0 → 5 ימים
    year 2: seniority=2 → days=6, fraction=1.0, scope=1.0 → 6 ימים
    year 3: seniority=3 → days=6, fraction=1.0, scope=1.0 → 6 ימים

    grand_total_days = 17.0
    """
    start = date(2021, 1, 1)
    end = date(2024, 1, 1)  # Exactly 3 years

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end, Decimal("1.0"))

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    assert result.entitled is True
    assert result.not_entitled_reason is None
    assert result.industry == "general"
    assert len(result.years) == 3

    # Year 1: seniority=1 → days=5
    assert result.years[0].year_number == 1
    assert result.years[0].seniority_years == 1
    assert result.years[0].base_days == 5
    assert result.years[0].is_partial is False
    assert result.years[0].entitled_days == Decimal("5")

    # Year 2: seniority=2 → days=6
    assert result.years[1].year_number == 2
    assert result.years[1].seniority_years == 2
    assert result.years[1].base_days == 6
    assert result.years[1].entitled_days == Decimal("6")

    # Year 3: seniority=3 → days=6
    assert result.years[2].year_number == 3
    assert result.years[2].seniority_years == 3
    assert result.years[2].base_days == 6
    assert result.years[2].entitled_days == Decimal("6")

    assert result.grand_total_days == Decimal("17")
    # Year 1: 5 × 378 = 1890
    # Year 2: 6 × 378 = 2268
    # Year 3: split at 2023-07-01 (181 days @ 378 + 184 days @ 418) ≈ 2388.99
    # Total ≈ 6546.99
    assert result.grand_total_value.quantize(Decimal("0.01")) == Decimal("6546.99")


# =============================================================================
# Test Case 2: Less than a year - not entitled
# =============================================================================

def test_case_2_less_than_year_not_entitled():
    """
    employment: 01.01.2024 – 01.06.2024 (5 חודשים)
    entitled = False
    grand_total_days  = 0
    grand_total_value = 0
    """
    start = date(2024, 1, 1)
    end = date(2024, 6, 1)  # About 5 months

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end)

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    assert result.entitled is False
    assert result.not_entitled_reason == "תקופת העסקה פחות משנה"
    assert result.grand_total_days == Decimal("0")
    assert result.grand_total_value == Decimal("0")
    assert len(result.years) == 0


# =============================================================================
# Test Case 3: 18 months (1 year + 6 months partial)
# =============================================================================

def test_case_3_eighteen_months_partial_year():
    """
    employment: 01.01.2023 – 01.07.2024 (18 חודשים)
    industry: general
    seniority at start: 0
    scope: 1.0

    year 1: seniority=1 → days=5, fraction=1.0, scope=1.0 → 5 ימים
    year 2: seniority=2 → days=6, fraction=6/12=0.5, scope=1.0 → 3 ימים

    grand_total_days = 8.0
    """
    start = date(2023, 1, 1)
    end = date(2024, 7, 1)  # 18 months

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end, Decimal("1.0"))

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    assert result.entitled is True
    assert len(result.years) == 2

    # Year 1: full year, seniority=1 → days=5
    assert result.years[0].year_number == 1
    assert result.years[0].seniority_years == 1
    assert result.years[0].base_days == 5
    assert result.years[0].is_partial is False
    assert result.years[0].entitled_days == Decimal("5")

    # Year 2: partial (6 months), seniority=2 → days=6, fraction=0.5
    assert result.years[1].year_number == 2
    assert result.years[1].seniority_years == 2
    assert result.years[1].base_days == 6
    assert result.years[1].is_partial is True
    assert result.years[1].partial_fraction == Decimal("0.5")
    assert result.years[1].entitled_days == Decimal("3")

    assert result.grand_total_days == Decimal("8")
    # Year 1: split at 2023-07-01 (181 days @ 378 + 184 days @ 418) ≈ 1990.82
    # Year 2: 3 × 418 = 1254
    # Total ≈ 3244.82
    assert result.grand_total_value.quantize(Decimal("0.01")) == Decimal("3244.82")


# =============================================================================
# Test Case 4: Construction industry with existing seniority
# =============================================================================

def test_case_4_construction_with_seniority():
    """
    employment: 01.01.2022 – 01.01.2024 (2 שנים)
    industry: construction
    seniority at start: 5 (5 שנות ותק ענפי לפני תחילת עסקה)
    scope: 0.5

    year 1: seniority=6 → days=9 (6 נמצא בטווח 5–10), fraction=1.0, scope=0.5 → 4.5 ימים
    year 2: seniority=7 → days=9 (7 נמצא בטווח 5–10), fraction=1.0, scope=0.5 → 4.5 ימים

    grand_total_days = 9.0
    """
    start = date(2022, 1, 1)
    end = date(2024, 1, 1)  # 2 years

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end, Decimal("0.5"))

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("5"),  # 5 years seniority at start
        month_aggregates=month_aggregates,
        industry="construction",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    assert result.entitled is True
    assert result.industry == "construction"
    assert len(result.years) == 2

    # Year 1: seniority=6 → days=9 (construction table: 5-10 = 9)
    assert result.years[0].year_number == 1
    assert result.years[0].seniority_years == 6
    assert result.years[0].base_days == 9
    assert result.years[0].avg_scope == Decimal("0.5")
    assert result.years[0].entitled_days == Decimal("4.5")

    # Year 2: seniority=7 → days=9
    assert result.years[1].year_number == 2
    assert result.years[1].seniority_years == 7
    assert result.years[1].base_days == 9
    assert result.years[1].avg_scope == Decimal("0.5")
    assert result.years[1].entitled_days == Decimal("4.5")

    assert result.grand_total_days == Decimal("9.0")
    # Year 1 (2022): 4.5 × 378 = 1701
    # Year 2 (2023): split at 2023-07-01 (181 days @ 378 + 184 days @ 418) ≈ 1791.74
    # Total ≈ 3492.74
    assert result.grand_total_value.quantize(Decimal("0.01")) == Decimal("3492.74")


# =============================================================================
# Test Case 5: Exactly 1 year (boundary case)
# =============================================================================

def test_case_5_exactly_one_year_boundary():
    """
    employment: 01.01.2023 – 01.01.2024 (365 ימים מלאים — שנה אחת בדיוק)
    entitled = True  (השלים שנה, לא פחות)

    year 1: שנה מלאה → fraction = 1.0
    """
    start = date(2023, 1, 1)
    end = date(2024, 1, 1)  # Exactly 1 year (366 days including both ends)

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end, Decimal("1.0"))

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    assert result.entitled is True
    assert len(result.years) == 1

    # Year 1: full year, seniority=1
    assert result.years[0].year_number == 1
    assert result.years[0].is_partial is False
    assert result.years[0].seniority_years == 1
    assert result.years[0].base_days == 5
    assert result.years[0].entitled_days == Decimal("5")

    assert result.grand_total_days == Decimal("5")


# =============================================================================
# Anti-pattern tests
# =============================================================================

def test_anti_pattern_seniority_floored():
    """Seniority for table lookup must be floored to integer."""
    start = date(2023, 1, 1)
    end = date(2024, 7, 1)

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end)

    # 1.5 years seniority - should floor to 1
    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("1.5"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    # Year 1: seniority = floor(1.5) + 1 = 2 → 6 days (seniority 2 is in range 2-3)
    assert result.years[0].seniority_years == 2
    assert result.years[0].base_days == 6


def test_anti_pattern_per_year_day_value():
    """Each employment year gets its own day value segments based on effective dates."""
    start = date(2022, 1, 1)
    end = date(2024, 1, 1)

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end)

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    # Year 1 (2022): single segment, day_value = 378
    assert len(result.years[0].segments) == 1
    assert result.years[0].segments[0].day_value == Decimal("378")

    # Year 2 (2023): two segments split at 2023-07-01
    assert len(result.years[1].segments) == 2
    assert result.years[1].segments[0].day_value == Decimal("378")
    assert result.years[1].segments[1].day_value == Decimal("418")


def test_industry_fallback_to_general():
    """If industry not found, fall back to general."""
    start = date(2023, 1, 1)
    end = date(2024, 1, 1)

    employment_periods = [make_employment_period(start, end)]
    month_aggregates = make_month_aggregates(start, end)

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="unknown_industry",  # Not in table
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    assert result.entitled is True
    # Should fall back to general table
    assert result.years[0].base_days == 5  # general: seniority 1 -> 5 days


def test_no_intermediate_rounding():
    """No rounding in intermediate calculations."""
    start = date(2023, 1, 1)
    end = date(2024, 7, 1)

    employment_periods = [make_employment_period(start, end)]
    # 0.75 scope
    month_aggregates = make_month_aggregates(start, end, Decimal("0.75"))

    result = compute_recreation(
        employment_periods=employment_periods,
        total_seniority_years=Decimal("0"),
        month_aggregates=month_aggregates,
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )

    # Year 1: seniority=1 → 5 days, 5 * 1.0 * 0.75 = 3.75
    assert result.years[0].entitled_days == Decimal("3.75")
    # Year 2: seniority=2 → 6 days, 6 * 0.5 * 0.75 = 2.25
    assert result.years[1].entitled_days == Decimal("2.25")
    # Total: 6.0 (no rounding)
    assert result.grand_total_days == Decimal("6")


# =============================================================================
# Employment gap (user decisions 2026-12-10: a break counts for nothing; > 6 months resets)
# =============================================================================

def test_gap_longer_than_six_months_starts_a_new_employment():
    """A 9-month gap (04–12.2020) resets: years restart from the return date."""
    from app.modules.recreation import _years_by_continuous_employment

    periods = [
        EmploymentPeriod(id="EP1", start=date(2018, 5, 1), end=date(2020, 3, 31)),
        EmploymentPeriod(id="EP2", start=date(2021, 1, 1), end=date(2022, 4, 30)),
    ]
    years, rows, _ = _years_by_continuous_employment(periods, True, "employer", Decimal("0"))

    assert rows == [1, 2, 1, 2]
    assert [(y.whole_months, y.is_partial) for y in years] == [(12, False), (11, True), (12, False), (4, True)]
    assert years[2].start == date(2021, 1, 1)


# =============================================================================
# Industry toggles (settings.json → recreation_config)
# =============================================================================

def test_no_waiting_period_toggle_cleaning():
    """Cleaning has no waiting year: 6 whole months → 7 days × 6/12."""
    start, end = date(2024, 1, 1), date(2024, 6, 30)
    result = compute_recreation(
        employment_periods=[make_employment_period(start, end)],
        total_seniority_years=Decimal("0"),
        month_aggregates=make_month_aggregates(start, end),
        industry="cleaning",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
        waiting_period=False,
        seniority_basis="employer",
    )
    assert result.entitled is True
    assert len(result.years) == 1
    assert result.years[0].partial_fraction == Decimal("6") / Decimal("12")
    assert result.grand_total_days == Decimal("7") * Decimal("6") / Decimal("12")


def test_employer_seniority_basis_ignores_prior_industry_seniority():
    """seniority_basis=employer: prior industry seniority does not move the table row."""
    start, end = date(2021, 1, 1), date(2021, 12, 31)
    kwargs = dict(
        employment_periods=[make_employment_period(start, end)],
        month_aggregates=make_month_aggregates(start, end),
        industry="general",
        get_recreation_days=mock_get_recreation_days,
        get_recreation_day_value=mock_get_recreation_day_value,
        get_all_effective_dates=mock_get_all_effective_dates,
    )
    by_employer = compute_recreation(total_seniority_years=Decimal("10"),
                                     seniority_basis="employer", **kwargs)
    by_industry = compute_recreation(total_seniority_years=Decimal("10"),
                                     seniority_basis="industry", **kwargs)
    assert by_employer.years[0].seniority_years == 1
    assert by_employer.years[0].base_days == 5
    assert by_employer.seniority_basis == "employer"
    assert by_industry.years[0].seniority_years == 11
    assert by_industry.years[0].base_days == 8


def test_recreation_config_loaded_from_settings():
    """settings.json toggles: construction by industry seniority, cleaning without waiting year."""
    from app.utils.static_data import get_static_data
    settings = get_static_data().settings
    assert settings.get_recreation_config("construction").seniority_basis == "industry"
    assert settings.get_recreation_config("general").seniority_basis == "employer"
    assert settings.get_recreation_config("cleaning").waiting_period is False
    assert settings.get_recreation_config("general").waiting_period is True
    assert settings.get_recreation_config("unknown").waiting_period is True


class TestBreakLongerThanSixMonths:
    """User decisions 10.12.2026: a break longer than 6 months resets seniority at this employer
    (new waiting year, table row from 1); industry seniority is never reset."""

    def _run(self, periods, industry="general", basis="employer", waiting=True, prior=Decimal("0")):
        eps = [make_employment_period(a, b) for a, b in periods]
        mas = []
        for a, b in periods:
            mas += make_month_aggregates(a, b)
        return compute_recreation(
            employment_periods=eps, total_seniority_years=prior, month_aggregates=mas,
            industry=industry, get_recreation_days=mock_get_recreation_days,
            get_recreation_day_value=mock_get_recreation_day_value,
            get_all_effective_dates=mock_get_all_effective_dates,
            waiting_period=waiting, seniority_basis=basis,
        )

    def test_reset_starts_a_new_waiting_year(self):
        # 2 years, break 01.01.2023–01.08.2023 (7 months), then 10 months: the second
        # employment did not complete a year → only the first two years are paid.
        r = self._run([(date(2021, 1, 1), date(2022, 12, 31)), (date(2023, 8, 2), date(2024, 6, 1))])
        assert r.entitled is True
        assert [y.seniority_years for y in r.years] == [1, 2]

    def test_reset_restarts_the_table_row(self):
        r = self._run([(date(2019, 1, 1), date(2022, 12, 31)), (date(2023, 9, 1), date(2024, 8, 31))])
        assert [y.seniority_years for y in r.years] == [1, 2, 3, 4, 1]

    def test_six_month_break_continues(self):
        # break 01.07–31.12.2021 = exactly 6 months → no reset
        r = self._run([(date(2021, 1, 1), date(2021, 6, 30)), (date(2022, 1, 1), date(2022, 12, 31))])
        assert [y.seniority_years for y in r.years] == [1, 2]
        assert r.years[1].partial_fraction == Decimal("0.5")

    def test_industry_seniority_is_not_reset(self):
        # construction, industry basis: row continues from the earlier employment
        r = self._run([(date(2019, 1, 1), date(2020, 12, 31)), (date(2021, 9, 1), date(2022, 8, 31))],
                      industry="construction", basis="industry")
        assert [y.seniority_years for y in r.years] == [1, 2, 3]


# =============================================================================
# Payment date (SKILL §Payment Date, user decision 25.12.2026): it decides the limitation
# =============================================================================

@pytest.mark.parametrize("start,end,waiting,ends,months,due", [
    ("2019-01-01", "2019-12-31", False, False, (6, 9), "2019-09-30"),  # a calendar year: its summer
    ("2010-09-01", "2011-08-31", False, False, (6, 9), "2011-09-30"),  # the year of the national ruling
    ("2018-03-01", "2019-02-28", False, False, (6, 9), "2018-09-30"),  # the summer inside the year
    ("2018-03-01", "2019-02-28", True, False, (6, 9), "2019-02-28"),   # the waiting year: once completed
    ("2019-01-01", "2019-07-31", False, True, (6, 9), "2019-07-31"),   # the work ended before the season did
    ("2019-10-01", "2020-03-31", False, True, (6, 9), "2020-03-31"),   # no summer in the last year
    ("2019-01-01", "2019-12-31", False, False, (8, 8), "2019-08-31"),  # halls: August
])
def test_payment_due(start, end, waiting, ends, months, due):
    from app.modules.recreation import EmploymentYear, payment_due
    y = EmploymentYear(1, date.fromisoformat(start), date.fromisoformat(end), False, 12, completes_waiting=waiting)
    assert payment_due(y, months, ends) == date.fromisoformat(due)
