"""Layer 0: the input (saved to the .case file)."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from .enums import (
    District,
    HolidayEveWork,
    NetOrGross,
    PatternType,
    RestDay,
    SalaryType,
    SeniorityMethod,
    TerminationReason,
)
from .duration import Duration

if TYPE_CHECKING:
    from app.modules.pattern_translator import PatternSource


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
class HolidayWorkException:
    """One holiday in one calendar year that differs from SSOTInput.worked_holidays."""
    year: int = 0
    holiday_id: str = ""
    worked: bool = False


@dataclass
class LodgingInput:
    """Lodging periods: travel days in every industry, אש"ל in construction."""
    periods: list[LodgingPeriod] = field(default_factory=list)
    # Empty list = no lodging at all.
    # Periods must not overlap. Gaps between periods = no lodging.


@dataclass
class CaseMetadata:
    case_name: str = ""
    created_at: datetime | None = None
    notes: str = ""
    # Free notes of the other form sections, by section key (user, 24.12.2026). Never calculated on
    section_notes: dict[str, str] = field(default_factory=dict)


@dataclass
class PersonalDetails:
    id_number: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    birth_year: int = 0  # Required - rights depend on age
    # Optional full birth date (user, 24.12.2026: workers who started under 18). When given, its
    # year is birth_year. Read through utils/age.py worker_birthday, never directly.
    birth_date: date | None = None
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
    # Why he slept away from home (construction, meal-allowance SKILL §3.2): "employer" (the employer
    # demanded it) | "no_way_home" (no reasonable way home) | "own_choice" (no אש"ל) | None = not stated
    lodging_demand: str | None = None
    lodging_demand_details: str | None = None  # who demanded, when, how: for the claim and the affidavit
    employer_transport: bool | None = None     # the employer drove the workers home each day. None = not stated
    lodging_claim_anyway: bool = False         # the lawyer claims אש"ל though a circumstance is missing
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


# His home, the apartment the defendant supplied, the one he rented, or where the employer picked him up
WORK_SITE_ORIGINS = ("home", "employer_apartment", "own_apartment", "pickup")


@dataclass
class WorkSite:
    """A place the worker travelled to (renovation worker, travel/SKILL.md §Travel Time)."""
    place: str = ""
    start: date | None = None         # None = from the start of the employment
    end: date | None = None           # None = to its end
    days: int | None = None           # work days there in each week / month. None = every work day
    days_unit: str = "week"           # "week" | "month"
    origin: str = "home"              # where the trip began: one of WORK_SITE_ORIGINS
    distance_km: Decimal | None = None  # one way, from the origin
    travel_minutes: Decimal | None = None  # one way, the whole trip
    estimated: bool = False           # the distance and the time came from the program's estimate, unchecked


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
    # Written by the pattern translator for cyclic / statistical patterns, from the cycle itself and
    # not from its dates (user decisions 26.12.2026): most of its weeks have more than 5 work days (a
    # tie = yes), and its average net weekly hours. None = a weekly pattern
    cycle_six_day_week: bool | None = None
    cycle_weekly_hours: Decimal | None = None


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
    # overtime: the daily threshold in a 5-day week, "legal" (8.4) | "nine" (user, 25.12.2026)
    daily_threshold: str = "legal"
    # gardening: by the general law and orders, without the agriculture order (user, 25.12.2026)
    gardening_general_law: bool = False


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
    # The employer gave the worker a clear notice of the weekly rest hours (user, 25.12.2026). Without one
    # a Saturday rest day lasts until midnight (overtime-calculation/SKILL.md §7.2). Only for Saturday.
    rest_hours_notice: bool = False
    district: District = District.TEL_AVIV
    industry: str = "general"
    filing_date: date | None = None
    # The worker worked on holidays that fell on pattern work days (default NO, user
    # decision 12.12.2026; until then yes): when yes the shifts stay and their hours are
    # priced like the rest day.
    worked_on_holidays: bool = False
    # Which holidays he worked (user, 24.12.2026): a list replaces worked_on_holidays, and an
    # exception changes one holiday in one year. None = all or none, by worked_on_holidays.
    worked_holidays: list[str] | None = None
    worked_holiday_exceptions: list[HolidayWorkException] = field(default_factory=list)
    # Work on a holiday eve (user decision 12.12.2026, holidays/SKILL.md)
    holiday_eve_work: HolidayEveWork = HolidayEveWork.AS_EVE_OF_REST
    termination_reason: TerminationReason | None = None  # Required for severance

    # Training fund
    is_construction_foreman: bool = False
    # Cleaning: אחראי ניקיון (cleaning-minimum-wage SKILL) — higher industry minimum
    is_cleaning_supervisor: bool = False
    # Construction: עובד שיפוצים (construction-tariff SKILL §עובד שיפוצים): his tariff table and
    # promotion, and the meals of each work day (daily_meals)
    is_renovation_worker: bool = False
    # ... work days a week on which the employer supplied a meal (0-7). None = none was supplied
    employer_meal_days: int | None = None
    # ... the sites he travelled to, for the travel time beyond 50 km each way (travel_time)
    work_sites: list[WorkSite] = field(default_factory=list)
    training_fund_tiers: list[TrainingFundTier] = field(default_factory=list)

    # Travel allowance (construction)
    travel_distance_km: Decimal | None = None  # One-way distance from home to site
    # What travelling to work and back cost on a work day (travel/SKILL.md §Daily Cost): the lower
    # of it and the order's daily cap is claimed; None → the cap. Wood (up to 20 workers),
    # agriculture, gardening: the actual fare is refunded, never below the general rate
    travel_daily_fare: Decimal | None = None
    travel_route: str = ""  # the legs of the way and what each cost, in the lawyer's words
    lodging_input: 'LodgingInput | None' = None  # Lodging pattern, every industry (אש"ל: construction only)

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


@dataclass
class InputNormalization:
    """One rule by which an answer on the form decided another value (pipeline step 0a)."""
    rule: str = ""  # metal_large | no_permit_no_payslips | sleeps_at_home | future_end
    field: str = ""  # industry | claim_document.payslips | lodging_input | employment_periods
    entered: Any = None  # lodging: how many periods were entered; future_end: the date entered
    used: Any = None
