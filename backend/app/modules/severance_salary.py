"""The determining wage of severance pay and the days of a partial month (severance/SKILL.md
§Last Salary Determination, §Partial Months)."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from ..ssot import EffectivePeriod, LastSalaryInfo, LastSalaryMethod, LastSalaryPMRUsed, PeriodMonthRecord


def _get_calendar_days_in_month(year: int, month: int) -> int:
    """Get the number of days in a month."""
    return calendar.monthrange(year, month)[1]


def _compute_partial_fraction(
    month: tuple[int, int],
    effective_periods: list[EffectivePeriod],
    effective_period_id: str,
) -> tuple[int, int, Decimal]:
    """Compute partial fraction for a month based on employment.

    Returns:
        Tuple of (calendar_days_employed, total_calendar_days, partial_fraction)
    """
    year, mon = month
    total_days = _get_calendar_days_in_month(year, mon)
    month_start = date(year, mon, 1)
    month_end = date(year, mon, total_days)

    # Find the effective period
    ep = None
    for period in effective_periods:
        if period.id == effective_period_id:
            ep = period
            break

    if ep is None:
        return 0, total_days, Decimal("0")

    # Calculate days employed in this month
    employed_start = max(month_start, ep.start)
    employed_end = min(month_end, ep.end)

    if employed_start > employed_end:
        return 0, total_days, Decimal("0")

    days_employed = (employed_end - employed_start).days + 1
    fraction = Decimal(days_employed) / Decimal(total_days)

    return days_employed, total_days, fraction


def _month_fully_employed(month: tuple[int, int], effective_periods: list[EffectivePeriod]) -> bool:
    """True if employment covers every day of the calendar month.

    A month is partial only when employment started or ended inside it (or a gap falls in
    it). A mid-month change of salary or pattern splits the month into several effective
    periods, but the month is still a full month of employment (severance/SKILL.md).
    """
    year, mon = month
    total_days = _get_calendar_days_in_month(year, mon)
    month_start = date(year, mon, 1)
    month_end = date(year, mon, total_days)
    covered: set[int] = set()
    for ep in effective_periods:
        a = max(month_start, ep.start)
        b = min(month_end, ep.end)
        if a <= b:
            covered.update(range(a.day, b.day + 1))
    return len(covered) == total_days


def _determine_last_salary(
    period_month_records: list[PeriodMonthRecord],
    effective_periods: list[EffectivePeriod],
    pmr_weights: dict[tuple[str, tuple[int, int]], Decimal] | None = None,
) -> LastSalaryInfo:
    """Determine the last salary.

    Rule (severance/SKILL.md §Last Salary Determination):
    1. One data point per calendar month of the last 12: a month split by a mid-month
       change counts once, its salary = the PMRs' salary_monthly weighted by their share
       of the month (user decision 10.12.2026: each part of the month counts proportionally).
    2. Keep full months only (employment covers the whole month); none → all months.
    3. Salary did NOT change across them → the last month's salary.
    4. Salary DID change → simple average of the monthly salaries.
    """
    if not period_month_records:
        return LastSalaryInfo()

    # Monthly salary: weighted PMR salaries (a single PMR has weight 1)
    month_salary: dict[tuple[int, int], Decimal] = {}
    for pmr in period_month_records:
        w = (pmr_weights or {}).get((pmr.effective_period_id, pmr.month), Decimal("1"))
        month_salary[pmr.month] = month_salary.get(pmr.month, Decimal("0")) + pmr.salary_monthly * w

    months_desc = sorted(month_salary, reverse=True)
    last_year, last_mon = months_desc[0]

    # Calculate 12 months ago (start of the 12-month window)
    target_mon = last_mon - 11
    if target_mon <= 0:
        twelve_months_ago = (last_year - 1, target_mon + 12)
    else:
        twelve_months_ago = (last_year, target_mon)

    recent = [m for m in months_desc if m >= twelve_months_ago]
    full = [m for m in recent if _month_fully_employed(m, effective_periods)]
    working = full if full else recent

    pmrs_used = [LastSalaryPMRUsed(month=m, salary_monthly=month_salary[m]) for m in working]

    # Weighted sums can differ from the input by a rounding residue: compare to the agora
    distinct = {month_salary[m].quantize(Decimal("0.01")) for m in working}

    if len(distinct) == 1:
        return LastSalaryInfo(
            last_salary=month_salary[working[0]],
            method=LastSalaryMethod.LAST_FULL_PMR,
            salary_changed_in_last_year=False,
            pmrs_used=pmrs_used,
        )
    avg_salary = sum((month_salary[m] for m in working), Decimal("0")) / len(working)
    return LastSalaryInfo(
        last_salary=avg_salary,
        method=LastSalaryMethod.AVG_12_MONTHS,
        salary_changed_in_last_year=True,
        pmrs_used=pmrs_used,
    )
