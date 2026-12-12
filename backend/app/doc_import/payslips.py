"""Salary tiers from payslip months (docs/skills/document-import/SKILL.md §תלושי שכר).

Grouping only: consecutive months with the same rate type and rate become one tier.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

RATE_LABEL = {"hourly": "לשעה", "daily": "ליום", "monthly": "לחודש"}


@dataclass
class PayslipMonth:
    month: str                    # YYYY-MM
    rate_type: str                # hourly | daily | monthly
    rate: Decimal
    gross_total: Decimal | None = None
    hours_paid: Decimal | None = None
    days_paid: Decimal | None = None
    source: str = ""


@dataclass
class TierProposal:
    tier: dict
    months: list[str] = field(default_factory=list)
    explain: str = ""


@dataclass
class PayslipSummary:
    tiers: list[TierProposal]
    missing_months: list[str]
    issues: list[str]


def _next_month(key: str) -> str:
    y, m = int(key[:4]), int(key[5:])
    return f"{y + (m == 12):04d}-{m % 12 + 1:02d}"


def _bounds(key: str) -> tuple[date, date]:
    y, m = int(key[:4]), int(key[5:])
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def _money(d: Decimal) -> str:
    s = f"{d.quantize(Decimal('0.01')):,f}"
    return s[:-3] if s.endswith(".00") else s


def _mm(key: str) -> str:
    return f"{key[5:]}.{key[:4]}"


def derive_salary_tiers(months: list[PayslipMonth]) -> PayslipSummary:
    issues: list[str] = []
    seen: dict[str, PayslipMonth] = {}
    for p in months:
        if p.rate_type not in RATE_LABEL:
            issues.append(f"{_mm(p.month)}: סוג שכר לא מוכר. התלוש לא נכלל.")
            continue
        if p.rate <= 0:
            issues.append(f"{_mm(p.month)}: אין תעריף. התלוש לא נכלל.")
            continue
        if p.month in seen:
            prev = seen[p.month]
            if (prev.rate_type, prev.rate) != (p.rate_type, p.rate):
                issues.append(f"{_mm(p.month)}: שני תלושים לאותו חודש עם תעריף שונה. נכלל הראשון.")
            continue
        seen[p.month] = p
    ordered = [seen[k] for k in sorted(seen)]

    groups: list[list[PayslipMonth]] = []
    missing: list[str] = []
    for p in ordered:
        if groups:
            last = groups[-1][-1]
            expected = _next_month(last.month)
            while expected < p.month:
                missing.append(expected)
                expected = _next_month(expected)
            contiguous = _next_month(last.month) == p.month
            if contiguous and (last.rate_type, last.rate) == (p.rate_type, p.rate):
                groups[-1].append(p)
                continue
        groups.append([p])

    tiers = []
    for i, g in enumerate(groups):
        start, _ = _bounds(g[0].month)
        _, end = _bounds(g[-1].month)
        p0 = g[0]
        span = _mm(g[0].month) if len(g) == 1 else f"{_mm(g[0].month)}–{_mm(g[-1].month)}"
        count = "תלוש אחד" if len(g) == 1 else f"{len(g)} תלושים"
        tiers.append(TierProposal(
            tier={
                "id": f"doc-tier-{start.isoformat()}-{i + 1}",
                "start": start.isoformat(),
                "end": end.isoformat(),
                "amount": f"{p0.rate:f}",
                "type": p0.rate_type,
                "net_or_gross": "gross",
                "source": {"kind": "payslips", "months": len(g)},
            },
            months=[p.month for p in g],
            explain=f"תעריף {_money(p0.rate)} ₪ {RATE_LABEL[p0.rate_type]} בתלושים {span} ({count}).",
        ))
    return PayslipSummary(tiers, missing, issues)
