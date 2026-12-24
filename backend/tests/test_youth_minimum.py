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


def _unit(amount: str, birthday: date, wage_type=SalaryType.DAILY, days=(0, 1, 2, 3, 4), end=18, month=(2025, 6), **kw):
    ep = EffectivePeriod(id="ep", start=date(2025, 1, 1), end=date(2025, 12, 31), pattern_work_days=list(days),
                         pattern_default_shifts=[TimeRange(time(8), time(end))])
    return process_period_month_record(PeriodMonthRecord(effective_period_id="ep", month=month), ep, Decimal(amount),
                                       wage_type, NetOrGross.GROSS, birthday=birthday, youth_full_day=Decimal("8"), **kw)


def test_minors_daily_and_shift_wage_is_divided_by_8():
    """24.12.2026: a minor's full day is 8 hours in a 5-day week too (Youth Labour Law §20)."""
    minor, adult = date(2008, 1, 15), date(2000, 1, 1)
    for wage_type in (SalaryType.DAILY, SalaryType.PER_SHIFT):
        r = _unit("400", minor, wage_type, is_global=True)
        assert (r.salary_hourly, r.salary_daily, r.daily_pay_covers_hours) == (50, 400, 8)
        assert r.salary_hours_basis == "full_day_youth"
        # the pension / severance base stays the days' pay: 400 a day of 21.67 a month
        assert abs(r.salary_monthly - 400 / Decimal("8.4") * 182) < Decimal("1e-20")
        assert abs(r.salary_hourly * r.salary_month_hours - r.salary_monthly) < Decimal("1e-20")
        r = _unit("400", adult, wage_type, is_global=True)
        assert (r.salary_unit_hours, r.daily_pay_covers_hours) == (Decimal("8.4"), Decimal("8.4"))
        assert r.salary_hours_basis == "full_day"
    # below the minimum: exactly the youth hourly minimum, for 8 hours
    r = _unit("100", minor)
    youth_hourly = get_minimum_wage(date(2025, 6, 1), "monthly") * Decimal("0.83") / 173
    assert abs(r.salary_hourly - youth_hourly) < Decimal("1e-20") and abs(r.minimum_gap - (youth_hourly * 8 - 100)) < Decimal("1e-20")
    # unchanged: a six-day week, a day shorter than 8 hours
    assert _unit("400", minor, days=range(6)).salary_hours_basis == "full_day"
    r = _unit("400", minor, end=13)
    assert r.salary_unit_hours == 5 and r.salary_hours_basis == "longest_day"


def test_a_day_of_a_minors_hourly_wage_is_8_hours():
    """User, 24.12.2026: vacation and holiday days of an hourly wage too; the wage itself is as entered."""
    minor, adult = date(2008, 1, 15), date(2000, 1, 1)
    r, a = _unit("40", minor, SalaryType.HOURLY), _unit("40", adult, SalaryType.HOURLY)
    assert (r.salary_hourly, r.salary_daily, r.salary_hours_basis) == (40, 320, "hourly_full_day_youth")
    assert (a.salary_daily, a.salary_hours_basis) == (336, "hourly_full_day")
    assert r.salary_monthly == a.salary_monthly == 40 * 182
    # turning 18: 10 days of 8 hours, 20 of 8.4
    r = _unit("40", date(2007, 6, 11), SalaryType.HOURLY)
    assert abs(r.salary_daily - Decimal(320 * 10 + 336 * 20) / 30) < Decimal("1e-20")
    assert r.salary_hourly == 40 and r.salary_hours_basis == "hourly_full_day_youth_18"
    # a six-day week, and a day shorter than 8 hours, do not change
    assert _unit("40", minor, SalaryType.HOURLY, days=range(6)).salary_hours_basis == "hourly_full_day"
    r = _unit("40", minor, SalaryType.HOURLY, end=13)
    assert r.salary_day_hours == 5 and r.salary_hours_basis == "hourly_longest_day"


def test_minors_daily_wage_in_the_month_he_turns_18():
    r = _unit("400", date(2007, 6, 11))   # 10 days as a minor, 20 as an adult
    assert abs(r.salary_hourly - (Decimal(50) * 10 + 400 / Decimal("8.4") * 20) / 30) < Decimal("1e-20")
    assert r.salary_daily == 400 and r.salary_hours_basis == "full_day_youth_18"
    assert abs(r.salary_monthly - 400 / Decimal("8.4") * 182) < Decimal("1e-20")
    assert abs(400 / r.salary_unit_hours - r.salary_hourly) < Decimal("1e-20")
    assert _unit("400", date(2007, 6, 11), month=(2025, 7)).salary_hours_basis == "full_day"


def test_global_daily_wage_pays_for_8_hours_until_the_18th_birthday():
    """Each shift by the age on its day: 10 hours a day, 2 unpaid before the birthday and 1.6 from it on."""
    from app.modules.overtime.stage8_pricing import run_pricing
    from app.ssot import Shift
    r = _unit("400", date(2007, 6, 11), is_global=True)
    shifts = [Shift(id=str(d), date=date(2025, 6, d), effective_period_id="ep", assigned_day=date(2025, 6, d), assigned_week="w",
                    net_hours=Decimal("10"), regular_hours=Decimal("8"), ot_tier1_hours=Decimal("2"),
                    ot_tier2_hours=Decimal("0"), non_rest_regular_hours=Decimal("8"),
                    non_rest_ot_tier1_hours=Decimal("2")) for d in (10, 11)]
    run_pricing(shifts, {("ep", (2025, 6)): r}, {"w": Decimal("8.4")}, Decimal("8"), date(2025, 6, 11))
    unpaid = [sum(b.hours for b in s.pricing_breakdown if b.unpaid_base) for s in shifts]
    assert unpaid == [2, Decimal("1.6")]
