"""Monthly hours average (user, 16.12.2026): a partial month counts in proportion."""

from decimal import Decimal

from app.modules.monthly_hours import compute_monthly_hours_average
from app.ssot import MonthAggregate


def _m(month, employed, days, regular, ot):
    return MonthAggregate(month=month, employed_days=employed, days_in_month=days,
                          total_regular_hours=Decimal(regular), total_ot_hours=Decimal(ot))


def test_regular_path_partial_first_and_last_month():
    aggs = [_m((2022, 1), 20, 31, "123.15", "24.1"), _m((2022, 2), 28, 28, "168", "39"),
            _m((2022, 3), 31, 31, "192", "44"), _m((2022, 4), 5, 30, "40.4", "0")]
    res = compute_monthly_hours_average(aggs, lambda m: Decimal("1"))
    weight = Decimal(20) / 31 + 2 + Decimal(5) / 30
    assert res.weight_total == weight
    assert res.avg_total_hours == (Decimal("123.15") + Decimal("24.1") + 168 + 39 + 192 + 44 + Decimal("40.4")) / weight
    assert res.avg_regular_hours == (Decimal("123.15") + 168 + 192 + Decimal("40.4")) / weight
    # overtime: over the same months, so the two add up to the total
    assert res.ot_months == 3
    assert res.avg_ot_hours == (Decimal("24.1") + 39 + 44) / weight
    assert abs(res.avg_regular_hours + res.avg_ot_hours - res.avg_total_hours) < Decimal("1e-20")


def test_month_cut_by_limitation_counts_its_claimed_share():
    aggs = [_m((2019, 5), 31, 31, "180", "40"), _m((2019, 6), 30, 30, "176", "42")]
    shares = {(2019, 5): Decimal("0.5"), (2019, 6): Decimal("1")}
    res = compute_monthly_hours_average(aggs, lambda m: shares[m])
    assert [r.weight for r in res.months] == [Decimal("0.5"), Decimal("1")]
    assert res.months[0].regular_hours == 90 and res.months[0].ot_hours == 20
    assert res.avg_total_hours == (Decimal("110") + 218) / Decimal("1.5")


def test_time_barred_and_unemployed_months_left_out():
    aggs = [_m((2018, 1), 31, 31, "180", "40"), _m((2018, 2), 0, 28, "0", "0"), _m((2018, 3), 31, 31, "184", "0")]
    res = compute_monthly_hours_average(aggs, lambda m: Decimal("0") if m == (2018, 1) else Decimal("1"))
    assert [r.month for r in res.months] == [(2018, 3)]
    assert res.avg_total_hours == 184 and res.ot_months == 0 and res.avg_ot_hours == 0


def test_no_months():
    res = compute_monthly_hours_average([], lambda m: Decimal("1"))
    assert res.months == [] and res.avg_total_hours == 0
