"""Layer 6: limitation (התיישנות)."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .duration import Duration


@dataclass
class FreezePeriodApplied:
    name: str = ""
    start_date: date | None = None
    end_date: date | None = None
    days: int = 0
    duration: Duration = field(default_factory=Duration)


@dataclass
class LimitationWindow:
    type_id: str = ""
    type_name: str = ""
    base_window_start: date | None = None
    effective_window_start: date | None = None
    # The first day claimed of what is paid by the month: the general window's boundary month whole, since
    # its wage is due at its end (limitation/SKILL.md §Filtering Results). Vacation: effective_window_start
    claim_start: date | None = None
    freeze_periods_applied: list[FreezePeriodApplied] = field(default_factory=list)
    claimable_duration: Duration = field(default_factory=Duration)  # effective_window_start → filing_date


@dataclass
class PartialMonth:
    month: tuple[int, int] = (0, 0)
    full_amount: Decimal = Decimal("0")
    fraction: Decimal = Decimal("0")
    claimable_amount: Decimal = Decimal("0")
    # Travel days / lodging nights claimed in the month: the month's days × fraction,
    # rounded down to whole days (user decision 10.12.2026). None for other rights.
    claimable_units: Decimal | None = None


@dataclass
class RightLimitationResult:
    limitation_type_id: str = ""
    full_amount: Decimal = Decimal("0")
    claimable_amount: Decimal = Decimal("0")
    excluded_amount: Decimal = Decimal("0")
    claimable_duration: Duration = field(default_factory=Duration)
    excluded_duration: Duration | None = None
    partial_months: list[PartialMonth] | None = None


@dataclass
class TimelineSummary:
    total_employment_days: int = 0
    claimable_days_general: int = 0
    excluded_days_general: int = 0
    claimable_days_vacation: int = 0
    excluded_days_vacation: int = 0
    total_freeze_days: int = 0


@dataclass
class TimelineWorkPeriod:
    start_date: date | None = None
    end_date: date | None = None
    duration: Duration = field(default_factory=Duration)


@dataclass
class TimelineData:
    employment_start: date | None = None
    employment_end: date | None = None
    filing_date: date | None = None
    limitation_windows: list[LimitationWindow] = field(default_factory=list)
    freeze_periods: list[FreezePeriodApplied] = field(default_factory=list)
    work_periods: list[TimelineWorkPeriod] = field(default_factory=list)
    summary: TimelineSummary = field(default_factory=TimelineSummary)


@dataclass
class MonthFraction:
    month: tuple[int, int] = (0, 0)
    fraction: Decimal = Decimal("0")  # 1 = whole month in the window, 0 = time-barred


@dataclass
class WageDelay:
    window_start: date | None = None  # §17א: one year before filing, freezes included
    per_right: dict[str, str] = field(default_factory=dict)  # right id → "wage" | "severance"


@dataclass
class LimitationResults:
    windows: list[LimitationWindow] = field(default_factory=list)
    per_right: dict[str, RightLimitationResult] = field(default_factory=dict)
    timeline_data: TimelineData = field(default_factory=TimelineData)
    # Each month's share in the claim period, per limitation type (ssot/SKILL.md layer 6, 21.12.2026)
    month_fractions: dict[str, list[MonthFraction]] = field(default_factory=dict)
    wage_delay: WageDelay = field(default_factory=WageDelay)
    # True when no filing date was entered and the calculation date was used instead
    filing_date_is_calculation_date: bool = False
