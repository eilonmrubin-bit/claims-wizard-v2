"""The regular wage of a period-month: the salary with the order's seniority bonus and family
allowance (seniority-bonus/SKILL.md §In the base of other rights, user decision 25.12.2026)."""

from decimal import Decimal

from app.ssot import PeriodMonthRecord

ZERO = Decimal("0")


def supplement_monthly(pmr: PeriodMonthRecord) -> Decimal:
    """Seniority bonus + family allowance, the value of a full-time month."""
    return pmr.seniority_supplement + pmr.family_supplement


def regular_monthly(pmr: PeriodMonthRecord) -> Decimal:
    return (pmr.salary_monthly or ZERO) + supplement_monthly(pmr)


def regular_hourly(pmr: PeriodMonthRecord) -> Decimal:
    extra = supplement_monthly(pmr)
    return pmr.salary_hourly + extra / pmr.salary_month_hours if extra else pmr.salary_hourly
