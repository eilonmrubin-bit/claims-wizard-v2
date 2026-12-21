"""Unlawful deductions from the wage (user, 21.12.2026): the employer deducted the cost of the
work permits from the plaintiff's wage. The claim gets a cause "השלמת שכר - ניכויים שלא כדין"
that asks the deducted sums back, month by month at their nominal amount, with interest and
linkage and wage-delay compensation by the usual rules (claim_delay.py).

Input: input.claim_document.permit_deduction = {"monthly_amount": number, "start": "YYYY-MM",
"end": "YYYY-MM"}; an empty start/end = the employment's first/last month. Only months inside
the employment count.
"""
from __future__ import annotations

from datetime import date
from typing import Any

RID = "unlawful_deductions"


def _d(s: Any) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def _ym(s: Any) -> tuple[int, int] | None:
    try:
        y, m = str(s)[:7].split("-")
        return int(y), int(m)
    except (ValueError, AttributeError):
        return None


def monthly_amount(ssot: dict) -> float:
    pd = ((ssot.get("input") or {}).get("claim_document") or {}).get("permit_deduction") or {}
    try:
        return max(0.0, float(pd.get("monthly_amount") or 0))
    except (TypeError, ValueError):
        return 0.0


def months(ssot: dict) -> list[tuple[int, int]]:
    """The calendar months in which the deduction was made (inside the employment)."""
    inp = ssot.get("input") or {}
    pd = (inp.get("claim_document") or {}).get("permit_deduction") or {}
    if monthly_amount(ssot) <= 0:
        return []
    worked: set[tuple[int, int]] = set()
    for ep in inp.get("employment_periods") or []:
        a, b = _d(ep.get("start")), _d(ep.get("end"))
        if a is None or b is None:
            continue
        y, m = a.year, a.month
        while (y, m) <= (b.year, b.month):
            worked.add((y, m))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if not worked:
        return []
    lo = _ym(pd.get("start")) or min(worked)
    hi = _ym(pd.get("end")) or max(worked)
    return sorted(x for x in worked if lo <= x <= hi)
