"""Layer 5: overtime, holidays, recreation and vacation results."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .enums import WeekType


@dataclass
class OvertimeMonthlyBreakdown:
    month: tuple[int, int] = (0, 0)
    claim_amount: Decimal = Decimal("0")
    regular_hours: Decimal = Decimal("0")
    ot_hours: Decimal = Decimal("0")
    shifts_count: int = 0


@dataclass
class OvertimeResult:
    total_claim: Decimal = Decimal("0")
    monthly_breakdown: list[OvertimeMonthlyBreakdown] = field(default_factory=list)


@dataclass
class HolidayEntry:
    name: str = ""
    hebrew_date: str = ""
    gregorian_date: date | None = None
    employed_on_date: bool = False
    before_seniority: bool = False
    day_of_week: str = ""
    week_type: WeekType | None = None
    is_rest_day: bool = False
    is_eve_of_rest: bool = False
    excluded: bool = False
    exclude_reason: str | None = None
    entitled: bool = False
    day_value: Decimal | None = None
    claim_amount: Decimal | None = None
    removed_from_pattern: bool = False  # Fell on a pattern work day: not counted as a work day
    in_monthly_wage: bool = False  # On a day paid by a monthly wage that already holds the holiday


@dataclass
class HolidayTempPayMonth:
    """Temporary worker's monthly pay instead of holidays (agriculture/gardening)."""
    month: tuple[int, int] = (0, 0)
    monthly_wage: Decimal = Decimal("0")  # full-time monthly salary × job scope
    rate: Decimal = Decimal("0")          # 0.02
    amount: Decimal = Decimal("0")


@dataclass
class HolidayYearResult:
    year: int = 0
    holidays: list[HolidayEntry] = field(default_factory=list)
    election_day_entitled: bool = False
    election_day_value: Decimal | None = None
    # Written by the limitation phase: he worked, inside the claim period, on a wage that gives the
    # day of choice (holidays/SKILL.md §Industry Rules)
    election_day_claimed: bool | None = None
    total_entitled_days: int = 0
    total_claim: Decimal = Decimal("0")
    # Written by the limitation phase (display only): holidays dated inside the window
    # + the election day's share. Summed over the years = per_right["holidays"].claimable_amount
    claimable_claim: Decimal | None = None
    # Agriculture / gardening: months before the gate, paid a share of the wage instead
    temp_pay_months: list[HolidayTempPayMonth] = field(default_factory=list)
    temp_pay_total: Decimal = Decimal("0")


@dataclass
class HolidaysResult:
    seniority_eligibility_date: date | None = None
    per_year: list[HolidayYearResult] = field(default_factory=list)
    grand_total_days: int = 0
    grand_total_claim: Decimal = Decimal("0")
    # The industry's order (holidays/SKILL.md §Industry Rules), for display and the claim
    industry: str = ""
    extra_day_kind: str = ""        # "" | "election" (construction) | "choice"
    pay_on_rest_day: bool = False
    gate_kind: str = "months"       # "months" | "work_days" | "none"
    gate_count: int = 3


@dataclass
class RecreationDayValueSegment:
    """A segment within an employment year where day_value is constant."""
    segment_start: date | None = None
    segment_end: date | None = None
    day_value: Decimal = Decimal("0")
    day_value_effective_date: date | None = None
    weight: Decimal = Decimal("0")  # days_in_segment / total_year_days
    segment_value: Decimal = Decimal("0")  # weight × entitled_days × day_value


@dataclass
class RecreationYearData:
    """Recreation data for a single employment year."""
    year_number: int = 0  # 1, 2, 3, ...
    year_start: date | None = None
    year_end: date | None = None
    is_partial: bool = False
    partial_fraction: Decimal | None = None  # 0 < x < 1, None if full year
    seniority_years: int = 0  # seniority at start of this year
    base_days: int = 0  # days per year from table
    avg_scope: Decimal = Decimal("0")  # average job scope
    entitled_days: Decimal = Decimal("0")  # base_days × partial_fraction × avg_scope
    segments: list[RecreationDayValueSegment] = field(default_factory=list)
    entitled_value: Decimal = Decimal("0")  # Σ segment_value
    # The last day the year's recreation was to be paid on (recreation/SKILL.md §Payment Date), which
    # decides its limitation. None = paid by the month (cleaning, hourly wage)
    payment_due: date | None = None
    # Written by the limitation phase (display only): the part of the year inside the window
    claimable_fraction: Decimal | None = None  # 1 = whole year, 0 = time-barred, 0<x<1 = split
    claimable_value: Decimal | None = None     # entitled_value × claimable_fraction


@dataclass
class RecreationResult:
    """Recreation pay calculation result."""
    entitled: bool = False  # Whether employee met waiting period (1 year)
    not_entitled_reason: str | None = None  # Reason if entitled=False

    industry: str = ""  # general | construction | agriculture | cleaning | metal | wood | wood_large | metal_large | garages | gardening | halls
    industry_fallback_used: bool = False  # True if industry not found and fell back to general
    seniority_basis: str = "industry"  # "industry" | "employer" (settings.json recreation_config)

    years: list[RecreationYearData] = field(default_factory=list)

    grand_total_days: Decimal = Decimal("0")  # Total days (no rounding)
    grand_total_value: Decimal = Decimal("0")  # Total value in NIS (round only in display)

    # Fired after 11+ months: the waiting year was waived (§3 presumption, toggle; 17.12.2026)
    near_year_presumption: bool = False
    # Agriculture/gardening §32(ד): temporary worker's share of the wage in the first months
    # [first day, first permanent day] of every continuous employment
    temp_periods: list[list[date]] = field(default_factory=list)
    temp_pay_months: list[HolidayTempPayMonth] = field(default_factory=list)
    temp_pay_total: Decimal = Decimal("0")


