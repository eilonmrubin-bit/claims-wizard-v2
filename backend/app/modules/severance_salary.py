"""The determining wage of severance pay and the days of a partial month (severance/SKILL.md
§Last Salary Determination, §Partial Months)."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from ..ssot import EffectivePeriod, LastSalaryInfo, LastSalaryMethod, LastSalaryPMRUsed, PeriodMonthRecord
from ..utils.regular_wage import regular_monthly

AGORA = Decimal("0.01")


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


def _is_reduction(before: PeriodMonthRecord, after: PeriodMonthRecord) -> bool:
    """True if the wage was reduced between the two months (reg 8, severance/SKILL.md): the full-time
    monthly value fell and so did the wage as entered. A lower gross of the same net wage, another
    pattern with the same wage, or a monthly wage cut only with the job scope is not a reduction."""
    if before.salary_monthly.quantize(AGORA) <= after.salary_monthly.quantize(AGORA):
        return False
    same_kind = (before.salary_input_type == after.salary_input_type
                 and before.salary_input_net_or_gross == after.salary_input_net_or_gross)
    return not same_kind or before.salary_input_amount > after.salary_input_amount


def _determine_last_salary(
    period_month_records: list[PeriodMonthRecord],
    effective_periods: list[EffectivePeriod],
) -> tuple[LastSalaryInfo, dict[tuple[str, tuple[int, int]], Decimal]]:
    """The determining wage of one continuous employment (severance/SKILL.md §Last Salary
    Determination, user decision 25.12.2026): the last wage for the whole employment, never an
    average; the months before a reduction use the wage on its eve.

    Returns the info and the wage of each (effective_period_id, month).
    """
    ends = {ep.id: ep for ep in effective_periods}

    def order(pmr: PeriodMonthRecord) -> tuple:
        ep = ends.get(pmr.effective_period_id)
        return pmr.month, ep.start if ep else date.min

    paid = sorted((p for p in period_month_records if p.salary_monthly > 0), key=order)
    if not paid:
        return LastSalaryInfo(), {}

    ref = paid[-1]
    used = [ref]
    salary_used: dict[tuple[str, tuple[int, int]], Decimal] = {}
    for pmr in reversed(paid):
        if _is_reduction(pmr, ref):
            ref = pmr
            used.append(ref)
        salary_used[(pmr.effective_period_id, pmr.month)] = regular_monthly(ref)

    info = LastSalaryInfo(
        last_salary=regular_monthly(paid[-1]),
        wage_rose=any(regular_monthly(p).quantize(AGORA) < salary_used[(p.effective_period_id, p.month)].quantize(AGORA)
                      for p in paid),
        method=LastSalaryMethod.LAST_SALARY if len(used) == 1 else LastSalaryMethod.BEFORE_REDUCTION,
        pmrs_used=[LastSalaryPMRUsed(
            month=p.month, salary_monthly=regular_monthly(p),
            salary_alone=p.salary_monthly, seniority_supplement=p.seniority_supplement,
            family_supplement=p.family_supplement, effective_period_id=p.effective_period_id,
            period_end=ends[p.effective_period_id].end if p.effective_period_id in ends else None,
            before_reduction=i > 0,
        ) for i, p in enumerate(used)],
    )
    return info, salary_used


def determining_wages(
    period_month_records: list[PeriodMonthRecord],
    effective_periods: list[EffectivePeriod],
    ep_group: dict[str, int],
) -> tuple[LastSalaryInfo, dict[tuple[str, tuple[int, int]], Decimal]]:
    """The determining wage of every (effective_period_id, month), each continuous employment (ep_group)
    by its own wages. The info shows the last wage of the latest employment, and the wages that every
    employment was set by."""
    infos: list[LastSalaryInfo] = []
    salary_used: dict[tuple[str, tuple[int, int]], Decimal] = {}
    for g in sorted(set(ep_group.values()), reverse=True):
        eps = [ep for ep in effective_periods if ep_group[ep.id] == g]
        ids = {ep.id for ep in eps}
        info, by_month = _determine_last_salary(
            [p for p in period_month_records if p.effective_period_id in ids], eps)
        if by_month:
            infos.append(info)
            salary_used.update(by_month)
    if not infos:
        return LastSalaryInfo(), {}
    wages = [w for info in infos for w in info.pmrs_used]
    return LastSalaryInfo(
        last_salary=infos[0].last_salary,
        wage_rose=any(info.wage_rose for info in infos),
        method=(LastSalaryMethod.BEFORE_REDUCTION if any(w.before_reduction for w in wages)
                else LastSalaryMethod.LAST_SALARY),
        pmrs_used=wages,
    ), salary_used
