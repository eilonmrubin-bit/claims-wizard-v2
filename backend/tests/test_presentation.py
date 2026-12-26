"""Tests for the presentation module (SSOT layer 8), docs/skills/presentation/SKILL.md.

Step 3 of the plan: pension, severance and training fund.
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.presentation import MonthShare, compute_presentation, exact_places, month_rows
from app.modules.presentation_contributions import pension_lines, training_fund_lines
from app.ssot import (
    ClaimSummary,
    ClaimSummaryRight,
    EmploymentPeriod,
    LimitationResults,
    LimitationWindow,
    MonthFraction,
    PensionMonthData,
    PensionResult,
    RightsResults,
    SSOTInput,
    TrainingFundMonthDetail,
    TrainingFundSegment,
)
from tests.qa_cases import make_case

D = Decimal


def share_of(fractions: dict, periods=((date(2023, 1, 1), date(2023, 12, 31)),)) -> MonthShare:
    lr = LimitationResults(
        windows=[LimitationWindow(type_id="general", effective_window_start=date(2023, 1, 1))],
        month_fractions={"general": [MonthFraction(month=m, fraction=D(f)) for m, f in fractions.items()]},
    )
    inp = SSOTInput(employment_periods=[EmploymentPeriod(id=f"p{i}", start=s, end=e)
                                        for i, (s, e) in enumerate(periods)])
    return MonthShare(lr, inp, date(2026, 12, 21))


def pmonth(month, salary="6000", scope="1", rate="0.065", ef="1", low="0") -> PensionMonthData:
    return PensionMonthData(month=month, salary_monthly=D(salary), job_scope=D(scope), pension_rate=D(rate),
                            eligible_fraction=D(ef), first_months_share=D(low))


class TestMonthShare:
    def test_listed_month_is_the_limitation_fraction(self):
        assert share_of({(2023, 3): "0.25"}).claimed((2023, 3)) == D("0.25")

    def test_type_none_is_the_whole_month(self):
        assert share_of({(2023, 3): "0.25"}).claimed((2023, 3), "none") == 1

    def test_employed_part_of_a_month(self):
        sh = share_of({}, periods=((date(2023, 3, 16), date(2023, 12, 31)),))
        assert sh.employed((2023, 3)) == D(16) / D(31)


class TestMonthRows:
    def test_same_salary_and_scope_is_one_row(self):
        sh = share_of({(2023, m): "1" for m in range(1, 13)})
        rows = month_rows([((2023, m), D(6000), D(1), D(6000)) for m in (1, 2, 3)], sh)
        assert len(rows) == 1 and rows[0][2] == 3 and rows[0][3] == D(18000)

    def test_month_cut_by_limitation_counts_in_part(self):
        sh = share_of({})
        rows = month_rows([((2023, 1), D(6000), D(1), D(3000))], sh)
        assert rows[0][2] == D("0.5")

    def test_partial_employed_month_shows_the_real_scope(self):
        # the stored scope of a half month already holds the half: shown as half a month at 100%
        sh = share_of({}, periods=((date(2023, 4, 16), date(2023, 12, 31)),))
        part = sh.employed((2023, 4))
        rows = month_rows([((2023, 4), D(6000), part, D(6000) * part)], sh)
        assert rows[0][1] == 1 and rows[0][2] == part

    def test_zero_base_is_left_out(self):
        assert month_rows([((2023, 1), D(6000), D(1), D(0))], share_of({})) == []


class TestPension:
    def test_lines_by_rate_and_first_months_before_2017(self):
        sh = share_of({(2016, m): "1" for m in range(1, 13)})
        pn = PensionResult(entitled=True, first_months_end=date(2016, 7, 1), months=[
            pmonth((2016, 5), rate="0.071", low="1"), pmonth((2016, 6), rate="0.071", low="1"),
            pmonth((2016, 7), rate="0.071", low="0"), pmonth((2016, 8), rate="0.071")])
        rp = pension_lines(pn, sh, SSOTInput())
        rates = rp.group("rates").lines
        assert [(ln.start, ln.factors[1].value) for ln in rates] == [
            (date(2016, 5, 1), D("0.06")), (date(2016, 7, 1), D("0.071"))]
        assert rates[0].amount == D("720.00") and rates[1].amount == D("852.000")
        assert rp.group("base").lines[0].factors[0].value == 4

    def test_claimed_part_and_waiting_share(self):
        # a month half inside the claim period, of which the worker was entitled for 60%
        sh = share_of({(2023, 5): "0.5"})
        rp = pension_lines(PensionResult(entitled=True, months=[pmonth((2023, 5), ef="0.6")]), sh, SSOTInput())
        assert rp.group("base").lines[0].amount == D("1800.0")
        assert rp.group("rates").lines[0].amount == D("0.065") * D("1800.0")

    def test_time_barred_month_has_no_line(self):
        sh = share_of({(2023, 5): "0"})
        rp = pension_lines(PensionResult(entitled=True, months=[pmonth((2023, 5))]), sh, SSOTInput())
        assert rp.group("base").lines == [] and rp.group("rates").lines == []

    def test_cleaning_additions(self):
        sh = share_of({(2023, 1): "1"})
        m = pmonth((2023, 1), rate="0.075")
        m.travel_addition = D("15")  # 5% of 300
        rp = pension_lines(PensionResult(entitled=True, months=[m]), sh, SSOTInput())
        (line,) = rp.group("additions").lines
        assert line.key == "travel" and line.factors[0].value == D("300") and line.amount == D("15")


class TestTrainingFund:
    def test_base_and_rates_from_the_segments(self):
        sh = share_of({(2023, 1): "1", (2023, 2): "0.5"})
        md = [TrainingFundMonthDetail(month=(2023, m), salary_base=D(8000), job_scope=D(1), month_required=D(200),
                                      segments=[TrainingFundSegment(employer_rate=D("0.025"),
                                                                    segment_required=D(200))]) for m in (1, 2)]
        from app.ssot import TrainingFundData
        rp = training_fund_lines(TrainingFundData(eligible=True, monthly_detail=md), sh, SSOTInput())
        assert rp.facts["months"] == D("1.5")
        assert rp.facts["first_month"] == D(202301)
        (line,) = rp.group("rates").lines
        assert line.factors[0].value == D(12000) and line.amount == D("300.000")


def test_exact_places_makes_the_line_check_out():
    # 0.5833 years × 6,000 = 3,499.80, not 3,500.00: the years need more digits
    x = D(7) / D(12)
    assert exact_places(x, 6000.0, x * 6000) > 2
    assert round(round(float(x), exact_places(x, 6000.0, x * 6000)) * 6000, 2) == round(float(x * 6000), 2)


def test_no_right_without_a_summary_row():
    out = compute_presentation(SSOTInput(), [], [], RightsResults(pension=PensionResult(entitled=True)),
                               LimitationResults(), {}, ClaimSummary())
    assert out.rights == {}


def test_claimed_is_the_summary_amount():
    cs = ClaimSummary(per_right=[ClaimSummaryRight(right_id="pension", after_deductions=D("123.45"))])
    out = compute_presentation(SSOTInput(), [], [], RightsResults(pension=PensionResult(entitled=True)),
                               LimitationResults(), {}, cs)
    assert out.rights["pension"].claimed == D("123.45")


@pytest.mark.parametrize("i", range(0, 40, 3))
def test_lines_add_up_to_the_claim_summary(i):
    """Integration: in generated cases, the lines of each right = its amount after limitation."""
    r = TestClient(app).post("/calculate", json=make_case(i)).json()
    if not r.get("success"):
        pytest.skip("case not calculated")
    s = r["ssot"]
    per = {p["right_id"]: p for p in s["claim_summary"]["per_right"]}
    for rid, rp in s["presentation"]["rights"].items():
        g = {x["key"]: x for x in rp["groups"]}
        lines = lambda k, g=g: sum(float(ln["amount"]) for ln in (g.get(k) or {"lines": []})["lines"])
        if rid == "pension":
            got = lines("rates") + lines("additions")
        elif rid == "training_fund":
            got = lines("rates")
        elif rid == "overtime":
            got = lines("wages")
            assert got == pytest.approx(lines("average"), abs=0.011)
        elif rid == "travel":
            got = lines("runs")
            assert got == pytest.approx(lines("segments"), abs=0.011)
        elif rid in ("salary_completion", "unlawful_deductions", "meal_allowance", "seniority_bonus", "annual_grant", "meal_money",
                     "family_allowance", "shift_supplement"):
            got = sum(float(ln["amount"]) for x in rp["groups"] for ln in x["lines"])
        elif rid in ("recreation", "vacation", "holidays"):
            got = sum(float(x["total"] or 0) for x in rp["groups"] if x["key"].startswith("year:")) + lines("temp")
        else:
            got = float(rp["facts"].get("main", 0)) + lines("additions") - float(rp["facts"].get("section_14", 0))
        assert got == pytest.approx(float(per[rid]["after_limitation"]), abs=0.011), rid
        assert float(rp["claimed"]) == pytest.approx(float(per[rid]["after_deductions"]))


# ------------------------------------------------------------------ step 4: years

from app.modules.presentation_yearly import holidays_lines, recreation_lines, vacation_lines  # noqa: E402
from app.ssot import (  # noqa: E402
    HolidayEntry, HolidayYearResult, HolidaysResult, RecreationDayValueSegment, RecreationResult,
    RecreationYearData, VacationResult, VacationYearData,
)


class TestRecreation:
    def test_part_of_a_year_in_whole_months_is_k_of_12(self):
        sh = share_of({})
        y = RecreationYearData(year_number=1, year_start=date(2023, 1, 1), year_end=date(2023, 12, 31),
                               is_partial=True, partial_fraction=D(2) / D(12), base_days=5, avg_scope=D(1),
                               entitled_days=D(5) * D(2) / D(12),
                               segments=[RecreationDayValueSegment(day_value=D(418), weight=D(1),
                                                                   segment_value=D(5) * D(2) / D(12) * D(418))])
        y.entitled_value = y.segments[0].segment_value
        rp = recreation_lines(RecreationResult(entitled=True, years=[y]), sh, SSOTInput())
        (line,) = rp.group("year:1").lines
        assert line.key == "terms"
        frac = next(f for f in line.factors if f.kind == "fraction")
        assert (frac.numerator, frac.denominator) == (2, 12)

    def test_time_barred_year_has_no_group(self):
        sh = share_of({}, periods=((date(2015, 1, 1), date(2023, 12, 31)),))
        y = RecreationYearData(year_number=1, year_start=date(2015, 1, 1), year_end=date(2015, 12, 31),
                               base_days=5, avg_scope=D(1), entitled_days=D(5), entitled_value=D(2090), claimable_fraction=D(0))
        rp = recreation_lines(RecreationResult(entitled=True, years=[y]), sh, SSOTInput())
        assert rp.group("year:1") is None and rp.facts["days"] == 0


class TestVacation:
    def test_partial_year_by_work_days_drops_the_part_of_a_day(self):
        # 12 days × 100 work days ÷ 240 = 5 days (a part of a day dropped)
        y = VacationYearData(year=2023, is_partial=True, partial_fraction=D(100) / D(240), weighted_base_days=D(12),
                             entitled_days=D(5), claimable_days=D(5), claimable_fraction=D(1),
                             avg_daily_salary=D(300), claimable_value=D(1500),
                             work_days=100, full_year_threshold=D(240))
        (line,) = vacation_lines(VacationResult(years=[y]), share_of({}), SSOTInput()).group("year:2023").lines
        assert line.key == "floor"
        frac = next(f for f in line.factors if f.kind == "fraction")
        assert (frac.numerator, frac.denominator) == (100, 240)

    def test_used_days_are_a_line_of_their_own(self):
        y = VacationYearData(year=2023, weighted_base_days=D(12), entitled_days=D(12), claimable_fraction=D(1),
                             claimable_days=D(9), used_days_applied=D(3), avg_daily_salary=D(300),
                             claimable_value=D(2700))
        lines = vacation_lines(VacationResult(years=[y], deduct_used_days=True), share_of({}),
                               SSOTInput()).group("year:2023").lines
        assert [ln.key for ln in lines] == ["term", "used", "value"]
        assert lines[1].amount == 3 and lines[2].amount == D(2700)


class TestHolidays:
    def test_election_day_by_the_years_share_and_rest_day_count(self):
        sh = share_of({}, periods=((date(2023, 1, 1), date(2023, 12, 31)),))
        hs = [HolidayEntry(name="פסח", gregorian_date=date(2023, 4, 6), employed_on_date=True, entitled=True,
                           day_value=D(400), claim_amount=D(400)),
              HolidayEntry(name="שבועות", gregorian_date=date(2023, 5, 27), employed_on_date=True,
                           exclude_reason="חל ביום מנוחה")]
        y = HolidayYearResult(year=2023, holidays=hs, election_day_entitled=True, election_day_value=D(400))
        rp = holidays_lines(HolidaysResult(per_year=[y]), sh, SSOTInput())
        assert rp.facts["considered"] == 2 and rp.facts["fell"] == 1 and rp.facts["due"] == 2
        assert rp.facts["single_value"] == D(400)
        (line,) = rp.group("year:2023").lines
        assert line.factors[0].value == 2 and line.amount == D(800)


def test_printed_figures_are_the_exact_values_rounded_half_up():
    """22.12.2026 before/after comparison: a float in the export put some halves down (3.675 is
    stored as 3.67499...). The module rounds the exact value, half up, for print."""
    from app.modules.presentation import shown
    assert shown(D("933.125"), 2) == D("933.13")
    assert shown(D(14) * D(63) / D(240), 2) == D("3.68")
    sh = share_of({(2023, 1): "1"})
    m = pmonth((2023, 1), salary="1617", rate="0.075")
    rp = pension_lines(PensionResult(entitled=True, months=[m]), sh, SSOTInput())
    out = compute_presentation(SSOTInput(), [], [], RightsResults(pension=PensionResult(entitled=True, months=[m])),
                               share_of({(2023, 1): "1"}).limitation, {},
                               ClaimSummary(per_right=[ClaimSummaryRight(right_id="pension")]))
    (line,) = out.rights["pension"].group("rates").lines
    assert line.amount == D("121.275") and line.amount_shown == D("121.28")
    assert rp.group("rates").lines[0].amount == D("121.275")
