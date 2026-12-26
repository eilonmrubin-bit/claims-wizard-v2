"""Layer 1: the weaver's output, effective periods and gaps."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .enums import NetOrGross, SalaryType
from .duration import Duration
from .layer0_input import DayShifts, TimeRange


@dataclass
class EffectivePeriod:
    """Atomic period with single work pattern and salary tier."""
    id: str
    start: date
    end: date
    duration: Duration = field(default_factory=Duration)
    employment_period_id: str = ""
    work_pattern_id: str = ""
    salary_tier_id: str = ""

    # Denormalized from axes
    pattern_work_days: list[int] = field(default_factory=list)
    pattern_default_shifts: list[TimeRange] = field(default_factory=list)
    pattern_default_breaks: list[TimeRange] = field(default_factory=list)
    pattern_per_day: dict[int, DayShifts] | None = None
    pattern_daily_overrides: dict[date, DayShifts] | None = None
    pattern_cycle_six_day_week: bool | None = None  # cyclic / statistical only (WorkPattern)
    pattern_cycle_weekly_hours: Decimal | None = None
    salary_amount: Decimal = Decimal("0")
    salary_type: SalaryType = SalaryType.HOURLY
    salary_net_or_gross: NetOrGross = NetOrGross.GROSS
    salary_is_global: bool | None = None
    salary_day_hours_basis: str | None = None
    salary_absence_deduction: bool = False
    salary_absence_divisor_days: Decimal | None = None


@dataclass
class EmploymentGap:
    """Gap between employment periods."""
    start: date
    end: date
    duration: Duration = field(default_factory=Duration)
    before_period_id: str = ""
    after_period_id: str = ""


@dataclass
class TotalEmployment:
    """Summary of entire employment period."""
    first_day: date | None = None
    last_day: date | None = None
    total_duration: Duration = field(default_factory=Duration)
    worked_duration: Duration = field(default_factory=Duration)
    gap_duration: Duration = field(default_factory=Duration)
    periods_count: int = 0
    gaps_count: int = 0
