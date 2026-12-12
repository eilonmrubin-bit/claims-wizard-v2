"""Cleaning industry minimum wage (docs/skills/cleaning-minimum-wage/SKILL.md, user decision
12.12.2026: only where it is higher than the general minimum). Sources: cleaning extension
order 2014 (Y.P. 6759) §5; public-bodies order 2013 §2 as amended 2025 + the Chief Labor
Relations Officer's circular of 24.12.2025 (private sector)."""

from datetime import date
from decimal import Decimal as D

from app.modules.cleaning_minimum import cleaning_minimum
from tests.test_golden_rules import FULL, SUN_THU, run, near

B = D("182")


class TestTable:
    def test_2014_order_fixed_values(self):
        w = cleaning_minimum(date(2014, 6, 1), False, D("4300"), B)
        assert (w.monthly, w.hourly) == (D("4646.25"), D("24.98"))
        s = cleaning_minimum(date(2014, 6, 1), True, D("4300"), B)
        assert (s.monthly, s.hourly) == (D("4852.75"), D("26.09"))

    def test_none_before_order_and_2017_to_2025(self):
        assert cleaning_minimum(date(2014, 2, 1), False, D("4300"), B) is None
        assert cleaning_minimum(date(2017, 1, 1), True, D("5000"), B) is None
        assert cleaning_minimum(date(2025, 12, 1), False, D("6247.67"), B) is None

    def test_2026_supplement_over_national(self):
        # 1.1.2026: 6,247.67 + 675 = 6,922.67 (38.03 an hour); 1.4.2026: 6,443.85 + 675 = 7,118.85
        w = cleaning_minimum(date(2026, 1, 1), False, D("6247.67"), B)
        assert w.monthly == D("6922.67") and near(w.hourly, D("6922.67") / 182)
        assert cleaning_minimum(date(2026, 4, 1), False, D("6443.85"), B).monthly == D("7118.85")
        assert cleaning_minimum(date(2026, 4, 1), True, D("6443.85"), B).monthly == D("7126.85")

    def test_2027_steps(self):
        assert cleaning_minimum(date(2027, 1, 1), False, D("6443.85"), B).monthly == D("7193.85")
        assert cleaning_minimum(date(2027, 1, 1), True, D("6443.85"), B).monthly == D("7293.85")
        assert cleaning_minimum(date(2027, 4, 1), False, D("6443.85"), B).monthly == D("7243.85")
        assert cleaning_minimum(date(2027, 4, 1), True, D("6443.85"), B).monthly == D("7343.85")


def test_pipeline_hourly_below_cleaning_minimum():
    """Feb 2026: 36 an hour > national 34.32 but < cleaning 6,922.67 / 182 → raised, gap claimed."""
    s = run(date(2026, 2, 1), date(2026, 2, 28), filing=date(2026, 6, 1), industry="cleaning", amount=36)
    pmr = next(p for p in s.period_month_records if p.month == (2026, 2))
    assert (pmr.minimum_source, pmr.minimum_applied) == ("cleaning", True)
    assert near(pmr.salary_hourly, D("6922.67") / 182)
    assert pmr.industry_min_monthly == D("6922.67")
    assert s.rights_results.salary_completion.entitled


def test_pipeline_monthly_below_cleaning_minimum():
    s = run(date(2026, 4, 1), date(2026, 4, 30), filing=date(2026, 6, 1), industry="cleaning",
            amount=7000, stype="monthly", days=SUN_THU, shift=FULL)
    pmr = next(p for p in s.period_month_records if p.month == (2026, 4))
    assert pmr.minimum_source == "cleaning" and pmr.minimum_applied
    assert near(pmr.minimum_wage_value, D("7118.85"))  # full-time (42 h) pattern


def test_supervisor_minimum():
    s = run(date(2026, 4, 1), date(2026, 4, 30), filing=date(2026, 6, 1), industry="cleaning",
            amount=36, cleaning_supervisor=True)
    pmr = next(p for p in s.period_month_records if p.month == (2026, 4))
    assert near(pmr.salary_hourly, D("7126.85") / 182)


def test_paid_above_cleaning_minimum_nothing_claimed():
    s = run(date(2026, 2, 1), date(2026, 2, 28), filing=date(2026, 6, 1), industry="cleaning", amount=40)
    assert not any(p.minimum_applied for p in s.period_month_records)
    assert not s.rights_results.salary_completion.entitled


def test_national_minimum_when_no_industry_value():
    """2025: the cleaning minimum equals the general one → national source."""
    s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 6, 1), industry="cleaning", amount=30)
    pmr = next(p for p in s.period_month_records if p.month == (2025, 5))
    assert (pmr.minimum_source, pmr.minimum_applied) == ("national", True)
    assert pmr.industry_min_monthly is None


def test_other_industries_untouched():
    s = run(date(2026, 2, 1), date(2026, 2, 28), filing=date(2026, 6, 1), industry="general", amount=36)
    assert all(p.minimum_source == "national" and not p.minimum_applied for p in s.period_month_records)
