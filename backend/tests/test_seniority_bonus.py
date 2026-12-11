"""Seniority bonus (docs/skills/seniority-bonus/SKILL.md).

Cleaning order 2014 §7 (user decision 11.12.2026): 0.35 ₪ per work hour from the 2nd year,
0.46 ₪ from the 6th year, by seniority at the employer, nominal.
"""

from datetime import date
from decimal import Decimal as D

from app.modules.seniority_bonus import compute_seniority_bonus
from app.ssot import MonthAggregate, PeriodMonthRecord, SeniorityMonthly
from tests.test_golden_rules import run, near

CLEANING = {"unit": "hour", "seniority_basis": "employer",
            "tiers": [{"from_year": 2, "amount": 0.35}, {"from_year": 6, "amount": 0.46}]}


def _inputs(months_at_start: list[int], hours=D("180"), salary=D("10000"), scope=D("1")):
    pmrs, mas, sen = [], [], []
    for i, m in enumerate(months_at_start):
        month = (2024, i + 1)
        pmrs.append(PeriodMonthRecord(effective_period_id="ep1", month=month, total_regular_hours=hours,
                                      total_ot_hours=D("0"), salary_monthly=salary))
        mas.append(MonthAggregate(month=month, job_scope=scope))
        sen.append(SeniorityMonthly(month=month, employer_seniority_cumulative=m, total_industry_cumulative=m + 120))
    return pmrs, mas, sen


def _run(config, months, **kw):
    pmrs, mas, sen = _inputs(months, **kw)
    return compute_seniority_bonus("x", config, pmrs, mas, sen)


class TestTiersPerHour:
    def test_first_year_nothing(self):
        assert not _run(CLEANING, [0, 6, 11]).entitled

    def test_second_year_035(self):
        r = _run(CLEANING, [12, 59])
        assert [m.rate for m in r.monthly_breakdown] == [D("0.35"), D("0.35")]
        assert r.grand_total == D("0.35") * 180 * 2

    def test_sixth_year_046(self):
        r = _run(CLEANING, [60])
        assert r.grand_total == D("0.46") * 180

    def test_employer_basis_ignores_industry_seniority(self):
        assert not _run(CLEANING, [3]).entitled

    def test_industry_basis(self):
        assert _run({**CLEANING, "seniority_basis": "industry"}, [3]).grand_total == D("0.46") * 180


class TestPerYearUnits:
    def test_percent_capped(self):
        # metal-like: 0.5% × min(years, 30) of wage × scope
        cfg = {"unit": "percent", "per_year": True, "amount": 0.005, "max_years": 30}
        r = _run(cfg, [36, 12 * 40], scope=D("0.5"))
        assert near(r.monthly_breakdown[0].claim_amount, D(10000) * D("0.5") * D("0.005") * 3)
        assert near(r.monthly_breakdown[1].claim_amount, D(10000) * D("0.5") * D("0.005") * 30)

    def test_fixed_per_year_from_second_year(self):
        # agriculture-like: 17.50 × min(years, 13) × job scope
        cfg = {"unit": "month_fixed", "per_year": True, "amount": 17.5, "max_years": 13}
        r = _run(cfg, [11, 12, 12 * 20], scope=D("0.8"))
        assert [m.counted_years for m in r.monthly_breakdown] == [1, 13]
        assert near(r.grand_total, D("17.5") * D("0.8") * 14)


def test_cleaning_pipeline():
    """Cleaning 01.01.2022–31.12.2024, Sun–Thu 8.4 h: the bonus starts in Jan 2023 (2nd year)
    at 0.35 per work hour (e.g. Jan 2023: 23 days × 8.4 = 193.2 h → 67.62)."""
    s = run(date(2022, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="cleaning")
    sb = s.rights_results.seniority_bonus
    assert sb.entitled and sb.monthly_breakdown[0].month == (2023, 1)
    first = sb.monthly_breakdown[0]
    assert first.rate == D("0.35") and near(first.claim_amount, first.base * D("0.35"))
    assert s.limitation_results.per_right["seniority_bonus"].claimable_amount == sb.grand_total
    gen = run(date(2022, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="general")
    assert not gen.rights_results.seniority_bonus.entitled


def test_toggle_off():
    s = run(date(2022, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="cleaning",
            toggles={"seniority_bonus": {"enabled": False}})
    assert not s.rights_results.seniority_bonus.entitled


class TestTariffGap:
    """Garages (ע"ע 11521-02-22 עיסה סדר): 1% × years × grade-1 tariff 1,485; only the part
    of the bonus not covered by the personal wage's excess over the minimum wage."""
    CFG = {"unit": "tariff_gap", "per_year": True, "amount": 0.01, "max_years": 30, "tariff": 1485}

    def _run(self, months, salary, scope=D("1")):
        pmrs, mas, sen = _inputs(months, salary=salary, scope=scope)
        return compute_seniority_bonus("garages", self.CFG, pmrs, mas, sen,
                                       minimum_wage_monthly=lambda m: D("5880"))

    def test_wage_at_minimum_full_bonus(self):
        r = self._run([12 * 10], D("5880"))
        assert near(r.grand_total, D("1485") * D("0.10"))

    def test_wage_above_minimum_offsets(self):
        r = self._run([12 * 10], D("5900"))
        m = r.monthly_breakdown[0]
        assert near(m.offset, D("20")) and near(m.claim_amount, D("148.5") - D("20"))

    def test_wage_covers_bonus_nothing_claimed(self):
        assert not self._run([12 * 10], D("6100")).entitled

    def test_cap_30_years_and_scope(self):
        r = self._run([12 * 45], D("5880"), scope=D("0.5"))
        assert r.monthly_breakdown[0].counted_years == 30
        assert near(r.grand_total, D("1485") * D("0.30") * D("0.5"))

    def test_first_year_nothing(self):
        assert not self._run([11], D("5880")).entitled


def test_new_industries_pipeline():
    """Settings entries: metal 0.5%/yr on wage paid, garages tariff gap, agri/gardening 17.50/yr."""
    for ind in ("metal", "garages", "agriculture", "gardening"):
        # garages: hourly wage at the minimum, so the tariff bonus is not covered by the wage
        amount = 20 if ind == "garages" else 50
        s = run(date(2020, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry=ind, amount=amount)
        sb = s.rights_results.seniority_bonus
        assert sb.entitled, ind
        assert sb.monthly_breakdown[0].month == (2021, 1), ind
    garages = run(date(2020, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="garages")
    assert not garages.rights_results.seniority_bonus.entitled  # 50/h covers 1% × 1,485 × years
    agri = run(date(2020, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="agriculture")
    first = agri.rights_results.seniority_bonus.monthly_breakdown[0]
    assert first.counted_years == 1 and near(first.claim_amount, D("17.5") * first.base)
