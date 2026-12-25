"""Layer 2: daily records, shifts and weeks."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from datetime import date as _date
from decimal import Decimal
from typing import Optional

from .enums import DaySegmentType, WeekType
from .layer0_input import TimeRange


@dataclass
class DaySegment:
    """Segment of a day with specific type (regular/eve_of_rest/rest)."""
    start: time
    end: time
    type: DaySegmentType = DaySegmentType.REGULAR


@dataclass
class PatternHoliday:
    """A holiday that fell on a pattern work day and was not counted as worked."""
    date: Optional[_date] = None
    name: str = ""
    effective_period_id: str = ""
    pattern_hours: Decimal = Decimal("0")


@dataclass
class DailyRecord:
    """Single day record with templates and segments."""
    date: date
    effective_period_id: str = ""
    day_of_week: int = 0  # 0=Sunday..6=Saturday
    is_work_day: bool = False
    is_rest_day: bool = False

    shift_templates: list[TimeRange] = field(default_factory=list)
    break_templates: list[TimeRange] = field(default_factory=list)
    day_segments: list[DaySegment] | None = None  # Filled by OT stage 3.5

    # Holiday on a pattern work day (pipeline step 1b): no shifts are generated,
    # the pattern's net hours count as paid hours for job scope.
    holiday_name: str | None = None
    holiday_pattern_hours: Decimal = Decimal("0")
    # Holiday eve on a pattern work day whose shifts were changed by holiday_eve_work
    # (pipeline step 1c): the eve's name and its original net pattern hours (job scope).
    holiday_eve_name: str | None = None
    holiday_eve_pattern_hours: Decimal | None = None


@dataclass
class ShiftSegment:
    """Work segment within a shift."""
    start: datetime
    end: datetime


@dataclass
class PricingBreakdown:
    """Pricing breakdown for a shift segment."""
    hours: Decimal = Decimal("0")
    tier: int = 0  # 0, 1, or 2
    in_rest: bool = False
    rate_multiplier: Decimal = Decimal("1")  # 1.00/1.25/1.50/1.75/2.00
    claim_multiplier: Decimal = Decimal("0")  # 0.00/0.25/0.50/0.75/1.00
    hourly_wage: Decimal = Decimal("0")
    claim_amount: Decimal = Decimal("0")
    # Hours beyond the full day a daily wage pays for: claimed at the full rate
    unpaid_base: bool = False


@dataclass
class Shift:
    """Single shift with all OT calculations."""
    id: str
    date: date
    shift_index: int = 0
    effective_period_id: str = ""

    # Stage 1 - Assembly
    start: datetime | None = None
    end: datetime | None = None
    segments: list[ShiftSegment] = field(default_factory=list)
    breaks: list[ShiftSegment] = field(default_factory=list)
    net_hours: Decimal = Decimal("0")

    # Stage 2 - Assignment
    assigned_day: date | None = None
    assigned_week: str = ""
    # The month the shift is counted in: of assigned_day, or of `date` when assigned_day is
    # already outside the shift's effective period (read it through `month`)
    assigned_month: tuple[int, int] | None = None

    # Stage 4 - Threshold
    threshold: Decimal = Decimal("0")
    threshold_reason: str = ""
    eve_name: str = ""  # display: which eve of rest, e.g. "ערב יום כיפור" / "ערב שבת"

    # Stage 5 - Daily OT
    regular_hours: Decimal = Decimal("0")
    ot_tier1_hours: Decimal = Decimal("0")
    ot_tier2_hours: Decimal = Decimal("0")
    daily_ot_hours: Decimal = Decimal("0")
    weekly_ot_hours: Decimal = Decimal("0")

    # Stage 7 - Rest window
    rest_window_regular_hours: Decimal = Decimal("0")
    rest_window_ot_tier1_hours: Decimal = Decimal("0")
    rest_window_ot_tier2_hours: Decimal = Decimal("0")
    non_rest_regular_hours: Decimal = Decimal("0")
    non_rest_ot_tier1_hours: Decimal = Decimal("0")
    non_rest_ot_tier2_hours: Decimal = Decimal("0")
    # A Friday worked in a five-day workplace, where the industry order pays every hour of it at
    # a raised rate (agriculture and gardening order §17(ג), overtime SKILL §Industry Overrides)
    order_friday: bool = False
    rest_name: str = ""  # display: which rest the rest-window hours fall in, e.g. "שבת" / "שמחת תורה"

    # Stage 8 - Pricing (filled in Phase 2)
    claim_amount: Decimal | None = None
    pricing_breakdown: list[PricingBreakdown] | None = None

    @property
    def month(self) -> tuple[int, int] | None:
        """The (year, month) every monthly figure counts this shift in; None when unassigned."""
        if self.assigned_month is not None:
            return self.assigned_month
        return (self.assigned_day.year, self.assigned_day.month) if self.assigned_day else None

    @property
    def listed_day(self) -> date | None:
        """The day the shift is listed on: its assigned day, or the day it started when the
        assigned day is outside its month."""
        day = self.assigned_day
        return day if day is None or (day.year, day.month) == self.month else self.date


@dataclass
class Week:
    """Week record with classification and OT."""
    id: str  # e.g., "2024-W15"
    year: int = 0
    week_number: int = 0
    start_date: date | None = None
    end_date: date | None = None

    # Stage 3 - Classification
    distinct_work_days: int = 0
    week_type: WeekType = WeekType.FIVE_DAY

    # Stage 6 - Weekly OT
    total_regular_hours: Decimal = Decimal("0")
    weekly_ot_hours: Decimal = Decimal("0")
    weekly_threshold: Decimal = Decimal("42")

    # Stage 7 - Rest window
    rest_window_start: datetime | None = None
    rest_window_end: datetime | None = None
    rest_window_work_hours: Decimal = Decimal("0")
    # Saturday rest: the hours worked from havdalah to midnight, rest hours when no notice was given
    saturday_night_hours: Decimal = Decimal("0")

    # Partial week
    is_partial: bool = False
    partial_reason: str | None = None
    partial_detail: str | None = None
