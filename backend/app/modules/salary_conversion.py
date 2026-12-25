"""Salary conversion module — converts salary input to all types.

Converts user salary input (hourly/daily/monthly/per-shift, net/gross)
to all salary types, enforcing minimum wage.

See docs/skills/salary-conversion/SKILL.md for complete documentation.
"""

import csv
from dataclasses import dataclass
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from app.ssot import (
    PeriodMonthRecord,
    EffectivePeriod,
    SalaryType,
    NetOrGross,
)
DEFAULT_FULL_TIME_HOURS_BASE = Decimal("182")  # Statutory monthly hours (hourly ↔ monthly)
from app.modules.pattern_hours import (  # some are imported from here by the pipeline and tests
    _compute_pattern_avg_hours,
    _pattern_days,
    _time_diff_hours,
    compute_full_day_hours,
    compute_pattern_paid_hours,
    pattern_full_day,
)
from app.modules.youth_minimum import YOUTH_MONTHLY_HOURS, combine_month_parts, monthly_paid_hours, period_month_youth_parts
from app.modules.net_to_gross import gross_up, monthly_net_basis, to_record
from app.utils.age import under_18

# Net → gross: the employee pension contribution is part of the gross-up
# as if it were part of the wage, shown in the calculation (user decision 13.12.2026)
# The employee pension share is grossed up only when the payslips were fictitious: then the
# claim says the employer took it on (user, 20.12.2026; before: always, 13.12.2026). The
# pipeline decides (include_employee_pension_for); the alternative calculation can override.
# The fixed gross-up the user may choose per case instead of the bracket gross-up
# (user, 13.12.2026: "net + 12%", the office's practice before PR 159)
FIXED_NET_TO_GROSS = Decimal("1.12")


@dataclass
class MinimumWageEntry:
    """Minimum wage entry from historical table."""
    effective_date: date
    hourly: Decimal
    daily_5day: Decimal
    daily_6day: Decimal
    monthly: Decimal


@dataclass
class SalaryConversionResult:
    """Result of salary conversion for a single period×month."""
    # Minimum wage check
    minimum_wage_value: Decimal
    minimum_wage_type: str
    minimum_applied: bool
    minimum_gap: Decimal
    effective_amount: Decimal

    # Converted values
    salary_hourly: Decimal
    salary_daily: Decimal
    salary_monthly: Decimal
    # The hours the input was divided by (daily / shift hours, 182 × scope, 1 for hourly)
    # and the hours a day's pay is built from (hourly × these = salary_daily)
    unit_hours: Decimal = Decimal("0")
    day_hours: Decimal = Decimal("0")
    # hourly × these = salary_monthly: 182, fewer for a minor's monthly wage of 40+ weekly hours
    month_hours: Decimal = DEFAULT_FULL_TIME_HOURS_BASE
    minimum_source: str = "national"  # "youth" (under 18) / "tariff" / "cleaning" when an industry minimum was higher


# Module-level cache for minimum wage data
_minimum_wage_cache: list[MinimumWageEntry] | None = None


