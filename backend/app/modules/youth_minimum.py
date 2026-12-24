"""Youth minimum wage: the share by age, and a month in which it changes at a birthday.

See docs/skills/salary-conversion/SKILL.md §Step 2, "Youth minimum".
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.modules.salary_conversion import SalaryConversionResult

# Youth minimum wage (תקנות שכר מינימום (נוער עובד וחניכים), התשמ"ח-1987, §4-§6):
# under 16 = 70%, 16 = 75%, 17 = 83% of the minimum; full time = 40 weekly hours.
# The birthday comes from utils/age.worker_birthday: the date entered, or 1 January of the
# birth year when only the year is known (the worker-favourable reading).
YOUTH_MONTHLY_HOURS = Decimal("173")
YOUTH_FACTORS = {15: Decimal("0.70"), 16: Decimal("0.75"), 17: Decimal("0.83")}


def youth_factor_on(birthday: date | None, day: date) -> Decimal | None:
    """The youth minimum-wage share on a day, None from the 18th birthday (that day included)."""
    if birthday is None:
        return None
    age = day.year - birthday.year - ((day.month, day.day) < (birthday.month, birthday.day))
    if age >= 18:
        return None
    return YOUTH_FACTORS[max(age, 15)]


def monthly_paid_hours(full_time_hours: Decimal, scope: Decimal, minor: bool) -> Decimal:
    """The hours a monthly wage pays for: 182 × job scope; for a minor 173 at most, the
    full-time month of 40 weekly hours (regs §5א, §6). Hours beyond them are not in the wage."""
    hours = full_time_hours * scope
    return min(hours, YOUTH_MONTHLY_HOURS) if minor else hours


def youth_month_parts(birthday: date | None, first: date, last: date) -> list[tuple[int, Decimal | None]]:
    """[(calendar days, share)] of the days first..last of one month: one part, or two when the
    share changes at a birthday inside them. Each part of the month has the minimum of its age."""
    parts: list[tuple[int, Decimal | None]] = []
    for k in range((last - first).days + 1):
        factor = youth_factor_on(birthday, first + timedelta(days=k))
        if parts and parts[-1][1] == factor:
            parts[-1] = (parts[-1][0] + 1, factor)
        else:
            parts.append((1, factor))
    return parts


def period_month_youth_parts(birthday: date | None, month_start: date, start: date,
                             end: date) -> list[tuple[int, Decimal | None]]:
    """youth_month_parts of the days of a month that the period start..end covers."""
    month_end = date(month_start.year + month_start.month // 12, month_start.month % 12 + 1, 1) - timedelta(days=1)
    first, last = max(month_start, start), min(month_end, end)
    if last < first:  # a last night shift assigned to a month after the period
        first = last = month_start
    return youth_month_parts(birthday, first, last)


def combine_month_parts(parts: list[tuple[int, SalaryConversionResult]]) -> SalaryConversionResult:
    """One result for a month in which the minimum changed at a birthday: every part has its own
    minimum, weighted by its calendar days. minimum_wage_value is then the wage due for the month
    (in each part the higher of the wage paid and the minimum), so value − paid = gap holds."""
    if len(parts) == 1:
        return parts[0][1]
    days = sum(n for n, _ in parts)

    def avg(name: str) -> Decimal:
        return sum((getattr(r, name) * n for n, r in parts), Decimal("0")) / days

    applied = [r for _, r in parts if r.minimum_applied]
    sources = [r.minimum_source for _, r in parts]
    effective, hourly, monthly = avg("effective_amount"), avg("salary_hourly"), avg("salary_monthly")

    # A monthly, daily or per-shift wage is divided by fewer hours before the 18th birthday: the
    # month's divisor is the one that gives its average hourly wage
    def divisor(name: str, amount: Decimal) -> Decimal:
        same = hourly <= 0 or len({getattr(r, name) for _, r in parts}) == 1
        return getattr(parts[0][1], name) if same else amount / hourly

    daily = avg("salary_daily")
    return replace(
        parts[0][1],
        minimum_wage_value=effective if applied else avg("minimum_wage_value"),
        minimum_applied=bool(applied),
        minimum_gap=avg("minimum_gap"),
        minimum_source="youth" if "youth" in sources else sources[0],
        effective_amount=effective,
        salary_hourly=hourly,
        salary_daily=daily,
        salary_monthly=monthly,
        unit_hours=divisor("unit_hours", effective),
        day_hours=divisor("day_hours", daily),
        month_hours=divisor("month_hours", monthly),
    )
