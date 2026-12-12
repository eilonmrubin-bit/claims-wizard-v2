"""New industries from the office's claims (user, 11.12.2026): metal, wood (up to 20 /
over 20 workers), garages, gardening. Rules from the extension orders as published in
Yalkut HaPirsumim (docs/skills/holidays §Industry Rules, vacation, recreation, training-fund,
travel §Actual Fare). Expected values derived by hand from those rules.

2024 holidays (Sun–Thu worker, Saturday rest): Pesach Tue 23.4, Pesach 7 Mon 29.4,
Independence Tue 14.5, Shavuot Wed 12.6, RH1 Thu 3.10, RH2 Fri 4.10 (eve of rest in a
5-day week), YK Sat 12.10 (rest day), Sukkot Thu 17.10, Shmini Atzeret Thu 24.10; 1 May = Wed.
"""

from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.vacation import _lookup_base_days
from app.utils.static_data import get_static_data
from app.pipeline import run_full_pipeline
from tests.test_golden_rules import run

TWO_YEARS = dict(start=date(2023, 1, 1), end=date(2024, 12, 31), filing=date(2025, 6, 1))


def year(ssot, y):
    return next(r for r in ssot.rights_results.holidays.per_year if r.year == y)


class TestHolidaysByIndustry:
    @pytest.mark.parametrize("industry, days", [
        ("general", 7),      # 9 − RH2 (eve of rest, 5-day week) − YK (rest day)
        ("metal", 8),        # 7 + a day of choice
        ("garages", 10),     # 9 also on the rest day / eve + choice day
        ("wood_large", 10),  # same, from the first day
        ("wood", 8),         # 7 + 1 May (Wed)
        ("agriculture", 10),  # permanent annual worker: 10 a year
        ("gardening", 10),
    ])
    def test_days_2024(self, industry, days):
        ssot = run(industry=industry, **TWO_YEARS)
        assert year(ssot, 2024).total_entitled_days == days

    def test_wood_75_work_days_retroactive(self):
        # 01.03–31.12.2024: 75 work days reached in June → Pesach (23.4, 29.4) count too
        ssot = run(industry="wood", start=date(2024, 3, 1), end=date(2024, 12, 31), filing=date(2025, 6, 1))
        names = [h.name for h in year(ssot, 2024).holidays if h.entitled]
        assert "פסח" in names and "1 במאי" in names
        # general: the 3-month gate opens 01.06 → no Pesach
        gen = run(industry="general", start=date(2024, 3, 1), end=date(2024, 12, 31), filing=date(2025, 6, 1))
        assert "פסח" not in [h.name for h in year(gen, 2024).holidays if h.entitled]

    def test_wood_under_75_work_days_nothing(self):
        # 01.03–31.05.2024: 65 work days → no holiday at all
        ssot = run(industry="wood", start=date(2024, 3, 1), end=date(2024, 5, 31), filing=date(2025, 6, 1))
        assert year(ssot, 2024).total_entitled_days == 0

    def test_agriculture_temporary_worker_two_percent(self):
        # Gate: 6 months → 01.07.2023. Jan–Jun 2023: 2% of the monthly wage (50 × 182 = 9,100 full time)
        ssot = run(industry="agriculture", **TWO_YEARS)
        y23 = year(ssot, 2023)
        assert [t.month for t in y23.temp_pay_months] == [(2023, m) for m in range(1, 7)]
        for t in y23.temp_pay_months:
            assert t.rate == D("0.02")
            assert t.amount == t.monthly_wage * D("0.02")
        assert all(h.gregorian_date >= date(2023, 7, 1) for h in y23.holidays if h.entitled)
        assert not year(ssot, 2024).temp_pay_months

    def test_construction_keeps_election_day(self):
        ssot = run(industry="construction", **TWO_YEARS)
        assert ssot.rights_results.holidays.extra_day_kind == "election"
        assert year(ssot, 2024).total_entitled_days == 8