@dataclass
class VacationWeekTypeSegment:
    """A segment within a calendar year with uniform week type."""
    segment_start: date | None = None
    segment_end: date | None = None
    week_type: str = ""  # "five_day" | "six_day"
    weeks_count: Decimal = Decimal("0")
    weight: Decimal = Decimal("0")  # weeks_count / total_weeks_in_year
    base_days: int = 0  # days per table for this week type
    weighted_days: Decimal = Decimal("0")  # weight × base_days


@dataclass
class VacationSeniorityPart:
    """Part of a calendar year with one seniority (vacation/SKILL.md §Seniority Change Within a Year).

    A year in which the seniority rises (anniversary of the months worked) or restarts (break
    longer than 6 months) is split at that date; each part takes the days of its own seniority.
    """
    part_start: date | None = None
    part_end: date | None = None
    seniority_years: int = 0
    work_days: int = 0                          # actual work days in the part
    fraction: Decimal = Decimal("0")            # share of a full year: work_days / Σ work_days × partial_fraction
    weighted_base_days: Decimal = Decimal("0")  # days for a full year at this seniority (week types weighted)
    entitled_days: Decimal = Decimal("0")       # weighted_base_days × fraction


@dataclass
class VacationYearData:
    """Vacation data for a single calendar year."""
    year: int = 0
    year_start: date | None = None  # Jan 1 or employment start (partial)
    year_end: date | None = None  # Dec 31 or employment end (partial)
    is_partial: bool = False
    partial_fraction: Decimal | None = None  # None if full year
    work_days: int = 0  # pattern work days in the year, inside the employment
    # work days that give the full vacation: 200 / 240, a sixth less in a five-day week (§Partial Year)
    full_year_threshold: Decimal = Decimal("0")
    five_day_share: Decimal = Decimal("0")  # share of the year's weeks with exactly 5 work days
    partial_description: str = ""  # e.g. "9 חודשים (אפריל–דצמבר)" for UI
    seniority_years: int = 0
    age_at_year_start: int | None = None  # construction only
    age_55_split: bool = False  # construction: turned 55 this year
    is_55_plus: bool = False  # construction: entire year computed with 55+ table
    youth_days: bool = False  # under 18: the Youth Labour Law §27 gave more days this year (§Under 18)
    turned_18: date | None = None  # the day inside this year on which youth_days stop (split in seniority_parts)
    week_type_segments: list[VacationWeekTypeSegment] = field(default_factory=list)
    # Seniority changes inside the year: one part per seniority (empty = one seniority all year)
    seniority_parts: list[VacationSeniorityPart] = field(default_factory=list)
    weighted_base_days: Decimal = Decimal("0")
    entitled_days: Decimal = Decimal("0")
    avg_daily_salary: Decimal = Decimal("0")
    year_value: Decimal = Decimal("0")
    claimable_fraction: Decimal | None = None  # 1.0=full, 0.0=excluded, 0<x<1=partial (split by limitation)
    # Used-days deduction (optional, off by default — vacation/SKILL.md §Used Days).
    # Written in Phase 3 by apply_used_days, after claimable_fraction is known.
    used_days_applied: Decimal = Decimal("0")   # used days allocated to this year
    used_days_value: Decimal = Decimal("0")     # used_days_applied × avg_daily_salary
    net_days: Decimal = Decimal("0")            # entitled_days − used_days_applied
    net_value: Decimal = Decimal("0")           # net_days × avg_daily_salary
    claimable_days: Decimal = Decimal("0")      # days of this year left in the claim after limitation and used days
    claimable_value: Decimal = Decimal("0")     # claimable_days × avg_daily_salary


@dataclass
class VacationResult:
    """Annual vacation calculation result."""
    entitled: bool = True

    industry: str = ""
    seniority_basis: str = ""  # "employer" | "industry"

    years: list[VacationYearData] = field(default_factory=list)

    grand_total_days: Decimal = Decimal("0")
    grand_total_value: Decimal = Decimal("0")
    # Claimable days after limitation (computed by pipeline after limitation)
    claimable_total_days: Decimal = Decimal("0")
    # Used-days deduction (optional — vacation/SKILL.md §Used Days)
    deduct_used_days: bool = False
    used_days_order: str = ""                        # "oldest_first" | "claim_period_only"
    used_days_input: Decimal = Decimal("0")          # total days the user entered
    grand_total_used_days: Decimal = Decimal("0")    # Σ used_days_applied
    grand_total_used_value: Decimal = Decimal("0")   # Σ used_days_value
    used_days_unallocated: Decimal = Decimal("0")    # days entered beyond what could be deducted
    grand_total_net_days: Decimal = Decimal("0")     # Σ net_days
    grand_total_net_value: Decimal = Decimal("0")    # Σ net_value (amount before limitation)
