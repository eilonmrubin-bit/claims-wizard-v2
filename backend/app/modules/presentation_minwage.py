"""The minimum-wage table of the claim (layer 8, presentation/SKILL.md `minimum_wages`).

One row per run of consecutive months with the same legal minimum, only the months of the claim
period in which the wage was below the minimum (user, 10.12.2026). The value is the law's
full-time minimum of the month: the period-month record's own is scaled by job scope or by the
hours of a day. A month with several records counts once; a break in the work starts a new row.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..ssot import MinimumWageRow
from .salary_conversion import DEFAULT_FULL_TIME_HOURS_BASE, get_minimum_wage
from .youth_minimum import YOUTH_MONTHLY_HOURS


def _age_minimum(month: date, unit: str, factor: Decimal | None) -> Decimal:
    """The full-time minimum for a youth share; the regular one from age 18 (factor None)."""
    if factor is None:
        return get_minimum_wage(month, unit)
    monthly = get_minimum_wage(month, "monthly") * factor
    return monthly if unit == "monthly" else monthly / YOUTH_MONTHLY_HOURS


def _industry_minimum(r, unit: str, adult_hourly: Decimal) -> Decimal:
    """The industry's full-time minimum. A minor's hour is 1/173 of the month (salary-conversion SKILL);
    in the month of the 18th birthday each part of it counts by its days."""
    monthly = r.tariff_monthly if r.minimum_source == "tariff" else r.industry_min_monthly
    if unit == "monthly":
        return monthly
    parts = r.minimum_youth_parts or [{"days": 1, "factor": r.minimum_youth_factor}]
    total = sum(((adult_hourly if p["factor"] is None else monthly / YOUTH_MONTHLY_HOURS) * p["days"]
                 for p in parts), Decimal(0))
    return total / sum(p["days"] for p in parts)


def _legal_minimum(r) -> tuple[str, Decimal, str, int | None]:
    """(unit, value, source, construction grade) of the month's full-time minimum."""
    month = date(int(r.month[0]), int(r.month[1]), 1)
    unit = "monthly" if r.minimum_wage_type == "monthly" else "hourly"
    if r.minimum_source == "tariff" and r.tariff_monthly:
        # construction tariff (the industry minimum, §18; an hour = 1/182, §19(b); a minor's 1/173)
        value = _industry_minimum(r, unit, r.tariff_monthly / DEFAULT_FULL_TIME_HOURS_BASE)
        return unit, value, "tariff", int(r.tariff_grade or 1)
    if r.minimum_source == "cleaning" and r.industry_min_monthly:
        # the cleaning industry's minimum, only where it is above the national one
        value = _industry_minimum(r, unit, r.industry_min_hourly or Decimal(0))
        return unit, value, "cleaning", None
    if r.minimum_source == "youth" and r.minimum_youth_factor:
        parts = r.minimum_youth_parts or [{"days": 1, "factor": r.minimum_youth_factor}]
        total = sum((_age_minimum(month, unit, p["factor"]) * p["days"] for p in parts), Decimal(0))
        return unit, total / sum(p["days"] for p in parts), "youth", None
    return unit, get_minimum_wage(month, unit), "national", None


def minimum_wage_rows(pmrs: list, window_start: date | None, claimed=None) -> list[MinimumWageRow]:
    """`claimed(month)`: the month's part in the claim period. The month in which the period starts
    can still be wholly time-barred, when no day of it after the start was employed."""
    out: list[MinimumWageRow] = []
    seen: set[tuple[int, int]] = set()
    for r in sorted(pmrs or [], key=lambda x: tuple(x.month)):
        m = (int(r.month[0]), int(r.month[1]))
        if not r.minimum_applied or m in seen or (window_start and m < (window_start.year, window_start.month)):
            continue
        seen.add(m)
        if claimed is not None and claimed(m) <= 0:
            continue
        unit, value, source, grade = _legal_minimum(r)
        prev = out[-1] if out else None
        if (prev is not None and (prev.unit, prev.value, prev.source, prev.grade) == (unit, value, source, grade)
                and prev.last[0] * 12 + prev.last[1] + 1 == m[0] * 12 + m[1]):
            prev.last = m
            prev.months += 1
        else:
            out.append(MinimumWageRow(first=m, last=m, months=1, unit=unit, value=value, source=source, grade=grade))
    return out
