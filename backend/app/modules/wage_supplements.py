"""The full-time monthly value of the order's seniority bonus and family allowance in each period-month,
which enters the regular wage of overtime, severance and pension.

See docs/skills/seniority-bonus/SKILL.md §In the base of other rights. The pipeline writes the values
to the period-month records before the overtime is priced.
"""

from decimal import Decimal
from typing import NamedTuple

from app.ssot import IndustryAllowanceResult, PeriodMonthRecord, SeniorityBonusResult

from .salary_conversion import DEFAULT_FULL_TIME_HOURS_BASE

ZERO = Decimal("0")
# The work days of a full-time month in a five-day week: 182 hours of 8.4 hours a day. A six-day
# week has more days; the lower number never overstates a daily allowance
FULL_MONTH_DAYS = DEFAULT_FULL_TIME_HOURS_BASE / Decimal("8.4")


class Supplements(NamedTuple):
    seniority: Decimal
    family: Decimal


def compute_wage_supplements(
    seniority_bonus: SeniorityBonusResult | None,
    family_allowance: IndustryAllowanceResult | None,
    family_amounts: dict,
    period_month_records: list[PeriodMonthRecord],
) -> dict[tuple[str, tuple[int, int]], Supplements]:
    """(effective_period_id, month) → the supplements due. family_amounts = the industry's amounts for
    the spouse status ({"monthly", "daily"}); a daily amount counts for the days of a full month."""
    bonus: dict = {}
    for x in (seniority_bonus.monthly_breakdown if seniority_bonus else []):
        bonus[(x.effective_period_id, x.month)] = x.full_month_value
    family: dict = {}
    due = {(x.effective_period_id, x.month): x.basis for x in (family_allowance.monthly_breakdown if family_allowance else [])}
    for pmr in period_month_records:
        basis = due.get((pmr.effective_period_id, pmr.month))
        if basis == "work_days":
            family[(pmr.effective_period_id, pmr.month)] = Decimal(str(family_amounts["daily"])) * FULL_MONTH_DAYS
        elif basis is not None:
            family[(pmr.effective_period_id, pmr.month)] = Decimal(str(family_amounts["monthly"]))
    return {k: Supplements(bonus.get(k, ZERO), family.get(k, ZERO)) for k in {*bonus, *family}}
