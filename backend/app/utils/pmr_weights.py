"""Share of each period-month record (PMR) within its calendar month.

A month can hold several PMRs when an input axis changes mid-month (salary,
pattern or employment period). Each PMR's salary_monthly is a full-time
monthly salary, and job_scope belongs to the whole month, so a per-PMR
amount must be weighted by the PMR's share of the month's hours; otherwise
the month is counted once per PMR.
"""

from decimal import Decimal

from ..ssot import MonthAggregate, PeriodMonthRecord


def compute_pmr_weights(
    period_month_records: list[PeriodMonthRecord],
    month_aggregates: list[MonthAggregate],
) -> dict[tuple[str, tuple[int, int]], Decimal]:
    """Return {(effective_period_id, month): weight}; weights in a month sum to 1.

    weight = PMR regular hours / month regular hours. A month with no hours
    splits equally between its PMRs. A single PMR in a month always gets 1.
    """
    month_hours = {ma.month: ma.total_regular_hours for ma in month_aggregates}
    pmrs_per_month: dict[tuple[int, int], int] = {}
    hours_per_month: dict[tuple[int, int], Decimal] = {}
    for pmr in period_month_records:
        pmrs_per_month[pmr.month] = pmrs_per_month.get(pmr.month, 0) + 1
        hours_per_month[pmr.month] = hours_per_month.get(pmr.month, Decimal("0")) + (
            pmr.total_regular_hours or Decimal("0")
        )

    weights: dict[tuple[str, tuple[int, int]], Decimal] = {}
    for pmr in period_month_records:
        count = pmrs_per_month[pmr.month]
        if count == 1:
            weights[(pmr.effective_period_id, pmr.month)] = Decimal("1")
            continue
        total = month_hours.get(pmr.month) or hours_per_month[pmr.month]
        if total and total > 0:
            weights[(pmr.effective_period_id, pmr.month)] = (
                (pmr.total_regular_hours or Decimal("0")) / total
            )
        else:
            weights[(pmr.effective_period_id, pmr.month)] = Decimal("1") / Decimal(count)
    return weights
