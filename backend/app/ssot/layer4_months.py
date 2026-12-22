"""Layer 4: monthly totals, job scope and industry seniority."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .enums import SeniorityMethod
from .duration import Duration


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
