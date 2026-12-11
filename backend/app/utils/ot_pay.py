"""Full pay for overtime and rest-day work in a month (cleaning order 2014 §9(b)(2)).

Shared by severance (6% addition) and pension (7.5% addition) in the cleaning industry.
"""

from decimal import Decimal

from ..ssot import Shift


def full_ot_and_rest_monthly_pay(shifts: list[Shift], month: tuple[int, int]) -> Decimal:
    """Σ hours × rate_multiplier × hourly_wage over the month's pricing parts that are
    overtime (tier > 0) or rest-day work (in_rest). FULL pay, not the premium only.

    Rest-day work was added on 11.12.2026 (user decision on the cleaning order §9(b)(2):
    "בעד עבודה בשעות נוספות או ביום המנוחה").
    """
    total = Decimal("0")
    year, mon = month
    for shift in shifts:
        day = shift.assigned_day
        if day is None or day.year != year or day.month != mon or shift.pricing_breakdown is None:
            continue
        for pb in shift.pricing_breakdown:
            if pb.tier > 0 or pb.in_rest:
                total += pb.hours * pb.rate_multiplier * pb.hourly_wage
    return total
