"""Layer 7: deductions and the claim summary."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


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
