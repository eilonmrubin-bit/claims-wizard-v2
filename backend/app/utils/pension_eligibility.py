"""Who is entitled to pension contributions, and from when (pension/SKILL.md §Waiting Period, §Age).

The general pension order (consolidated 2011, §4(א)(7), §6(ה)) covers a worker from age 21
(a woman from 20) and, if he was not insured when he started, from the end of 6 months of work.
An industry order that insures "every worker" from the start of work is more favourable and
wins (user decision 17.12.2026, after Nevo): construction, cleaning, agriculture, gardening,
garages from the first day with no age; metal from the first day, workers aged 18+ (the order's
definition of "עובד"). In agriculture, gardening, metal and garages the first 6 months of an
uninsured worker were paid at the industry order's 6% until 30.6.2016; the general order's floor
raises a lower industry rate in those months too: 6.25% from 1.7.2016 and, from 1.1.2017, the
usual rate table (user decision 24.12.2026, after Nevo: order 2011 §5(א), order 2016 §3(2)).

The same fraction applies to the employer's severance contributions (severance/SKILL.md
§Waiting Period for Required Contributions).
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.utils.age import date_of_age, worker_birthday
from app.utils.employment_breaks import reset_dates

# Industries whose own order gives pension from the first day of work
DAY_ONE_INDUSTRIES = {"construction", "cleaning", "agriculture", "gardening", "metal", "garages",
                      "metal_large"}
# Industries whose first 6 months (uninsured worker) had a lower employer rate until the end of 2016
LOW_FIRST_MONTHS = {"agriculture", "gardening", "metal", "garages", "metal_large"}
FIRST_MONTHS_RATES = [(date(1900, 1, 1), Decimal("0.06")), (date(2016, 7, 1), Decimal("0.0625"))]
FIRST_MONTHS_UNTIL = date(2017, 1, 1)  # from this day the usual rate applies from the first day
# Minimum age by industry: (men, women). None = no age condition.
GENERAL_AGE = (21, 20)
AGE_BY_INDUSTRY: dict[str, tuple[int, int] | None] = {
    "construction": None, "cleaning": None, "agriculture": None, "gardening": None,
    "garages": None, "metal": (18, 18),
    # Metal >20: industry pension order 2006 §4 excludes a worker under 18 (user 20.12.2026)
    "metal_large": (18, 18),
}
WAITING_MONTHS = 6
# The general pension order insures the wage up to the average wage in the economy
# (National Insurance Law §2, the "קצבאות" column, btl.gov.il; data/average_wage.csv).
# Industry orders that insure from the first day carry no such ceiling, except the metal
# industry pension order 2006 (metal >20 workers) §2(ט): twice the average wage.
CEILING_MULTIPLIER = {"metal_large": Decimal("2")}
_AVERAGE_WAGE: list[tuple[date, Decimal]] | None = None


def average_wage(on: date) -> Decimal | None:
    """The average wage in the economy in force on a day (None before the table)."""
    global _AVERAGE_WAGE
    if _AVERAGE_WAGE is None:
        import csv
        from pathlib import Path
        path = Path(__file__).resolve().parent.parent.parent / "data" / "average_wage.csv"
        with open(path, encoding="utf-8") as f:
            _AVERAGE_WAGE = sorted((date.fromisoformat(r["effective_date"]), Decimal(r["monthly"]))
                                   for r in csv.DictReader(f))
    value = None
    for d, v in _AVERAGE_WAGE:
        if d <= on:
            value = v
    return value


def first_months_rate(month: tuple[int, int]) -> Decimal:
    """The employer rate of an uninsured worker's first months, in a month before 2017."""
    on = date(month[0], month[1], 1)
    return next(r for d, r in reversed(FIRST_MONTHS_RATES) if d <= on)


def _add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    raise ValueError(d)


@dataclass
class WageCap:
    """The ceiling that capped a month: the full month's, the month's employed part, its days."""
    ceiling: Decimal
    share: Decimal
    days: int


