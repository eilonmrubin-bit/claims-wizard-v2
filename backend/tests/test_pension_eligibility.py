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


def test_agriculture_first_six_months_at_six_percent():
    # uninsured: Jan–Jun 6%, Jul–Dec 6.5% → 10,000 × (0.06 × 6 + 0.065 × 6) = 7,500
    assert near(_pension(insured=False, birth=2006, industry="agriculture"), 7500)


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
    assert s.rights_results.severance.eligible is False
