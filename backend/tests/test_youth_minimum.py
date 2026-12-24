"""Youth minimum wage (תקנות שכר מינימום (נוער עובד וחניכים), §4-§6)."""
from datetime import date, time
from decimal import Decimal

from app.modules.salary_conversion import (
    convert_salary, get_minimum_wage, process_period_month_record,
)
from app.modules.youth_minimum import YOUTH_MONTHLY_HOURS, youth_factor_on, youth_month_parts
from app.modules.presentation_minwage import minimum_wage_rows
from app.ssot import EffectivePeriod, NetOrGross, PeriodMonthRecord, SalaryType, TimeRange


def test_factor_by_age():
    jan1 = date(2010, 1, 1)
    assert youth_factor_on(jan1, date(2025, 6, 1)) == Decimal("0.70")   # 15
    assert youth_factor_on(jan1, date(2024, 6, 1)) == Decimal("0.70")   # 14 → under 16
    assert youth_factor_on(jan1, date(2026, 6, 1)) == Decimal("0.75")   # 16
    assert youth_factor_on(jan1, date(2027, 6, 1)) == Decimal("0.83")   # 17
    assert youth_factor_on(jan1, date(2028, 6, 1)) is None              # 18
    assert youth_factor_on(None, date(2026, 6, 1)) is None


def test_share_changes_on_the_birthday_itself():
    b = date(2008, 7, 11)
    assert youth_factor_on(b, date(2025, 7, 10)) == Decimal("0.75")
    assert youth_factor_on(b, date(2025, 7, 11)) == Decimal("0.83")
    # Kol Zchut's example: 1-10.7 as 16, 11-31.7 as 17
    assert youth_month_parts(b, date(2025, 7, 1), date(2025, 7, 31)) == [(10, Decimal("0.75")), (21, Decimal("0.83"))]
    assert youth_month_parts(b, date(2025, 7, 15), date(2025, 7, 31)) == [(17, Decimal("0.83"))]
    # the 15th birthday changes nothing: one part
    assert youth_month_parts(b, date(2023, 7, 1), date(2023, 7, 31)) == [(31, Decimal("0.70"))]


def _july(amount: str, birthday: date, wage_type=SalaryType.HOURLY, end=date(2025, 12, 31)):
    ep = EffectivePeriod(id="ep", start=date(2025, 1, 1), end=end, pattern_work_days=[0, 1, 2, 3, 4],
                         pattern_default_shifts=[TimeRange(time(8), time(16))])
    return process_period_month_record(
        PeriodMonthRecord(effective_period_id="ep", month=(2025, 7)), ep,
        Decimal(amount), wage_type, NetOrGross.GROSS, birthday=birthday)


def test_birthday_month_is_split_by_days():
    monthly = get_minimum_wage(date(2025, 7, 1), "monthly")
    low, high = (monthly * f / 173 for f in (Decimal("0.75"), Decimal("0.83")))
    r = _july("20", date(2008, 7, 11))
    due = (low * 10 + high * 21) / 31
    assert r.minimum_applied and r.minimum_source == "youth"
    assert abs(r.salary_hourly - due) < Decimal("1e-20")
    assert abs(r.minimum_gap - (due - 20)) < Decimal("1e-20")
    assert [(p["days"], p["factor"]) for p in r.minimum_youth_parts] == [(10, Decimal("0.75")), (21, Decimal("0.83"))]
    row, = minimum_wage_rows([r], None)
    assert (row.source, row.months) == ("youth", 1) and abs(row.value - due) < Decimal("1e-20")


def test_wage_between_the_two_minimums_is_completed_only_after_the_birthday():
    monthly = get_minimum_wage(date(2025, 7, 1), "monthly")
    r = _july("29", date(2008, 7, 11))   # above 27.09, below 29.97
    gap = (monthly * Decimal("0.83") / 173 - 29) * 21 / 31
    assert r.minimum_applied and abs(r.minimum_gap - gap) < Decimal("1e-20")
    assert abs(r.minimum_wage_value - 29 - gap) < Decimal("1e-20")


def test_eighteenth_birthday_and_whole_months():
    r = _july("20", date(2007, 7, 11))
    assert [p["factor"] for p in r.minimum_youth_parts] == [Decimal("0.83"), None]
    r = _july("20", date(2007, 7, 1))    # 18 on the 1st: an adult's month
    assert r.minimum_source == "national" and r.minimum_youth_parts is None
    r = _july("20", date(2008, 7, 11), end=date(2025, 7, 10))   # left before the birthday
    assert r.minimum_youth_parts is None and r.minimum_youth_factor == Decimal("0.75")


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


def _monthly(amount: str, scope: str, birthday: date, month=(2025, 6)):
    ep = EffectivePeriod(id="ep", start=date(2025, 1, 1), end=date(2025, 12, 31), pattern_work_days=[0, 1, 2, 3, 4],
                         pattern_default_shifts=[TimeRange(time(8), time(18))])
    return process_period_month_record(PeriodMonthRecord(effective_period_id="ep", month=month), ep, Decimal(amount),
                                       SalaryType.MONTHLY, NetOrGross.GROSS, monthly_scope=Decimal(scope), birthday=birthday)


def test_minors_monthly_wage_is_divided_by_173_at_most():
    """24.12.2026: ÷ 182 gave an hourly wage up to 5% below the youth hourly minimum."""
    minor = date(2008, 1, 15)
    youth_hourly = get_minimum_wage(date(2025, 6, 1), "monthly") * Decimal("0.83") / 173
    for scope in ("1", "0.98", "0.5"):   # 42 hours, 41.2, part time (below 173 hours: 182 × scope)
        r = _monthly("1000", scope, minor)
        assert r.minimum_applied and abs(r.salary_hourly - youth_hourly) < Decimal("1e-20")
        # the pension / severance base (× scope) stays the wage itself
        assert abs(r.salary_monthly * Decimal(scope) - r.effective_amount) < Decimal("1e-20")
        assert abs(r.salary_hourly * r.salary_month_hours - r.salary_monthly) < Decimal("1e-20")
    r = _monthly("9000", "1", minor)     # above the minimum: the same hours
    assert abs(r.salary_hourly - Decimal(9000) / 173) < Decimal("1e-20") and r.salary_monthly == 9000
    assert r.salary_hours_basis == "monthly_youth" and _monthly("9000", "0.5", minor).salary_hours_basis == "monthly"
    adult = _monthly("9000", "1", date(2000, 1, 1))
    assert adult.salary_hourly == Decimal(9000) / 182 and adult.salary_month_hours == 182
    assert adult.salary_hours_basis == "monthly"


def test_minors_monthly_wage_in_the_month_he_turns_18():
    r = _monthly("9000", "1", date(2007, 6, 11))   # 10 days as a minor, 20 as an adult
    assert abs(r.salary_hourly - (Decimal(9000) / 173 * 10 + Decimal(9000) / 182 * 20) / 30) < Decimal("1e-20")
    assert abs(r.salary_monthly - 9000) < Decimal("1e-20") and r.salary_hours_basis == "monthly_youth_18"
    assert abs(r.effective_amount / r.salary_unit_hours - r.salary_hourly) < Decimal("1e-20")
    assert _monthly("9000", "1", date(2007, 6, 11), (2025, 7)).salary_unit_hours == 182