def _load_minimum_wage_data(data_path: Path | None = None) -> list[MinimumWageEntry]:
    """Load minimum wage data from CSV file."""
    global _minimum_wage_cache

    if _minimum_wage_cache is not None:
        return _minimum_wage_cache

    if data_path is None:
        # Default path relative to backend directory
        data_path = Path(__file__).parent.parent.parent / "data" / "minimum_wage.csv"

    entries = []
    with open(data_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            entries.append(MinimumWageEntry(
                effective_date=date.fromisoformat(row["effective_date"]),
                hourly=Decimal(row["hourly"]),
                daily_5day=Decimal(row["daily_5day"]),
                daily_6day=Decimal(row["daily_6day"]),
                monthly=Decimal(row["monthly"]),
            ))

    # Sort by date descending for efficient lookup
    entries.sort(key=lambda e: e.effective_date, reverse=True)
    _minimum_wage_cache = entries
    return entries


def _clear_minimum_wage_cache():
    """Clear the minimum wage cache (for testing)."""
    global _minimum_wage_cache
    _minimum_wage_cache = None


def get_minimum_wage(
    target_date: date,
    wage_type: Literal["hourly", "daily_5day", "daily_6day", "monthly"],
    data_path: Path | None = None,
) -> Decimal:
    """Get minimum wage for a specific date and type.

    Args:
        target_date: The date to look up
        wage_type: Type of minimum wage to return
        data_path: Optional path to CSV file

    Returns:
        The minimum wage value
    """
    entries = _load_minimum_wage_data(data_path)

    # Find the latest entry with effective_date <= target_date
    for entry in entries:
        if entry.effective_date <= target_date:
            return getattr(entry, wage_type)

    # If no entry found, use the oldest entry (shouldn't happen in practice)
    if entries:
        return getattr(entries[-1], wage_type)

    raise ValueError(f"No minimum wage data found for {target_date}")


def convert_salary(
    input_amount: Decimal,
    input_type: SalaryType,
    input_net_or_gross: NetOrGross,
    pattern_avg_hours_per_day: Decimal,
    pattern_avg_hours_per_shift: Decimal | None,
    target_date: date,
    full_time_hours_base: Decimal = DEFAULT_FULL_TIME_HOURS_BASE,
    data_path: Path | None = None,
    monthly_scope: Decimal = Decimal("1"),
    paid_hours_per_day: Decimal | None = None,
    paid_hours_per_shift: Decimal | None = None,
    month_hours_ratio: Decimal = Decimal("1"),
    industry_min_monthly: Decimal | None = None,
    industry_min_hourly: Decimal | None = None,
    industry_min_source: str = "tariff",
    net_to_gross_ratio: Decimal | None = None,
    youth_factor: Decimal | None = None,
) -> SalaryConversionResult:
    """Convert salary from input type to all types.

    Args:
        input_amount: The raw salary amount
        input_type: Type of input (hourly/daily/monthly/per_shift)
        input_net_or_gross: Whether input is net or gross
        pattern_avg_hours_per_day: Average hours per day from weekly pattern.
            Constant per EffectivePeriod, not computed from monthly actuals.
        pattern_avg_hours_per_shift: Average hours per shift from weekly pattern
            (for per_shift only)
        target_date: Date for minimum wage lookup
        data_path: Optional path to minimum wage CSV
        monthly_scope: Pattern job scope (monthly input only): the salary pays for
            182 × scope hours
        paid_hours_per_day / paid_hours_per_shift: Hours a daily / per-shift wage
            pays for (capped at a legal full day, compute_pattern_paid_hours). When
            given, they replace the pattern averages as the divisor, and the daily
            salary is the pay for those hours.

    Returns:
        SalaryConversionResult with all converted values
    """
    # Step 1: Gross normalization: a net wage × the gross-up ratio of its month
    # (gross ÷ net, net-to-gross SKILL)
    if input_net_or_gross == NetOrGross.NET:
        if net_to_gross_ratio is None:
            raise ValueError("A net wage needs its gross-up ratio (net-to-gross SKILL)")
        gross_amount = input_amount * net_to_gross_ratio
    else:
        gross_amount = input_amount

    # A daily / per-shift wage pays for at most a legal full day (user decision 09.12.2026)
    day_hours_for_daily = pattern_avg_hours_per_day
    if input_type == SalaryType.DAILY and paid_hours_per_day is not None:
        pattern_avg_hours_per_day = paid_hours_per_day
    if input_type == SalaryType.PER_SHIFT and paid_hours_per_shift is not None:
        pattern_avg_hours_per_shift = paid_hours_per_shift
    if paid_hours_per_day is not None:
        # daily / per-shift: the hours the day's pay covers; hourly and monthly: the day's value
        # is the hourly wage × a legal full day (user decisions 20.12.2026, 24.12.2026)
        day_hours_for_daily = paid_hours_per_day

    # Step 2: Minimum wage check (user decision 08.12.2026).
    # Monthly salary: compared to the monthly minimum × job scope.
    # Hourly, daily and per-shift: compared per hour — the input is divided by the
    # pattern's hours per unit and compared to the hourly minimum (so a long day or
    # shift is checked by its real hours). The minimum is expressed in the input's unit.
    if input_type == SalaryType.HOURLY:
        hours_per_unit = Decimal("1")
    elif input_type == SalaryType.DAILY:
        hours_per_unit = pattern_avg_hours_per_day
    elif input_type == SalaryType.MONTHLY:
        hours_per_unit = monthly_paid_hours(full_time_hours_base, monthly_scope, youth_factor is not None)
    elif input_type == SalaryType.PER_SHIFT:
        hours_per_unit = pattern_avg_hours_per_shift or Decimal("0")
    else:
        raise ValueError(f"Unknown salary type: {input_type}")

    # An industry minimum (construction tariff, cleaning industry minimum; full-time
    # monthly) replaces the national minimum only when higher. Its hour is given
    # (industry_min_hourly) or is 1/182 of the monthly value (construction §19(b)); a minor's is 1/173.
    # industry_min_source names it: "tariff" (construction) | "cleaning".
    minimum_source = "national"
    if input_type == SalaryType.MONTHLY:
        comparison_type = "monthly"
        full_minimum = get_minimum_wage(target_date, comparison_type, data_path)
        if youth_factor is not None:
            # Youth minimum (regs §4, §6): a % of the monthly minimum; full time = 40
            # weekly hours (173 a month), so the 182-hour scope is rescaled to 173.
            full_minimum = full_minimum * youth_factor
            youth_scope = min(Decimal("1"), monthly_scope * full_time_hours_base / YOUTH_MONTHLY_HOURS)
            minimum_source = "youth"
        if industry_min_monthly is not None and industry_min_monthly > full_minimum:
            full_minimum, minimum_source = industry_min_monthly, industry_min_source
        minimum_wage = full_minimum * (youth_scope if youth_factor is not None else monthly_scope)
    else:
        comparison_type = "hourly"
        hourly_minimum = get_minimum_wage(target_date, comparison_type, data_path)
        if youth_factor is not None:
            # Youth hourly minimum = 1/173 of the youth monthly minimum (regs §5א)
            hourly_minimum = (get_minimum_wage(target_date, "monthly", data_path)
                              * youth_factor / YOUTH_MONTHLY_HOURS)
            minimum_source = "youth"
        if youth_factor is not None and industry_min_monthly is not None:
            # A minor's hour is 1/173 of the monthly value in the industry's minimum too (regs §5א;
            # user, 25.12.2026), as his monthly wage is compared
            industry_hourly = industry_min_monthly / YOUTH_MONTHLY_HOURS
        elif industry_min_hourly is not None:
            industry_hourly = industry_min_hourly
        elif industry_min_monthly is not None and full_time_hours_base > 0:
            industry_hourly = industry_min_monthly / full_time_hours_base
        else:
            industry_hourly = None
        if industry_hourly is not None and industry_hourly > hourly_minimum:
            hourly_minimum, minimum_source = industry_hourly, industry_min_source
        minimum_wage = hourly_minimum * hours_per_unit  # in the input's unit

    if hours_per_unit > 0 and gross_amount < minimum_wage:
        effective_amount = minimum_wage
        minimum_applied = True
        minimum_gap = minimum_wage - gross_amount
    else:
        effective_amount = gross_amount
        minimum_applied = False
        minimum_gap = Decimal("0")

    # Step 3: Convert to all types (through hourly pivot)
    # IMPORTANT: daily↔hourly uses constant hours per EP (the legal full day, or the pattern
    # average when the tier chose it), not computed from monthly actuals.
    if input_type == SalaryType.HOURLY:
        hourly = effective_amount
    elif input_type == SalaryType.DAILY:
        if pattern_avg_hours_per_day == 0:
            hourly = Decimal("0")
        else:
            hourly = effective_amount / pattern_avg_hours_per_day
    elif input_type == SalaryType.MONTHLY:
        if full_time_hours_base == 0 or monthly_scope <= 0:
            hourly = Decimal("0")
        else:
            # Pay for monthly_scope of a full-time month (182 hours; a minor's: 173 at most)
            hourly = effective_amount / hours_per_unit
    elif input_type == SalaryType.PER_SHIFT:
        if pattern_avg_hours_per_shift is None or pattern_avg_hours_per_shift == 0:
            hourly = Decimal("0")
        else:
            hourly = effective_amount / pattern_avg_hours_per_shift
    else:
        raise ValueError(f"Unknown salary type: {input_type}")

    # Convert hourly to other types
    daily = hourly * day_hours_for_daily
    # A minor's daily / per-shift wage: fewer hours a day, so fewer hours a month (month_hours_ratio).
    # The monthly value (pension, severance base) stays the days' pay itself
    month_hours = full_time_hours_base * month_hours_ratio
    if input_type == SalaryType.MONTHLY and 0 < hours_per_unit < full_time_hours_base * monthly_scope:
        # A minor's: the monthly wage × job scope stays the wage itself (pension, severance base)
        month_hours = hours_per_unit / monthly_scope
    monthly = hourly * month_hours

    return SalaryConversionResult(
        minimum_source=minimum_source,
        minimum_wage_value=minimum_wage,
        minimum_wage_type=comparison_type,
        minimum_applied=minimum_applied,
        minimum_gap=minimum_gap,
        effective_amount=effective_amount,
        salary_hourly=hourly,
        salary_daily=daily,
        salary_monthly=monthly,
        unit_hours=hours_per_unit,
        day_hours=day_hours_for_daily,
        month_hours=month_hours,
    )


def process_period_month_record(
    pmr: PeriodMonthRecord,
    ep: EffectivePeriod,
    input_amount: Decimal,
    input_type: SalaryType,
    input_net_or_gross: NetOrGross,
    data_path: Path | None = None,
    monthly_scope: Decimal = Decimal("1"),
    full_day_5: Decimal = Decimal("8.4"),
    full_day_6: Decimal = Decimal("8.0"),
    is_global: bool | None = None,
    day_hours_basis: str | None = None,
    industry_min_monthly: Decimal | None = None,
    industry_min_hourly: Decimal | None = None,
    industry_min_source: str = "tariff",
    pattern_weekly_hours: Decimal = Decimal("0"),
    residency: str = "non_resident",
    include_employee_pension: bool = False,
    credit_points: Decimal = Decimal("0"),
    net_to_gross_method: str = "brackets",
    birthday: date | None = None,
    youth_full_day: Decimal | None = None,
) -> PeriodMonthRecord:
    """Process a PeriodMonthRecord and fill in salary fields.

    Args:
        pmr: The period month record with hours data filled
        ep: The EffectivePeriod to compute pattern average hours from
        input_amount: Raw salary input amount
        input_type: Type of salary input
        input_net_or_gross: Net or gross
        data_path: Optional path to minimum wage CSV
        youth_full_day: a full day of a worker under 18 (8 h in every week, ot_config.youth); it
            replaces a longer full day of a daily / per-shift wage before the 18th birthday

    Returns:
        Updated PeriodMonthRecord with salary fields filled
    """
    # Use first day of month for minimum wage lookup
    year, month = pmr.month
    target_date = date(year, month, 1)

    # Compute pattern average hours (constant per EP)
    avg_per_day, avg_per_shift = _compute_pattern_avg_hours(ep)

    # Net → gross (net-to-gross SKILL): the month's net for the pattern's regular work,
    # grossed up with the deductions of the month's tax year
    ratio = None
    gu = None
    if input_net_or_gross == NetOrGross.NET and net_to_gross_method == "fixed_12":
        ratio = FIXED_NET_TO_GROSS
        gross_amount = input_amount * ratio
    elif input_net_or_gross == NetOrGross.NET:
        net_month = monthly_net_basis(input_amount, input_type.value, pattern_weekly_hours,
                                      avg_per_day, avg_per_shift)
        # under 18 on the 1st of the month: the month of the 18th birthday has no deduction
        gu = gross_up(net_month, target_date, residency, credit_points, include_employee_pension,
                      minor=under_18(birthday, target_date))
        ratio = gu.ratio
        gross_amount = input_amount * ratio
    else:
        gross_amount = input_amount
    # Global pay (user decision 09.12.2026): a fixed amount marked as global, that does
    # not grow with overtime. Unmarked = paid by a fixed hourly rate → premium only.
    # A monthly wage is global unless the user turned it off (user, 10.12.2026).
    global_pay = (is_global is not False) if input_type == SalaryType.MONTHLY else bool(is_global)
    full_day = pattern_full_day(ep, full_day_5, full_day_6)
    # Hours a daily / per-shift wage is divided by (user decision 20.12.2026, replacing the
    # regular day of 10.12): a legal full day, 8 h in a 6-day week, 8.4 h in a 5-day week,
    # whatever the pattern's day lengths. Only when no pattern day reaches it (part time),
    # the longest pattern day. The tier can still choose the pattern average.
    # An hourly wage is kept as entered; a day of it is worth the hourly wage × the same
    # legal full day (8 / 8.4), whatever the monthly or weekly hours (20.12.2026). The same for a
    # day of a monthly wage (user, 24.12.2026; it was × the pattern average).
    unit_paid = input_type in (SalaryType.DAILY, SalaryType.PER_SHIFT)

    def full_day_at(minor: bool) -> Decimal:
        # A minor's full day is 8 h in a 5-day week too, for every salary type (24.12.2026)
        return min(full_day, youth_full_day) if minor and youth_full_day else full_day

    def paid_hours(minor: bool) -> tuple | None:
        day_h = full_day_at(minor)
        if unit_paid and day_hours_basis == "average":
            return compute_pattern_paid_hours(ep, min(full_day_5, day_h), min(full_day_6, day_h)) if global_pay else None
        return compute_full_day_hours(ep, day_h)

    no_regular_day = False

    # A month with a birthday that changes the youth share has two parts (days the period covers)
    youth_parts = period_month_youth_parts(birthday, target_date, ep.start, ep.end)

    paid_by_part = [paid_hours(factor is not None) for _, factor in youth_parts]
    paid = paid_by_part[-1]
    adult_paid = paid_hours(False)
    part_results = [(days, convert_salary(
        input_amount=input_amount,
        input_type=input_type,
        input_net_or_gross=input_net_or_gross,
        pattern_avg_hours_per_day=avg_per_day,
        pattern_avg_hours_per_shift=avg_per_shift if input_type == SalaryType.PER_SHIFT else None,
        target_date=target_date,
        full_time_hours_base=DEFAULT_FULL_TIME_HOURS_BASE,
        data_path=data_path,
        monthly_scope=monthly_scope if input_type == SalaryType.MONTHLY else Decimal("1"),
        paid_hours_per_day=part_paid[0] if part_paid else None,
        paid_hours_per_shift=part_paid[1] if part_paid else None,
        month_hours_ratio=(part_paid[0] / adult_paid[0]
                           if unit_paid and part_paid and adult_paid and part_paid != adult_paid
                           else Decimal("1")),
        industry_min_monthly=industry_min_monthly,
        industry_min_hourly=industry_min_hourly,
        industry_min_source=industry_min_source,
        net_to_gross_ratio=ratio,
        youth_factor=factor,
    )) for (days, factor), part_paid in zip(youth_parts, paid_by_part)]
    result = combine_month_parts(part_results)
    # Daily / per-shift global pay: the base of every minute beyond the legal full day
    # (8 / 8.4 by the week's type, overtime stage 8) was never paid (user decision
    # 20.12.2026, any pattern kind). The value written is the pattern's full day.
    # Monthly global pay: overtime_base_unpaid below.
    last_full_day = full_day_at(youth_parts[-1][1] is not None)
    pmr.daily_pay_covers_hours = last_full_day if global_pay and unit_paid else None
    pmr.no_regular_day = no_regular_day
    # How the hourly wage was reached, for the results' calculation drawer (display only)
    pmr.salary_unit_hours = result.unit_hours
    pmr.salary_day_hours = result.day_hours
    pmr.salary_month_hours = result.month_hours
    pmr.salary_full_day_hours = last_full_day
    if unit_paid:
        if day_hours_basis == "average":
            pmr.salary_hours_basis = "average_paid" if paid is not None else "average"
        elif len(set(paid_by_part)) > 1:
            pmr.salary_hours_basis = "full_day_youth_18"
        elif paid is not None and paid[0] < last_full_day:
            pmr.salary_hours_basis = "longest_day"
        elif last_full_day < full_day:
            pmr.salary_hours_basis = "full_day_youth"
        else:
            pmr.salary_hours_basis = "full_day"
        lengths = Counter(net for net, _ in _pattern_days(ep))
        pmr.pattern_day_lengths = sorted(([h, c] for h, c in lengths.items()), key=lambda x: (-x[1], -x[0]))
    elif input_type == SalaryType.HOURLY and paid is not None:
        if len(set(paid_by_part)) > 1:
            pmr.salary_hours_basis = "hourly_full_day_youth_18"
        elif paid[0] < last_full_day:
            pmr.salary_hours_basis = "hourly_longest_day"
        else:
            pmr.salary_hours_basis = "hourly_full_day_youth" if last_full_day < full_day else "hourly_full_day"
    else:
        pmr.salary_hours_basis = input_type.value
        if result.month_hours < DEFAULT_FULL_TIME_HOURS_BASE:
            pmr.salary_hours_basis = "monthly_youth_18" if youth_parts[-1][1] is None else "monthly_youth"
    pmr.overtime_base_unpaid = global_pay and input_type == SalaryType.MONTHLY

    # Update the record
    pmr.salary_input_amount = input_amount
    pmr.salary_input_type = input_type
    pmr.salary_input_net_or_gross = input_net_or_gross
    pmr.salary_gross_amount = gross_amount
    if gu is not None:
        pmr.net_monthly_basis = gu.net
        pmr.gross_monthly_basis = gu.gross
        pmr.net_to_gross_ratio = gu.ratio
        pmr.net_to_gross = {**to_record(gu), "weekly_hours": pattern_weekly_hours,
                            "avg_day_hours": avg_per_day, "avg_shift_hours": avg_per_shift}
        pmr.net_to_gross_method = "brackets"
    elif ratio is not None:  # fixed 12%: no monthly basis, no deductions table
        pmr.net_monthly_basis = pmr.gross_monthly_basis = None
        pmr.net_to_gross_ratio = ratio
        pmr.net_to_gross = None
        pmr.net_to_gross_method = "fixed_12"
    else:
        pmr.net_monthly_basis = pmr.gross_monthly_basis = pmr.net_to_gross_ratio = None
        pmr.net_to_gross = None
        pmr.net_to_gross_method = None

    pmr.minimum_wage_value = result.minimum_wage_value
    pmr.minimum_wage_type = result.minimum_wage_type
    pmr.minimum_applied = result.minimum_applied
    pmr.minimum_gap = result.minimum_gap
    pmr.minimum_source = result.minimum_source
    # The share of the month's first days (every part of a birthday month: minimum_youth_parts)
    pmr.minimum_youth_factor = youth_parts[0][1]
    pmr.minimum_youth_parts = [
        {"days": days, "factor": factor, "minimum": r.minimum_wage_value}
        for (days, r), (_, factor) in zip(part_results, youth_parts)
    ] if len(youth_parts) > 1 else None
    pmr.effective_amount = result.effective_amount

    pmr.salary_hourly = result.salary_hourly
    pmr.salary_daily = result.salary_daily
    pmr.salary_monthly = result.salary_monthly

    return pmr
