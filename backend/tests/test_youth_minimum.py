"""Youth minimum wage (תקנות שכר מינימום (נוער עובד וחניכים), §4-§6)."""
from datetime import date
from decimal import Decimal

from app.modules.salary_conversion import (
    convert_salary, get_minimum_wage, youth_factor_for, YOUTH_MONTHLY_HOURS,
)
from app.ssot import SalaryType, NetOrGross


def test_factor_by_age():
    assert youth_factor_for(2010, 2025) == Decimal("0.70")   # 15
    assert youth_factor_for(2010, 2024) == Decimal("0.70")   # 14 → under 16
    assert youth_factor_for(2010, 2026) == Decimal("0.75")   # 16
    assert youth_factor_for(2010, 2027) == Decimal("0.83")   # 17
    assert youth_factor_for(2010, 2028) is None              # 18
    assert youth_factor_for(None, 2026) is None
    assert youth_factor_for(0, 2026) is None


def test_hourly_youth_minimum_is_monthly_share_over_173():
    d = date(2025, 6, 1)
    r = convert_salary(Decimal("20"), SalaryType.HOURLY, NetOrGross.GROSS,
                       Decimal("8"), None, d, youth_factor=Decimal("0.75"))
    expected = get_minimum_wage(d, "monthly") * Decimal("0.75") / YOUTH_MONTHLY_HOURS
    assert r.minimum_applied and r.minimum_source == "youth"
    assert r.minimum_wage_value == expected


def test_youth_above_youth_minimum_not_completed():
    d = date(2025, 6, 1)
    adult_hourly = get_minimum_wage(d, "hourly")
    # paid 85% of the adult hourly minimum: below the adult minimum, above 70% youth
    pay = adult_hourly * Decimal("0.85")
    r = convert_salary(pay, SalaryType.HOURLY, NetOrGross.GROSS, Decimal("8"), None, d,
                       youth_factor=Decimal("0.70"))
    assert not r.minimum_applied
    adult = convert_salary(pay, SalaryType.HOURLY, NetOrGross.GROSS, Decimal("8"), None, d)
    assert adult.minimum_applied


def test_monthly_youth_full_time_is_40_hours():
    d = date(2025, 6, 1)
    # 40 weekly hours of a 42-hour base = 173/182 scope → a full youth month
    scope = YOUTH_MONTHLY_HOURS / Decimal("182")
    r = convert_salary(Decimal("1000"), SalaryType.MONTHLY, NetOrGross.GROSS,
                       Decimal("8"), None, d, monthly_scope=scope, youth_factor=Decimal("0.83"))
    assert r.minimum_wage_value == get_minimum_wage(d, "monthly") * Decimal("0.83")
