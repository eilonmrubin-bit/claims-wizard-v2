"""Industry allowances (docs/skills/industry-bonuses/SKILL.md, approved 11.12.2026).

Agriculture / gardening order 2001 appendix B, nominal: annual grant 4 ₪ per work day (monthly
worker: half a salary a year = wage ÷ 24), meal money 4 ₪ per work day, family allowance for a
married worker 29 ₪ a month / 1.16 ₪ a day (spouse working: 14.50 / 0.58).
"""

from datetime import date
from decimal import Decimal as D

from app.modules.industry_allowances import compute_industry_allowance
from app.ssot import MonthAggregate, PeriodMonthRecord, SalaryType
from tests.test_golden_rules import run, near

GRANT = {"per_work_day": 4.0, "monthly_divisor": 24}
MEAL = {"per_work_day": 4.0}
FAMILY = {"not_working": {"monthly": 29.0, "daily": 1.16}, "working": {"monthly": 14.5, "daily": 0.58}}


def _inputs(stype=SalaryType.DAILY, days=22, salary=D("6000"), scope=D("1")):
    pmr = PeriodMonthRecord(effective_period_id="ep1", month=(2024, 1), work_days_count=days,
                            salary_input_type=stype, salary_monthly=salary)
    return [pmr], [MonthAggregate(month=(2024, 1), job_scope=scope)]


def _run(right, cfg, spouse=None, **kw):
    pmrs, mas = _inputs(**kw)
    return compute_industry_allowance(right, "agriculture", cfg, pmrs, mas, spouse_status=spouse)


class TestAnnualGrant:
    def test_daily_worker_per_work_day(self):
        assert _run("annual_grant", GRANT, days=22).grand_total == D("88")

    def test_monthly_worker_half_salary_a_year(self):
        r = _run("annual_grant", GRANT, stype=SalaryType.MONTHLY, salary=D("6000"), scope=D("0.5"))
        assert near(r.grand_total, D("6000") * D("0.5") / 24)
        assert r.monthly_breakdown[0].basis == "monthly_wage"


class TestMealMoney:
    def test_per_work_day_also_monthly_worker(self):
        assert _run("meal_money", MEAL, stype=SalaryType.MONTHLY, days=20).grand_total == D("80")

    def test_no_work_days_nothing(self):
        assert not _run("meal_money", MEAL, days=0).entitled


class TestFamilyAllowance:
    def test_not_married_nothing(self):
        assert not _run("family_allowance", FAMILY, spouse=None).entitled

    def test_daily_worker_spouse_not_working(self):
        assert near(_run("family_allowance", FAMILY, spouse="not_working", days=25).grand_total, D("1.16") * 25)

    def test_monthly_worker_by_job_scope(self):
        r = _run("family_allowance", FAMILY, spouse="working", stype=SalaryType.MONTHLY, scope=D("0.8"))
        assert near(r.grand_total, D("14.5") * D("0.8"))

    def test_monthly_only_config_halls_like(self):
        r = _run("family_allowance", {"not_working": {"monthly": 30.0}}, spouse="not_working", days=22, scope=D("1"))
        assert r.grand_total == D("30") and r.monthly_breakdown[0].basis == "job_scope"


def test_no_config_not_entitled():
    assert not _run("annual_grant", None).entitled


def test_pipeline_agriculture():
    """Agriculture 2023, Sun–Thu, hourly: grant + meal 4 ₪ per work day each; family by spouse input."""
    s = run(date(2023, 1, 1), date(2023, 12, 31), filing=date(2024, 6, 1), industry="agriculture",
            rsi={"family_allowance": {"spouse_status": "not_working"}})
    rr = s.rights_results
    days = sum(p.work_days_count for p in s.period_month_records)
    assert rr.annual_grant.grand_total == D("4") * days
    assert rr.meal_money.grand_total == D("4") * days
    assert near(rr.family_allowance.grand_total, D("1.16") * days)
    lim = s.limitation_results.per_right
    assert lim["annual_grant"].claimable_amount == rr.annual_grant.grand_total
    gen = run(date(2023, 1, 1), date(2023, 12, 31), filing=date(2024, 6, 1), industry="general")
    assert not gen.rights_results.annual_grant.entitled and not gen.rights_results.family_allowance.entitled


def test_pipeline_halls_family_allowance():
    """Halls (user 11.12.2026): 30 ₪ a month for a married worker whose spouse does not work."""
    s = run(date(2023, 1, 1), date(2023, 12, 31), filing=date(2024, 6, 1), industry="halls",
            rsi={"family_allowance": {"spouse_status": "not_working"}})
    assert s.rights_results.family_allowance.grand_total == D("360")
    assert not s.rights_results.annual_grant.entitled
