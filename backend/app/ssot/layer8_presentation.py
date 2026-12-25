"""SSOT layer 8: the presentation (docs/skills/presentation/SKILL.md, ssot/SKILL.md layer 8).

Every number the statement of claim, the Excel appendix and the results screen show is worked
out once, by the `presentation` module, and kept here. Numbers and keys only, never wording.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class Factor:
    """One factor of a calculation line, in the printed order of multiplication."""
    # "months" | "days" | "years" | "hours" | "salary" | "scope" | "rate" | "fraction" | "value" | "count"
    kind: str = "value"
    value: Decimal = Decimal(0)
    places: int = 2            # digits to show (a scope or a rate: digits of the fraction itself)
    basis: str | None = None   # what the value is: "monthly", "last_salary" ...
    numerator: Decimal | None = None
    denominator: Decimal | None = None
    shown: Decimal | None = None  # the value as printed: rounded half up to `places`


@dataclass
class CalcLine:
    key: str = ""              # the kind of line, which picks the wording (not the wording itself)
    start: date | None = None  # the period the line covers (the claim period's part only)
    end: date | None = None
    factors: list[Factor] = field(default_factory=list)
    amount: Decimal = Decimal(0)
    amount_places: int = 2


@dataclass
class LineGroup:
    key: str = ""
    lines: list[CalcLine] = field(default_factory=list)
    total: Decimal | None = None      # sum of the lines (None with one line)
    deduction: Decimal | None = None  # "בניכוי"
    due: Decimal | None = None        # what is left after the deduction


@dataclass
class RightPresentation:
    right_id: str = ""
    groups: list[LineGroup] = field(default_factory=list)
    facts: dict[str, Decimal] = field(default_factory=dict)
    claimed: Decimal = Decimal(0)   # = claim_summary.per_right.after_deductions

    def group(self, key: str) -> LineGroup | None:
        return next((g for g in self.groups if g.key == key), None)


@dataclass
class WageInputFacts:
    """The wage as entered (salary input type and amount) over all the months it was paid:
    the facts chapter states it once (presentation/SKILL.md §facts)."""
    input_type: str = ""
    amount: Decimal = Decimal(0)
    day_hours: Decimal | None = None          # gross daily ÷ gross hourly, when one value (4 digits)
    hourly: Decimal | None = None             # gross hourly, when one value (4 digits)
    # The salary paragraphs (claim_salary): the months with an hourly wage, a net wage's values
    # brought to the gross-up of its first month (by_year: the gross-up changes between years)
    by_year: bool = False
    one_wage: bool = False                    # one hourly wage and one day length (6 digits)
    gross_hourly: Decimal = Decimal(0)
    gross_daily: Decimal = Decimal(0)
    gross_monthly: Decimal = Decimal(0)
    month_hours: Decimal = Decimal(0)         # gross monthly ÷ gross hourly
    day_length: Decimal = Decimal(0)          # gross daily ÷ gross hourly
    unit_hours: Decimal = Decimal(0)          # a shift's hours (per-shift pay), else a day's
    job_scope: Decimal = Decimal(1)           # monthly pay: effective ÷ full-time monthly
    net_hourly: Decimal = Decimal(0)          # the amount entered ÷ unit_hours


@dataclass
class BlockFacts:
    """A period of the facts chapter: consecutive effective periods with the same salary tier
    and work pattern (by content)."""
    start: date | None = None
    end: date | None = None
    salary_tier_id: str = ""
    work_pattern_id: str = ""
    effective_period_ids: list[str] = field(default_factory=list)
    hourly: Decimal = Decimal(0)              # gross hourly: the one value, or the average by work days
    hourly_uniform: bool = True
    daily: Decimal = Decimal(0)               # gross daily, likewise
    daily_uniform: bool = True
    wage_varies: bool = False                 # the daily (2 digits) or hourly (3 digits) wage changes in the block
    unit_hours: Decimal = Decimal(0)          # the hours of a day (a shift for per-shift pay) the wage is divided by; 0 = they vary in the block (the 18th birthday)
    day_value: Decimal = Decimal(0)           # hourly × unit_hours
    month_value: Decimal = Decimal(0)         # hourly × month_hours
    month_hours: Decimal | None = Decimal(182)  # the statutory monthly hours, 173 for a minor's monthly wage; None = they vary in the block
    ot_premium: Decimal = Decimal(0)          # the 25% premium of an overtime hour, on the daily-wage hourly
    net_hourly: Decimal | None = None         # a net daily / per-shift wage ÷ unit_hours
    job_scope: Decimal | None = None          # the most common scope of the block's full months
    net_to_gross: Decimal | None = None       # a net wage: the one gross-up ratio, or the average by work days
    net_to_gross_uniform: bool = True
    claim_share: Decimal = Decimal(1)         # the block's part in the claim period (general limitation)
    claim_days: Decimal = Decimal(0)          # its calendar days × claim_share: the weight of its days a week


@dataclass
class SalaryRecordFacts:
    """A period × month's figures for the results' "איך חושב השכר" steps."""
    effective_period_id: str = ""
    month: tuple[int, int] = (0, 0)
    pattern_days: int = 0                    # the days of the pattern's day lengths
    regular_days: int | None = None          # of them, the days of the regular day's length
    regular_share: Decimal | None = None     # regular_days ÷ pattern_days
    weekly_units: Decimal = Decimal(0)       # a net daily / per-shift wage: days or shifts a week (weekly hours ÷ their length)
    full_time_hours: Decimal = Decimal(0)    # the statutory monthly hours (182)
    monthly_scope: Decimal = Decimal(0)      # a monthly wage: the hours it is divided by ÷ 182
    net_as_gross: bool = False               # a net wage taken as gross (the alternative calculation)


@dataclass
class Facts:
    wage_inputs: list[WageInputFacts] = field(default_factory=list)
    blocks: list[BlockFacts] = field(default_factory=list)
    # The overtime sentence of the facts chapter: "routine_ot" (1 when at least half the weeks
    # worked have overtime), "many_ot" (1 when they average more than 5 overtime hours a week),
    # and the monthly average of each rate's hours in the claim period (key = the shift field)
    hours: dict[str, Decimal] = field(default_factory=dict)
    job_scope_average: Decimal | None = None   # the mean of every month's job scope (results screen)
    salary_records: list[SalaryRecordFacts] = field(default_factory=list)
    long_break: bool = False   # a break of more than 6 months between two employment periods


@dataclass
class GrossUpRow:
    """A run of consecutive months with the same net wage and gross-up (net-to-gross/SKILL.md
    §Display): the claim's gross-up section and the Excel sheet. Values from layer 3
    (period_month_records.net_to_gross); the three last fields are worked out here."""
    first: tuple[int, int] = (0, 0)
    last: tuple[int, int] = (0, 0)
    months: list[tuple[int, int]] = field(default_factory=list)
    tax_year: int = 0
    input_amount: Decimal = Decimal(0)
    input_type: str = ""
    net_month: Decimal = Decimal(0)
    gross_month: Decimal = Decimal(0)
    ratio: Decimal = Decimal(0)
    residency: str = "non_resident"
    details: dict = field(default_factory=dict)      # layer 3 net_to_gross, as stored
    gross_amount: Decimal = Decimal(0)               # the wage as entered × ratio
    total_deductions: Decimal = Decimal(0)           # income tax + national insurance + health + employee pension
    units_per_month: Decimal | None = None           # hours / days / shifts a month (weekly × 52 ÷ 12)
    segment: dict | None = None    # the stretch of gross wages on which the net was solved (net_to_gross.segment_of)
    derivation: dict | None = None # the figures of the Excel derivation table (modules/presentation_gross_table.py)


@dataclass
class LimitationByRight:
    """The results screen's "השפעת ההתיישנות על כל זכות": the rights shown with an amount, largest
    first, each one's share left to claim and its bar's length, and the totals of those rows."""
    rows: list[dict] = field(default_factory=list)   # right_id, claim_share, bar_share (full ÷ the largest full)
    total_full: Decimal = Decimal(0)
    total_after: Decimal = Decimal(0)
    total_expired: Decimal = Decimal(0)
    excluded_by_type: dict[str, Decimal] = field(default_factory=dict)   # limitation type → time-barred amount
    freeze_days: dict[str, int] = field(default_factory=dict)            # limitation type → days of freezes applied
    extension_days: dict[str, int] = field(default_factory=dict)         # limitation type → base − effective window start


@dataclass
class ScreenYear:
    """A year row of a right's breakdown on the results screen: its months' sum, the part claimed
    (a month cut by the limitation window: its claimable amount) and the averages the row shows."""
    year: int = 0
    months: int = 0
    status: str = "claimable"                    # "claimable" | "partial" | "excluded" (by the window start)
    total: Decimal = Decimal(0)
    claimed: Decimal = Decimal(0)
    averages: dict[str, Decimal] = field(default_factory=dict)   # e.g. "salary", "rate", "scope"
    counts: dict[str, int] = field(default_factory=dict)         # e.g. "eligible", "split"
    expired_part: Decimal = Decimal(0)    # a year cut by the window: the sum of its time-barred items (holidays)


@dataclass
class RightScreen:
    """A right's figures on the results screen (presentation/SKILL.md "מסך התוצאות")."""
    years: list[ScreenYear] = field(default_factory=list)          # every year, with its status
    active_years: list[ScreenYear] = field(default_factory=list)   # by month, for a right split at month level
    expired_years: list[ScreenYear] = field(default_factory=list)
    expired_total: Decimal = Decimal(0)
    expired_days: int = 0                                           # holidays: the entitled days of the time-barred years
    rates: list[Decimal] = field(default_factory=list)             # the distinct rates of the claimable months
    month_values: dict[str, Decimal] = field(default_factory=dict) # "YYYY-MM" → a month's figure (e.g. its effective rate)
    flags: dict[str, bool] = field(default_factory=dict)           # e.g. travel "rate_changed"


