"""Layer 5: the severance pay result."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .enums import (
    LastSalaryMethod,
    Section14Status,
    SeveranceLimitationType,
    SeverancePath,
    TerminationReason,
)


@dataclass
class LastSalaryPMRUsed:
    """A month whose wage is a determining wage: the last, or the one on the eve of a reduction."""
    month: tuple[int, int] = (0, 0)
    salary_monthly: Decimal = Decimal("0")
    salary_alone: Decimal = Decimal("0")  # salary_monthly without the two supplements below
    seniority_supplement: Decimal = Decimal("0")  # inside salary_monthly: the order's seniority bonus
    family_supplement: Decimal = Decimal("0")  # and family allowance
    effective_period_id: str = ""
    period_end: date | None = None  # the last day of that wage's effective period
    before_reduction: bool = False  # the wage on the eve of a reduction


@dataclass
class LastSalaryInfo:
    """Information about last salary determination."""
    last_salary: Decimal = Decimal("0")
    method: LastSalaryMethod = LastSalaryMethod.LAST_SALARY
    wage_rose: bool = False  # some month was paid less than its determining wage
    # [0] = the last wage; then going back: the eve of each reduction, and the last wage (and
    # reductions) of each earlier employment, before a break of more than six months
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
    # required contributions, general order: the average wage, when it capped the insured wage
    # (as PensionMonthData.wage_ceiling)
    wage_ceiling: Decimal | None = None
    # the employed part of that month, and its calendar days (user, 24.12.2026): the ceiling × the part
    wage_ceiling_share: Decimal = Decimal("1")
    wage_ceiling_days: int = 0
    amount: Decimal = Decimal("0")
    # full severance, section 14 holds: the part of the month deposited for, and the sum of the
    # severance that the deposit replaces (user, 25.12.2026)
    deposited_share: Decimal = Decimal("0")
    section_14_covered: Decimal = Decimal("0")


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
    required_in_deposit_periods: Decimal | None = None  # section 14 holds for part of the employment only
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
    # The end of the pension order's six months, when they set the start of the contributions (a worker
    # not insured when he started, general order); None: insured, a day-one industry, or a later age
    waiting_end: date | None = None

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

    # Path B after a break of more than 6 months: the order's contributions for the continuous
    # employments short of a year, claimed besides the statutory severance (user, 24.12.2026)
    short_period_contributions: RequiredContributionsData | None = None

    # Cleaning Additions (shared between full and required)
    ot_addition: OTAdditionData | None = None
    recreation_addition: RecreationAdditionData | None = None

    # Section 14 Comparison
    section_14_comparison: Section14Comparison | None = None
    # Section 14 holds: what the deposits replace (deducted from full_severance), and, when they
    # were made in part of the employment only, the periods entered (user, 25.12.2026)
    section_14_covered: Decimal = Decimal("0")
    # the part of it that comes from deposits above the order's rate, on account of the top-up
    section_14_excess: Decimal = Decimal("0")
    section_14_partial: bool = False
    deposit_periods: list[dict[str, date]] = field(default_factory=list)
    # Section 14 holds: deposits made before the order's minimum age, credited on account of the severance
    # of those months (= deduction_override), and that age (user, 25.12.2026)
    on_account: Decimal = Decimal("0")
    on_account_age: int | None = None

    # Final Claim
    claim_before_deductions: Decimal = Decimal("0")
    deduction_override: Decimal | None = None  # on_account for path A, null for B/C
    total_claim: Decimal = Decimal("0")

    # Monthly Breakdown (for limitation module)
    monthly_breakdown: list[SeveranceMonthlyBreakdown] = field(default_factory=list)
