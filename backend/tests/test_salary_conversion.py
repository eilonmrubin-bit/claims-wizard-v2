"""Tests for salary conversion module.

Test cases from docs/skills/salary-conversion/SKILL.md.
"""

import pytest
from datetime import date, time
from decimal import Decimal
from pathlib import Path
import tempfile
import os

from app.modules.salary_conversion import (
    convert_salary,
    get_minimum_wage,
    process_period_month_record,
    _clear_minimum_wage_cache,
    _compute_pattern_avg_hours,
    NET_TO_GROSS_MULTIPLIER,
)
from app.ssot import (
    PeriodMonthRecord,
    EffectivePeriod,
    TimeRange,
    SalaryType,
    NetOrGross,
    WeekType,
)


@pytest.fixture(autouse=True)
def clear_cache():
    """Clear minimum wage cache before each test."""
    _clear_minimum_wage_cache()
    yield
    _clear_minimum_wage_cache()


@pytest.fixture
def test_data_path():
    """Create a test minimum wage CSV file."""
    content = """effective_date,hourly,daily_5day,daily_6day,monthly
2018-04-01,29.12,244.62,212.00,5300.00
2023-04-01,30.61,257.16,222.87,5571.75
2024-04-01,32.30,271.38,235.20,5880.02
2025-04-01,34.32,288.35,249.90,6247.67
"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
        f.write(content)
        path = Path(f.name)
    yield path
    os.unlink(path)


class TestMinimumWageLookup:
    """Test minimum wage historical table lookup."""

    def test_lookup_exact_date(self, test_data_path):
        """Lookup on exact effective date."""
        result = get_minimum_wage(date(2024, 4, 1), "hourly", test_data_path)
        assert result == Decimal("32.30")

    def test_lookup_date_after_effective(self, test_data_path):
        """Lookup date after effective date uses that rate."""
        result = get_minimum_wage(date(2024, 6, 15), "hourly", test_data_path)
        assert result == Decimal("32.30")

    def test_lookup_date_before_next_effective(self, test_data_path):
        """Lookup date before next change uses current rate."""
        result = get_minimum_wage(date(2025, 3, 31), "hourly", test_data_path)
        assert result == Decimal("32.30")  # Still 2024 rate

    def test_lookup_different_types(self, test_data_path):
        """Lookup different wage types."""
        target = date(2024, 6, 1)

        hourly = get_minimum_wage(target, "hourly", test_data_path)
        daily_5 = get_minimum_wage(target, "daily_5day", test_data_path)
        daily_6 = get_minimum_wage(target, "daily_6day", test_data_path)
        monthly = get_minimum_wage(target, "monthly", test_data_path)

        assert hourly == Decimal("32.30")
        assert daily_5 == Decimal("271.38")
        assert daily_6 == Decimal("235.20")
        assert monthly == Decimal("5880.02")

    def test_lookup_old_date(self, test_data_path):
        """Lookup date from old period uses old rate."""
        result = get_minimum_wage(date(2020, 1, 1), "hourly", test_data_path)
        assert result == Decimal("29.12")  # 2018 rate


class TestGrossNormalization:
    """Test Step 1: Net to Gross conversion."""

    def test_net_to_gross_multiplier(self, test_data_path):
        """Net input multiplied by 1.12."""
        result = convert_salary(
            input_amount=Decimal("4800"),
            input_type=SalaryType.MONTHLY,
            input_net_or_gross=NetOrGross.NET,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 4800 * 1.12 = 5376, still below minimum 5880.02
        assert result.minimum_applied is True
        assert result.effective_amount == Decimal("5880.02")

    def test_gross_unchanged(self, test_data_path):
        """Gross input unchanged."""
        result = convert_salary(
            input_amount=Decimal("6000"),
            input_type=SalaryType.MONTHLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 6000 gross > minimum 5880.02
        assert result.minimum_applied is False
        assert result.effective_amount == Decimal("6000")


class TestMinimumWageCheck:
    """Test Step 2: Minimum wage enforcement."""

    def test_below_minimum_hourly(self, test_data_path):
        """Hourly below minimum is flagged and replaced."""
        result = convert_salary(
            input_amount=Decimal("25"),  # Below 32.30
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is True
        assert result.minimum_wage_value == Decimal("32.30")
        assert result.minimum_wage_type == "hourly"
        assert result.minimum_gap == Decimal("7.30")  # 32.30 - 25
        assert result.effective_amount == Decimal("32.30")
        assert result.salary_hourly == Decimal("32.30")

    def test_above_minimum_hourly(self, test_data_path):
        """Hourly above minimum passes through."""
        result = convert_salary(
            input_amount=Decimal("45"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is False
        assert result.minimum_gap == Decimal("0")
        assert result.effective_amount == Decimal("45")
        assert result.salary_hourly == Decimal("45")

    def test_daily_5day_minimum(self, test_data_path):
        """Daily input compared to daily_5day minimum."""
        result = convert_salary(
            input_amount=Decimal("200"),  # Below 271.38
            input_type=SalaryType.DAILY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8.4"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is True
        assert result.minimum_wage_type == "daily_5day"
        assert result.effective_amount == Decimal("271.38")

    def test_daily_6day_minimum(self, test_data_path):
        """Daily input compared to daily_6day minimum for 6-day week."""
        result = convert_salary(
            input_amount=Decimal("200"),  # Below 235.20
            input_type=SalaryType.DAILY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("7.28"),  # full 6-day day = 182 / 25
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.SIX_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is True
        assert result.minimum_wage_type == "daily_6day"
        assert result.effective_amount == Decimal("235.20")

    def test_per_shift_uses_daily_minimum(self, test_data_path):
        """Per-shift input compared to daily minimum."""
        result = convert_salary(
            input_amount=Decimal("200"),  # Below daily minimum
            input_type=SalaryType.PER_SHIFT,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("9"),
            pattern_avg_hours_per_shift=Decimal("9"),  # ≥ full day: unscaled
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is True
        assert result.minimum_wage_type == "daily_5day"  # Not hourly!
        assert result.effective_amount == Decimal("271.38")


class TestConversions:
    """Test Step 3: Conversion to all types."""

    def test_hourly_to_all(self, test_data_path):
        """Convert from hourly to all types."""
        result = convert_salary(
            input_amount=Decimal("45"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8.4"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.salary_hourly == Decimal("45")
        assert result.salary_daily == Decimal("45") * Decimal("8.4")  # 378
        assert result.salary_monthly == Decimal("45") * Decimal("182")  # 8190

    def test_daily_to_all(self, test_data_path):
        """Convert from daily to all types."""
        result = convert_salary(
            input_amount=Decimal("378"),
            input_type=SalaryType.DAILY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8.4"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 378 / 8.4 = 45 hourly
        assert result.salary_hourly == Decimal("45")
        assert result.salary_daily == Decimal("378")
        # 45 * 182 = 8190
        assert result.salary_monthly == Decimal("45") * Decimal("182")

    def test_monthly_to_all(self, test_data_path):
        """Convert from monthly to all types."""
        result = convert_salary(
            input_amount=Decimal("8190"),
            input_type=SalaryType.MONTHLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8.4"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 8190 / 182 = 45 hourly
        assert result.salary_hourly == Decimal("45")
        # 45 * 8.4 = 378
        assert result.salary_daily == Decimal("45") * Decimal("8.4")
        assert result.salary_monthly == Decimal("8190")

    def test_per_shift_to_all(self, test_data_path):
        """Convert from per-shift to all types."""
        result = convert_salary(
            input_amount=Decimal("360"),  # Per shift
            input_type=SalaryType.PER_SHIFT,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=Decimal("8"),
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 360 / 8 = 45 hourly
        assert result.salary_hourly == Decimal("45")
        # 45 * 8 = 360
        assert result.salary_daily == Decimal("360")
        # 45 * 182 = 8190 (always uses full_time_hours_base)
        assert result.salary_monthly == Decimal("8190")


class TestEdgeCases:
    """Test edge cases from skill documentation."""

    def test_minimum_wage_changes_mid_period(self, test_data_path):
        """Minimum wage changes mid-tier - different months use different rates."""
        # March 2024 - still 2023 rate
        result_mar = convert_salary(
            input_amount=Decimal("25"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 3, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # April 2024 - new rate
        result_apr = convert_salary(
            input_amount=Decimal("25"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 4, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result_mar.minimum_wage_value == Decimal("30.61")  # 2023 rate
        assert result_apr.minimum_wage_value == Decimal("32.30")  # 2024 rate

    def test_net_below_minimum_after_gross(self, test_data_path):
        """Net input still below minimum after ×1.12."""
        # Net 4800 * 1.12 = 5376, still below monthly minimum 5880.02
        result = convert_salary(
            input_amount=Decimal("4800"),
            input_type=SalaryType.MONTHLY,
            input_net_or_gross=NetOrGross.NET,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is True
        assert result.effective_amount == Decimal("5880.02")
        # Gap is from gross (5376) to minimum
        assert result.minimum_gap == Decimal("5880.02") - (Decimal("4800") * NET_TO_GROSS_MULTIPLIER)

    def test_zero_salary(self, test_data_path):
        """Zero salary - minimum wage still applies."""
        result = convert_salary(
            input_amount=Decimal("0"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.minimum_applied is True
        assert result.effective_amount == Decimal("32.30")
        assert result.minimum_gap == Decimal("32.30")

    def test_varying_shift_lengths(self, test_data_path):
        """Per-shift with varying shift lengths uses average."""
        # Average 7.5 hours per shift
        result = convert_salary(
            input_amount=Decimal("300"),
            input_type=SalaryType.PER_SHIFT,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=Decimal("7.5"),
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 300 / 7.5 = 40 hourly
        assert result.salary_hourly == Decimal("40")


class TestAntiPatterns:
    """Test anti-patterns from skill doc."""

    def test_monthly_uses_full_time_base(self, test_data_path):
        """salary_monthly always uses full_time_hours_base (182), not actual hours."""
        # Even with 160 actual hours/month, monthly = hourly * 182
        result = convert_salary(
            input_amount=Decimal("45"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 45 * 182 = 8190 (always uses full_time_hours_base, not actual hours)
        assert result.salary_monthly == Decimal("8190")

    def test_conversion_through_hourly_pivot(self, test_data_path):
        """All conversions go through hourly pivot."""
        # Daily to monthly should go daily → hourly → monthly
        result = convert_salary(
            input_amount=Decimal("336"),  # Daily
            input_type=SalaryType.DAILY,
            input_net_or_gross=NetOrGross.GROSS,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 336 / 8 = 42 hourly
        # 42 * 182 = 7644 monthly (always uses full_time_hours_base)
        assert result.salary_hourly == Decimal("42")
        assert result.salary_monthly == Decimal("42") * Decimal("182")

    def test_minimum_after_gross_not_before(self, test_data_path):
        """Minimum check happens AFTER net→gross, not before."""
        # Net 30 → gross 33.60 > minimum 32.30
        result = convert_salary(
            input_amount=Decimal("30"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.NET,
            pattern_avg_hours_per_day=Decimal("8"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 6, 1),
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        # 30 * 1.12 = 33.60 > 32.30
        assert result.minimum_applied is False
        assert result.effective_amount == Decimal("33.60")


class TestPeriodMonthRecordProcessing:
    """Test processing of PeriodMonthRecord."""

    def test_process_record(self, test_data_path):
        """Process a period month record fills all salary fields."""
        # Create EP with 5-day, 8-hour pattern
        ep = EffectivePeriod(
            id="ep1",
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            pattern_work_days=[0, 1, 2, 3, 4],  # Sun-Thu
            pattern_default_shifts=[
                TimeRange(start_time=time(8, 0), end_time=time(16, 0))
            ],
            pattern_default_breaks=[],
            salary_amount=Decimal("45"),
            salary_type=SalaryType.HOURLY,
            salary_net_or_gross=NetOrGross.GROSS,
        )

        pmr = PeriodMonthRecord(
            effective_period_id="ep1",
            month=(2024, 6),
            work_days_count=22,
            shifts_count=22,
            total_regular_hours=Decimal("176"),
            total_ot_hours=Decimal("10"),
        )

        result = process_period_month_record(
            pmr=pmr,
            ep=ep,
            input_amount=Decimal("45"),
            input_type=SalaryType.HOURLY,
            input_net_or_gross=NetOrGross.GROSS,
            week_type=WeekType.FIVE_DAY,
            data_path=test_data_path,
        )

        assert result.salary_input_amount == Decimal("45")
        assert result.salary_input_type == SalaryType.HOURLY
        assert result.salary_input_net_or_gross == NetOrGross.GROSS
        assert result.salary_gross_amount == Decimal("45")
        assert result.minimum_applied is False
        assert result.salary_hourly == Decimal("45")
        assert result.salary_daily == Decimal("360")  # 45 * 8 hours
        # 45 * 182 = 8190 (always uses full_time_hours_base)
        assert result.salary_monthly == Decimal("8190")


class TestPatternAvgHoursComputation:
    """Test that pattern average hours are computed correctly from EP."""

    def test_compute_pattern_avg_hours_6day(self):
        """6-day pattern: Sun-Thu 10.5h, Fri 9.5h → avg 10.3333h/day."""
        from app.ssot import DayShifts

        ep = EffectivePeriod(
            id="EP1",
            start=date(2024, 8, 7),
            end=date(2024, 12, 31),
            pattern_work_days=[0, 1, 2, 3, 4, 5],  # Sun-Fri
            pattern_default_shifts=[],
            pattern_default_breaks=[],
            pattern_per_day={
                0: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                1: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                2: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                3: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                4: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                5: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(16, 0))]),
            },
        )

        avg_day, avg_shift = _compute_pattern_avg_hours(ep)

        # (10.5 * 5 + 9.5) / 6 = 62/6 = 10.3333...
        assert avg_day == Decimal("62") / Decimal("6")
        assert avg_shift == Decimal("62") / Decimal("6")  # 1 shift per day

    def test_pattern_avg_constant_across_months(self, test_data_path):
        """Same pattern, different months → same hourly rate.

        The pattern average is constant per EP, not computed from monthly actuals.
        """
        from app.ssot import DayShifts

        ep = EffectivePeriod(
            id="EP1",
            start=date(2024, 8, 7),
            end=date(2024, 12, 31),
            pattern_work_days=[0, 1, 2, 3, 4, 5],  # Sun-Fri (6 days)
            pattern_default_shifts=[],
            pattern_default_breaks=[],
            pattern_per_day={
                0: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                1: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                2: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                3: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                4: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(17, 0))]),
                5: DayShifts(shifts=[TimeRange(start_time=time(6, 30), end_time=time(16, 0))]),
            },
        )

        avg_day, _ = _compute_pattern_avg_hours(ep)

        # Daily 650 net → gross 728
        result = convert_salary(
            input_amount=Decimal("650"),
            input_type=SalaryType.DAILY,
            input_net_or_gross=NetOrGross.NET,
            pattern_avg_hours_per_day=avg_day,
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 8, 1),
            week_type=WeekType.SIX_DAY,
            data_path=test_data_path,
        )

        # Hourly = 728 / (62/6) = 728 * 6 / 62 ≈ 70.45
        expected_hourly = Decimal("728") / (Decimal("62") / Decimal("6"))
        assert abs(result.salary_hourly - expected_hourly) < Decimal("0.01")


class TestPatternHoursConversion:
    """Test that daily↔hourly uses pattern average hours (constant per EP)."""

    def test_daily_net_650_pattern_avg(self, test_data_path):
        """650 net daily, 10.33 avg pattern hours → ~70.47 hourly.

        Example: Worker paid 650 NIS/day net, pattern 06:30-17:00 (10.5 hours avg).
        A daily wage covers the entire shift as defined by the pattern.
        """
        result = convert_salary(
            input_amount=Decimal("650"),
            input_type=SalaryType.DAILY,
            input_net_or_gross=NetOrGross.NET,
            pattern_avg_hours_per_day=Decimal("10.3333"),
            pattern_avg_hours_per_shift=None,
            target_date=date(2024, 8, 1),
            week_type=WeekType.SIX_DAY,
            data_path=test_data_path,
        )
        # gross = 650 × 1.12 = 728
        # hourly = 728 / 10.3333 ≈ 70.45
        # monthly = 70.45 × 182 ≈ 12,822
        assert abs(result.salary_hourly - Decimal("70.45")) < Decimal("1")
        assert abs(result.salary_daily - Decimal("728")) < Decimal("1")
        assert abs(result.salary_monthly - Decimal("12822")) < Decimal("100")


class TestPartTimeMonthly:
    """Monthly salary of a part-time pattern: minimum × scope; full-time equivalent = salary ÷ scope."""

    def test_half_time_above_scaled_minimum(self, test_data_path):
        r = convert_salary(
            input_amount=Decimal("3000"), input_type=SalaryType.MONTHLY,
            input_net_or_gross=NetOrGross.GROSS, pattern_avg_hours_per_day=Decimal("4.2"),
            pattern_avg_hours_per_shift=None, target_date=date(2024, 6, 1),
            data_path=test_data_path, monthly_scope=Decimal("0.5"),
        )
        # 5880.02 × 0.5 = 2940.01 < 3000 → no completion
        assert r.minimum_applied is False
        assert r.salary_hourly == Decimal("3000") / Decimal("91")
        assert abs(r.salary_monthly - Decimal("6000")) < Decimal("0.0001")

    def test_half_time_below_scaled_minimum(self, test_data_path):
        r = convert_salary(
            input_amount=Decimal("2500"), input_type=SalaryType.MONTHLY,
            input_net_or_gross=NetOrGross.GROSS, pattern_avg_hours_per_day=Decimal("4.2"),
            pattern_avg_hours_per_shift=None, target_date=date(2024, 6, 1),
            data_path=test_data_path, monthly_scope=Decimal("0.5"),
        )
        assert r.minimum_applied is True
        assert r.minimum_gap == Decimal("440.01")
        assert r.salary_monthly == Decimal("5880.02")

    def test_pattern_scope(self):
        from app.modules.salary_conversion import _compute_pattern_scope
        ep = EffectivePeriod(id="ep", start=date(2024, 1, 1), end=date(2024, 12, 31),
                             pattern_work_days=[0, 1, 2, 3, 4],
                             pattern_default_shifts=[TimeRange(start_time=time(8, 0), end_time=time(12, 12))],
                             pattern_default_breaks=[])
        assert _compute_pattern_scope(ep, Decimal("182")) == Decimal("0.5")


def test_short_day_daily_minimum_scaled(test_data_path):
    """4.2-hour days (half of 8.4): daily 150 vs 271.38 × 0.5 = 135.69 → no completion."""
    r = convert_salary(
        input_amount=Decimal("150"), input_type=SalaryType.DAILY, input_net_or_gross=NetOrGross.GROSS,
        pattern_avg_hours_per_day=Decimal("4.2"), pattern_avg_hours_per_shift=None,
        target_date=date(2024, 6, 1), week_type=WeekType.FIVE_DAY, data_path=test_data_path,
    )
    assert r.minimum_applied is False
    assert r.minimum_wage_value == Decimal("271.38") * Decimal("4.2") / (Decimal("182") / Decimal("21.67"))