@dataclass
class OtTier:
    """A tier row of the overtime breakdown: the hours of one rate, split by what is claimed for them."""
    tier: int = 0                 # 0, 1, 2 (pricing_breakdown.tier)
    in_rest: bool = False
    full_hour: bool = False       # the hour itself was not paid (global pay): the whole rate is claimed
    rate_pct: Decimal = Decimal(0)
    hours: Decimal = Decimal(0)
    amount: Decimal = Decimal(0)
    hour_claim: Decimal = Decimal(0)   # what is claimed per hour: the claimed share × the period's hourly wage
    hours_after: Decimal = Decimal(0)  # in the claim period (a month cut by the window: by its fraction)
    amount_after: Decimal = Decimal(0)


@dataclass
class OtHours:
    """Hours of a group of shifts, by kind, as the detailed tab tags them."""
    shifts: int = 0
    regular: Decimal = Decimal(0)       # outside a rest window
    order_friday: Decimal = Decimal(0)  # regular hours of a Friday the industry order pays at 150%
    rest_regular: Decimal = Decimal(0)  # 150%, or the order's rate (rest_regular_pct)
    rest_regular_pct: Decimal = Decimal(150)
    ot1: Decimal = Decimal(0)           # 125%
    rest_ot1: Decimal = Decimal(0)      # 175%
    ot2: Decimal = Decimal(0)           # 150%
    rest_ot2: Decimal = Decimal(0)      # 200%
    claim: Decimal = Decimal(0)


