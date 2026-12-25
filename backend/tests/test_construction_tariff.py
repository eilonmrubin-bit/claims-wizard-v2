"""Construction tariff wage = industry minimum (docs/skills/construction-tariff/SKILL.md,
user decision 11.12.2026). Orders: 2015 (Y.P. 7134) §16(c)/§17(c)/§18–§20, 2025 (Y.P. 13286,
in force 1.4.2025) §8–§10, §16, §17, §20."""

from datetime import date
from decimal import Decimal as D

from app.modules.construction_tariff import construction_tariff, new_grade, old_grade
from tests.test_golden_rules import run, near


class TestGrades:
    def test_old_grade_every_three_years_up_to_3(self):
        assert [old_grade(m) for m in (0, 35, 36, 71, 72, 200)] == [1, 1, 2, 2, 3, 3]

    def test_2025_placement(self):
        # old grades 1–2 → 1, old 3 → 2 (§8.1); foremen → 1 (§8.2)
        assert new_grade(date(2025, 4, 1), 71, 0, False) == 1
        assert new_grade(date(2025, 4, 1), 72, 0, False) == 2
        assert new_grade(date(2025, 4, 1), 200, 0, True) == 1

    def test_2025_promotion_counts_from_1_4_2025(self):
        # 1→2 after 3 full years in grade 1, 2→3 after 4 more (§20(b))
        assert new_grade(date(2028, 3, 1), 0, 35, False) == 1
        assert new_grade(date(2028, 4, 1), 0, 36, False) == 2
        assert new_grade(date(2032, 4, 1), 0, 84, False) == 3
        assert new_grade(date(2029, 4, 1), 0, 48, True) == 2  # foreman: 4 years


class TestTables:
    def test_before_2018_none(self):
        assert construction_tariff(date(2017, 12, 1), 0, None, 0, False) is None

    def test_2015_table(self):
        t = construction_tariff(date(2020, 1, 1), 80, None, 0, False)
        assert (t.grade, t.scheme, t.monthly) == (3, "2015", D("5800"))
        assert construction_tariff(date(2020, 1, 1), 0, None, 0, True).monthly == D("7500")

    def test_2025_tables_and_pulses(self):
        assert construction_tariff(date(2025, 4, 1), 0, 0, 0, False).monthly == D("5800")
        assert construction_tariff(date(2025, 12, 1), 0, 0, 0, False).monthly == D("6300")  # grade 1 from 1.12.2025
        assert construction_tariff(date(2025, 4, 1), 100, 100, 0, False).monthly == D("6200")  # grade 2
        assert construction_tariff(date(2027, 4, 1), 100, 100, 0, False).monthly == D("6350")
        assert construction_tariff(date(2027, 4, 1), 0, 0, 0, False).monthly == D("6300")  # grade 1 stays 6,300
        assert construction_tariff(date(2030, 4, 1), 100, 100, 0, False).monthly == D("6650")
        assert construction_tariff(date(2025, 4, 1), 0, 0, 0, True).monthly == D("10000")

    def test_a_higher_grade_is_never_below_a_lower_one(self):
        # user decision 25.12.2026: from 1.12.2025 grade 1 is 6,300 and the table leaves grade 2 at 6,200
        assert construction_tariff(date(2025, 11, 1), 100, 100, 0, False).monthly == D("6200")
        t = construction_tariff(date(2025, 12, 1), 100, 100, 0, False)
        assert (t.grade, t.monthly) == (2, D("6300"))
        assert construction_tariff(date(2027, 3, 1), 100, 100, 0, False).monthly == D("6300")
        # every month, seniority and role
        for foreman in (False, True):
            for on in (date(y, m, 1) for y in range(2018, 2032) for m in range(1, 13)):
                since = max(0, (on.year - 2025) * 12 + on.month - 4)
                pay = [construction_tariff(on, n, n, since, foreman).monthly for n in range(0, 121, 12)]
                assert pay == sorted(pay), (on, foreman)


def test_pipeline_grade_2_from_december_2025():
    """8 years in the industry → grade 2. An hourly wage of 34 in 1/2026: 6,300 / 182 = 34.62, above
    the national minimum (6,247.67 / 182 = 34.33) and grade 2's table (6,200)."""
    s = run(date(2025, 11, 1), date(2026, 1, 31), filing=date(2026, 3, 1), industry="construction",
            prior=96, amount=34)
    months = {p.month: p for p in s.period_month_records}
    assert (months[(2026, 1)].tariff_grade, months[(2026, 1)].minimum_source) == (2, "tariff")
    assert near(months[(2026, 1)].salary_hourly, D(6300) / 182)
    assert months[(2025, 11)].minimum_source == "national"


def test_pipeline_tariff_as_minimum():
    """Prior industry seniority 60 months → grade 2 (5,700). Jan 2023: 5,700 / 182 = 31.32 an
    hour > national 29.12 → the tariff is the minimum; an hourly wage of 30 is raised to
    31.32 and the gap is claimed in salary completion."""
    s = run(date(2023, 1, 1), date(2023, 3, 31), filing=date(2023, 6, 1), industry="construction",
            prior=60, amount=30)
    pmr = next(p for p in s.period_month_records if p.month == (2023, 1))
    assert (pmr.tariff_grade, pmr.minimum_source, pmr.minimum_applied) == (2, "tariff", True)
    assert near(pmr.salary_hourly, D(5700) / 182)
    assert s.rights_results.salary_completion.entitled


def test_paid_above_tariff_nothing_claimed():
    s = run(date(2023, 1, 1), date(2023, 3, 31), filing=date(2023, 6, 1), industry="construction",
            prior=60, amount=40)
    assert not any(p.minimum_applied for p in s.period_month_records)
    assert not s.rights_results.salary_completion.entitled


def test_other_industries_untouched():
    s = run(date(2023, 1, 1), date(2023, 3, 31), filing=date(2023, 6, 1), industry="general", prior=60, amount=30)
    assert all(p.minimum_source == "national" and p.tariff_monthly is None for p in s.period_month_records)
