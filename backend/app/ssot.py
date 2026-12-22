"""SSOT (Single Source of Truth) data structures for Claims Wizard.

This module defines all data structures used throughout the pipeline.
See docs/skills/ssot/SKILL.md for complete documentation.
"""

from dataclasses import dataclass, field
from datetime import date, time, datetime
from datetime import date as _date
from decimal import Decimal
from enum import Enum
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.modules.pattern_translator import PatternSource


# =============================================================================
# Enums
# =============================================================================

class SalaryType(str, Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    MONTHLY = "monthly"
    PER_SHIFT = "per_shift"


class NetOrGross(str, Enum):
    NET = "net"
    GROSS = "gross"


class RestDay(str, Enum):
    SATURDAY = "saturday"
    FRIDAY = "friday"
    SUNDAY = "sunday"


class HolidayEveWork(str, Enum):
    """Work on a holiday eve that is a pattern work day (user decision 12.12.2026)."""
    AS_EVE_OF_REST = "as_eve_of_rest"  # the hours of the eve-of-rest day (Friday) of that week; none there = no work
    REGULAR = "regular"                # the pattern of that weekday, unchanged
    NONE = "none"                      # did not work on the eve


class District(str, Enum):
    JERUSALEM = "jerusalem"
    TEL_AVIV = "tel_aviv"
    HAIFA = "haifa"
    SOUTH = "south"
    GALIL = "galil"


class SeniorityMethod(str, Enum):
    PRIOR_PLUS_PATTERN = "prior_plus_pattern"
    TOTAL_PLUS_PATTERN = "total_plus_pattern"
    MATASH_PDF = "matash_pdf"


class TerminationReason(str, Enum):
    FIRED = "fired"  # פוטר
    RESIGNED_AS_FIRED = "resigned_as_fired"  # התפטר בדין מפוטר
    RESIGNED = "resigned"  # התפטר
    # Work stopped by outside constraints, not by the worker or employer (e.g. war).
    # Severance as for resigned: the order's contributions only (user, 15.12.2026)
    OTHER_STOP = "other_stop"  # הפסקת עבודה אחרת


class SeverancePath(str, Enum):
    SECTION_14_HOLDS = "section_14_holds"  # PATH A
    SECTION_14_FALLS = "section_14_falls"  # PATH B
    CONTRIBUTIONS = "contributions"  # PATH C (resigned)


class Section14Status(str, Enum):
    HOLDS = "holds"
    FALLS = "falls"


class LastSalaryMethod(str, Enum):
    LAST_FULL_PMR = "last_full_pmr"
    AVG_12_MONTHS = "avg_12_months"


class SeveranceLimitationType(str, Enum):
    NONE = "none"
    GENERAL = "general"


class DaySegmentType(str, Enum):
    REGULAR = "regular"
    EVE_OF_REST = "eve_of_rest"
    REST = "rest"


class WeekType(int, Enum):
    FIVE_DAY = 5
    SIX_DAY = 6


class PatternType(str, Enum):
    WEEKLY_SIMPLE = "weekly_simple"
    CYCLIC = "cyclic"
    STATISTICAL = "statistical"


# =============================================================================
# Duration - Common type for all period calculations
# =============================================================================

@dataclass
class Duration:
    """Duration with multiple representations.

    Numeric values are computed by the module creating the period.
    Display string is filled by the Duration formatter in Phase 4.
    """
    days: int = 0
    months_decimal: Decimal = Decimal("0")
    years_decimal: Decimal = Decimal("0")
    months_whole: int = 0
    days_remainder: int = 0
    years_whole: int = 0
    months_remainder: int = 0
    display: str = ""  # Filled by Phase 4 formatter


# =============================================================================
# Layer 0 - Input (saved to .case file)
# =============================================================================

@dataclass
class CaseMetadata:
    case_name: str = ""
    created_at: datetime | None = None
    notes: str = ""


@dataclass
class PersonalDetails:
    id_number: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    birth_year: int = 0  # Required - rights depend on age
    # Net → gross gross-up (net-to-gross SKILL, user decision 13.12.2026): the worker's
    # national-insurance status, credit points (default none: most clients are foreign
    # workers) and marital status (shown with the gross-up)
    residency: str = "non_resident"  # "resident" | "non_resident" | "area" (Palestinian employed in the Area)
    tax_credit_points: Decimal = Decimal("0")
    # Hidden feature (user 13.12.2026, no form field yet): when set, the credit points of each
    # tax year come from credit_points_by_status.csv by status and plaintiff gender, instead of
    # tax_credit_points. "resident" | "foreign_care" | "foreign_other" | "palestinian" | "no_permit"
    worker_status: str | None = None
    # "brackets" = the full gross-up per tax year (default); "fixed_12" = net + 12%, the
    # office's former practice, chosen per case (user, 13.12.2026)
    net_to_gross_method: str = "brackets"  # "brackets" | "fixed_12"
    marital_status: str | None = None  # "single" | "married" | "divorced" | "widowed"


@dataclass
class DefendantDetails:
    name: str | None = None
    id_number: str | None = None
    address: str | None = None
    notes: str | None = None
    # Statement of claim only (several defendants, "ביחד ולחוד"):
    role: str = "employer"       # "employer" | "owner" | "manpower" | "user_company"
    gender: str | None = None    # older versions' choice: "female" = נתבעת | "male" = נתבע. For
                                 # defendant_details: None = claim_document.defendant_gender
    kind: str | None = None      # "company" (נתבעת, ח.פ) | "male" (נתבע, ת.ז) | "female" (נתבעת, ת.ז).
                                 # None = detected from name + id (export/defendant_type.py)


@dataclass
class ClaimDocumentInput:
    """Details used only by the statement-of-claim export (כתב תביעה). Not used in calculation."""
    court_city: str | None = None            # בית הדין (עיר). ריק = לפי המחוז
    case_number: str | None = None           # מספר תיק (סע"ש)
    plaintiff_residence: str | None = None   # מקום מגורים של התובע
    # תושב ישראל (user, 22.12.2026), לאימות תצהיר מרחוק: None = לא צוין, נשאל בהפקה
    resident_in_israel: bool | None = None
    deponent_language: str | None = None     # שפת המצהיר בתצהיר: "arabic" | "hebrew" | None = נשאל בהפקה
    job_title: str | None = None             # תפקיד
    work_conditions: str | None = None       # תנאי עבודה (פירוט עובדתי)
    additional_facts: str | None = None      # פירוט עובדתי נוסף
    termination_details: str | None = None   # נסיבות הפסקת העבודה
    # גרסת התובע המלאה לשעות העבודה, כשהשעות שהוזנו הן הצד הנמוך שלה (user, 21.12.2026, צופאן)
    hours_full_version: str | None = None
    plaintiff_gender: str = "male"           # "male" = תובע | "female" = תובעת
    defendant_gender: str | None = None      # older versions' choice: "female" = נתבעת | "male" = נתבע.
                                             # Now defendant_details.kind; None = detected
    # Facts that decide which claim components are included (user's wording, 10.12.2026):
    work_permit: str | None = None           # None = לא צוין | "with" (באישור עבודה, דו"חות המת"ש) | "without" | "bought" (אישור שקנה מצד שלישי)
    payslips: str | None = None              # None = לא צוין | "received" | "none" | "fictitious"
    managers: list[dict[str, str]] = field(default_factory=list)  # [{role, name}] מי ניהל את התובע בשוטף
    # ניכוי עלות אישורי העבודה מהשכר (user, 21.12.2026): {monthly_amount, start "YYYY-MM", end "YYYY-MM"}
    # (ריק = תחילת/סוף העבודה); None = לא נוכה. עילה "השלמת שכר - ניכויים שלא כדין"
    permit_deduction: dict | None = None
    # None = לא צוין | "home" (בביתו: תקופות הלינה לא נכנסות לחישוב) | "sites" | "employer_apartment"
    # | "own_apartment"
    lodging_place: str | None = None
    home_travel_cost: Decimal | None = None  # עלות נסיעה הביתה הלוך ושוב, ש"ח
    no_employment_notice: bool = False       # לא נחתם הסכם עבודה ולא נמסרה הודעה לעובד
    # הוחתם על הסכם בעברית בלבד, שאינו קורא; אינו הודעה לעובד (user, 11.12.2026)
    contract_hebrew_only: bool = False
    # התפטרות בדין מפוטר, הסיבה (סעיף 11(א)): wage_withholding | pay_cut | no_payslips | humiliation
    resignation_reason: str | None = None
    no_prior_notice: bool = True             # פוטר ללא הודעה מוקדמת (רק כשפוטר) = רכיב הודעה מוקדמת
    no_hearing: bool = True                  # פוטר בלי שימוע (רק כשפוטר) = רכיב פיטורים שלא כדין
    # Components the app does not calculate, amount per id:
    # unpaid_wages, prior_notice, unlawful_dismissal, section_26, notice_law
    # (section_26 / notice_law: included only by payslips / no_employment_notice;
    # no amount = the default, 5,000 / 15,000)
    manual_items: dict[str, Decimal] = field(default_factory=dict)
    # Different defendants in different periods (user, 15.12.2026): [{start, end, defendants}],
    # defendants = places in the form (0 = defendant_details, k = additional_defendants[k-1]).
    # Dates outside every range belong to all the defendants. Splits the claim's amounts only.
    defendant_periods: list[dict] = field(default_factory=list)


@dataclass
class TimeRange:
    start_time: time
    end_time: time


@dataclass
class EmploymentPeriod:
    id: str
    start: date
    end: date
    duration: Duration = field(default_factory=Duration)


@dataclass
class DayShifts:
    shifts: list[TimeRange] = field(default_factory=list)
    breaks: list[TimeRange] | None = None


@dataclass
class WeekPatternB:
    """A single week in a cyclic (Level B) pattern."""
    work_days: list[int] = field(default_factory=list)  # 0=Sunday..6=Saturday
    per_day: dict[int, DayShifts] | None = None  # Key: day of week
    repeats: int = 1  # Number of times this week appears in cycle


@dataclass
class PatternLevelB:
    """Cyclic (Level B) pattern configuration."""
    cycle_length: int = 1
    cycle: list[WeekPatternB] = field(default_factory=list)


@dataclass
class WorkPattern:
    id: str
    start: date
    end: date
    duration: Duration = field(default_factory=Duration)
    work_days: list[int] = field(default_factory=list)  # 0=Sunday..6=Saturday
    default_shifts: list[TimeRange] = field(default_factory=list)
    default_breaks: list[TimeRange] = field(default_factory=list)
    per_day: dict[int, DayShifts] | None = None  # Key: day of week
    daily_overrides: dict[date, DayShifts] | None = None  # Key: specific date
    pattern_type: PatternType | None = None  # weekly_simple, cyclic, statistical
    level_b: PatternLevelB | None = None  # Cyclic pattern configuration


@dataclass
class SalaryTier:
    id: str
    start: date
    end: date
    duration: Duration = field(default_factory=Duration)
    amount: Decimal = Decimal("0")
    type: SalaryType = SalaryType.HOURLY
    net_or_gross: NetOrGross = NetOrGross.GROSS
    # Global pay (a fixed amount that does not grow with overtime), marked by the user:
    # the base of overtime hours was never paid. Unmarked (None/False) = fixed hourly rate.
    is_global: bool | None = None
    # Daily / per-shift wage: the hours it is divided by. "regular" (default, None) = a legal
    # full day, 8 h in a 6-day week / 8.4 h in a 5-day week (user decision 20.12.2026; the
    # longest pattern day when none reaches it), "average" = the pattern average.
    day_hours_basis: str | None = None
    # Monthly wage cut for every day not worked (user decision 10.12.2026): the employer
    # deducted monthly ÷ absence_divisor_days for each absence. Holiday pay is then due
    # (a holiday is also deducted), valued at monthly ÷ absence_divisor_days a day.
    absence_deduction: bool = False
    absence_divisor_days: Decimal | None = None


@dataclass
class SeniorityInput:
    method: SeniorityMethod = SeniorityMethod.PRIOR_PLUS_PATTERN
    prior_months: int | None = None  # Method א - prior seniority before defendant
    total_industry_months: int | None = None  # Method ב - total industry seniority
    matash_file: bytes | None = None  # Method ג


@dataclass
class AlternativeInput:
    """The alternative calculation (תחשיב חלופי), chosen in the results side panel (user,
    13.12.2026). Never saved as the claim: the court documents are always the regular
    calculation. See salary-conversion/SKILL.md and overtime-calculation/SKILL.md."""
    net_as_gross: bool = False           # a salary entered as net is taken as gross (no gross-up)
    hourly_basis: str = "legal"          # overtime: "legal" | "actual_hours"
    claim_scope: str = "legal"           # overtime: "legal" | "premium_only"
    monthly_ot_cap: Decimal | None = None  # overtime: None = all hours; 0 < N <= 60 (amendment 24)
    # net-to-gross: the employee pension share in the gross-up (user, 20.12.2026):
    # "auto" = by the payslips fact (fictitious → included) | "with" | "without"
    employee_pension: str = "auto"


@dataclass
class TrainingFundTier:
    """Custom training fund tier from personal contract.

    Defines employer contribution rate for a seniority range.
    seniority_type: 'industry' (ותק ענפי) | 'employer' (ותק אצל מעסיק)
    from_months: inclusive lower bound in months
    to_months: exclusive upper bound in months. None = no upper limit (open-ended)
    employer_rate: Decimal, e.g. Decimal("0.075") for 7.5%
    """
    seniority_type: str = "employer"       # "employer" | "industry"
    from_months: int = 0
    to_months: int | None = None           # None = ללא הגבלה עליונה
    employer_rate: Decimal = Decimal("0")


@dataclass
class SSOTInput:
    """Layer 0 - All user input. Saved to .case file."""

    case_metadata: CaseMetadata = field(default_factory=CaseMetadata)
    personal_details: PersonalDetails = field(default_factory=PersonalDetails)
    defendant_details: DefendantDetails = field(default_factory=DefendantDetails)
    # Further defendants (2, 3, ...), sued jointly and severally. Statement of claim only.
    additional_defendants: list[DefendantDetails] = field(default_factory=list)

    # Three input axes
    employment_periods: list[EmploymentPeriod] = field(default_factory=list)
    work_patterns: list[WorkPattern] = field(default_factory=list)
    salary_tiers: list[SalaryTier] = field(default_factory=list)

    # Simple inputs
    rest_day: RestDay = RestDay.SATURDAY
    district: District = District.TEL_AVIV
    industry: str = "general"
    filing_date: date | None = None
    # The worker worked on holidays that fell on pattern work days (default NO, user
    # decision 12.12.2026; until then yes): when yes the shifts stay and their hours are
    # priced like the rest day.
    worked_on_holidays: bool = False
    # Work on a holiday eve (user decision 12.12.2026, holidays/SKILL.md)
    holiday_eve_work: HolidayEveWork = HolidayEveWork.AS_EVE_OF_REST
    termination_reason: TerminationReason | None = None  # Required for severance

    # Training fund
    is_construction_foreman: bool = False
    # Cleaning: אחראי ניקיון (cleaning-minimum-wage SKILL) — higher industry minimum
    is_cleaning_supervisor: bool = False
    training_fund_tiers: list[TrainingFundTier] = field(default_factory=list)

    # Travel allowance (construction)
    travel_distance_km: Decimal | None = None  # One-way distance from home to site
    # Wood (up to 20 workers) and agriculture/gardening: the orders refund the actual
    # public-transport fare. Daily fare (all trips of a work day); None → the general rate
    travel_daily_fare: Decimal | None = None
    lodging_input: 'LodgingInput | None' = None  # Lodging pattern for construction

    # Seniority
    seniority_input: SeniorityInput = field(default_factory=SeniorityInput)

    # Toggles and deductions
    right_toggles: dict[str, dict[str, bool]] = field(default_factory=dict)
    deductions_input: dict[str, Decimal] = field(default_factory=dict)
    right_specific_inputs: dict[str, dict[str, Any]] = field(default_factory=dict)

    # Pattern sources (Level B/C patterns for translation)
    pattern_sources: list['PatternSource'] | None = None

    # The alternative calculation: None = the regular calculation (the claim)
    alternative: AlternativeInput | None = None

    # Statement-of-claim export only (כתב תביעה)
    claim_document: ClaimDocumentInput = field(default_factory=ClaimDocumentInput)


# =============================================================================
# Layer 1 - Weaver output
# =============================================================================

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


# =============================================================================
# Layer 2 - Daily records and shifts
# =============================================================================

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
    rest_name: str = ""  # display: which rest the rest-window hours fall in, e.g. "שבת" / "שמחת תורה"

    # Stage 8 - Pricing (filled in Phase 2)
    claim_amount: Decimal | None = None
    pricing_breakdown: list[PricingBreakdown] | None = None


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

    # Partial week
    is_partial: bool = False
    partial_reason: str | None = None
    partial_detail: str | None = None


# =============================================================================
# Layer 3 - Period×Month records
# =============================================================================

@dataclass
class PeriodMonthRecord:
    """Aggregation for a specific effective_period × calendar month."""
    effective_period_id: str = ""
    month: tuple[int, int] = (0, 0)  # (year, month)

    # Hours - from Aggregator
    work_days_count: int = 0
    shifts_count: int = 0
    total_regular_hours: Decimal = Decimal("0")
    total_ot_hours: Decimal = Decimal("0")
    avg_regular_hours_per_day: Decimal = Decimal("0")
    avg_regular_hours_per_shift: Decimal = Decimal("0")
    # Total hours (regular + OT) for salary conversion

    # Salary - from Salary Conversion
    salary_input_amount: Decimal = Decimal("0")
    salary_input_type: SalaryType = SalaryType.HOURLY
    salary_input_net_or_gross: NetOrGross = NetOrGross.GROSS
    salary_gross_amount: Decimal = Decimal("0")
    # Net input only (net-to-gross SKILL): the month's net for the pattern's regular work,
    # the gross that leaves it after that tax year's deductions, gross ÷ net, and the
    # deductions (tax_year, income_tax, tax_before_credits, credit_points,
    # credit_point_value, pension_credit, national_insurance, ni_threshold,
    # ni_reduced_rate, ni_full_rate, employee_pension, employee_pension_rate, residency)
    net_monthly_basis: Decimal | None = None
    gross_monthly_basis: Decimal | None = None
    net_to_gross_ratio: Decimal | None = None
    net_to_gross: dict | None = None
    net_to_gross_method: str | None = None  # "brackets" | "fixed_12"; None for a gross wage

    # Minimum wage check
    minimum_wage_value: Decimal = Decimal("0")
    minimum_wage_type: str = ""
    minimum_applied: bool = False
    minimum_gap: Decimal = Decimal("0")
    # Construction: the order's tariff wage is the industry minimum (construction-tariff
    # SKILL, user decision 11.12.2026). "tariff" when it is higher than the national minimum.
    # Cleaning: the industry minimum wage (cleaning-minimum-wage SKILL, user decision
    # 12.12.2026), "cleaning" only when it is higher than the national minimum.
    minimum_source: str = "national"  # "national" | "youth" | "tariff" | "cleaning"
    minimum_youth_factor: Decimal | None = None  # youth minimum share (70/75/83%) when the worker was under 18
    tariff_grade: int | None = None
    tariff_monthly: Decimal | None = None  # full-time monthly tariff of the month
    # Cleaning industry minimum of the month (full-time monthly and hourly), None elsewhere
    industry_min_monthly: Decimal | None = None
    industry_min_hourly: Decimal | None = None
    effective_amount: Decimal = Decimal("0")

    # Processed salary
    salary_hourly: Decimal = Decimal("0")
    salary_daily: Decimal = Decimal("0")
    salary_monthly: Decimal = Decimal("0")
    # Daily / per-shift GLOBAL wage (any pattern kind): the legal full day it pays for
    # (8.4 / 8 by the pattern; stage 8 uses each week's own type). Hours beyond it in a
    # day were unpaid → claimed in full in overtime (user decisions 09.12 + 20.12.2026).
    daily_pay_covers_hours: Decimal | None = None
    # Cases calculated before 20.12.2026 only (the regular-day rule of 10.12.2026 was
    # replaced by the legal full day): the pattern average was used. Now always False.
    no_regular_day: bool = False
    # Display only (the results' calculation drawer): the hours the input was divided by,
    # the hours of a day's pay, how they were chosen ("full_day" | "longest_day" | "average" |
    # "average_paid" for daily / per-shift, "hourly_full_day" | "hourly_longest_day" for
    # hourly, else the salary type) and the
    # pattern's day lengths [[net hours, number of days], ...] (daily / per-shift).
    salary_unit_hours: Decimal = Decimal("0")
    salary_day_hours: Decimal = Decimal("0")
    salary_hours_basis: str = ""
    pattern_day_lengths: list = field(default_factory=list)
    # Monthly (global) salary pays for 182 × scope regular hours only: every overtime
    # hour was unpaid → claimed in full (user decision 09.12.2026)
    overtime_base_unpaid: bool = False


# =============================================================================
# Layer 4 - Monthly aggregates and seniority
# =============================================================================

@dataclass
class MonthAggregate:
    """Monthly aggregation across all periods."""
    month: tuple[int, int] = (0, 0)  # (year, month)

    # Hours - from Aggregator
    total_regular_hours: Decimal = Decimal("0")
    total_ot_hours: Decimal = Decimal("0")
    total_work_days: int = 0
    total_shifts: int = 0

    # Job scope — from the work pattern (job-scope/SKILL.md)
    full_time_weekly_hours: Decimal = Decimal("42")
    pattern_weekly_hours: Decimal = Decimal("0")  # Average weekly pattern hours of the employed days
    employed_days: int = 0  # Calendar days employed in the month
    days_in_month: int = 0
    raw_scope: Decimal = Decimal("0")  # Σ day pattern scope ÷ days in month
    job_scope: Decimal = Decimal("0")  # min(raw_scope, 1.0)


@dataclass
class SeniorityMonthly:
    """Monthly seniority record."""
    month: tuple[int, int] = (0, 0)
    worked: bool = False
    at_defendant_cumulative: int = 0
    at_defendant_years_cumulative: Decimal = Decimal("0")
    total_industry_cumulative: int = 0
    total_industry_years_cumulative: Decimal = Decimal("0")
    # Seniority at this employer since the last reset (break > 6 months, seniority/SKILL.md)
    employer_seniority_cumulative: int = 0
    employer_seniority_years_cumulative: Decimal = Decimal("0")


@dataclass
class MatashRecord:
    """Record extracted from MATASH PDF."""
    employer_name: str = ""
    start_date: date | None = None
    end_date: date | None = None
    duration: Duration = field(default_factory=Duration)
    industry: str = ""
    is_defendant: bool = False
    is_relevant_industry: bool = False
    months_counted: int = 0


@dataclass
class SeniorityTotals:
    """Total seniority summary."""
    input_method: SeniorityMethod = SeniorityMethod.PRIOR_PLUS_PATTERN
    prior_seniority_months: int = 0
    at_defendant_months: int = 0
    at_defendant_years: Decimal = Decimal("0")
    total_industry_months: int = 0
    total_industry_years: Decimal = Decimal("0")
    employer_seniority_months: int = 0           # since the last reset
    employer_seniority_resets: list[date] = field(default_factory=list)
    matash_records: list[MatashRecord] | None = None


# =============================================================================
# Layer 5 - Rights results (Phase 2)
# =============================================================================

# -----------------------------------------------------------------------------
# Severance Data Structures
# -----------------------------------------------------------------------------

@dataclass
class LastSalaryPMRUsed:
    """PMR entry used in last salary calculation."""
    month: tuple[int, int] = (0, 0)
    salary_monthly: Decimal = Decimal("0")


@dataclass
class LastSalaryInfo:
    """Information about last salary determination."""
    last_salary: Decimal = Decimal("0")
    method: LastSalaryMethod = LastSalaryMethod.LAST_FULL_PMR
    salary_changed_in_last_year: bool = False
    pmrs_used: list[LastSalaryPMRUsed] = field(default_factory=list)


@dataclass
class SeveranceMonthlyDetail:
    """Monthly detail for severance base calculation."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    calendar_days_employed: int = 0
    total_calendar_days: int = 0
    partial_fraction: Decimal = Decimal("0")
    job_scope: Decimal = Decimal("0")
    salary_used: Decimal = Decimal("0")
    amount: Decimal = Decimal("0")


@dataclass
class SeverancePeriodSummary:
    """Period summary for severance calculation."""
    effective_period_id: str = ""
    start: date | None = None
    end: date | None = None
    months_count: int = 0
    avg_job_scope: Decimal = Decimal("0")
    avg_salary_monthly: Decimal | None = None  # Only for required contributions
    subtotal: Decimal = Decimal("0")


@dataclass
class FullSeveranceData:
    """Full severance calculation data."""
    base_total: Decimal = Decimal("0")
    ot_total: Decimal = Decimal("0")  # 0 if not cleaning
    recreation_total: Decimal = Decimal("0")  # 0 if not cleaning or pending
    recreation_pending: bool = False
    grand_total: Decimal = Decimal("0")
    base_monthly_detail: list[SeveranceMonthlyDetail] = field(default_factory=list)
    period_summaries: list[SeverancePeriodSummary] = field(default_factory=list)


@dataclass
class RequiredContributionsData:
    """Required contributions calculation data."""
    base_total: Decimal = Decimal("0")
    ot_total: Decimal = Decimal("0")  # same as full_severance.ot_total
    recreation_total: Decimal = Decimal("0")  # same as full_severance.recreation_total
    grand_total: Decimal = Decimal("0")
    base_monthly_detail: list[SeveranceMonthlyDetail] = field(default_factory=list)
    period_summaries: list[SeverancePeriodSummary] = field(default_factory=list)


@dataclass
class OTAdditionMonthlyDetail:
    """Monthly OT addition detail (cleaning industry)."""
    month: tuple[int, int] = (0, 0)
    effective_period_id: str = ""
    full_ot_monthly_pay: Decimal = Decimal("0")
    job_scope: Decimal = Decimal("0")
    amount: Decimal = Decimal("0")


@dataclass
class OTAdditionData:
    """OT addition data for cleaning industry."""
    rate: Decimal = Decimal("0.06")
    total: Decimal = Decimal("0")
    monthly_detail: list[OTAdditionMonthlyDetail] = field(default_factory=list)


@dataclass
class RecreationAdditionMonthlyDetail:
    """Monthly recreation addition detail (cleaning industry)."""
    month: tuple[int, int] = (0, 0)
    annual_recreation_value: Decimal = Decimal("0")
    monthly_value: Decimal = Decimal("0")
    partial_fraction: Decimal = Decimal("0")
    amount: Decimal = Decimal("0")


@dataclass
class RecreationAdditionData:
    """Recreation addition data for cleaning industry."""
    rate: Decimal = Decimal("0.08333")
    total: Decimal = Decimal("0")
    recreation_pending: bool = True
    monthly_detail: list[RecreationAdditionMonthlyDetail] = field(default_factory=list)


@dataclass
class Section14Comparison:
    """Section 14 comparison data."""
    actual_deposits: Decimal = Decimal("0")
    required_contributions_total: Decimal = Decimal("0")
    difference: Decimal = Decimal("0")  # actual - required
    status: Section14Status | None = None


@dataclass
class SeveranceMonthlyBreakdown:
    """Monthly breakdown for limitation module."""
    month: tuple[int, int] = (0, 0)
    claim_amount: Decimal = Decimal("0")


@dataclass
class SeveranceData:
    """Complete severance calculation result."""
    # Eligibility
    eligible: bool = False
    ineligible_reason: str | None = None
    # Fired after 11+ months: the §3 presumption completed the first year (user, 17.12.2026)
    section_3_presumption: bool = False
    # Less than the minimum year (general rule, 12 months): only the pension order's severance
    # contributions are claimed, as in PATH C (user, 20.12.2026)
    contributions_only: bool = False

    # Path & Status
    termination_reason: TerminationReason | None = None
    industry: str = ""
    path: SeverancePath | None = None
    section_14_status: Section14Status | None = None
    limitation_type: SeveranceLimitationType = SeveranceLimitationType.NONE

    # Rates
    severance_rate: Decimal = Decimal("0.08333")
    contribution_rate: Decimal = Decimal("0")
    ot_addition_rate: Decimal | None = None  # 0.06 for cleaning
    recreation_addition_rate: Decimal | None = None  # 0.08333 for cleaning

    # Last Salary
    last_salary_info: LastSalaryInfo = field(default_factory=LastSalaryInfo)

    # Full Severance
    full_severance: FullSeveranceData = field(default_factory=FullSeveranceData)

    # Required Contributions
    required_contributions: RequiredContributionsData = field(default_factory=RequiredContributionsData)

    # Cleaning Additions (shared between full and required)
    ot_addition: OTAdditionData | None = None
    recreation_addition: RecreationAdditionData | None = None

    # Section 14 Comparison
    section_14_comparison: Section14Comparison | None = None

    # Final Claim
    claim_before_deductions: Decimal = Decimal("0")
    deduction_override: Decimal | None = None  # 0 for path A, null for B/C
    total_claim: Decimal = Decimal("0")

    # Monthly Breakdown (for limitation module)
    monthly_breakdown: list[SeveranceMonthlyBreakdown] = field(default_factory=list)


# -----------------------------------------------------------------------------
# Other Rights Data Structures
# -----------------------------------------------------------------------------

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
    temp_months_end: date | None = None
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
    partial_description: str = ""  # e.g. "9 חודשים (אפריל–דצמבר)" for UI
    seniority_years: int = 0
    age_at_year_start: int | None = None  # construction only
    age_55_split: bool = False  # construction: turned 55 this year
    is_55_plus: bool = False  # construction: entire year computed with 55+ table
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
    # share paid at the industry order's 6% (agriculture, gardening, metal, garages, first 6 months)
    eligible_fraction: Decimal = Decimal("1")
    first_months_share: Decimal = Decimal("0")
    wage_ceiling: Decimal | None = None  # general order: the average wage, when it capped the insured wage
    month_value: Decimal = Decimal("0")  # base_value + the additions (both already × eligible_fraction)


@dataclass
class PensionResult:
    """Pension calculation result."""
    entitled: bool = True
    industry: str = ""
    insured_at_start: bool = False           # §Waiting Period input
    waiting_end: date | None = None          # None = no waiting period (day-one industry or insured)
    age_from: date | None = None             # None = no age condition
    first_months_end: date | None = None     # 6% by the industry order until this day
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


# -----------------------------------------------------------------------------
# Travel Allowance Data Structures
# -----------------------------------------------------------------------------

@dataclass
class VisitGroup:
    """A recurring visit pattern within a lodging period.

    Describes how many nights each visit lasts, and how many such visits
    occur per week or per month.
    """
    id: str = ""
    nights_per_visit: int = 1  # how many nights each visit in this group lasts (>= 1)
    count: int = 1  # how many such visits per week or per month (>= 1)
    # nights contributed by this group = nights_per_visit x count
    # travel days contributed by this group = count x 2 (departure + return per visit)


@dataclass
class LodgingPeriod:
    """Definition of a lodging period with visit groups.

    Defines lodging pattern for a date range.
    pattern_type: 'none' | 'weekly' | 'monthly'
    cycle_weeks: Number of consecutive work weeks per cycle (only for weekly pattern).
                 Default is 1 (standard weekly). When > 1, the travel formula is applied
                 once per block of cycle_weeks, not per individual week.
    visit_groups: list of VisitGroup defining the lodging pattern
    """
    id: str = ""
    start: date | None = None  # inclusive
    end: date | None = None  # inclusive
    snap_to: str | None = None  # "employment_period" | "work_pattern" | None
    snap_ref_id: str | None = None  # id of the snapped EP or WP, if any
    pattern_type: str = "none"  # "none" | "weekly" | "monthly"
    cycle_weeks: int = 1  # relevant only when pattern_type == "weekly"
    visit_groups: list[VisitGroup] = field(default_factory=list)


def total_nights(p: LodgingPeriod) -> int:
    """Compute total nights per unit (week or month) from visit groups."""
    return sum(vg.nights_per_visit * vg.count for vg in p.visit_groups)


def total_visits(p: LodgingPeriod) -> int:
    """Compute total visits per unit (week or month) from visit groups."""
    return sum(vg.count for vg in p.visit_groups)


@dataclass
class LodgingInput:
    """Lodging input for construction workers."""
    periods: list[LodgingPeriod] = field(default_factory=list)
    # Empty list = no lodging at all.
    # Periods must not overlap. Gaps between periods = no lodging.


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


# Meal Allowance (אש"ל) Data Structures
# -----------------------------------------------------------------------------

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
    not_entitled_reason: str | None = None  # "not_construction" | "no_lodging_input" | "disabled"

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
    hours: Decimal = Decimal("0")  # Regular + OT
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
    basis: str = ""  # "work_days" | "monthly_wage" | "job_scope"
    base: Decimal = Decimal("0")  # work days / monthly wage × scope / job scope
    rate: Decimal = Decimal("0")  # ₪ per day / share of the wage / ₪ per month
    claim_amount: Decimal = Decimal("0")


@dataclass
class IndustryAllowanceResult:
    """Annual grant / meal money / family allowance by the industry's extension order."""
    entitled: bool = False
    right_id: str = ""  # "annual_grant" | "meal_money" | "family_allowance"
    industry: str = ""
    source: str = ""  # legal source, shown as a tooltip in the results
    spouse_status: str = ""  # family allowance only: "not_working" | "working"
    monthly_breakdown: list[IndustryAllowanceMonthDetail] = field(default_factory=list)
    grand_total: Decimal = Decimal("0")


@dataclass
class RightsResults:
    """Results for all rights (Phase 2)."""
    overtime: OvertimeResult | None = None
    holidays: HolidaysResult | None = None
    vacation: VacationResult | None = None
    severance: SeveranceData | None = None
    pension: PensionResult | None = None
    recreation: RecreationResult | None = None
    training_fund: TrainingFundData | None = None
    salary_completion: 'SalaryCompletionResult | None' = None
    seniority_bonus: 'SeniorityBonusResult | None' = None
    travel: 'TravelData | None' = None
    meal_allowance: 'MealAllowanceData | None' = None
    annual_grant: 'IndustryAllowanceResult | None' = None
    meal_money: 'IndustryAllowanceResult | None' = None
    family_allowance: 'IndustryAllowanceResult | None' = None


# =============================================================================
# Layer 6 - Limitation results (Phase 3)
# =============================================================================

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


# =============================================================================
# Layer 7 - Deductions and claim summary (Phase 3)
# =============================================================================

@dataclass
class DeductionResult:
    right_id: str = ""
    calculated_amount: Decimal = Decimal("0")
    deduction_amount: Decimal = Decimal("0")
    net_amount: Decimal = Decimal("0")
    show_deduction: bool = False
    show_right: bool = False
    warning: bool = False


@dataclass
class ClaimSummaryRight:
    right_id: str = ""
    name: str = ""
    full_amount: Decimal = Decimal("0")
    after_limitation: Decimal = Decimal("0")
    after_deductions: Decimal = Decimal("0")
    deduction_amount: Decimal = Decimal("0")
    show: bool = False
    limitation_type: str = ""
    limitation_excluded: Decimal = Decimal("0")


@dataclass
class EmploymentSummary:
    worker_name: str | None = None
    defendant_name: str | None = None
    total_duration_display: str = ""
    worked_duration_display: str = ""
    filing_date: date | None = None
    filing_date_display: str = ""


@dataclass
class MonthlyHoursRow:
    """A month of the claim period in the monthly hours average (modules/monthly_hours.py)."""
    month: tuple[int, int] = (0, 0)
    employed_days: int = 0
    days_in_month: int = 0
    claim_share: Decimal = Decimal("1")  # share of the month inside the claim period
    weight: Decimal = Decimal("0")  # employed_days ÷ days_in_month × claim_share
    regular_hours: Decimal = Decimal("0")  # claimed part
    ot_hours: Decimal = Decimal("0")  # claimed part
    total_hours: Decimal = Decimal("0")


@dataclass
class MonthlyHoursAverage:
    """Monthly averages stated in the claim; a partial month counts in proportion (16.12.2026)."""
    months: list[MonthlyHoursRow] = field(default_factory=list)
    weight_total: Decimal = Decimal("0")
    total_hours: Decimal = Decimal("0")
    regular_hours: Decimal = Decimal("0")
    ot_hours: Decimal = Decimal("0")
    avg_total_hours: Decimal = Decimal("0")
    avg_regular_hours: Decimal = Decimal("0")
    ot_months: int = 0  # months with overtime hours
    ot_weight_total: Decimal = Decimal("0")
    avg_ot_hours: Decimal = Decimal("0")  # over the months with overtime only


@dataclass
class ClaimSummary:
    total_before_limitation: Decimal = Decimal("0")
    total_after_limitation: Decimal = Decimal("0")
    total_after_deductions: Decimal = Decimal("0")
    per_right: list[ClaimSummaryRight] = field(default_factory=list)
    employment_summary: EmploymentSummary = field(default_factory=EmploymentSummary)
    monthly_hours: MonthlyHoursAverage = field(default_factory=MonthlyHoursAverage)


# =============================================================================
# Main SSOT structure
# =============================================================================

@dataclass
class SSOT:
    """Single Source of Truth - Complete state of a claim calculation."""

    # Layer 0 - Input
    input: SSOTInput = field(default_factory=SSOTInput)

    # Layer 1 - Weaver output
    effective_periods: list[EffectivePeriod] = field(default_factory=list)
    employment_gaps: list[EmploymentGap] = field(default_factory=list)
    total_employment: TotalEmployment = field(default_factory=TotalEmployment)

    # Layer 2 - Daily records and shifts
    daily_records: list[DailyRecord] = field(default_factory=list)
    pattern_holidays: list['PatternHoliday'] = field(default_factory=list)  # Holidays removed from the pattern
    shifts: list[Shift] = field(default_factory=list)
    weeks: list[Week] = field(default_factory=list)

    # Layer 3 - Period×Month records
    period_month_records: list[PeriodMonthRecord] = field(default_factory=list)

    # Layer 4 - Monthly aggregates and seniority
    month_aggregates: list[MonthAggregate] = field(default_factory=list)
    seniority_monthly: list[SeniorityMonthly] = field(default_factory=list)
    seniority_totals: SeniorityTotals = field(default_factory=SeniorityTotals)

    # Layer 5 - Rights results
    rights_results: RightsResults = field(default_factory=RightsResults)

    # Layer 6 - Limitation results
    limitation_results: LimitationResults = field(default_factory=LimitationResults)

    # Layer 7 - Deductions and claim summary
    deduction_results: dict[str, DeductionResult] = field(default_factory=dict)
    claim_summary: ClaimSummary = field(default_factory=ClaimSummary)
