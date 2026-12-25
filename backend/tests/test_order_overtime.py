"""Overtime rates and thresholds an industry order sets above the law (overtime SKILL §Industry
Overrides): wood 1985 §5 / §10 (a day of 8 hours), metal over 20 workers 1973 §7(א) and §8(ד) (8 hours, 200%), agriculture and gardening 2001 §17(ב) (175% in the
weekly rest and on a holiday) and §17(ג) (150% on a Friday of a five-day workplace).
Expected values derived by hand from those sections, for an hourly wage of 50.
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal as D

import pytest

from app.modules.overtime.orchestrator import run_overtime_stages_1_to_7
from app.modules.overtime.stage8_pricing import price_shift
from app.pipeline import _ot_config_from_settings
from app.ssot import DailyRecord, District, RestDay, TimeRange
from tests.test_golden_rules import run

PERIOD = dict(start=date(2024, 5, 19), end=date(2024, 6, 8), filing=date(2025, 6, 1))
SUNDAY = date(2024, 5, 19)
WOOD, AGRI = ("wood", "wood_large", "metal_large"), ("agriculture", "gardening")


def _weeks(weeks: list[list[float]], industry: str, rest: RestDay = RestDay.SATURDAY, start: int = 7, birthday=None):
    """weeks: the hours of each day from Sunday. Every shift is priced at 50 an hour."""
    records = []
    for w, hours in enumerate(weeks):
        for i, h in enumerate(hours):
            if h:
                end = datetime.combine(SUNDAY, time(start)) + timedelta(hours=h)
                records.append(DailyRecord(date=SUNDAY + timedelta(days=7 * w + i), effective_period_id="ep", is_work_day=True,
                                           shift_templates=[TimeRange(time(start), end.time())]))
    cfg = _ot_config_from_settings(industry, birthday)
    r = run_overtime_stages_1_to_7(records, rest, District.TEL_AVIV, cfg)
    assert r.success, r.errors
    return {s.assigned_day: (s, price_shift(s, D(50), config=cfg).claim_amount) for s in r.shifts}


def _day(result, week: int, day: int):
    return result[SUNDAY + timedelta(days=7 * week + day)]


@pytest.mark.parametrize("industry", WOOD)
def test_wood_day_of_eight_hours(industry):
    shift, claim = _day(_weeks([[10] * 5], industry), 0, 0)
    assert (shift.threshold, shift.ot_tier1_hours) == (8, 2) and claim == 2 * 50 * D("0.25")
    law, _ = _day(_weeks([[10] * 5], "general"), 0, 0)
    assert (law.threshold, law.ot_tier1_hours) == (D("8.4"), D("1.6"))


@pytest.mark.parametrize("industry", WOOD)
def test_wood_exact_day_has_no_overtime_and_night_keeps_seven(industry):
    assert _day(_weeks([[8] * 5], industry), 0, 0)[1] == 0
    nights = _weeks([[8] * 5], industry, start=22).values()
    assert min(s.threshold for s, _ in nights) == max(s.threshold for s, _ in nights) == 7


@pytest.mark.parametrize("industry", WOOD)
def test_wood_daily_wage_is_divided_as_before(industry):
    kw = dict(days=[0, 1, 2, 3, 4], shift=("07:00", "17:00"), amount=420, stype="daily", glob=True, **PERIOD)
    a, b = run(industry=industry, **kw), run(industry="general", **kw)
    for x, y in zip(a.period_month_records, b.period_month_records, strict=True):
        assert x.salary_hourly == y.salary_hourly == 50 and x.daily_pay_covers_hours == y.daily_pay_covers_hours == D("8.4")


@pytest.mark.parametrize("industry, rate", [*((i, D("1.75")) for i in AGRI), ("metal_large", D(2)), ("general", D("1.5")), ("wood", D("1.5"))])
def test_rest_day_rate(industry, rate):
    # Saturday 7:00-15:00, a week of 32 hours: eight regular hours in the rest window
    shift, claim = _day(_weeks([[8, 8, 8, 0, 0, 0, 8]], industry), 0, 6)
    assert shift.rest_window_regular_hours == 8 and claim == 8 * 50 * (rate - 1)


@pytest.mark.parametrize("industry", AGRI)
def test_overtime_on_the_rest_day_is_not_raised_again(industry):
    # 11 hours: 8.4 at 175%, 2 at 175%, 0.6 at 200%
    _, claim = _day(_weeks([[8, 8, 8, 0, 0, 0, 11]], industry), 0, 6)
    assert claim == 50 * (D("10.4") * D("0.75") + D("0.6"))


@pytest.mark.parametrize("industry", AGRI)
def test_holiday_is_paid_like_the_rest_day(industry):
    # Shavuot, Wednesday 12.6.2024, worked 8:00-16:24
    kw = dict(start=date(2024, 6, 2), end=date(2024, 6, 22), filing=date(2025, 6, 1), holiday_work=True, shift=("08:00", "16:24"))
    by_day = {s.assigned_day: s.claim_amount for s in run(industry=industry, **kw).shifts}
    assert by_day[date(2024, 6, 12)] == D("8.4") * 50 * D("0.75")


def test_every_hour_of_the_metal_rest_day_is_at_200():
    # 11 hours on Saturday: no overtime hour is paid less than a regular one, and nothing is added to 200%
    shift, claim = _day(_weeks([[8, 8, 8, 0, 0, 0, 11]], "metal_large"), 0, 6)
    assert claim == 11 * 50
    assert (shift.rest_window_regular_hours, shift.rest_window_ot_tier1_hours, shift.rest_window_ot_tier2_hours) == (8, 0, 3)
    small, small_claim = _day(_weeks([[8, 8, 8, 0, 0, 0, 11]], "metal"), 0, 6)
    assert small_claim == 50 * (D("8.4") * D("0.5") + 2 * D("0.75") + D("0.6")), "the 2004 order has no such section"


FIVE = [8, 8, 8, 8, 8]


@pytest.mark.parametrize("industry", AGRI)
def test_a_friday_in_a_five_day_workplace(industry):
    shift, claim = _day(_weeks([FIVE, FIVE, [*FIVE, 5]], industry), 2, 5)
    # 40 hours before it: 2 regular hours, 3 beyond the 42 of the week. All five at 150%
    assert shift.order_friday and shift.ot_tier1_hours == 0
    assert shift.regular_hours + shift.ot_tier2_hours == 5 and claim == 5 * 50 * D("0.5")


@pytest.mark.parametrize("weeks, industry, why", [
    ([FIVE, FIVE, [*FIVE, 5]], "general", "no such section in the law"),
    ([[*FIVE, 5]] * 3, "agriculture", "a six-day workplace"),
    ([FIVE, [*FIVE, 5]] * 2, "agriculture", "half of the weeks only"),
    ([[8, 8, 0, 0, 0]] * 2 + [[8, 8, 0, 0, 0, 5]], "agriculture", "two days a week: not a five-day workplace"),
    ([[8, 8, 8, 8, 0, 5]] * 3, "agriculture", "five days, Friday one of them"),
])
def test_no_friday_rate(weeks, industry, why):
    assert not any(s.order_friday for s, _ in _weeks(weeks, industry).values()), why


def test_the_rest_window_part_of_a_friday_keeps_the_rest_rate():
    # Friday 16:00-22:00 (candles at 19:15 or so): 150% before the window, 175% inside it
    shift, claim = _day(_weeks([FIVE, FIVE, [8, 8, 8, 0, 0, 6]], "agriculture", start=16), 2, 5)
    rest = shift.rest_window_regular_hours
    assert 0 < rest < 6 and shift.regular_hours == 6
    assert claim == 50 * ((6 - rest) * D("0.5") + rest * D("0.75"))


def test_friday_as_the_rest_day():
    result = _weeks([[8, 8, 8, 8, 8]] * 2 + [[8, 8, 8, 0, 0, 5]], "agriculture", rest=RestDay.FRIDAY)
    shift, claim = _day(result, 2, 5)
    assert not shift.order_friday and claim == 5 * 50 * D("0.75")


@pytest.mark.parametrize("industry", [*AGRI, *WOOD])
def test_under_18_the_order_still_applies(industry):
    child = date(2008, 1, 1)
    shift, claim = _day(_weeks([[8, 8, 0, 0, 0, 0, 8]], industry, birthday=child), 0, 6)
    assert shift.threshold <= 8 and claim == 8 * 50 * {"metal_large": 1, "wood": D("0.5"), "wood_large": D("0.5")}.get(industry, D("0.75"))


def test_the_claim_names_the_order_only_where_it_adds():
    """The source of the extra pay in the claim: the law, and the order where it gives more."""
    from app.export import claim_wording_causes as WC

    assert WC.extra_source(False, True) == WC.EXTRA_BY_LAW
    assert WC.extra_source(False, True, by_order=True) == "המחויבת בחוק שעות עבודה ומנוחה ובצו ההרחבה"
    assert "ובצו ההרחבה, ועד שמלאו לתובע 18 שנה" in WC.extra_source(True, True, by_order=True)
    assert WC.extra_source(True, False, by_order=True) == WC.EXTRA_UNDER_18


def test_the_wording_of_the_excel_follows_the_settings():
    from app.export.overtime_orders import EIGHT_HOUR_DAY, REST_AT_175, REST_AT_200
    from app.utils.static_data import get_static_data
    orders = get_static_data().settings.ot_industry_overrides
    assert {i for i, o in orders.items() if o.get("threshold_5day") == 8} == EIGHT_HOUR_DAY
    assert {i for i, o in orders.items() if o.get("rest_regular_rate") == D("1.75")} == REST_AT_175
    assert {i for i, o in orders.items() if o.get("rest_regular_rate") == 2} == REST_AT_200
    assert all("threshold_5day" not in o or i in EIGHT_HOUR_DAY for i, o in orders.items())
    assert all("rest_regular_rate" not in o or i in REST_AT_175 | REST_AT_200 for i, o in orders.items())
