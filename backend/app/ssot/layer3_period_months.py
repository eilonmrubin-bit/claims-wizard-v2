"""Layer 3: one record per effective period and month (hours, wages)."""

from dataclasses import dataclass, field
from decimal import Decimal

from .enums import NetOrGross, SalaryType


@dataclass
class PeriodMonthRecord:
    """Aggregation for a specific effective_period × calendar month."""
    effective_period_id: str = ""
    month: tuple[int, int] = (0, 0)  # (year, month)

    # Hours - from Aggregator
    work_days_count: int = 0
    shifts_count: int = 0
    total_regular_hours: Decimal = Decimal("0")
    total_ot_hours: Decimal = Decimal("0")
    avg_regular_hours_per_day: Decimal = Decimal("0")
    avg_regular_hours_per_shift: Decimal = Decimal("0")
    # Total hours (regular + OT) for salary conversion

    # Salary - from Salary Conversion
    salary_input_amount: Decimal = Decimal("0")
    salary_input_type: SalaryType = SalaryType.HOURLY
    salary_input_net_or_gross: NetOrGross = NetOrGross.GROSS
    salary_gross_amount: Decimal = Decimal("0")
    # Net input only (net-to-gross SKILL): the month's net for the pattern's regular work,
    # the gross that leaves it after that tax year's deductions, gross ÷ net, and the
    # deductions (tax_year, income_tax, tax_before_credits, credit_points,
    # credit_point_value, pension_credit, national_insurance, ni_threshold,
    # ni_reduced_rate, ni_full_rate, employee_pension, employee_pension_rate, residency,
    # ni_minor: a resident under 18, no national insurance and no health tax)
    net_monthly_basis: Decimal | None = None
    gross_monthly_basis: Decimal | None = None
    net_to_gross_ratio: Decimal | None = None
    net_to_gross: dict | None = None
    net_to_gross_method: str | None = None  # "brackets" | "fixed_12"; None for a gross wage

    # Minimum wage check
    minimum_wage_value: Decimal = Decimal("0")
    minimum_wage_type: str = ""
    minimum_applied: bool = False
    minimum_gap: Decimal = Decimal("0")
    # Construction: the order's tariff wage is the industry minimum (construction-tariff
    # SKILL, user decision 11.12.2026). "tariff" when it is higher than the national minimum.
    # Cleaning: the industry minimum wage (cleaning-minimum-wage SKILL, user decision
    # 12.12.2026), "cleaning" only when it is higher than the national minimum.
    minimum_source: str = "national"  # "national" | "youth" | "tariff" | "cleaning"
    minimum_youth_factor: Decimal | None = None  # youth minimum share (70/75/83%) when the worker was under 18
    # Only in a month whose youth share changes at a birthday: [{"days", "factor" (None from 18),
    # "minimum" (in the input's unit)}]. minimum_wage_value is then the wage due for the month.
    minimum_youth_parts: list[dict] | None = None
    tariff_grade: int | None = None
    tariff_monthly: Decimal | None = None  # full-time monthly tariff of the month
    # Cleaning industry minimum of the month (full-time monthly and hourly), None elsewhere
    industry_min_monthly: Decimal | None = None
    industry_min_hourly: Decimal | None = None
    effective_amount: Decimal = Decimal("0")

    # Processed salary
    salary_hourly: Decimal = Decimal("0")
    salary_daily: Decimal = Decimal("0")
    salary_monthly: Decimal = Decimal("0")
    # The order's seniority bonus and family allowance due in the month, as a full-time monthly
    # value: part of the regular wage of overtime, severance and pension (seniority-bonus SKILL
    # §In the base of other rights, user decision 25.12.2026). Not inside salary_monthly.
    seniority_supplement: Decimal = Decimal("0")
    family_supplement: Decimal = Decimal("0")
    # Daily / per-shift GLOBAL wage (any pattern kind): the legal full day it pays for
    # (8.4 / 8 by the pattern; stage 8 uses each week's own type). Hours beyond it in a
    # day were unpaid → claimed in full in overtime (user decisions 09.12 + 20.12.2026).
    daily_pay_covers_hours: Decimal | None = None
    # Cases calculated before 20.12.2026 only (the regular-day rule of 10.12.2026 was
    # replaced by the legal full day): the pattern average was used. Now always False.
    no_regular_day: bool = False
    # Display only (the results' calculation drawer): the hours the input was divided by,
    # the hours of a day's pay, how they were chosen ("full_day" | "longest_day" | "average" |
    # "average_paid" | "full_day_youth" (a minor's 8 h in a 5-day week) | "full_day_youth_18" (the
    # month of the 18th birthday) for daily / per-shift, "hourly_full_day" | "hourly_longest_day" |
    # "hourly_full_day_youth" | "hourly_full_day_youth_18" for hourly, "monthly_youth" | "monthly_youth_18" for a minor's monthly wage divided by 173, the
    # latter in the month of the 18th birthday; else the salary type) and the
    # pattern's day lengths [[net hours, number of days], ...] (daily / per-shift).
    salary_unit_hours: Decimal = Decimal("0")
    salary_day_hours: Decimal = Decimal("0")
    salary_month_hours: Decimal = Decimal("182")  # hourly × these = salary_monthly
    salary_full_day_hours: Decimal = Decimal("0")  # the legal full day of the pattern's week: 8.4 / 8
    salary_hours_basis: str = ""
    pattern_day_lengths: list = field(default_factory=list)
    # Monthly (global) salary pays for 182 × scope regular hours only: every overtime
    # hour was unpaid → claimed in full (user decision 09.12.2026)
    overtime_base_unpaid: bool = False
