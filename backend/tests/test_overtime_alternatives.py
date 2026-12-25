"""The alternative calculation (תחשיב חלופי): overtime options, net as gross,
and gardening by the general law.

overtime-calculation/SKILL.md §Alternative Calculations, salary-conversion/SKILL.md
§Net/gross alternative. The alternative is a separate calculation (SSOTInput.alternative);
the regular calculation (the claim) never changes.

Case: 7–11.01.2024, Sun–Thu 08:00–18:00 (10 h), global monthly 9,100 ₪ → 50 ₪/h (9,100 ÷ 182).
50 hours in the month: 42 paid by the salary, 8 overtime hours (1.6 a day, tier 1).
Legal (user 09.12.2026): 8 × 125% × 50 = 500.
"""

from datetime import date
from decimal import Decimal as D

import pytest

from app.ssot import AlternativeInput
from tests.test_golden_rules import run, amounts, near


def _alt(basis="legal", scope="legal", cap=None, net=False):
    return AlternativeInput(net_as_gross=net, hourly_basis=basis, claim_scope=scope,
                            monthly_ot_cap=D(str(cap)) if cap is not None else None)


def _case(alt=None, glob=True, **kw):
    return run(date(2024, 1, 7), date(2024, 1, 13), shift=("08:00", "18:00"), amount=9100,
               stype="monthly", filing=date(2025, 1, 1), glob=glob, alt=alt, **kw)


def _ot(s):
    return amounts(s)["overtime"][0]


@pytest.mark.parametrize("alt, expected", [
    # Salary spread over all 50 hours worked: 9,100/182 × 42/50 = 42/h → 8 × 125% × 42
    (_alt(basis="actual_hours"), 420),
    # Premium only: 8 × 25% × 50
    (_alt(scope="premium_only"), 100),
    # Both: 8 × 25% × 42
    (_alt(basis="actual_hours", scope="premium_only"), 84),
    # Amendment 24 cap entered lower (4 h a month): 4 × 125% × 50
    (_alt(cap=4), 250),
    # Cap + actual hours: the pay is spread over the 46 counted hours → 4 × 125% × 50 × 42/46
    (_alt(basis="actual_hours", cap=4), D(4) * D("1.25") * D(50) * D(42) / D(46)),
    # Cap above the month's overtime changes nothing
    (_alt(cap=60), 500),
])
def test_alternative_amounts(alt, expected):
    s = _case(alt)
    assert near(_ot(s), expected)
    assert near(s.rights_results.overtime.total_claim, expected)


def test_regular_calculation_untouched():
    """Without an alternative the claim is the legal calculation."""
    assert near(_ot(_case()), 500)


def test_other_rights_unchanged_by_overtime_options():
    """Overtime options re-price overtime only."""
    base, alt = _case(), _case(_alt(scope="premium_only", cap=4))
    a, b = amounts(base), amounts(alt)
    assert {k: v for k, v in a.items() if k != "overtime"} == {k: v for k, v in b.items() if k != "overtime"}


def test_actual_hours_without_global_pay_is_the_legal_rate():
    """Pay not marked global has no unpaid hours: its hourly rate already is per hour worked."""
    assert near(_ot(_case(_alt(basis="actual_hours"), glob=False)), 100)


def test_cap_is_per_calendar_month_and_proportional():
    """Two weeks in one month, 16 overtime hours, cap 4 → every overtime hour counts at 4/16."""
    s = run(date(2024, 1, 7), date(2024, 1, 20), shift=("08:00", "18:00"), amount=9100,
            stype="monthly", filing=date(2025, 1, 1), glob=True, alt=_alt(cap=4))
    assert near(_ot(s), D(4) * D("1.25") * D(50))


def test_overtime_already_paid_is_offset():
    """Overtime paid (deductions_input.overtime = 150) is offset in the alternative too."""
    s = _case(_alt(cap=4), ded={"overtime": 150})
    row = next(r for r in s.claim_summary.per_right if r.right_id == "overtime")
    assert near(row.after_deductions, 100)    # 250 − 150


def test_net_as_gross_equals_the_case_entered_as_gross():
    """Net as gross: the whole calculation as if the net amount were gross (no +12%)."""
    def case(net, alt=None):
        return run(date(2023, 1, 1), date(2024, 12, 31), shift=("08:00", "17:00"), amount=9000,
                   stype="monthly", net=net, filing=date(2025, 6, 1), term="fired", alt=alt)
    alt, gross, legal = case(True, _alt(net=True)), case(False), case(True)
    assert amounts(alt) == amounts(gross)
    assert alt.claim_summary.total_after_deductions < legal.claim_summary.total_after_deductions
    # the record still says the salary was entered as net
    assert all(r.salary_input_net_or_gross.value == "net" for r in alt.period_month_records)


def test_api_alternative_reaches_the_calculation():
    """Integration: the results panel's JSON → /calculate → overtime re-priced."""
    from tests.test_golden_rules import _api_case, SUN_THU
    wp = {"id": "wp1", "start": "2024-01-01", "end": "2024-12-31", "work_days": SUN_THU,
          "default_shifts": [{"start_time": "08:00:00", "end_time": "18:00:00"}], "default_breaks": []}
    base = _api_case(work_patterns=[wp])
    alt = _api_case(work_patterns=[wp], alternative={"claim_scope": "premium_only", "monthly_ot_cap": 500})
    ot = lambda s: next(r for r in s["claim_summary"]["per_right"] if r["right_id"] == "overtime")
    # Hourly pay (not global): premium only = the legal amount; a cap above 60 is 60
    assert alt["input"]["alternative"]["monthly_ot_cap"] == 60
    assert ot(alt)["full_amount"] <= ot(base)["full_amount"]


