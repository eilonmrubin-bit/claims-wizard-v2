"""Pension / severance-contribution conditions and the §3 presumption (user decisions
17.12.2026, pension/SKILL.md §Waiting Period, §Age; severance/SKILL.md §Section 3)."""

from datetime import date
from decimal import Decimal as D

import pytest

from tests.test_golden_rules import amounts, near, run

YEAR = dict(start=date(2024, 1, 1), end=date(2024, 12, 31), amount=10000, stype="monthly",
            filing=date(2025, 6, 1))


def _pension(**kw):
    return amounts(run(**{**YEAR, **kw}))["pension"][0]


def test_general_uninsured_waits_six_months():
    # 10,000 × 6.5% × 6 months (Jul–Dec) = 3,900
    assert near(_pension(insured=False), 3900)


def test_general_insured_at_start_from_day_one():
    assert near(_pension(insured=True), 7800)


def test_general_age_21_men():
    # born 2003 → age 21 from 01.01.2024 (birth year only); born 2004 → never in 2024
    assert near(_pension(insured=True, birth=2003), 7800)
    assert near(_pension(insured=True, birth=2004), 0)


def test_general_age_20_women():
    from types import SimpleNamespace as NS
    from app.utils.pension_eligibility import compute_pension_eligibility
    ep = [NS(start=date(2024, 1, 1), end=date(2024, 12, 31))]
    woman = compute_pension_eligibility("general", ep, True, 2004, "female")
    man = compute_pension_eligibility("general", ep, True, 2004, "male")
    assert woman.age_from == date(2024, 1, 1) and woman.fraction((2024, 3)) == 1
    assert man.age_from == date(2025, 1, 1) and man.fraction((2024, 3)) == 0


def test_waiting_and_age_take_the_later():
    # born 2003 → 21 on 01.01.2024; uninsured → waiting until 01.07.2024 → 6 months
    assert near(_pension(insured=False, birth=2003), 3900)


@pytest.mark.parametrize("industry", ["construction", "cleaning"])
def test_favourable_orders_day_one_no_age(industry):
    v = _pension(insured=False, birth=2006, industry=industry)
    assert v > 0
    s = run(**YEAR, insured=False, birth=2006, industry=industry)
    assert all(m.eligible_fraction == 1 for m in s.rights_results.pension.months)


@pytest.mark.parametrize("industry", ["agriculture", "gardening", "metal", "garages"])
def test_first_six_months_of_an_uninsured_worker(industry):
    """The general order's floor raises the industry order's 6% (user, 24.12.2026): 6.25% from
    1.7.2016, 6.5% from 1.1.2017, in the first months too."""
    # 2024: 10,000 × 6.5% × 12 = 7,800, insured or not
    assert near(_pension(insured=False, birth=2004, industry=industry), 7800)
    assert near(_pension(insured=True, birth=2004, industry=industry), 7800)
    from types import SimpleNamespace as NS
    from app.utils.pension_eligibility import compute_pension_eligibility, first_months_rate
    el = compute_pension_eligibility(industry, [NS(start=date(2016, 9, 1), end=date(2018, 12, 31))])
    assert el.first_months_end == date(2017, 1, 1)
    assert el.low_rate_share((2016, 12)) == 1 and el.low_rate_share((2017, 1)) == 0
    assert [first_months_rate(m) for m in ((2015, 1), (2016, 6), (2016, 7), (2016, 12))] == [
        D("0.06"), D("0.06"), D("0.0625"), D("0.0625")]
    el = compute_pension_eligibility(industry, [NS(start=date(2016, 1, 1), end=date(2018, 12, 31))])
    assert el.first_months_end == date(2016, 7, 1)  # then the usual rate table
    assert compute_pension_eligibility(industry, [NS(start=date(2020, 1, 1), end=date(2021, 1, 1))]).first_months_end is None


def test_metal_age_18():
    # born 2007 → 18 only from 2025 → nothing in 2024
    assert near(_pension(insured=True, birth=2007, industry="metal"), 0)
    assert _pension(insured=True, birth=2006, industry="metal") > 0


