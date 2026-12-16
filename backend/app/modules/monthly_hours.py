"""Monthly hours average (ממוצע שעות חודשי) for the claim, the results and the Excel appendix.

The claim states "X שעות חודשיות, מתוכם Y שעות המזכות בשכר רגיל" and "בממוצע כ-Z שעות נוספות
בחודש". A month the worker started or left in the middle, or that the limitation window cuts,
counts in proportion (user, 16.12.2026), not as a whole month and not left out:

    weight(month)        = employed_days ÷ days_in_month × claim_share(month)
    claimed hours(month) = month hours × claim_share(month)
    average              = Σ claimed hours ÷ Σ weight

claim_share = the month's share inside the claim period (limitation window, by employed days).
Overtime is averaged over the months that have overtime hours only.
See docs/skills/aggregator/SKILL.md §ממוצע שעות חודשי.
"""

from collections.abc import Callable
from decimal import Decimal

from app.ssot import MonthAggregate, MonthlyHoursAverage, MonthlyHoursRow


def compute_monthly_hours_average(
    month_aggregates: list[MonthAggregate],
    claim_share: Callable[[tuple[int, int]], Decimal],
) -> MonthlyHoursAverage:
    rows: list[MonthlyHoursRow] = []
    for m in sorted(month_aggregates, key=lambda a: tuple(a.month)):
        if not m.days_in_month or not m.employed_days:
            continue
        share = Decimal(claim_share(tuple(m.month)))
        if share <= 0:
            continue
        employed = Decimal(m.employed_days) / Decimal(m.days_in_month)
        regular = Decimal(m.total_regular_hours) * share
        ot = Decimal(m.total_ot_hours) * share
        rows.append(MonthlyHoursRow(
            month=tuple(m.month),
            employed_days=m.employed_days,
            days_in_month=m.days_in_month,
            claim_share=share,
            weight=employed * share,
            regular_hours=regular,
            ot_hours=ot,
            total_hours=regular + ot,
        ))
    result = MonthlyHoursAverage(months=rows)
    if not rows:
        return result
    result.weight_total = sum((r.weight for r in rows), Decimal("0"))
    result.total_hours = sum((r.total_hours for r in rows), Decimal("0"))
    result.regular_hours = sum((r.regular_hours for r in rows), Decimal("0"))
    result.ot_hours = sum((r.ot_hours for r in rows), Decimal("0"))
    if result.weight_total > 0:
        result.avg_total_hours = result.total_hours / result.weight_total
        result.avg_regular_hours = result.regular_hours / result.weight_total
    with_ot = [r for r in rows if r.ot_hours > 0]
    result.ot_months = len(with_ot)
    result.ot_weight_total = sum((r.weight for r in with_ot), Decimal("0"))
    if result.ot_weight_total > 0:
        result.avg_ot_hours = result.ot_hours / result.ot_weight_total
    return result
