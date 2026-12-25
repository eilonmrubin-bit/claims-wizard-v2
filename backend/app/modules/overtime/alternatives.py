"""The alternative calculation (תחשיב חלופי) for overtime.

The regular overtime (stage 8) stays the claim figure. The alternative calculation, run
separately (SSOTInput.alternative), re-prices the stage-8 pricing rows with three
independent choices (hourly basis, claim scope, monthly overtime cap). The fourth, the daily
threshold, is applied in stage 4 through the config (pipeline._ot_config_from_settings).

See docs/skills/overtime-calculation/SKILL.md §Alternative Calculations.
"""

from decimal import Decimal

from app.ssot import AlternativeInput, Shift

MAX_MONTHLY_OT_CAP = Decimal("60")  # Wage Protection Law amendment 24, sec. 26ב
ALTERNATIVE_DAILY_THRESHOLD = Decimal("9")  # hours a day in a 5-day week, before overtime

Month = tuple[int, int]


def _cap_factors(shifts: list[Shift], cap: Decimal | None) -> tuple[dict[Month, Decimal], dict[Month, Decimal]]:
    """Overtime (tier 1/2) hours per calendar month and the factor that brings them to the cap."""
    ot_hours: dict[Month, Decimal] = {}
    for sh in shifts:
        if sh.assigned_day is None:
            continue
        key = sh.month
        for row in sh.pricing_breakdown or []:
            if row.tier in (1, 2):
                ot_hours[key] = ot_hours.get(key, Decimal("0")) + row.hours
            else:
                ot_hours.setdefault(key, Decimal("0"))
    factors: dict[Month, Decimal] = {}
    for key, hours in ot_hours.items():
        if cap is None or hours <= cap:
            factors[key] = Decimal("1")
        else:
            factors[key] = cap / hours
    return ot_hours, factors


def _counted(row, factor: Decimal) -> Decimal:
    return row.hours * factor if row.tier in (1, 2) else row.hours


def _hourly_ratios(
    shifts: list[Shift], factors: dict[Month, Decimal],
) -> dict[tuple[str, Month], Decimal]:
    """Pay spread over all counted hours: paid ÷ (paid + counted unpaid), per period × month."""
    paid: dict[tuple[str, Month], Decimal] = {}
    unpaid: dict[tuple[str, Month], Decimal] = {}
    for sh in shifts:
        if sh.assigned_day is None:
            continue
        month = sh.month
        key = (sh.effective_period_id, month)
        for row in sh.pricing_breakdown or []:
            if row.unpaid_base:
                unpaid[key] = unpaid.get(key, Decimal("0")) + _counted(row, factors.get(month, Decimal("1")))
            else:
                paid[key] = paid.get(key, Decimal("0")) + row.hours
    ratios: dict[tuple[str, Month], Decimal] = {}
    for key in set(paid) | set(unpaid):
        p = paid.get(key, Decimal("0"))
        total = p + unpaid.get(key, Decimal("0"))
        ratios[key] = p / total if total > 0 else Decimal("1")
    return ratios


def apply_alternative_pricing(alternative: AlternativeInput, shifts: list[Shift]) -> list[Shift]:
    """Main function: re-price every stage-8 pricing row by the alternative's options.

    Per row: hours → counted hours (monthly cap, tier 1/2 only), hourly wage → × ratio (pay
    spread over the hours worked), claim multiplier − 1 for unpaid-base rows when only the
    premium is claimed; claim_amount = wage × multiplier × hours. The shift's claim_amount is
    the sum, so the monthly breakdown, limitation and every export follow.
    """
    cap = alternative.monthly_ot_cap
    if cap is not None:
        cap = min(max(cap, Decimal("0")), MAX_MONTHLY_OT_CAP)
    _, factors = _cap_factors(shifts, cap)
    ratios = _hourly_ratios(shifts, factors) if alternative.hourly_basis == "actual_hours" else {}
    premium_only = alternative.claim_scope == "premium_only"
    for sh in shifts:
        if sh.assigned_day is None or not sh.pricing_breakdown:
            continue
        month = sh.month
        factor = factors.get(month, Decimal("1"))
        ratio = ratios.get((sh.effective_period_id, month), Decimal("1"))
        total = Decimal("0")
        for row in sh.pricing_breakdown:
            row.hours = _counted(row, factor)
            row.hourly_wage = row.hourly_wage * ratio
            if premium_only and row.unpaid_base:
                row.claim_multiplier -= Decimal("1")
                row.unpaid_base = False
            row.claim_amount = row.hourly_wage * row.claim_multiplier * row.hours
            total += row.claim_amount
        sh.claim_amount = total
    return shifts
