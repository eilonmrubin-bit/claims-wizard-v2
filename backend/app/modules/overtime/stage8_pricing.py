"""Stage 8: Pricing — calculate claim amounts for overtime.

This stage runs in the RIGHTS CALCULATION phase (after salary conversion),
not with stages 1-7 in the INPUT PROCESSING phase.

See docs/skills/overtime-calculation/SKILL.md for complete documentation.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.ssot import Shift, PricingBreakdown, PeriodMonthRecord


# Rate multipliers by tier and rest status
RATE_MULTIPLIERS = {
    # (tier, in_rest) -> rate_multiplier
    (0, False): Decimal("1.00"),
    (1, False): Decimal("1.25"),
    (2, False): Decimal("1.50"),
    (0, True): Decimal("1.50"),
    (1, True): Decimal("1.75"),
    (2, True): Decimal("2.00"),
}

# Claim multipliers (difference from base pay)
# When employer_paid_rest_premium is False
CLAIM_MULTIPLIERS_FULL = {
    # (tier, in_rest) -> claim_multiplier
    (0, False): Decimal("0.00"),  # Regular hours - no claim
    (1, False): Decimal("0.25"),  # 25% bonus
    (2, False): Decimal("0.50"),  # 50% bonus
    (0, True): Decimal("0.50"),   # Rest premium only
    (1, True): Decimal("0.75"),   # Rest + OT tier 1
    (2, True): Decimal("1.00"),   # Rest + OT tier 2
}

# Claim multipliers when employer_paid_rest_premium is True
# (only OT bonus, not rest premium)
CLAIM_MULTIPLIERS_NO_REST = {
    (0, False): Decimal("0.00"),
    (1, False): Decimal("0.25"),
    (2, False): Decimal("0.50"),
    (0, True): Decimal("0.00"),   # No rest premium claim
    (1, True): Decimal("0.25"),   # Only OT tier 1
    (2, True): Decimal("0.50"),   # Only OT tier 2
}


@dataclass
class PricingResult:
    """Result of pricing calculation for a shift."""
    claim_amount: Decimal
    breakdown: list[PricingBreakdown]


def _get_hourly_wage(
    shift: Shift,
    period_month_records: dict[tuple[str, tuple[int, int]], PeriodMonthRecord],
) -> Decimal:
    """Get hourly wage for a shift from period_month_records.

    Args:
        shift: The shift to price
        period_month_records: Map of (effective_period_id, month) -> record

    Returns:
        The hourly wage for the shift's period and month
    """
    if shift.assigned_day is None:
        return Decimal("0")

    key = (
        shift.effective_period_id,
        (shift.assigned_day.year, shift.assigned_day.month),
    )

    record = period_month_records.get(key)
    if record is None:
        return Decimal("0")

    return record.salary_hourly


def price_shift(
    shift: Shift,
    hourly_wage: Decimal,
    employer_paid_rest_premium: bool = False,
    unpaid_hours: Decimal = Decimal("0"),
) -> PricingResult:
    """Calculate claim amount for a single shift.

    Uses the hour breakdown from stage 7 (rest_window_* and non_rest_* fields).

    Args:
        shift: The shift with OT tiers and rest window hours filled
        hourly_wage: The hourly wage for this shift
        employer_paid_rest_premium: If True, exclude rest premium from claim
        unpaid_hours: Hours of this shift beyond the full day a daily / per-shift wage
            pays for (user decision 09.12.2026). Their base pay (100%) was never paid,
            so they are claimed at 100% + the premium. Taken from the highest tier first.

    Returns:
        PricingResult with total claim amount and breakdown
    """
    claim_multipliers = (
        CLAIM_MULTIPLIERS_NO_REST if employer_paid_rest_premium
        else CLAIM_MULTIPLIERS_FULL
    )

    breakdown = []
    total_claim = Decimal("0")

    # Process each combination of (tier, in_rest)
    hour_segments = [
        # (hours, tier, in_rest)
        (shift.non_rest_regular_hours, 0, False),
        (shift.non_rest_ot_tier1_hours, 1, False),
        (shift.non_rest_ot_tier2_hours, 2, False),
        (shift.rest_window_regular_hours, 0, True),
        (shift.rest_window_ot_tier1_hours, 1, True),
        (shift.rest_window_ot_tier2_hours, 2, True),
    ]

    # Unpaid hours are the last hours of the day: highest tier first
    remaining_unpaid = max(unpaid_hours, Decimal("0"))
    unpaid_by_segment: dict[int, Decimal] = {}
    for idx in (5, 2, 4, 1, 3, 0):
        hours = hour_segments[idx][0]
        if remaining_unpaid <= 0 or hours <= 0:
            continue
        take = min(hours, remaining_unpaid)
        unpaid_by_segment[idx] = take
        remaining_unpaid -= take

    for idx, (hours, tier, in_rest) in enumerate(hour_segments):
        if hours <= 0:
            continue

        rate_multiplier = RATE_MULTIPLIERS[(tier, in_rest)]
        unpaid = unpaid_by_segment.get(idx, Decimal("0"))
        parts = [(hours - unpaid, False), (unpaid, True)]
        for part_hours, is_unpaid in parts:
            if part_hours <= 0:
                continue
            claim_multiplier = claim_multipliers[(tier, in_rest)] + (Decimal("1") if is_unpaid else Decimal("0"))
            claim_amount = hourly_wage * claim_multiplier * part_hours

            breakdown.append(PricingBreakdown(
                hours=part_hours,
                tier=tier,
                in_rest=in_rest,
                rate_multiplier=rate_multiplier,
                claim_multiplier=claim_multiplier,
                hourly_wage=hourly_wage,
                claim_amount=claim_amount,
                unpaid_base=is_unpaid,
            ))

            total_claim += claim_amount

    return PricingResult(
        claim_amount=total_claim,
        breakdown=breakdown,
    )


def run_pricing(
    shifts: list[Shift],
    period_month_records: dict[tuple[str, tuple[int, int]], PeriodMonthRecord],
    employer_paid_rest_premium: bool = False,
) -> list[Shift]:
    """Run pricing on all shifts.

    Args:
        shifts: List of shifts with OT tiers and rest window hours filled
        period_month_records: Map of (effective_period_id, month) -> record
        employer_paid_rest_premium: If True, exclude rest premium from claim

    Returns:
        List of shifts with claim_amount and pricing_breakdown filled
    """
    # Daily / per-shift wage: hours beyond the full day it pays for were unpaid.
    # They are the day's last hours, so they go to the latest shifts first.
    unpaid_per_shift: dict[int, Decimal] = {}
    by_day: dict = {}
    for shift in shifts:
        if shift.assigned_day is not None:
            by_day.setdefault(shift.assigned_day, []).append(shift)
    for day, day_shifts in by_day.items():
        first = day_shifts[0]
        record = period_month_records.get((first.effective_period_id, (day.year, day.month)))
        cap = getattr(record, "daily_pay_covers_hours", None) if record else None
        if cap is None:
            continue
        excess = sum((sh.net_hours for sh in day_shifts), Decimal("0")) - cap
        for sh in sorted(day_shifts, key=lambda x: x.start or datetime.min, reverse=True):
            if excess <= 0:
                break
            take = min(sh.net_hours, excess)
            unpaid_per_shift[id(sh)] = take
            excess -= take

    # Monthly salary: every overtime hour (tier 1/2) was unpaid
    for shift in shifts:
        if shift.assigned_day is None:
            continue
        record = period_month_records.get(
            (shift.effective_period_id, (shift.assigned_day.year, shift.assigned_day.month)))
        if record is not None and getattr(record, "overtime_base_unpaid", False):
            unpaid_per_shift[id(shift)] = (shift.ot_tier1_hours or Decimal("0")) + (shift.ot_tier2_hours or Decimal("0"))

    for shift in shifts:
        hourly_wage = _get_hourly_wage(shift, period_month_records)

        result = price_shift(shift, hourly_wage, employer_paid_rest_premium,
                             unpaid_per_shift.get(id(shift), Decimal("0")))

        shift.claim_amount = result.claim_amount
        shift.pricing_breakdown = result.breakdown

    return shifts


def calculate_monthly_totals(
    shifts: list[Shift],
) -> dict[tuple[int, int], Decimal]:
    """Calculate total claim amounts per month.

    Args:
        shifts: List of priced shifts

    Returns:
        Map of (year, month) -> total claim amount
    """
    totals: dict[tuple[int, int], Decimal] = {}

    for shift in shifts:
        if shift.assigned_day is None or shift.claim_amount is None:
            continue

        month = (shift.assigned_day.year, shift.assigned_day.month)
        if month not in totals:
            totals[month] = Decimal("0")

        totals[month] += shift.claim_amount

    return totals


def calculate_grand_total(shifts: list[Shift]) -> Decimal:
    """Calculate grand total claim amount across all shifts.

    Args:
        shifts: List of priced shifts

    Returns:
        Total claim amount
    """
    total = Decimal("0")

    for shift in shifts:
        if shift.claim_amount is not None:
            total += shift.claim_amount

    return total
