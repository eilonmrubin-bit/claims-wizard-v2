"""Vacation of a worker under 18 (vacation/SKILL.md §Under 18; user 24.12.2026): at least 18 calendar
days a year = 16 / 14 work days, until the day he turns 18."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.vacation import _lookup_base_days, compute_vacation
from app.utils.age import date_of_age
from tests.test_vacation import make_employment_period, make_period_month_records, make_seniority_totals, make_work_pattern

FIVE, SIX = [0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 5]


def _years(birthday, start=date(2021, 1, 1), end=date(2023, 12, 31), days=FIVE, industry="general"):
    r = compute_vacation(
        employment_periods=[make_employment_period(start, end)], work_patterns=[make_work_pattern(start, end, days)],
        period_month_records=make_period_month_records(start, end, Decimal("300")), industry=industry,
        seniority_totals=make_seniority_totals(), birthday=birthday)
    return {y.year: y for y in r.years}


@pytest.mark.parametrize("days,youth,adult", [(FIVE, 14, 12), (SIX, 16, 14)])
def test_until_18_and_not_after(days, youth, adult):
    y = _years(date(2005, 1, 1), days=days)
    assert [y[k].entitled_days for k in (2021, 2022, 2023)] == [youth, youth, adult]
    assert [y[k].youth_days for k in (2021, 2022, 2023)] == [True, True, False]


@pytest.mark.parametrize("industry", ["general", "construction", "cleaning", "agriculture", "metal", "wood", "halls"])
def test_an_order_with_fewer_days_does_not_lower_it(industry):
    assert _lookup_base_days(industry, 1, "six_day", is_minor=True) == 16
    assert _lookup_base_days(industry, 1, "five_day", is_minor=True) == 14
    assert _lookup_base_days(industry, 9, "six_day", is_minor=True) == _lookup_base_days(industry, 9, "six_day")


def test_the_year_he_turns_18_is_split_on_the_birthday():
    y = _years(date(2004, 7, 1))[2022]
    before, after = y.seniority_parts
    assert (before.part_end, after.part_start, y.turned_18) == (date(2022, 6, 30), date(2022, 7, 1), date(2022, 7, 1))
    assert (before.weighted_base_days, after.weighted_base_days) == (14, 12)
    share = Decimal(before.work_days) / (before.work_days + after.work_days)
    assert y.entitled_days == pytest.approx(share * 14 + (1 - share) * 12)


def test_an_adult_is_untouched():
    adult, unknown = _years(date(1990, 5, 5)), _years(None)
    assert adult == unknown
    assert not any(y.youth_days or y.turned_18 or y.seniority_parts for y in adult.values())


def test_birthday_on_the_start_or_after_the_end():
    assert not _years(date(2003, 1, 1))[2021].youth_days          # 18 on the first day
    last = _years(date(2006, 1, 1))[2023]                         # 18 the day after the end
    assert last.youth_days and last.turned_18 is None and not last.seniority_parts


def test_born_on_29_february():
    assert date_of_age(date(2004, 2, 29), 18) == date(2022, 3, 1)