@dataclass
class PensionEligibility:
    industry: str = "general"
    insured_at_start: bool = False
    employment_start: date | None = None
    waiting_end: date | None = None      # None = no waiting period
    age_from: date | None = None         # None = no age condition (or birth year unknown)
    age: int | None = None               # the order's minimum age, when there is an age_from
    eligible_from: date | None = None    # the later of waiting_end and age_from
    # employment that started again after a break of more than 6 months, in an industry with a waiting
    # period: the defendant may claim a new one (warning only, user 22.12.2026)
    restarts_after_long_break: list[date] = field(default_factory=list)
    # agriculture/gardening/metal/garages: the lower first-months rate until this day (before 2017)
    first_months_end: date | None = None
    # (year, month) → share of the month's employed days that are entitled
    fraction_by_month: dict[tuple[int, int], Decimal] = field(default_factory=dict)
    # (year, month) → share of the month's employed days at the first-months rate
    first_months_share: dict[tuple[int, int], Decimal] = field(default_factory=dict)

    # general-order industries: the insured wage is capped at the average wage
    wage_ceiling_applies: bool = False
    ceiling_multiplier: Decimal = Decimal("1")
    employed: list[tuple[date, date]] = field(default_factory=list)  # the employment periods

    def wage_ceiling(self, month: tuple[int, int]) -> Decimal | None:
        if not self.wage_ceiling_applies:
            return None
        avg = average_wage(date(month[0], month[1], 1))
        return avg * self.ceiling_multiplier if avg is not None else None

    def employed_days(self, month: tuple[int, int]) -> tuple[int, int]:
        """The calendar days of a month inside the employment periods, and the month's days."""
        n = calendar.monthrange(month[0], month[1])[1]
        first, last = date(month[0], month[1], 1), date(month[0], month[1], n)
        days = sum((min(e, last) - max(s, first)).days + 1 for s, e in self.employed if s <= last and e >= first)
        return min(days, n), n

    def cap(self, month: tuple[int, int], insured: Decimal) -> WageCap | None:
        """The ceiling, when a month's wage (× job scope) is above it; None when it is not. A month
        employed in part has the same part of the ceiling (user, 24.12.2026)."""
        ceiling = self.wage_ceiling(month)
        if ceiling is None:
            return None
        days, n = self.employed_days(month)
        share = Decimal(days) / Decimal(n) if days else Decimal("1")
        return WageCap(ceiling, share, days) if insured > ceiling * share else None

    def fraction(self, month: tuple[int, int]) -> Decimal:
        return self.fraction_by_month.get(month, Decimal("1"))

    def low_rate_share(self, month: tuple[int, int]) -> Decimal:
        return self.first_months_share.get(month, Decimal("0"))


def compute_pension_eligibility(
    industry: str,
    employment_periods: list,
    insured_at_start: bool = False,
    birth_year: int | None = None,
    gender: str | None = "male",
    birth_date: date | None = None,
) -> PensionEligibility:
    """Entitled share of every employed month (see the module docstring)."""
    el = PensionEligibility(industry=industry, insured_at_start=insured_at_start,
                            wage_ceiling_applies=(industry not in DAY_ONE_INDUSTRIES
                                                  or industry in CEILING_MULTIPLIER),
                            ceiling_multiplier=CEILING_MULTIPLIER.get(industry, Decimal("1")))
    periods = sorted((p for p in employment_periods if p.start and p.end), key=lambda p: p.start)
    if not periods:
        return el
    start = periods[0].start
    el.employment_start = start
    el.employed = [(p.start, p.end) for p in periods]

    day_one = industry in DAY_ONE_INDUSTRIES
    if not day_one and not insured_at_start:
        el.waiting_end = _add_months(start, WAITING_MONTHS)
        el.restarts_after_long_break = reset_dates(periods)
    if industry in LOW_FIRST_MONTHS and not insured_at_start and start < FIRST_MONTHS_UNTIL:
        el.first_months_end = min(_add_months(start, WAITING_MONTHS), FIRST_MONTHS_UNTIL)

    ages = AGE_BY_INDUSTRY.get(industry, GENERAL_AGE)
    birthday = worker_birthday(birth_year if birth_year and birth_year > 1900 else None, birth_date)
    if ages and birthday:
        age = ages[1] if gender == "female" else ages[0]
        # The full birth date when known (user, 25.12.2026); else 1 January of the birth year
        el.age, el.age_from = age, date_of_age(birthday, age)

    bounds = [d for d in (el.waiting_end, el.age_from) if d]
    el.eligible_from = max(bounds) if bounds else None

    if el.eligible_from is None and el.first_months_end is None:
        return el
    counts: dict[tuple[int, int], list[int]] = {}
    for p in periods:
        d = p.start
        while d <= p.end:
            c = counts.setdefault((d.year, d.month), [0, 0, 0])
            c[0] += 1
            if el.eligible_from is None or d >= el.eligible_from:
                c[1] += 1
                if el.first_months_end and d < el.first_months_end:
                    c[2] += 1
            d += timedelta(days=1)
    for m, (total, ok, low) in counts.items():
        if total:
            el.fraction_by_month[m] = Decimal(ok) / Decimal(total)
            if low:
                el.first_months_share[m] = Decimal(low) / Decimal(total)
    return el
