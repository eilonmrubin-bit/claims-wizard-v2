"""Layer 8 rows of the net → gross gross-up (net-to-gross/SKILL.md §Display, plan step 6).

The gross-up itself is layer 3 (salary conversion, modules/net_to_gross.py, on every period ×
month record with a net wage). Here consecutive months with the same net wage and gross-up are
joined into one row, in Decimal, with the figures the claim and the Excel state about the row.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..ssot import GrossUpRow
from .net_to_gross import segment_of
from .presentation_gross_table import derivation

ZERO = Decimal(0)
WEEKS = Decimal(52)
MONTHS = Decimal(12)


def _d(x) -> Decimal:
    return Decimal(str(x)) if x is not None else ZERO


def _q(x) -> Decimal:
    """The same gross-up, to a millionth of a shekel: the yearly solutions differ only far beyond it."""
    return (x or ZERO).quantize(Decimal("0.000001"))


def _units_per_month(typ: str, g: dict) -> Decimal | None:
    w = _d(g.get("weekly_hours"))
    if typ == "hourly":
        return w * WEEKS / MONTHS
    if typ == "daily" and _d(g.get("avg_day_hours")):
        return w / _d(g.get("avg_day_hours")) * WEEKS / MONTHS
    if typ == "per_shift" and _d(g.get("avg_shift_hours")):
        return w / _d(g.get("avg_shift_hours")) * WEEKS / MONTHS
    return None


def _segment(net: Decimal, m: tuple[int, int], g: dict) -> dict | None:
    seg = segment_of(net, date(m[0], m[1], 1), str(g.get("residency") or "non_resident"),
                     _d(g.get("credit_points")), _d(g.get("employee_pension_rate")) > 0,
                     bool(g.get("ni_minor")))
    if seg is None:
        return None
    out = {k: getattr(seg, k) for k in ("low", "high", "net_low", "net_high", "low_kind", "high_kind",
                                        "low_ceiling", "high_ceiling", "low_rate", "high_rate")}
    out["net_per_gross"] = seg.net_per_gross
    return out


def gross_up_rows(pmrs: list, start: date | None = None) -> list[GrossUpRow]:
    """One row per run of consecutive months with the same net wage and gross-up; `start`: only
    the months from it (the claim period)."""
    net = lambda r: str(getattr(r.salary_input_net_or_gross, "value", r.salary_input_net_or_gross)) == "net"
    recs = [r for r in pmrs or [] if net(r) and r.net_to_gross]
    if start is not None:
        recs = [r for r in recs if tuple(r.month) >= (start.year, start.month)]
    recs.sort(key=lambda r: (tuple(r.month), str(r.effective_period_id)))
    rows: list[GrossUpRow] = []
    for r in recs:
        m = (int(r.month[0]), int(r.month[1]))
        g = r.net_to_gross
        typ = str(getattr(r.salary_input_type, "value", r.salary_input_type))
        key = (_q(r.salary_input_amount), typ, _q(r.net_monthly_basis), _q(r.gross_monthly_basis))
        prev = rows[-1] if rows else None
        if prev is not None:
            adjacent = prev.last == m or prev.last[0] * 12 + prev.last[1] + 1 == m[0] * 12 + m[1]
            pkey = (_q(prev.input_amount), prev.input_type, _q(prev.net_month), _q(prev.gross_month))
            if pkey == key and adjacent:
                prev.last = m
                if m not in prev.months:
                    prev.months.append(m)
                continue
        ratio = r.net_to_gross_ratio or ZERO
        amount = r.salary_input_amount or ZERO
        rows.append(GrossUpRow(
            first=m, last=m, months=[m], tax_year=int(g.get("tax_year") or m[0]), input_amount=amount,
            input_type=typ, net_month=r.net_monthly_basis or ZERO, gross_month=r.gross_monthly_basis or ZERO,
            ratio=ratio, residency=str(g.get("residency") or "non_resident"), details=dict(g),
            gross_amount=amount * ratio,
            total_deductions=sum((_d(g.get(k)) for k in ("income_tax", "national_insurance", "health",
                                                          "employee_pension")), ZERO),
            units_per_month=_units_per_month(typ, g),
            segment=_segment(r.net_monthly_basis or ZERO, m, g)))
        rows[-1].derivation = derivation(g, rows[-1].net_month, rows[-1].gross_month, rows[-1].segment)
    return rows