# Daily threshold of 9 hours in a 5-day week, and gardening by the general law (user, 25.12.2026)

NINE = AlternativeInput(daily_threshold="nine")
GENERAL_LAW = AlternativeInput(gardening_general_law=True)


def _week(alt=None, shift=("08:00", "18:00"), amount=50, stype="hourly", **kw):
    """7–11.01.2024, Sun–Thu, 50 ₪ an hour."""
    return run(date(2024, 1, 7), date(2024, 1, 13), shift=shift, amount=amount, stype=stype,
               filing=date(2025, 1, 1), alt=alt, **kw)


def test_nine_hours_daily_and_weekly_overtime():
    """10 h a day: 1 h of daily overtime each day (5 × 25%). The 45 regular hours exceed 42 by 3,
    all in Thursday's shift, after its own hour of overtime: 1 × 25% and 2 × 50%."""
    s = _week(NINE)
    assert [sh.threshold for sh in s.shifts] == [D(9)] * 5
    assert near(_ot(s), 50 * (5 * D("0.25") + 1 * D("0.25") + 2 * D("0.5")))
    # the claim: 8 h of 25% (1.6 a day)
    assert near(_ot(_week()), 50 * 8 * D("0.25"))


def test_nine_hour_days_have_weekly_overtime_only():
    """9 h a day: no daily overtime; the 3 hours above 42 are weekly overtime (2 × 25%, 1 × 50%)."""
    s = _week(NINE, shift=("08:00", "17:00"))
    assert near(_ot(s), 50 * (2 * D("0.25") + D("0.5")))


def test_nine_hours_in_a_short_week_is_lower():
    """Four days of 9 h (36 h in the week): nothing above 9 a day or 42 a week."""
    days = [0, 1, 2, 3]
    assert _ot(_week(NINE, shift=("08:00", "17:00"), days=days)) == 0
    assert near(_ot(_week(shift=("08:00", "17:00"), days=days)), 50 * 4 * D("0.6") * D("0.25"))


@pytest.mark.parametrize("kw", [
    {"birth": 2008},                                    # under 18: 8 hours a day
    {"days": [0, 1, 2, 3, 4, 5], "shift": ("08:00", "16:30")},  # 6-day week: 8, Friday 7
    {"shift": ("21:00", "06:00")},                      # night work: 7
])
def test_other_thresholds_do_not_move(kw):
    assert [sh.threshold for sh in _week(NINE, **kw).shifts] == [sh.threshold for sh in _week(**kw).shifts]
    assert amounts(_week(NINE, **kw)) == amounts(_week(**kw))


def test_an_order_that_sets_the_day_keeps_it(monkeypatch):
    from app.pipeline import _ot_config_from_settings
    from app.utils.static_data import get_static_data
    monkeypatch.setitem(get_static_data().settings.ot_industry_overrides, "wood", {"threshold_5day": D(8)})
    assert _ot_config_from_settings("wood", None, D(9)).threshold_5day == 8
    assert _ot_config_from_settings("general", None, D(9)).threshold_5day == 9
    assert _ot_config_from_settings("general").threshold_5day == D("8.4")


def test_nine_hours_keeps_the_value_of_a_day():
    """A daily wage is still divided by 8.4, and only overtime changes."""
    def year(alt):
        return run(date(2023, 1, 1), date(2024, 12, 31), shift=("08:00", "18:00"), amount=420, stype="daily",
                   glob=True, filing=date(2025, 6, 1), term="fired", alt=alt)
    base, alt = year(None), year(NINE)
    assert {r.salary_hourly for r in alt.period_month_records} == {D(50)}
    a, b = amounts(base), amounts(alt)
    assert a.pop("overtime") != b.pop("overtime")
    assert a == b


def test_nine_hours_of_a_global_daily_wage():
    """A global daily wage pays for 8.4 hours. Sun–Wed of 9 h: the 0.6 h is unpaid and is not
    overtime, so it is claimed at 100%."""
    s = _week(NINE, shift=("08:00", "17:00"), days=[0, 1, 2, 3], amount=420, stype="daily", glob=True)
    assert near(_ot(s), 50 * 4 * D("0.6"))


def _gardener(industry, alt=None, **kw):
    return run(date(2021, 1, 1), date(2024, 12, 31), shift=("08:00", "17:00"), industry=industry, insured=False,
               filing=date(2025, 1, 1), term="fired", km=10, alt=alt, **kw)


def test_gardening_by_the_general_law_equals_the_general_case():
    alt, general, order = _gardener("gardening", GENERAL_LAW), _gardener("general"), _gardener("gardening")
    assert alt.input.industry == "general"
    assert amounts(alt) == amounts(general)
    assert alt.claim_summary.total_after_deductions < order.claim_summary.total_after_deductions
    # an amount paid for a right only the order grants changes nothing
    paid = _gardener("gardening", GENERAL_LAW, ded={"seniority_bonus": 100, "annual_grant": 50})
    assert paid.claim_summary.total_after_deductions == alt.claim_summary.total_after_deductions


@pytest.mark.parametrize("industry", ["agriculture", "construction", "general"])
def test_general_law_option_is_for_gardening_only(industry):
    s = _gardener(industry, GENERAL_LAW)
    assert s.input.industry == industry
    assert amounts(s) == amounts(_gardener(industry))


@pytest.mark.parametrize("raw, threshold, general", [
    ({"daily_threshold": "nine", "gardening_general_law": True}, "nine", True),
    ({"daily_threshold": "10", "gardening_general_law": "yes"}, "legal", False),
    ({}, "legal", False),
])
def test_reading_the_new_options(raw, threshold, general):
    from app.ssot_io.read_input import _parse_alternative
    alt = _parse_alternative(raw)
    assert (alt.daily_threshold, alt.gardening_general_law) == (threshold, general)