@pytest.mark.parametrize("industry", ["halls", "wood"])
def test_halls_and_wood_follow_the_general_order(industry):
    assert near(_pension(insured=False, industry=industry), 3900)


def test_severance_required_contributions_follow_the_waiting():
    # resigned: required 10,000 × 6% × 6 months (Jul–Dec) = 3,600 (12 months → eligible)
    s = run(**YEAR, insured=False, term="resigned")
    assert near(s.rights_results.severance.required_contributions.base_total, 3600)


def test_section_3_fired_after_eleven_months():
    s = run(date(2024, 1, 1), date(2024, 11, 30), amount=10000, stype="monthly",
            filing=date(2025, 6, 1), term="fired")
    sev = s.rights_results.severance
    assert sev.eligible and sev.section_3_presumption
    assert near(amounts(s)["severance"][0], D("833.30") * 11)


def test_section_3_not_for_resignation():
    s = run(date(2024, 1, 1), date(2024, 11, 30), amount=10000, stype="monthly",
            filing=date(2025, 6, 1), term="resigned_as_fired")
    sev = s.rights_results.severance
    # no §3 presumption: contributions only; the run is insured at start → 11 × 600 (user, 20.12.2026)
    assert not sev.section_3_presumption and sev.contributions_only
    assert near(sev.total_claim, 6600)


def test_wage_ceiling_general_order_only():
    from app.utils.pension_eligibility import average_wage, compute_pension_eligibility
    from decimal import Decimal
    from types import SimpleNamespace as NS
    p = [NS(start=date(2025, 1, 1), end=date(2025, 12, 31))]
    gen = compute_pension_eligibility("general", p, insured_at_start=True)
    assert gen.wage_ceiling((2025, 6)) == Decimal("13316")
    assert gen.wage_ceiling((2026, 2)) == Decimal("13769")
    con = compute_pension_eligibility("construction", p)
    assert con.wage_ceiling((2025, 6)) is None
    assert average_wage(date(2019, 7, 1)) == Decimal("10273")


def test_wage_ceiling_caps_general_pension():
    # monthly 20,000 in 2025, general industry, insured at start → base capped at 13,316
    s = run(date(2025, 1, 1), date(2025, 12, 31), amount=20000, stype="monthly",
            filing=date(2026, 1, 1))
    june = next(m for m in s.rights_results.pension.months if m.month == (2025, 6))
    assert june.wage_ceiling == D("13316")
    assert near(june.base_value, D("13316") * june.pension_rate)
    # construction: no ceiling
    c = run(date(2025, 1, 1), date(2025, 12, 31), amount=20000, stype="monthly",
            industry="construction", filing=date(2026, 1, 1))
    cj = next(m for m in c.rights_results.pension.months if m.month == (2025, 6))
    assert cj.wage_ceiling is None and cj.base_value > D("13316") * cj.pension_rate


def test_ceiling_of_a_month_employed_in_part():
    """A break inside a month, a start and an end inside a month, a whole month (user, 24.12.2026)."""
    from decimal import Decimal
    from types import SimpleNamespace as NS

    from app.utils.pension_eligibility import compute_pension_eligibility
    p = [NS(start=date(2025, 3, 17), end=date(2025, 5, 10)), NS(start=date(2025, 5, 22), end=date(2025, 7, 1))]
    for industry, times in (("general", 1), ("halls", 1), ("metal_large", 2)):
        el = compute_pension_eligibility(industry, p, insured_at_start=True)
        for month, days, n in (((2025, 3), 15, 31), ((2025, 4), 30, 30), ((2025, 5), 20, 31), ((2025, 7), 1, 31)):
            cap = el.cap(month, Decimal("99999"))
            assert (cap.ceiling, cap.share, cap.days) == (Decimal("13316") * times, Decimal(days) / Decimal(n), days)
            assert el.cap(month, cap.ceiling * cap.share) is None
    assert compute_pension_eligibility("construction", p).cap((2025, 3), Decimal("99999")) is None
