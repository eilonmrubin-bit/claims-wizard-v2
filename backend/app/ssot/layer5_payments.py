"""Layer 5: travel, lodging meals, salary completion and industry payments results."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class TravelWeekDetail:
    """Weekly detail for travel allowance calculation."""
    week_start: date | None = None
    week_end: date | None = None
    effective_period_id: str = ""
    work_days: int = 0
    week_pattern: str = "no_lodging"  # "full_lodging" | "daily_return" | "no_lodging"
    travel_days: int = 0
    daily_rate: Decimal = Decimal("0")
    week_travel_value: Decimal = Decimal("0")


@dataclass
class TravelMonthlyBreakdown:
    """Monthly breakdown for limitation module."""
    month: tuple[int, int] = (0, 0)  # (year, month)
    travel_days: int = 0
    # of travel_days: daily commutes from home (work days outside lodging visits); the rest
    # are departure / return days of lodging visits. Claim wording only (user 16.12.2026).
    commute_days: int = 0
    # what a departure / return day and a commute day are worth in this month (a commute is both
    # ways and may cost more, travel/SKILL.md §Daily Cost); None = no such days
    trip_rate: Decimal | None = None
    commute_rate: Decimal | None = None
    claim_amount: Decimal = Decimal("0")


@dataclass
class TravelData:
    """Travel allowance calculation result."""
    # Configuration
    industry: str = ""
    daily_rate: Decimal = Decimal("0")  # effective rate used (22.6 / 26.4 / 39.6)
    distance_km: Decimal | None = None  # from input, construction only
    distance_tier: str | None = None  # "standard" | "far" | null
    actual_fare: bool = False  # wood / agriculture / gardening: the daily fare entered in the form
    # what the form does not say of what the plaintiff has to prove (travel/SKILL.md §Daily Cost):
    # "lodging_periods" | "route" | "daily_cost" | "home_cost". With no cost the rate is the order's daily cap.
    missing_details: list[str] = field(default_factory=list)
    # The plaintiff's cost of a day travelled from home, and of a day of leaving the site or
    # returning to it (one way); None = not entered (travel/SKILL.md §Daily Cost)
    cost_day: Decimal | None = None
    cost_one_way: Decimal | None = None
    cost_below_cap: bool = False  # the cost, lower than the cap, is the rate of at least one month
    split_days: int = 0  # halls: split work days (two shifts on one date) paid twice

    # Lodging Summary
    has_lodging: bool = False
    lodging_periods_count: int = 0  # number of active lodging periods

    # Weekly Detail
    weekly_detail: list[TravelWeekDetail] = field(default_factory=list)

    # Monthly Breakdown (for limitation module)
    monthly_breakdown: list[TravelMonthlyBreakdown] = field(default_factory=list)

    # Totals
    grand_total_travel_days: int = 0
    grand_total_value: Decimal = Decimal("0")
    claim_before_deductions: Decimal = Decimal("0")  # = grand_total_value


@dataclass
class MealAllowanceMonthlyBreakdown:
    """Monthly breakdown for meal allowance calculation."""
    month: tuple[int, int] = (0, 0)  # (year, month)
    nights: Decimal = Decimal("0")  # pro-rated nights this month
    nightly_rate: Decimal = Decimal("0")
    claim_amount: Decimal = Decimal("0")


@dataclass
class MealAllowanceData:
    """Meal allowance (אש"ל) calculation result."""
    # Eligibility
    entitled: bool = False
    not_entitled_reason: str | None = None  # "not_construction" | "no_lodging_input" | "disabled" | "own_choice" | "demand_not_shown"
    # Why the nights are claimed (meal-allowance SKILL §3.2): "employer" | "circumstances" | "lawyer"
    demand_basis: str | None = None
    # The three circumstances; None = the form does not say
    no_transport: bool | None = None
    late_finish: bool | None = None  # most work days of the lodging periods ended after 17:00
    far_from_home: bool | None = None  # 40 km or more

    # Configuration
    industry: str = ""

    # Monthly Breakdown
    monthly_breakdown: list[MealAllowanceMonthlyBreakdown] = field(default_factory=list)

    # Totals
    grand_total_nights: Decimal = Decimal("0")
    grand_total_value: Decimal = Decimal("0")
    claim_before_deductions: Decimal = Decimal("0")  # = grand_total_value


@dataclass
class SalaryCompletionMonthDetail:
    """Minimum-wage gap for one PMR (salary-completion/SKILL.md)."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    minimum_gap: Decimal = Decimal("0")  # In the salary input unit
    hourly_gap: Decimal = Decimal("0")
    hours: Decimal = Decimal("0")  # Regular + OT, less unpaid_hours, and holiday_hours
    unpaid_hours: Decimal = Decimal("0")  # Global pay: claimed in full in overtime, not here
    holiday_hours: Decimal = Decimal("0")  # Holidays inside a monthly wage
    claim_amount: Decimal = Decimal("0")


@dataclass
class SalaryCompletionResult:
    """Salary completion (השלמת שכר מינימום) result."""
    entitled: bool = False
    monthly_breakdown: list[SalaryCompletionMonthDetail] = field(default_factory=list)
    grand_total: Decimal = Decimal("0")


@dataclass
class SeniorityBonusMonthDetail:
    """Seniority bonus of one PMR (seniority-bonus/SKILL.md)."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    completed_years: int = 0  # whole years at the start of the month
    counted_years: int = 0  # years multiplied (per-year units); 1 for tiers
    rate: Decimal = Decimal("0")  # ₪ per hour / ₪ per month per year / share per year
    base: Decimal = Decimal("0")  # hours / job scope / wage × scope / tariff × scope
    offset: Decimal = Decimal("0")  # tariff_gap: personal wage above the minimum (× scope)
    claim_amount: Decimal = Decimal("0")
    full_month_value: Decimal = Decimal("0")  # the bonus of a full-time month (the base of other rights)


@dataclass
class SeniorityBonusResult:
    """Seniority bonus (תוספת ותק) by the industry's extension order."""
    entitled: bool = False
    industry: str = ""
    unit: str = ""  # "hour" | "month_fixed" | "percent" | "tariff_gap"
    source: str = ""  # legal source (order + ruling), shown as a tooltip in the results
    monthly_breakdown: list[SeniorityBonusMonthDetail] = field(default_factory=list)
    grand_total: Decimal = Decimal("0")


@dataclass
class IndustryAllowanceMonthDetail:
    """One PMR of an industry allowance (industry-bonuses/SKILL.md)."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    basis: str = ""  # "work_days" | "monthly_wage" | "job_scope" | "second_shift" | "night_shift"
    base: Decimal = Decimal("0")  # work days / monthly wage × scope / job scope / supplement hours
    rate: Decimal = Decimal("0")  # ₪ per day / share of the wage / ₪ per month / hourly wage
    claim_amount: Decimal = Decimal("0")
    shifts: int = 0  # shift supplement only: the shifts of the month and their working hours
    shift_hours: Decimal = Decimal("0")


@dataclass
class IndustryAllowanceResult:
    """Annual grant / meal money / family allowance by the industry's extension order."""
    entitled: bool = False
    right_id: str = ""  # "annual_grant" | "meal_money" | "family_allowance" | "daily_meals" | "shift_supplement"
    industry: str = ""
    source: str = ""  # legal source, shown as a tooltip in the results
    spouse_status: str = ""  # family allowance only: "not_working" | "working"
    monthly_breakdown: list[IndustryAllowanceMonthDetail] = field(default_factory=list)
    grand_total: Decimal = Decimal("0")


@dataclass
class TravelTimeMonthDetail:
    """One site in one PMR: the time beyond 50 km (travel/SKILL.md §Travel Time)."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    site: int = 0        # place in input.work_sites
    days: int = 0        # days on which he travelled to the site or back
    trips: int = 0       # one-way trips: 2 a day from home, 1 on a day of leaving home or returning
    hours: Decimal = Decimal("0")
    rate: Decimal = Decimal("0")  # the regular hourly wage of the PMR
    claim_amount: Decimal = Decimal("0")


@dataclass
class TravelTimeSite:
    """What was found about one entry of input.work_sites."""
    minutes_beyond: Decimal | None = None  # one way, beyond 50 km. None: distance or time not stated
    days: int = 0
    status: str = ""  # "counted" | "near" (up to 50 km) | "missing" (distance or time) | "no_days"


@dataclass
class TravelTimeResult:
    """Travel time beyond 50 km each way (construction order 2015 §66, renovation worker)."""
    entitled: bool = False
    source: str = ""
    sites: list[TravelTimeSite] = field(default_factory=list)
    monthly_breakdown: list[TravelTimeMonthDetail] = field(default_factory=list)
    grand_total: Decimal = Decimal("0")
    not_entitled_reason: str | None = None  # "no_sites" | "missing" | "near" | "no_days"


@dataclass
class UnlawfulDeductionsMonthDetail:
    month: tuple[int, int] = (0, 0)
    claim_amount: Decimal = Decimal("0")  # the nominal amount deducted that month


@dataclass
class UnlawfulDeductionsResult:
    """The permit cost the employer deducted from the wage (unlawful-deductions/SKILL.md)."""
    entitled: bool = False
    monthly_amount: Decimal = Decimal("0")
    monthly_breakdown: list[UnlawfulDeductionsMonthDetail] = field(default_factory=list)
    grand_total: Decimal = Decimal("0")
