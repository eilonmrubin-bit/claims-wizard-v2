"""Halls industry (אולמות וגני אירועים): extension order 2008 to the general collective
agreement 7014/2006 (19.2.2006), gov.il extension-order-halls-2008. Rules: vacation §36
(metal table), recreation §42 (5 / 7 / 10), holidays §30-§33 (= general), night shift 6 hours
§16 + §22, split work day travel ×2 §60, pension §55 (6% < general order 6.5%), training fund
§66 (0.25% to a collective fund: not claimed). Expected values derived by hand from those rules.
"""

from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.vacation import _lookup_base_days
from app.utils.static_data import get_static_data
from tests.test_golden_rules import run

TWO_YEARS = dict(start=date(2023, 1, 1), end=date(2024, 12, 31), filing=date(2025, 6, 1))
NIGHT = ("22:00", "06:00")   # 8 hours, all inside 22:00-06:00 → night shift


def _hol_days(ssot, y):
    return next(r for r in ssot.rights_results.holidays.per_year if r.year == y).total_entitled_days


class TestTables:
    @pytest.mark.parametrize("seniority, week, days", [
        (1, "five_day", 12),   # order 10, the law (12) is the floor
        (5, "six_day", 14), (6, "five_day", 17), (9, "five_day", 23), (9, "six_day", 26),
    ])
    def test_vacation(self, seniority, week, days):
        assert _lookup_base_days("halls", seniority, week) == days

    @pytest.mark.parametrize("seniority, days", [(1, 5), (2, 7), (5, 7), (6, 10), (11, 10), (20, 10)])
    def test_recreation(self, seniority, days):
        assert get_static_data().get_recreation_days("halls", seniority) == days


class TestNightShift:
    def test_overtime_after_six_hours(self):
        # 3 nights a week (Sun, Tue, Thu) × 8 h = 24 h a week: no weekly OT, only daily
        kw = dict(days=[0, 2, 4], shift=NIGHT, **TWO_YEARS)
        gen = run(industry="general", **kw)
        hal = run(industry="halls", **kw)
        g = next(s for s in gen.shifts if s.net_hours == D("8"))
        h = next(s for s in hal.shifts if s.net_hours == D("8"))
        assert g.threshold == D("7") and h.threshold == D("6")
        assert g.ot_tier1_hours == D("1") and h.ot_tier1_hours == D("2")

    def test_day_shift_unchanged(self):
        hal = run(industry="halls", **TWO_YEARS)
        assert {s.threshold for s in hal.shifts} <= {D("8.4"), D("7")}


class TestTravelSplitDay:
    def test_two_shifts_a_day_paid_twice(self):
        split = [(TWO_YEARS["start"], TWO_YEARS["end"], [0, 1, 2, 3, 4],
                  [("08:00", "12:00"), ("17:00", "21:00")], [])]
        gen = run(industry="general", patterns=split, **TWO_YEARS).rights_results.travel
        hal = run(industry="halls", patterns=split, **TWO_YEARS).rights_results.travel
        assert hal.grand_total_travel_days == 2 * gen.grand_total_travel_days
        assert hal.grand_total_value == 2 * gen.grand_total_value
        assert hal.split_days == gen.grand_total_travel_days and gen.split_days == 0

    def test_one_shift_a_day_once(self):
        gen = run(industry="general", **TWO_YEARS).rights_results.travel
        hal = run(industry="halls", **TWO_YEARS).rights_results.travel
        assert hal.grand_total_value == gen.grand_total_value and hal.split_days == 0


class TestOtherRights:
    def test_holidays_like_general(self):
        assert _hol_days(run(industry="halls", **TWO_YEARS), 2024) == 7

    def test_pension_six_and_a_half(self):
        ssot = run(industry="halls", **TWO_YEARS)
        assert {m.pension_rate for m in ssot.rights_results.pension.months} == {D("0.065")}

    def test_training_fund_only_by_contract(self):
        assert run(industry="halls", **TWO_YEARS).rights_results.training_fund.eligible is False
