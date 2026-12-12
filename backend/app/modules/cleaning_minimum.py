"""Cleaning industry minimum wage (שכר מינימום ענפי בניקיון) —
docs/skills/cleaning-minimum-wage/SKILL.md (user decision 12.12.2026: applies only where it
is higher than the general minimum wage).

- 1.3.2014: cleaning extension order 2014 (Y.P. 6759) §5: worker 24.98/h, 4,646.25/month;
  cleaning supervisor (אחראי ניקיון) 26.09/h, 4,852.75/month (186-hour month).
- 1.1.2017 – 31.12.2025: equal to the general minimum (no industry value).
- 1.1.2026: the public-bodies order (קבלני שירות בתחומי השמירה והניקיון, 2013, §2 as
  amended 2025), extended to the private sector by the Chief Labor Relations Officer's
  circular of 24.12.2025: general monthly minimum + a supplement (worker 675 / supervisor
  683; 1.1.2027: 750 / 850; 1.4.2027: 800 / 900). An hour = monthly ÷ 182 (§2(4)).
"""

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

_cache: list[tuple[date, str, str, Decimal | None, Decimal | None]] | None = None


def _rows():
    global _cache
    if _cache is None:
        path = Path(__file__).parent.parent.parent / "data" / "cleaning_minimum_wage.csv"
        with open(path, encoding="utf-8") as f:
            _cache = sorted(
                (date.fromisoformat(r["effective_date"]), r["role"], r["kind"],
                 Decimal(r["monthly"]) if r["monthly"] else None,
                 Decimal(r["hourly"]) if r["hourly"] else None)
                for r in csv.DictReader(f)
            )
    return _cache


@dataclass
class CleaningMinimum:
    monthly: Decimal  # full-time monthly industry minimum
    hourly: Decimal   # hourly industry minimum


def cleaning_minimum(on: date, supervisor: bool, national_monthly: Decimal,
                     full_time_hours_base: Decimal) -> CleaningMinimum | None:
    """The cleaning industry minimum in force on `on`, None where the industry has none.

    national_monthly: the general full-time monthly minimum on that date (for the supplement).
    """
    role = "supervisor" if supervisor else "worker"
    row = None
    for r in _rows():
        if r[0] <= on and r[1] == role:
            row = r
    if row is None:
        return None
    _, _, kind, monthly, hourly = row
    if kind == "fixed" and monthly is not None and hourly is not None:
        return CleaningMinimum(monthly, hourly)
    if kind == "supplement" and monthly is not None and full_time_hours_base > 0:
        total = national_monthly + monthly
        return CleaningMinimum(total, total / full_time_hours_base)
    return None
