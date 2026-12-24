"""Layer 5: pension and training fund results."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class PensionMonthData:
    """Pension data for a single calendar month."""
    month: tuple[int, int] = (0, 0)  # (year, month)
    month_start: date | None = None
    salary_monthly: Decimal = Decimal("0")
    job_scope: Decimal = Decimal("0")
    pension_rate: Decimal = Decimal("0")
    base_value: Decimal = Decimal("0")  # salary_monthly × rate × job_scope
    # Cleaning order 2014 §9(b) (user decision 11.12.2026): pension on recreation pay,
    # on the full pay for overtime / rest-day work and on travel allowance. 0 elsewhere.
    recreation_base: Decimal = Decimal("0")  # annual full-time recreation ÷ 12 × job_scope
    recreation_addition: Decimal = Decimal("0")  # recreation_base × 7.5%
    ot_base: Decimal = Decimal("0")  # full OT + rest-day pay × job_scope
    ot_addition: Decimal = Decimal("0")  # ot_base × 7.5%
    travel_base: Decimal = Decimal("0")  # travel allowance due for the month
    travel_addition: Decimal = Decimal("0")  # travel_base × 5%
    seniority_bonus_base: Decimal = Decimal("0")  # seniority bonus due for the month
    seniority_bonus_addition: Decimal = Decimal("0")  # × 7.5% (§9(b)(1), user 11.12.2026)
    # §Waiting Period / §Age (user 17.12.2026): share of the month's employed days that are
    # entitled (0 in the waiting period or under age, partial in the boundary month), and the
    # share paid at the lower rate of the first 6 months before 2017 (agriculture, gardening, metal, garages)
    eligible_fraction: Decimal = Decimal("1")
    first_months_share: Decimal = Decimal("0")
    wage_ceiling: Decimal | None = None  # general order: the average wage, when it capped the insured wage
    # the employed part of that month, and its calendar days (user, 24.12.2026): the ceiling × the part
    wage_ceiling_share: Decimal = Decimal("1")
    wage_ceiling_days: int = 0
    month_value: Decimal = Decimal("0")  # base_value + the additions (both already × eligible_fraction)


@dataclass
class PensionResult:
    """Pension calculation result."""
    entitled: bool = True
    industry: str = ""
    insured_at_start: bool = False           # §Waiting Period input
    waiting_end: date | None = None          # None = no waiting period (day-one industry or insured)
    age_from: date | None = None             # None = no age condition
    # restarts after a break of more than 6 months: a new waiting period may be claimed (warning only)
    restarts_after_long_break: list[date] = field(default_factory=list)
    first_months_end: date | None = None     # the lower first-months rate until this day (before 2017)
    months: list[PensionMonthData] = field(default_factory=list)
    grand_total_value: Decimal = Decimal("0")


@dataclass
class TrainingFundSegment:
    """A segment within a month for training fund calculation (split month support)."""
    days: int = 0
    days_total: int = 0
    employer_rate: Decimal = Decimal("0")
    eligible: bool = True
    tier_source: str = "industry"  # "industry" | "custom"
    segment_required: Decimal = Decimal("0")


@dataclass
class TrainingFundMonthDetail:
    """Monthly detail for training fund calculation."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    salary_base: Decimal = Decimal("0")
    recreation_component: Decimal = Decimal("0")
    total_regular_hours: Decimal = Decimal("0")        # from PMR
    month_total_regular_hours: Decimal = Decimal("0")  # from MonthAggregate
    hours_weight: Decimal = Decimal("1")               # = total / month_total
    job_scope: Decimal = Decimal("1")                  # from MonthAggregate
    eligible_this_month: bool = True  # False if all segments are ineligible
    seniority_years: Decimal | None = None  # construction — at start of month
    is_split_month: bool = False
    month_required: Decimal = Decimal("0")  # sum of all segments
    segments: list[TrainingFundSegment] = field(default_factory=list)


@dataclass
class TrainingFundMonthlyBreakdown:
    """Monthly breakdown for limitation module."""
    month: tuple[int, int] = (0, 0)
    claim_amount: Decimal = Decimal("0")


@dataclass
class TrainingFundData:
    """Training fund calculation result."""
    eligible: bool = False
    ineligible_reason: str | None = None
    industry: str = ""
    is_construction_foreman: bool = False
    used_custom_tiers: bool = False
    recreation_pending: bool = False
    monthly_detail: list[TrainingFundMonthDetail] = field(default_factory=list)
    required_total: Decimal = Decimal("0")
    actual_deposits: Decimal = Decimal("0")
    claim_before_deductions: Decimal = Decimal("0")
    monthly_breakdown: list[TrainingFundMonthlyBreakdown] = field(default_factory=list)
