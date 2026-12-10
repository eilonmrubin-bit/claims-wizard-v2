"""Overtime alternative calculations (תחשיבים חלופיים) — negotiation figures only.

The legal overtime (stage 8) stays the claim figure. Each alternative re-prices the
stage-8 pricing rows with three independent choices (hourly basis, claim scope,
monthly overtime cap). Nothing here changes the legal result or the claim summary.

See docs/skills/overtime-calculation/SKILL.md §Alternative Calculations.
"""

from datetime import date
from decimal import Decimal

from app.ssot import (
    OvertimeAlternativeInput,
    OvertimeAlternativeMonth,
    OvertimeAlternativeResult,
    Shift,
)
from app.modules.limitation import filter_monthly_results

MAX_ALTERNATIVES = 3
MAX_MONTHLY_OT_CAP = Decimal("60")  # Wage Protection Law amendment 24, sec. 26ב

Month = tuple[int, int]


def _cap_factors(shifts: list[Shift], cap: Decimal | None) -> tuple[dict[Month, Decimal], dict[Month, Decimal]]:
    """Overtime (tier 1/2) hours per calendar month and the factor that brings them to the cap."""
    ot_hours: dict[Month, Decimal] = {}
    for sh in shifts:
        if sh.assigned_day is None:
            continue
        key = (sh.assigned_day.year, sh.assigned_day.month)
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
        month = (sh.assigned_day.year, sh.assigned_day.month)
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


def compute_alternative(
    alternative: OvertimeAlternativeInput,
    shifts: list[Shift],
    effective_window_start: date | None,
    filing_date: date | None,
    claim_total_after_deductions: Decimal,
    overtime_after_deductions: Decimal,
    overtime_deduction: Decimal = Decimal("0"),
    employed_ranges: list[tuple[date, date]] | None = None,
) -> OvertimeAlternativeResult:
    """Price one alternative from the stage-8 pricing rows."""
    cap = alternative.monthly_ot_cap
    if cap is not None:
        cap = min(max(cap, Decimal("0")), MAX_MONTHLY_OT_CAP)
    ot_hours, factors = _cap_factors(shifts, cap)
    ratios = (
        _hourly_ratios(shifts, factors)
        if alternative.hourly_basis == "actual_hours" else {}
    )
    premium_only = alternative.claim_scope == "premium_only"

    amounts: dict[Month, Decimal] = {m: Decimal("0") for m in ot_hours}
    for sh in shifts:
        if sh.assigned_day is None:
            continue
        month = (sh.assigned_day.year, sh.assigned_day.month)
        factor = factors.get(month, Decimal("1"))
        ratio = ratios.get((sh.effective_period_id, month), Decimal("1"))
        for row in sh.pricing_breakdown or []:
            mult = row.claim_multiplier
            if premium_only and row.unpaid_base:
                mult -= Decimal("1")
            amounts[month] += row.hourly_wage * ratio * mult * _counted(row, factor)

    monthly = [
        OvertimeAlternativeMonth(
            month=m,
            claim_amount=amounts[m],
            ot_hours=ot_hours[m],
            ot_hours_counted=ot_hours[m] * factors[m],
        )
        for m in sorted(amounts)
    ]
    total = sum((mb.claim_amount for mb in monthly), Decimal("0"))
    if effective_window_start is not None and filing_date is not None:
        after_limitation, _, _ = filter_monthly_results(
            {mb.month: mb.claim_amount for mb in monthly}, effective_window_start, filing_date,
            employed_ranges,
        )
    else:
        after_limitation = total

    # Overtime already paid (deductions_input) is offset exactly as in the legal claim
    after_deductions = max(after_limitation - overtime_deduction, Decimal("0"))

    return OvertimeAlternativeResult(
        id=alternative.id,
        name=alternative.name,
        hourly_basis=alternative.hourly_basis,
        claim_scope=alternative.claim_scope,
        monthly_ot_cap=cap,
        total_claim=total,
        after_limitation=after_limitation,
        after_deductions=after_deductions,
        ot_hours_total=sum((mb.ot_hours for mb in monthly), Decimal("0")),
        ot_hours_counted=sum((mb.ot_hours_counted for mb in monthly), Decimal("0")),
        claim_total_with_alternative=(
            claim_total_after_deductions - overtime_after_deductions + after_deductions
        ),
        monthly_breakdown=monthly,
    )


def compute_overtime_alternatives(
    alternatives: list[OvertimeAlternativeInput],
    shifts: list[Shift],
    effective_window_start: date | None,
    filing_date: date | None,
    claim_total_after_deductions: Decimal,
    overtime_after_deductions: Decimal,
    overtime_deduction: Decimal = Decimal("0"),
    employed_ranges: list[tuple[date, date]] | None = None,
) -> list[OvertimeAlternativeResult]:
    """Main function: price every alternative (at most 3)."""
    return [
        compute_alternative(
            alt, shifts, effective_window_start, filing_date,
            claim_total_after_deductions, overtime_after_deductions, overtime_deduction,
            employed_ranges,
        )
        for alt in alternatives[:MAX_ALTERNATIVES]
    ]