@dataclass
class OtPeriod:
    """An effective period of the overtime breakdown."""
    period_id: str = ""
    first_month: tuple[int, int] | None = None
    last_month: tuple[int, int] | None = None
    last_shift_month: tuple[int, int] | None = None
    hourly_wage: Decimal = Decimal(0)
    salary_input: Decimal = Decimal(0)
    minimum_applied: bool = False
    completion_amount: Decimal = Decimal(0)   # (hourly − the wage entered) × regular hours, when the minimum applied
    shifts: int = 0
    total_hours: Decimal = Decimal(0)
    regular_hours: Decimal = Decimal(0)
    ot_hours: Decimal = Decimal(0)
    total_claim: Decimal = Decimal(0)
    status: str = "claimable"                 # by its last shift's month
    tiers: list[OtTier] = field(default_factory=list)
    tier_hours: Decimal = Decimal(0)          # Σ tiers.hours (the table's total row)
    tier_hours_after: Decimal = Decimal(0)    # Σ tiers.hours_after


@dataclass
class OvertimeScreen:
    total: OtPeriod = field(default_factory=OtPeriod)          # every shift (tiers with hours_after)
    periods: list[OtPeriod] = field(default_factory=list)      # in order of their first shift
    expired_total: Decimal = Decimal(0)                         # the periods wholly time-barred
    expired_shifts_total: Decimal = Decimal(0)                  # the shifts of the months wholly time-barred (detailed tab)
    # "year:2024:active" / "year:2024:expired" (a year's months split by the window start),
    # "month:2024-03", "week:2024-03:<week id>", "day:2024-03-05"
    hours: dict[str, OtHours] = field(default_factory=dict)


