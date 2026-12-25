"""What every right's limitation needs (the claim window, the employment), and the rights that are
filtered month by month. Used by apply_limitation (limitation_apply.py; limitation/SKILL.md)."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from ..ssot import Duration, PartialMonth, RightLimitationResult
from ..utils.whole_days import whole_days
from .limitation import compute_duration, filter_monthly_results, wage_claim_start


@dataclass(frozen=True)
class Scope:
    window_start: date  # effective start of the general window
    filing_date: date
    employment_start: date | None
    employment_end: date | None
    employed_ranges: list[tuple[date, date]]

    @property
    def wage_start(self) -> date:
        """The first day claimed of the rights paid by the month."""
        return wage_claim_start(self.window_start)

    def durations(self, window_start: date | None = None) -> tuple[Duration, Duration | None]:
        """A right's claimable and excluded durations (general window unless another is given)."""
        window_start = window_start or self.window_start
        if not (self.employment_start and self.employment_end):
            return Duration(), None

        # Claimable: the window [window_start, filing_date] within the employment
        start = max(window_start, self.employment_start)
        end = min(self.filing_date, self.employment_end)
        claimable = compute_duration(start, end) if start <= end else Duration()

        # Excluded: employment before window_start
        excluded = None
        if self.employment_start < window_start:
            excluded_end = min(window_start - timedelta(days=1), self.employment_end)
            if self.employment_start <= excluded_end:
                excluded = compute_duration(self.employment_start, excluded_end)
        return claimable, excluded


def _partial_months(details, units: dict | None = None) -> list[PartialMonth] | None:
    """Months cut by the limitation window (0 < fraction < 1), for display (SSOT per_right.partial_months)."""
    months = [
        PartialMonth(
            month=month,
            full_amount=f.full_amount,
            fraction=f.fraction,
            claimable_amount=f.claimable_amount,
            claimable_units=(units or {}).get(month),
        )
        for month, f in details
        if Decimal("0") < f.fraction < Decimal("1")
    ]
    return months or None


def _whole_units(details, units_by_month: dict) -> tuple[Decimal, dict]:
    """Travel days / lodging nights in a month cut by the limitation window: the month's
    count × the fraction inside the window, rounded DOWN to whole days, × the month's rate
    (user decision 10.12.2026: no fractional days in the claim). Updates the details in
    place; returns the new claimable total and the claimed units of each cut month."""
    total = Decimal("0")
    claimed: dict = {}
    for month, f in details:
        n = Decimal(str(units_by_month.get(month) or 0))
        if Decimal("0") < f.fraction < Decimal("1") and n > 0:
            whole = whole_days(n * f.fraction)
            f.claimable_amount = f.full_amount / n * whole
            f.excluded_amount = f.full_amount - f.claimable_amount
            claimed[month] = whole
        total += f.claimable_amount
    return total, claimed


def sum_by_month(rows, value: str) -> dict[tuple[int, int], Decimal]:
    """A month split into several records has several rows: sum them."""
    out: dict[tuple[int, int], Decimal] = {}
    for row in rows:
        out[row.month] = out.get(row.month, Decimal("0")) + Decimal(getattr(row, value))
    return out


def filter_monthly_right(scope: Scope, full_amount: Decimal, rows, value: str = "claim_amount",
                         units: str | None = None, excluded_by_month: bool = False) -> RightLimitationResult:
    """General limitation, month by month, by the date the month was due: the month at the window's
    start is claimed whole; a month cut by the filing date, by its days (limitation/SKILL.md
    §Filtering Results). units = the rows' field of whole days / nights.
    excluded_by_month: the excluded amount is the sum of the months', not full - claimable."""
    claimable, excluded, details = filter_monthly_results(
        sum_by_month(rows, value), scope.wage_start, scope.filing_date, employed_ranges=scope.employed_ranges,
    )
    claimed_units = None
    if units:
        claimable, claimed_units = _whole_units(details, sum_by_month(rows, units))
    claimable_dur, excluded_dur = scope.durations(scope.wage_start)
    return RightLimitationResult(
        limitation_type_id="general",
        full_amount=full_amount,
        claimable_amount=claimable,
        excluded_amount=excluded if excluded_by_month else full_amount - claimable,
        claimable_duration=claimable_dur,
        excluded_duration=excluded_dur,
        partial_months=_partial_months(details, claimed_units),
    )
