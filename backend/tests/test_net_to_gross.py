"""Net → gross gross-up (docs/skills/net-to-gross/SKILL.md, user decision 13.12.2026)."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.net_to_gross import (
    deductions,
    employee_pension_rate,
    gross_up,
    monthly_net_basis,
    ni_rates,
    tax_year,
    to_record,
)


def _check_exact(gu, target, include_pension=True):
    """The gross leaves exactly the net (no rounding anywhere): the reverse check."""
    ty, ni = tax_year(target.year), ni_rates(target)
    p = employee_pension_rate(target) if include_pension else D(0)
    back = deductions(gu.gross, ty, ni, gu.residency == "resident", gu.credit_points, p).net
    assert abs(back - gu.net) < D("1e-20")
    assert abs(gu.check_net - gu.net) < D("1e-20")


class TestTables:
    def test_tax_year_2026_brackets(self):
        ty = tax_year(2026)
        assert ty.credit_point == D("242")
        # annual brackets (reg. 15: the month × 12)
        assert ty.brackets[0] == (D("84120"), D("0.10"))
        assert ty.brackets[2] == (D("228000"), D("0.20"))

    def test_tax_year_outside_table_uses_nearest(self):
        assert tax_year(2010).year == 2014
        assert tax_year(2030).year == 2026

    def test_ni_rates_by_month(self):
        def total(t):
            r = ni_rates(t).rates(True)
            return (r[0] + r[2], r[1] + r[3])
        assert total(date(2024, 12, 1)) == (D("0.035"), D("0.12"))
        assert total(date(2025, 1, 1)) == (D("0.0427"), D("0.1216"))
        assert total(date(2025, 2, 1)) == (D("0.0427"), D("0.1217"))
        assert ni_rates(date(2026, 1, 1)).rates(False) == (D("0.001"), D("0.0087"), 0, 0)
        # non-resident reduced rate was 0.04% until 2024 (BTL circulars 2016-2024, verified 13.12.2026)
        assert ni_rates(date(2024, 6, 1)).rates(False) == (D("0.0004"), D("0.0087"), 0, 0)
        assert ni_rates(date(2026, 3, 1)).threshold == D("7703")
        assert ni_rates(date(2021, 6, 1)).threshold == D("6331")

    def test_employee_pension_rate_steps(self):
        assert employee_pension_rate(date(2016, 6, 1)) == D("0.055")
        assert employee_pension_rate(date(2016, 7, 1)) == D("0.0575")
        assert employee_pension_rate(date(2017, 1, 1)) == D("0.06")


class TestGrossUp:
    @pytest.mark.parametrize("net", [D("1000"), D("5000"), D("6000"), D("7500"), D("12000"), D("70000")])
    @pytest.mark.parametrize("residency", ["resident", "non_resident"])
    @pytest.mark.parametrize("points", [D("0"), D("2.25")])
    def test_exact_inversion(self, net, residency, points):
        t = date(2026, 6, 1)
        gu = gross_up(net, t, residency, points)
        _check_exact(gu, t)
        assert gu.gross > net

    def test_memo_figure_resident_2_25_points(self):
        # Memo §6 (13.12.2026): resident, 2.25 points, 6% pension → 6,000 net ≈ +11.4%
        gu = gross_up(D("6000"), date(2026, 6, 1), "resident", D("2.25"))
        assert D("1.114") < gu.ratio < D("1.115")

    def test_non_resident_no_points_low_wage(self):
        # Below the first bracket and the NI threshold: tax 10% − 35% × 6%, NI 0.1%, pension 6%
        gu = gross_up(D("5000"), date(2026, 6, 1))
        assert gu.ratio == 1 / (1 - (D("0.10") - D("0.35") * D("0.06")) - D("0.001") - D("0.06"))
        assert gu.deductions.employee_pension == gu.gross * D("0.06")
        assert gu.deductions.health == 0  # a non-resident pays no health tax

    def test_credit_points_zero_tax_region(self):
        # 2.25 points cover the tax of a small wage: only NI and pension are deducted
        gu = gross_up(D("3000"), date(2026, 6, 1), "resident", D("2.25"))
        assert gu.deductions.income_tax == 0
        assert gu.ratio == 1 / (1 - D("0.0427") - D("0.06"))

    def test_without_employee_pension(self):
        t = date(2026, 6, 1)
        gu = gross_up(D("6000"), t, include_employee_pension=False)
        assert gu.deductions.employee_pension == 0 and gu.deductions.annual_pension_credit == 0
        _check_exact(gu, t, include_pension=False)

    def test_higher_net_higher_ratio(self):
        t = date(2023, 6, 1)
        ratios = [gross_up(D(n), t, "resident", D("2.25")).ratio for n in (5000, 7000, 9000, 12000)]
        assert ratios == sorted(ratios)

    def test_zero_net(self):
        gu = gross_up(D("0"), date(2026, 1, 1))
        assert gu.gross == 0 and gu.ratio == 1


class TestMonthlyNetBasis:
    def test_by_salary_type(self):
        # 5 days × 9 h = 45 weekly hours, 9 h days, two 4.5 h shifts a day
        assert monthly_net_basis(D("40"), "hourly", D("45"), D("9"), D("4.5")) == D("40") * 45 * 52 / D(12)
        assert monthly_net_basis(D("300"), "daily", D("45"), D("9"), D("4.5")) == D("300") * 5 * 52 / D(12)
        assert monthly_net_basis(D("150"), "per_shift", D("45"), D("9"), D("4.5")) == D("150") * 10 * 52 / D(12)
        assert monthly_net_basis(D("6000"), "monthly", D("45"), D("9"), D("4.5")) == D("6000")


class TestBracketSplit:
    def test_crossing_a_bracket_splits_the_tax(self):
        # 2026, 0 points: a net that grosses up above 7,010 a month (84,120 a year)
        gu = gross_up(D("7000"), date(2026, 6, 1))
        parts = gu.deductions.brackets
        assert [p.rate for p in parts] == [D("0.10"), D("0.14")]
        assert parts[0].income == D("84120") and parts[1].income == gu.gross * 12 - D("84120")
        dd = gu.deductions
        assert dd.income_tax == (dd.annual_tax_before_credits - dd.annual_pension_credit) / 12

    def test_record_has_every_step(self):
        rec = to_record(gross_up(D("6000"), date(2026, 6, 1), "resident", D("2.25")))
        for k in ("annual_income", "brackets", "annual_credit_points", "annual_pension_credit", "income_tax",
                  "national_insurance", "health", "employee_pension", "check_net", "other_income"):
            assert k in rec
        assert rec["health"] > 0


class TestStatusCreditPoints:
    """Credit points by worker status (hidden feature, user 13.12.2026; kolzchut, foreign-worker
    credit regulations 2014 + 2017 amendment, area-residents benefits regulations 1995)."""

    def test_foreign_other_by_year(self):
        from app.modules.net_to_gross import status_credit_points as sp
        assert sp("foreign_other", 2014) == D("2.25") and sp("foreign_other", 2014, "female") == D("2.75")
        assert sp("foreign_other", 2016) == D("0") and sp("foreign_other", 2016, "female") == D("0.5")
        assert sp("foreign_other", 2017) == D("0.5") and sp("foreign_other", 2017, "female") == D("1")
        assert sp("foreign_other", 2026) == D("1") and sp("foreign_other", 2026, "female") == D("1.5")

    def test_other_statuses(self):
        from app.modules.net_to_gross import status_credit_points as sp
        assert sp("foreign_care", 2020) == D("2.25")
        assert sp("palestinian", 2020, "female") == D("2.75")
        assert sp("resident", 2020) == D("2.25")
        assert sp("no_permit", 2020) == D("0") and sp("unknown", 2020) == D("0")


class TestStatusInPipeline:
    def test_status_overrides_entered_points_per_year(self):
        from tests.test_net_gross_exports import _net_ssot
        s = _net_ssot({"worker_status": "foreign_other", "tax_credit_points": 5})
        pts = {r["month"][0]: r["net_to_gross"]["credit_points"] for r in s["period_month_records"] if r.get("net_to_gross")}
        assert pts and all(float(v) == (1.0 if y >= 2018 else {2017: 0.5}.get(y, 0.0 if y >= 2015 else 2.25))
                           for y, v in pts.items())

    def test_without_status_entered_points(self):
        from tests.test_net_gross_exports import _net_ssot
        s = _net_ssot({"tax_credit_points": 2.25})
        assert all(float(r["net_to_gross"]["credit_points"]) == 2.25
                   for r in s["period_month_records"] if r.get("net_to_gross"))


class TestAreaResidents:
    """A Palestinian employed in the Area (settlements, military sites): BTL's separate table (user, 20.12.2026)."""

    def test_area_rates_by_year(self):
        from datetime import date
        from decimal import Decimal as D
        from app.modules.net_to_gross import ni_rates
        assert ni_rates(date(2023, 6, 1)).rates("area") == (D("0.0003"), D("0.0061"), 0, 0)
        assert ni_rates(date(2026, 3, 1)).rates("area") == (D("0.0007"), D("0.0061"), 0, 0)
        assert ni_rates(date(2023, 6, 1)).rates("non_resident") == (D("0.0004"), D("0.0087"), 0, 0)

    def test_area_gross_is_lower_and_exact(self):
        from datetime import date
        from decimal import Decimal as D
        from app.modules.net_to_gross import gross_up
        net = D("10000")
        area = gross_up(net, date(2023, 6, 1), "area")
        foreign = gross_up(net, date(2023, 6, 1), "non_resident")
        assert area.gross < foreign.gross
        assert abs(area.check_net - net) < D("1e-9")
        assert area.deductions.health == 0
