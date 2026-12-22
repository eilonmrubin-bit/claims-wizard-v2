"""Unlawful deductions from the wage (docs/skills/unlawful-deductions/SKILL.md).

The employer deducted the cost of the work permits from the wage (user, 21.12.2026). The right
is the deducted sum, month by month at its nominal amount: every calendar month of the
employment between the deduction's first and last month (empty = the employment's first / last
month). Limitation, deductions and the wage-delay compensation follow, as for every wage right.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from ..ssot import UnlawfulDeductionsMonthDetail, UnlawfulDeductionsResult


def _ym(v) -> tuple[int, int] | None:
    try:
        y, m = str(v)[:7].split("-")
        return int(y), int(m)
    except (ValueError, AttributeError):
        return None


def deduction_months(employed: list[tuple[date, date]], start_ym, end_ym) -> list[tuple[int, int]]:
    """The calendar months of the employment from start_ym to end_ym (None = the first / last)."""
    worked: set[tuple[int, int]] = set()
    for a, b in employed:
        y, m = a.year, a.month
        while (y, m) <= (b.year, b.month):
            worked.add((y, m))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if not worked:
        return []
    lo = start_ym or min(worked)
    hi = end_ym or max(worked)
    return sorted(x for x in worked if lo <= x <= hi)


def compute_unlawful_deductions(permit_deduction: dict | None,
                                employed: list[tuple[date, date]]) -> UnlawfulDeductionsResult:
    pd = permit_deduction or {}
    try:
        amount = max(Decimal(0), Decimal(str(pd.get("monthly_amount") or 0)))
    except (InvalidOperation, ValueError):
        amount = Decimal(0)
    if amount <= 0:
        return UnlawfulDeductionsResult()
    months = deduction_months(employed, _ym(pd.get("start")), _ym(pd.get("end")))
    rows = [UnlawfulDeductionsMonthDetail(month=m, claim_amount=amount) for m in months]
    return UnlawfulDeductionsResult(entitled=bool(rows), monthly_amount=amount, monthly_breakdown=rows,
                                    grand_total=amount * len(rows))