class TestTables:
    @pytest.mark.parametrize("industry, seniority, week, days", [
        ("metal", 9, "five_day", 23), ("metal", 5, "six_day", 14),
        ("garages", 9, "six_day", 26), ("garages", 1, "five_day", 12),  # law floor 12 > 10
        ("wood", 9, "five_day", 26), ("wood_large", 6, "six_day", 19),
        ("gardening", 10, "six_day", 24),
    ])
    def test_vacation(self, industry, seniority, week, days):
        assert _lookup_base_days(industry, seniority, week) == days

    @pytest.mark.parametrize("industry, seniority, days", [
        ("metal", 1, 5), ("metal", 9, 8), ("metal", 11, 9), ("metal", 12, 10),
        ("garages", 2, 6),  # order 5, general order 6 is the floor
        ("wood", 5, 7), ("wood", 6, 8), ("wood", 7, 9), ("wood", 20, 10),
        ("wood_large", 2, 6), ("gardening", 9, 9),
    ])
    def test_recreation(self, industry, seniority, days):
        assert get_static_data().get_recreation_days(industry, seniority) == days


class TestTrainingFundAndTravel:
    def test_gardening_training_fund_one_percent(self):
        ssot = run(industry="gardening", **TWO_YEARS)
        tf = ssot.rights_results.training_fund
        assert tf.eligible
        assert {sg.employer_rate for m in tf.monthly_detail for sg in m.segments} == {D("0.01")}

    def test_metal_training_fund_only_by_contract(self):
        ssot = run(industry="metal", **TWO_YEARS)
        assert ssot.rights_results.training_fund.eligible is False

    @pytest.mark.parametrize("industry, fare, rate", [
        ("agriculture", "30", D("30")), ("wood", "28.5", D("28.5")),
        ("wood", "18.5", None),  # below the general rate: the general rate (user, 13.12.2026)
        ("metal", "30", None),  # fare not used outside wood / agriculture / gardening
        ("gardening", None, None),
    ])
    def test_actual_fare(self, industry, fare, rate):
        base = run(industry="general", **TWO_YEARS).rights_results.travel.daily_rate
        inp_ssot = run(industry=industry, **TWO_YEARS)
        inp = inp_ssot.input
        inp.travel_daily_fare = D(fare) if fare else None
        res = run_full_pipeline(inp)
        assert res.success
        tr = res.ssot.rights_results.travel
        assert tr.daily_rate == (rate if rate is not None else base)
        assert tr.actual_fare is (rate is not None)

    def test_pension_six_and_a_half(self):
        ssot = run(industry="wood", **TWO_YEARS)
        assert {m.pension_rate for m in ssot.rights_results.pension.months} == {D("0.065")}


class TestConstructionHolidayGateByIndustry:
    """Construction order 2015 §41(b): 3 months of seniority in the industry in Israel
    (user decision 11.12.2026). Employment 01.03–31.12.2024."""

    KW = dict(start=date(2024, 3, 1), end=date(2024, 12, 31), filing=date(2025, 6, 1))

    def test_prior_industry_seniority_opens_gate_from_first_day(self):
        ssot = run(industry="construction", prior=12, **self.KW)
        names = [h.name for h in year(ssot, 2024).holidays if h.entitled]
        assert "פסח" in names

    def test_new_to_industry_waits_three_months(self):
        ssot = run(industry="construction", prior=0, **self.KW)
        assert "פסח" not in [h.name for h in year(ssot, 2024).holidays if h.entitled]

    def test_one_month_prior_opens_gate_after_two(self):
        # prior 1 + Mar + Apr = 3 at the end of April → gate 01.05 (no Pesach 23.4)
        ssot = run(industry="construction", prior=1, **self.KW)
        hol = year(ssot, 2024).holidays
        assert "פסח" not in [h.name for h in hol if h.entitled]
        assert any(h.entitled and h.gregorian_date == date(2024, 5, 14) for h in hol)

    def test_general_still_by_employer(self):
        ssot = run(industry="general", prior=12, **self.KW)
        assert "פסח" not in [h.name for h in year(ssot, 2024).holidays if h.entitled]