@dataclass
class MinimumWageRow:
    """A row of the claim's minimum-wage table: consecutive months with the same legal minimum."""
    first: tuple[int, int] = (0, 0)
    last: tuple[int, int] = (0, 0)
    months: int = 0
    unit: str = "hourly"                 # "hourly" | "monthly"
    value: Decimal = Decimal(0)          # the full-time minimum of the law or the order
    source: str = "national"             # "national" | "youth" | "tariff" | "cleaning"
    grade: int | None = None             # construction tariff grade


@dataclass
class ClaimItems:
    """The claim components the calculation does not compute (unpaid wages, prior notice,
    unlawful dismissal, §26, the notice law): which are included and their amounts, by the form's
    facts, the typed amounts and the defaults (modules/presentation_claim_items.py)."""
    amounts: dict[str, Decimal] = field(default_factory=dict)  # included component → amount
    typed: list[str] = field(default_factory=list)             # the amounts typed in the form
    notice_days: Decimal | None = None   # prior notice by the law's days (None = a month's wage)
    notice_days_places: int = 2          # the digits with which days × day's wage = amount checks out
    notice_daily: Decimal = Decimal(0)   # a day's wage for it: the last monthly salary ÷ 182 × 8.4
                                         # (monthly wage, §3) or ÷ 30 (hourly / daily wage, §4)
    notice_monthly_paid: bool = True     # the wage at the end was monthly: §3 of the law, else §4
    notice_law_full: bool = False        # the notice law at its ceiling ("מלוא סמכות ביה"ד")


@dataclass
class Presentation:
    # The rights move here one plan step at a time (step 3: pension, severance, training fund).
    # facts (the facts chapter) and gross_up arrive in step 6.
    rights: dict[str, RightPresentation] = field(default_factory=dict)
    facts: Facts = field(default_factory=Facts)
    gross_up: list[GrossUpRow] = field(default_factory=list)       # the claim period's months
    gross_up_all: list[GrossUpRow] = field(default_factory=list)   # every month (the alternative calculation)
    limitation_by_right: LimitationByRight = field(default_factory=LimitationByRight)
    screen: dict[str, RightScreen] = field(default_factory=dict)   # right id → the results screen's figures
    overtime_screen: OvertimeScreen = field(default_factory=OvertimeScreen)
    # the summary card: what limitation and the deductions cut off the claim total (0 under half an agora)
    summary_cuts: dict[str, Decimal] = field(default_factory=dict)
    claim_items: ClaimItems = field(default_factory=ClaimItems)
    minimum_wages: list[MinimumWageRow] = field(default_factory=list)  # the claim period, below the minimum
