"""Tests for meal allowance (אש"ל) module.

Test cases from skill §13.
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal

from app.modules.meal_allowance import compute_meal_allowance
from app.ssot import (
    LodgingInput,
    LodgingPeriod,
    VisitGroup,
    EmploymentPeriod,
    MealAllowanceData,
    DailyRecord,
)


def make_lodging_period(
    id: str,
    start: date,
    end: date,
    pattern_type: str = "weekly",
    total_nights: int = 4,
    total_visits: int = 1,
    visit_groups: list[VisitGroup] | None = None,
) -> LodgingPeriod:
    """Helper to create a LodgingPeriod with visit groups.

    Args:
        total_nights: Total nights per unit (week or month)
        total_visits: Total visits per unit (week or month)
        visit_groups: Explicit visit groups (overrides total_nights/total_visits)

    Creates visit groups to match the total_nights and total_visits.
    """
    if visit_groups is None and pattern_type != "none":
        if total_visits == 0:
            visit_groups = []
        elif total_nights % total_visits == 0:
            nights_per = total_nights // total_visits
            visit_groups = [VisitGroup(id="VG1", nights_per_visit=nights_per, count=total_visits)]
        else:
            base_nights = total_nights // total_visits
            remainder = total_nights % total_visits
            visit_groups = []
            for i in range(total_visits):
                nights = base_nights + (1 if i < remainder else 0)
                visit_groups.append(VisitGroup(id=f"VG{i+1}", nights_per_visit=nights, count=1))
    elif visit_groups is None:
        visit_groups = []

    return LodgingPeriod(
        id=id,
        start=start,
        end=end,
        snap_to=None,
        snap_ref_id=None,
        pattern_type=pattern_type,
        visit_groups=visit_groups,
    )


def make_employment_period(
    id: str,
    start: date,
    end: date,
) -> EmploymentPeriod:
    """Helper to create an EmploymentPeriod."""
    return EmploymentPeriod(
        id=id,
        start=start,
        end=end,
    )


def make_daily_records(
    start: date,
    end: date,
    work_days: list[int] = None,
) -> list[DailyRecord]:
    """Helper to create daily records for a date range.

    Args:
        start: Start date
        end: End date
        work_days: List of days of week that are work days (0=Sun..6=Sat).
                   Default: [0,1,2,3,4] (Sun-Thu)

    Returns:
        List of DailyRecord objects
    """
    if work_days is None:
        work_days = [0, 1, 2, 3, 4]  # Sun-Thu

    records = []
    current = start
    while current <= end:
        dow = (current.weekday() + 1) % 7  # Convert to Sun=0..Sat=6
        is_work = dow in work_days
        records.append(DailyRecord(
            date=current,
            effective_period_id="EP1",
            day_of_week=dow,
            is_work_day=is_work,
            is_rest_day=(dow == 6),  # Saturday
        ))
        current += timedelta(days=1)
    return records


class TestCase1ConstructionWeeklyLodgingFullYear:
    """Case 1: Construction, weekly lodging, 4 nights/week, full year 2024.

    industry: "construction"
    employment: 2024-01-01 – 2024-12-31
    lodging: 1 period, weekly, 4 nights/week, 1 visit/week
    rate: 143.5 ₪/night (post 2017)

    ~52 weeks × 4 nights × 143.5 ≈ 29,848 ₪

    Expected:
        grand_total_nights ≈ 208
        grand_total_value ≈ 29,848 ₪
    """

    def test_full_year_calculation(self):
        employment_periods = [
            make_employment_period("EP1", date(2024, 1, 1), date(2024, 12, 31))
        ]
        lodging_input = LodgingInput(
            periods=[
                make_lodging_period(
                    "LP1",
                    date(2024, 1, 1),
                    date(2024, 12, 31),
                    pattern_type="weekly",
                    total_nights=4,
                    total_visits=1,
                )
            ]
        )

        def get_rate(d: date) -> Decimal:
            return Decimal("143.50")

        # Generate daily records for all work days (Sun-Thu)
        daily_records = make_daily_records(date(2024, 1, 1), date(2024, 12, 31))

        result = compute_meal_allowance(
            industry="construction",
            lodging_input=lodging_input,
            employment_periods=employment_periods,
            daily_records=daily_records,
            get_rate=get_rate,
            right_enabled=True,
        )

        assert result.entitled is True
        assert result.not_entitled_reason is None
        # 52 weeks × 4 nights ≈ 208 nights
        # Allow some tolerance due to pro-rating
        assert result.grand_total_nights > Decimal("200")
        assert result.grand_total_nights < Decimal("220")
        # ~208 × 143.5 ≈ 29,848
        assert result.grand_total_value > Decimal("28000")
        assert result.grand_total_value < Decimal("32000")


class TestCase2RateChangeMidEmployment:
    """Case 2: Rate change mid-employment.

    industry: "construction"
    employment: 2017-01-01 – 2017-12-31
    lodging: 1 period, weekly, 4 nights/week, 1 visit/week

    Jan–May 2017 (21 weeks): 21 × 4 × 124.2 = 10,432.8 ₪
    Jun–Dec 2017 (31 weeks): 31 × 4 × 143.5 = 17,794 ₪
    Total ≈ 28,226.8 ₪
    """

    def test_rate_change(self):
        employment_periods = [
            make_employment_period("EP1", date(2017, 1, 1), date(2017, 12, 31))
        ]
        lodging_input = LodgingInput(
            periods=[
                make_lodging_period(
                    "LP1",
                    date(2017, 1, 1),
                    date(2017, 12, 31),
                    pattern_type="weekly",
                    total_nights=4,
                    total_visits=1,
                )
            ]
        )

        def get_rate(d: date) -> Decimal:
            # Rate change on 2017-06-01
            if d >= date(2017, 6, 1):
                return Decimal("143.50")
            else:
                return Decimal("124.20")

        # Generate daily records for all work days (Sun-Thu)
        daily_records = make_daily_records(date(2017, 1, 1), date(2017, 12, 31))

        result = compute_meal_allowance(
            industry="construction",
            lodging_input=lodging_input,
            employment_periods=employment_periods,
            daily_records=daily_records,
            get_rate=get_rate,
            right_enabled=True,
        )

        assert result.entitled is True
        # Total should be around 28,000
        assert result.grand_total_value > Decimal("25000")
        assert result.grand_total_value < Decimal("32000")


class TestCase3MonthlyLodging:
    """Case 3: Monthly lodging, 15 nights/month, 3 visits/month.

    industry: "construction"
    employment: 2023-01-01 – 2023-12-31
    lodging: 1 period, monthly, 15 nights/month, 3 visits/month
    rate: 143.5 ₪/night

    12 months × 15 nights × 143.5 = 25,830 ₪
    """

    def test_monthly_lodging(self):
        employment_periods = [
            make_employment_period("EP1", date(2023, 1, 1), date(2023, 12, 31))
        ]
        lodging_input = LodgingInput(
            periods=[
                make_lodging_period(
                    "LP1",
                    date(2023, 1, 1),
                    date(2023, 12, 31),
                    pattern_type="monthly",
                    total_nights=15,
                    total_visits=3,
                )
            ]
        )

        def get_rate(d: date) -> Decimal:
            return Decimal("143.50")

        # Monthly pattern doesn't use daily_records, but we pass empty list
        daily_records: list[DailyRecord] = []

        result = compute_meal_allowance(
            industry="construction",
            lodging_input=lodging_input,
            employment_periods=employment_periods,
            daily_records=daily_records,
            get_rate=get_rate,
            right_enabled=True,
        )

        assert result.entitled is True
        # 12 × 15 = 180 nights
        assert result.grand_total_nights == Decimal("180")
        # 180 × 143.5 = 25,830
        assert result.grand_total_value == Decimal("25830.00")


class TestNotConstruction:
    """Non-construction workers are not entitled."""

    def test_not_entitled(self):
        employment_periods = [
            make_employment_period("EP1", date(2024, 1, 1), date(2024, 12, 31))
        ]
        lodging_input = LodgingInput(
            periods=[
                make_lodging_period(
                    "LP1",
                    date(2024, 1, 1),
                    date(2024, 12, 31),
                    pattern_type="weekly",
                    total_nights=4,
                    total_visits=1,
                )
            ]
        )

        def get_rate(d: date) -> Decimal:
            return Decimal("143.50")

        result = compute_meal_allowance(
            industry="general",
            lodging_input=lodging_input,
            employment_periods=employment_periods,
            daily_records=[],
            get_rate=get_rate,
            right_enabled=True,
        )

        assert result.entitled is False
        assert result.not_entitled_reason == "not_construction"


class TestNoLodgingInput:
    """Construction worker without lodging input is not entitled."""

    def test_no_lodging(self):
        employment_periods = [
            make_employment_period("EP1", date(2024, 1, 1), date(2024, 12, 31))
        ]

        def get_rate(d: date) -> Decimal:
            return Decimal("143.50")

        result = compute_meal_allowance(
            industry="construction",
            lodging_input=None,
            employment_periods=employment_periods,
            daily_records=[],
            get_rate=get_rate,
            right_enabled=True,
        )

        assert result.entitled is False
        assert result.not_entitled_reason == "no_lodging_input"


class TestDisabled:
    """Right disabled returns not entitled."""

    def test_disabled(self):
        employment_periods = [
            make_employment_period("EP1", date(2024, 1, 1), date(2024, 12, 31))
        ]
        lodging_input = LodgingInput(
            periods=[
                make_lodging_period(
                    "LP1",
                    date(2024, 1, 1),
                    date(2024, 12, 31),
                    pattern_type="weekly",
                    total_nights=4,
                    total_visits=1,
                )
            ]
        )

        def get_rate(d: date) -> Decimal:
            return Decimal("143.50")

        result = compute_meal_allowance(
            industry="construction",
            lodging_input=lodging_input,
            employment_periods=employment_periods,
            daily_records=[],
            get_rate=get_rate,
            right_enabled=False,
        )

        assert result.entitled is False
        assert result.not_entitled_reason == "disabled"


class TestPatternTypeNone:
    """Pattern type 'none' means no lodging nights."""

    def test_pattern_none(self):
        employment_periods = [
            make_employment_period("EP1", date(2024, 1, 1), date(2024, 12, 31))
        ]
        lodging_input = LodgingInput(
            periods=[
                make_lodging_period(
                    "LP1",
                    date(2024, 1, 1),
                    date(2024, 12, 31),
                    pattern_type="none",
                )
            ]
        )

        def get_rate(d: date) -> Decimal:
            return Decimal("143.50")

        result = compute_meal_allowance(
            industry="construction",
            lodging_input=lodging_input,
            employment_periods=employment_periods,
            daily_records=[],
            get_rate=get_rate,
            right_enabled=True,
        )

        # No active periods = not entitled
        assert result.entitled is False
        assert result.not_entitled_reason == "no_lodging_input"


# =============================================================================
# Official rates (user approval 21.12.2026): sum of the 4 meals in the
# Wage Commissioner's circulars, per תקשי"ר 26.231
# =============================================================================

@pytest.mark.parametrize("day,rate", [
    (date(2017, 5, 31), "116.00"),   # 18.00 + 52.00 + 23.00 + 23.00 (from 1.6.2013)
    (date(2017, 6, 1), "124.20"),    # 19.30 + 55.70 + 24.60 + 24.60 (circular 2017-1-34)
    (date(2021, 6, 30), "124.20"),
    (date(2021, 7, 1), "132.90"),    # 20.70 + 59.60 + 26.30 + 26.30 (circular 2021-3-13)
    (date(2022, 10, 1), "142.80"),   # 22.20 + 64.00 + 28.30 + 28.30 (circular 2023-1-3)
    (date(2024, 8, 31), "142.80"),
    (date(2024, 9, 1), "153.00"),    # 23.80 + 68.60 + 30.30 + 30.30 (circular 2024-1-29)
])
def test_official_meal_rates(day, rate):
    from app.utils.static_data import get_static_data
    assert get_static_data().get_meal_allowance_rate(day, "construction") == Decimal(rate)


def test_official_copies_match_csv():
    """Every circular copy in data/official_sources sums to the CSV rate of its period."""
    import json
    from pathlib import Path
    from app.utils.static_data import get_static_data
    data = json.loads((Path(__file__).parent.parent / "data" / "official_sources" / "meal_takshir.json")
                      .read_text(encoding="utf-8"))
    sd = get_static_data()
    for c in (d for d in data["docs"] if "meals" in d):
        for i, day in ((0, c["prev_from"]), (1, c["from"])):
            total = sum(Decimal(v[i]) for v in c["meals"].values())
            assert sd.get_meal_allowance_rate(date.fromisoformat(day), "construction") == total, c["number"]
        for img in c["images"]:
            assert (Path(__file__).parent.parent / "data" / "official_sources" / img["file"]).exists()
