"""Golden tests: realistic cases computed by hand from "הכללים המשפטיים" (the user-approved
rules document), then run through the full pipeline.

Every expected value below was derived from the rules document only, with the arithmetic
written next to it. Holiday dates come from the Hebrew calendar (9 holidays a year, rules §7).
A failing test here means the calculation no longer matches the approved rules.
"""

from datetime import date, time, timedelta
from decimal import Decimal as D

import pytest

from app.pipeline import run_full_pipeline
from app.ssot import (
    ClaimDocumentInput,
    HolidayEveWork,
    SSOTInput, PersonalDetails, EmploymentPeriod, WorkPattern, SalaryTier, TimeRange,
    DayShifts, SalaryType, NetOrGross, RestDay, District, SeniorityInput, SeniorityMethod,
    TerminationReason, TrainingFundTier, LodgingInput, LodgingPeriod, VisitGroup,
)

FULL = ("08:00", "16:24")      # 8.4 h × 5 = 42 h → job scope 1.0
SUN_THU = [0, 1, 2, 3, 4]


def _t(a: str, b: str) -> TimeRange:
    h1, m1 = map(int, a.split(":"))
    h2, m2 = map(int, b.split(":"))
    return TimeRange(start_time=time(h1, m1), end_time=time(h2, m2))


def run(start=None, end=None, days=SUN_THU, shift=FULL, amount=50, stype="hourly",
        industry="general", filing=None, term=None, eps=None, patterns=None, salaries=None,
        birth=1980, prior=0, toggles=None, ded=None, rsi=None, net=False, km=None,
        lodging=None, foreman=False, tf_tiers=None, calc=None, glob=None, holiday_work=False, alt=None,
        cleaning_supervisor=False, eve="regular", rest="saturday", insured=True):
    """Run the pipeline. patterns: (start, end, work_days, shifts, breaks[, per_day]).

    holiday_work defaults to False (the app's default too, user decision 12.12.2026). eve
    defaults to "regular": these cases were computed by hand with the holiday eve worked like
    any day of the pattern. The app's default is "as_eve_of_rest" (12.12.2026), tested below.

    insured defaults to True (pension from the first day): these cases were computed before the
    general order's 6-month waiting period was applied (17.12.2026); it is tested on its own."""
    if insured:
        rsi = {**(rsi or {}), "pension": {"insured_at_start": True, **((rsi or {}).get("pension") or {})}}
    eps = eps or [(start, end)]
    patterns = patterns or [(start, end, days, [shift], [])]
    salaries = salaries or [(start, end, amount, stype)]
    inp = SSOTInput(
        personal_details=PersonalDetails(first_name="א", last_name="ב", birth_year=birth),
        employment_periods=[EmploymentPeriod(id=f"ep{i}", start=s, end=e) for i, (s, e) in enumerate(eps)],
        work_patterns=[
            WorkPattern(
                id=f"wp{i}", start=p[0], end=p[1], work_days=p[2],
                default_shifts=[_t(*x) for x in p[3]], default_breaks=[_t(*x) for x in p[4]],
                per_day=({k: DayShifts(shifts=[_t(*x) for x in v], breaks=[]) for k, v in p[5].items()}
                         if len(p) > 5 else None),
            )
            for i, p in enumerate(patterns)
        ],
        salary_tiers=[
            SalaryTier(id=f"st{i}", start=s, end=e, amount=D(str(a)), type=SalaryType(t),
                       net_or_gross=NetOrGross.NET if net else NetOrGross.GROSS, is_global=glob)
            for i, (s, e, a, t) in enumerate(salaries)
        ],
        rest_day=RestDay(rest), district=District.TEL_AVIV, industry=industry,
        filing_date=filing, worked_on_holidays=holiday_work,
        holiday_eve_work=HolidayEveWork(eve), termination_reason=TerminationReason(term) if term else None,
        is_construction_foreman=foreman, is_cleaning_supervisor=cleaning_supervisor,
        training_fund_tiers=tf_tiers or [],
        travel_distance_km=D(str(km)) if km is not None else None, lodging_input=lodging,
        claim_document=ClaimDocumentInput(lodging_demand="employer") if lodging else ClaimDocumentInput(),
        seniority_input=SeniorityInput(method=SeniorityMethod.PRIOR_PLUS_PATTERN, prior_months=prior),
        right_toggles=toggles or {}, deductions_input={k: D(str(v)) for k, v in (ded or {}).items()},
        right_specific_inputs=rsi or {},
        alternative=alt,
    )
    result = run_full_pipeline(inp, calculation_date=calc)
    assert result.success, result.error
    return result.ssot


def amounts(ssot) -> dict[str, tuple[D, D]]:
    """right_id → (full amount, after limitation)."""
    return {r.right_id: (r.full_amount, r.after_limitation) for r in ssot.claim_summary.per_right}


def near(value, expected, tol="0.01"):
    return abs(D(str(value)) - D(str(expected))) <= D(tol)


# =============================================================================
# 1. Job scope, holidays, recreation, vacation, pension, travel — one ordinary year
# =============================================================================

class TestOrdinaryYearPartTime:
    """General, 01.01–31.12.2024, Sun–Thu 08:00–16:00 (40 h/week), 50 ₪/h, filed 01.06.2025."""

    @pytest.fixture(scope="class")
    @classmethod
    def ssot(cls):
        return run(date(2024, 1, 1), date(2024, 12, 31), shift=("08:00", "16:00"), filing=date(2025, 6, 1))

    def test_job_scope_is_weekly_hours_over_42(self, ssot):
        # §2: 40 / 42, the same every month (short months do not change it)
        for ma in ssot.month_aggregates:
            assert near(ma.job_scope, D(40) / D(42), "0.0000001")

    def test_holidays(self, ssot):
        # §7: eligible from 01.04.2024. 2024 holidays: 23.4, 29.4, 14.5, 12.6, 3.10, 17.10, 24.10
        # (4.10 is Friday = eve of rest in a 5-day week, 12.10 is Saturday) → 7 × (8 h × 50) = 2,800
        assert near(amounts(ssot)["holidays"][0], 2800)

    def test_recreation(self, ssot):
        # §8: one full year (waiting year passed) → 5 days × 418 × 40/42 = 1,990.48
        assert near(amounts(ssot)["recreation"][0], D(5) * D(418) * D(40) / D(42))

    def test_vacation(self, ssot):
        # §9: seniority 1, 5-day week → 12 days × 400 = 4,800
        assert near(amounts(ssot)["vacation"][0], 4800)

    def test_pension(self, ssot):
        # §11: 50 × 182 = 9,100 × 6.5% × 40/42 × 12 = 6,760
        assert near(amounts(ssot)["pension"][0], 6760)

    def test_travel(self, ssot):
        # §13: 262 Sun–Thu days − 7 holidays on work days = 255 × 22.60 = 5,763
        assert near(amounts(ssot)["travel"][0], 5763)

    def test_overtime_only_on_holiday_eves(self, ssot):
        # A holiday eve is an eve of rest (user 09.12.2026): threshold 7, so each 8-hour eve shift
        # has 1 h at 25%. Eves on work days: 22.4, 28.4, 13.5, 11.6, 2.10, 16.10, 23.10
        # (3.10, the eve of 4.10, is itself a holiday) → 7 × 1 × 12.5 = 87.50
        assert near(amounts(ssot)["overtime"][0], "87.50")


class TestJobScopeFixtures:
    def test_half_time_in_a_single_month(self):
        # JOB_SCOPE fixture 2: Sun–Thu 4.2 h = 21 h → exactly 0.5, even for one month
        s = run(date(2024, 3, 1), date(2024, 3, 31), shift=("08:00", "12:12"), filing=date(2025, 1, 1))
        assert s.month_aggregates[0].job_scope == D("0.5")

    def test_full_time_in_a_single_month(self):
        # 8.4 h × 5 = 42 → 1.0 (May 2025, 21 work days and a holiday)
        s = run(date(2025, 5, 1), date(2025, 5, 31), amount=5000, stype="monthly", filing=date(2026, 1, 1))
        assert s.month_aggregates[0].job_scope == D("1")


# =============================================================================
# 2. Minimum wage and salary completion (§1, §5)
# =============================================================================

class TestMinimumWage:
    def test_hourly_below_minimum(self):
        # 30 ₪/h, May–Jun 2024 (min 32.30): gap 2.30 × (21 + 20 days × 8 h = 328 h) = 754.40
        s = run(date(2024, 5, 1), date(2024, 6, 30), shift=("08:00", "16:00"), amount=30, filing=date(2025, 1, 1))
        a = amounts(s)
        assert near(a["salary_completion"][0], "754.40")
        # pension on the minimum: 32.30 × 182 × 6.5% × 40/42 × 2 = 727.83
        assert near(a["pension"][0], D("32.30") * 182 * D("0.065") * D(40) / D(42) * 2)
        # travel: 43 Sun–Thu days − 14.5 − 12.6 = 41 × 22.60 = 926.60
        assert near(a["travel"][0], "926.60")
        # vacation (Annual Leave Law §3(ג), 17.12.2026): 12 × 43/240 = 2.15 → 2 whole days × 258.40
        assert near(a["vacation"][0], D(2) * D("258.40"))
        # holidays: under 3 months → 0
        assert near(a["holidays"][0], 0)

    @pytest.mark.parametrize("label,kw,expected", [
        # net 28/h × 42 h × 52/12 = 5,096 net a month (2025, non-resident, no credit points).
        # No employee pension in the gross-up unless the payslips were fictitious (user,
        # 20.12.2026): deductions 10% tax, 0.1% NI → ×1/0.899 = 31.146/h < 34.32
        # → 3.1743 × 168 h (20 days × 8.4) = 533.28
        ("net", dict(amount=28, net=True), "533.28"),
        # daily 250 ÷ 8.4 = 29.762 → (34.32 − 29.762) × 168 = 765.76
        ("daily", dict(amount=250, stype="daily"), "765.76"),
        # monthly 5,000 vs 6,247.67 × 1.0 → hourly gap 6,247.67/182 − 5,000/182 = 6.8553; the 20 days and
        # the holiday inside the wage (Independence Day; user, 25.12.2026): × (168 + 8.4) = 1,209.28
        ("monthly", dict(amount=5000, stype="monthly"), "1209.28"),
    ])
    def test_salary_completion_may_2025(self, label, kw, expected):
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1), **kw)
        assert near(amounts(s)["salary_completion"][0], expected), label

    def test_per_shift_12h_divided_by_full_day(self):
        # User decision 20.12.2026: a daily / per-shift wage is divided by a legal full day
        # (8.4 h in a 5-day week), not by the shift's 12 hours: 300 ÷ 8.4 = 35.71 ≥ 34.32
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1),
                amount=300, stype="per_shift", shift=("07:00", "19:00"))
        assert near(s.period_month_records[0].salary_hourly, D(300) / D("8.4"), "0.0001")
        assert near(amounts(s).get("salary_completion", (0, 0))[0], 0)

    def test_per_shift_12h_global_pays_for_a_full_day_only(self):
        # Global pay (user 09.12.2026): 300 per 12-hour shift pays for 8.4 h → 35.71/h ≥ 34.32
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1),
                amount=300, stype="per_shift", shift=("07:00", "19:00"), glob=True)
        assert near(s.period_month_records[0].salary_hourly, D(300) / D("8.4"), "0.0001")
        assert near(amounts(s).get("salary_completion", (0, 0))[0], 0)


# =============================================================================
# 3. Overtime (§6) — one week, 7–13.01.2024, 50 ₪/h
# =============================================================================

A, B = date(2024, 1, 7), date(2024, 1, 13)


class TestOvertimeWeek:
    def test_five_day_daily_threshold(self):
        # 4 × 10 h: 1.6 h over 8.4 at 25% → 4 × 1.6 × 0.25 × 50 = 80
        s = run(A, B, patterns=[(A, B, SUN_THU, [("08:00", "18:00")], [], {4: [("08:00", "16:00")]})])
        assert near(s.rights_results.overtime.total_claim, 80)

    def test_six_day_weekly_cap_on_friday(self):
        # 5 × 8 h + Friday 6 h = 46 → 4 weekly OT hours on Friday: 2 × 25% + 2 × 50% = 1.5 × 50 = 75
        s = run(A, B, patterns=[(A, B, [0, 1, 2, 3, 4, 5], [("08:00", "16:00")], [], {5: [("08:00", "14:00")]})])
        assert near(s.rights_results.overtime.total_claim, 75)

    def test_six_day_daily_and_weekly(self):
        # 5 × 9 h (1 h over 8.0 → 5 × 0.25) + Friday 5 h: regular 45 → 3 weekly OT on Friday
        # (2 × 0.25 + 1 × 0.5) → (1.25 + 1.0) × 50 = 112.5
        s = run(A, B, patterns=[(A, B, [0, 1, 2, 3, 4, 5], [("08:00", "17:00")], [], {5: [("08:00", "13:00")]})])
        assert near(s.rights_results.overtime.total_claim, "112.5")

    def test_saturday_in_rest_window(self):
        # Sat 10–16: 2 regular in window (50%) + 4 weekly OT in window (2 × 75% + 2 × 100%)
        # = (1.0 + 1.5 + 2.0) × 50 = 225
        s = run(A, B, patterns=[(A, B, [0, 1, 2, 3, 4, 6], [("08:00", "16:00")], [], {6: [("10:00", "16:00")]})])
        assert near(s.rights_results.overtime.total_claim, 225)

    def test_night_shift_threshold_7(self):
        # 4 × 22:00–06:00 (8 h, night threshold 7) → 4 × 1 × 0.25 × 50 = 50
        s = run(A, B, patterns=[(A, B, [0, 1, 2, 3], [("22:00", "06:00")], [])])
        assert near(s.rights_results.overtime.total_claim, 50)

    def test_monthly_breakdown_has_hours(self):
        s = run(A, B, patterns=[(A, B, SUN_THU, [("08:00", "18:00")], [], {4: [("08:00", "16:00")]})])
        m = s.rights_results.overtime.monthly_breakdown[0]
        assert m.shifts_count == 5 and near(m.ot_hours, "6.4") and near(m.regular_hours, "41.6")


# =============================================================================
# 4. Long case: 01.01.2017–31.12.2024, Sun–Fri 07:00–14:00 (6-day, 42 h), 50 ₪/h, fired,
#    filed 10.05.2026 → general window from 08.11.2018; vacation from 02.07.2020 (01.01.2021, the
#    3 years before the year employment ended, − 183 freeze days; user decision 11.12.2026)
# =============================================================================

class TestEightYearsSixDayWeek:
    @pytest.fixture(scope="class")
    @classmethod
    def ssot(cls):
        return run(date(2017, 1, 1), date(2024, 12, 31), days=[0, 1, 2, 3, 4, 5], shift=("07:00", "14:00"),
                   filing=date(2026, 5, 10), term="fired")

    def test_limitation_windows(self, ssot):
        w = {x.type_id: x.effective_window_start for x in ssot.limitation_results.windows}
        # §4: 10.05.2019 − 183 freeze days; vacation: 01.01.2021 (employment ended 2024) − 183
        assert w["general"] == date(2018, 11, 8)
        assert w["vacation"] == date(2020, 7, 2)

    def test_vacation(self, ssot):
        # §9: daily 7 × 50 = 350. Seniority 1–5 → 14, 6 → 16 (2022), 7 → 18, 8 → 19 (6-day law table)
        # full = 5 × 4,900 + 5,600 + 6,300 + 6,650 = 43,050
        # claim = 4,900 × 183/366 (2020 from 02.07) + 4,900 (2021) + 5,600 + 6,300 + 6,650 = 25,900
        full, lim = amounts(ssot)["vacation"]
        assert near(full, 43050)
        assert near(lim, 25900)

    def test_recreation(self, ssot):
        # §8 rows 5,6,6,7,7,7,7,7; 378 until 06.2023, 418 from 07.2023 (2023 split 181/184 days)
        y2023 = D(7) * (D(181) * 378 + D(184) * 418) / D(365)
        full = D(5 * 378 + 6 * 378 * 2 + 7 * 378 * 3) + y2023 + D(7 * 418)
        # 2018 was due by 30.09.2018, before the window (08.11.2018): time-barred as a whole
        claim = D(6 * 378 + 7 * 378 * 3) + y2023 + D(7 * 418)
        f, c = amounts(ssot)["recreation"]
        assert near(f, full) and near(c, claim)

    def test_pension(self, ssot):
        # §11: 9,100 × 6.5% = 591.50 × 96 months = 56,784; claim: from Nov 2018, whole (due at its end) = 74 months
        f, c = amounts(ssot)["pension"]
        assert near(f, 56784)
        assert near(c, D("591.5") * 74)

    def test_severance_fired_no_limitation(self, ssot):
        # §10: 9,100 × 8.333% × 96 = 72,797.09, no limitation when fired
        f, c = amounts(ssot)["severance"]
        assert near(f, "72797.09") and near(c, "72797.09")

    def test_holidays_six_day_week_friday_counts(self, ssot):
        # §7: 6-day week → only Saturday excluded. 60 holidays from 01.04.2017 (7 of them on
        # Friday), 44 from 08.11.2018. × 350
        f, c = amounts(ssot)["holidays"]
        assert near(f, 60 * 350) and near(c, 44 * 350)


def test_six_day_worker_rosh_hashana_friday_2024():
    """§7: Friday 04.10.2024 (Rosh Hashana II) counts for a 6-day worker even though the
    holiday removed that Friday's shift from the week. 8 holidays × 400 (50 × a full day of
    8 h in a 6-day week, user 20.12.2026) = 3,200."""
    s = run(date(2024, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1),
            patterns=[(date(2024, 1, 1), date(2024, 12, 31), [0, 1, 2, 3, 4, 5], [("08:00", "16:00")], [],
                       {5: [("08:00", "13:00")]})])
    assert near(amounts(s)["holidays"][0], 3200)


# =============================================================================
# 5. Severance (§10) — monthly 10,000 full time, 01.01.2022–31.12.2024
# =============================================================================

SEV = dict(start=date(2022, 1, 1), end=date(2024, 12, 31), amount=10000, stype="monthly", filing=date(2029, 6, 1))


class TestSeverance:
    def test_fired_no_deposits(self):
        assert near(amounts(run(term="fired", **SEV))["severance"][0], "29998.80")   # 833.30 × 36

    def test_fired_section_14_holds(self):
        # deposits 21,600 ≥ required 10,000 × 6% × 36 → full − required = 8,398.80
        assert near(amounts(run(term="fired", ded={"severance": 21600}, **SEV))["severance"][0], "8398.80")

    def test_fired_section_14_falls_deposits_deducted(self):
        r = {x.right_id: x for x in run(term="fired", ded={"severance": 10000}, **SEV).claim_summary.per_right}
        assert near(r["severance"].after_deductions, "19998.80")

    def test_resigned_required_minus_deposits(self):
        r = {x.right_id: x for x in run(term="resigned", ded={"severance": 5000}, **SEV).claim_summary.per_right}
        assert near(r["severance"].full_amount, 21600) and near(r["severance"].after_deductions, 16600)

    def test_resigned_limitation(self):
        # filed 01.01.2030 → window from 02.07.2022: July 2022, due at its end, is whole. 600 × 30
        s = run(term="resigned", **dict(SEV, filing=date(2030, 1, 1)))
        assert near(amounts(s)["severance"][1], 18000)

    def test_wage_rose_in_the_last_year(self):
        sal = [(date(2023, 1, 1), date(2023, 12, 31), 8000, "monthly"),
               (date(2024, 1, 1), date(2024, 6, 30), 9000, "monthly"),
               (date(2024, 7, 1), date(2024, 12, 31), 12000, "monthly")]
        s = run(date(2023, 1, 1), date(2024, 12, 31), salaries=sal, filing=date(2025, 1, 1), term="fired")
        # the last wage for the whole employment (user, 25.12.2026): 12,000 × 8.333% × 24 = 23,999.04
        assert near(amounts(s)["severance"][0], "23999.04")

    def test_wage_reduced_in_the_last_year(self):
        sal = [(date(2023, 1, 1), date(2024, 6, 30), 12000, "monthly"),
               (date(2024, 7, 1), date(2024, 12, 31), 9000, "monthly")]
        s = run(date(2023, 1, 1), date(2024, 12, 31), salaries=sal, filing=date(2025, 1, 1), term="fired")
        # reg 8: the 18 months before the reduction by 12,000, the last 6 by 9,000
        assert near(amounts(s)["severance"][0], (18 * D(12000) + 6 * D(9000)) * D("0.08333"))

    def test_end_mid_month(self):
        # ends 15.12.2024: 23 months + 15/31 × 833.30 = 19,569.11
        s = run(date(2023, 1, 1), date(2024, 12, 15), amount=10000, stype="monthly", filing=date(2025, 1, 1), term="fired")
        assert near(amounts(s)["severance"][0], "19569.11")

    @pytest.mark.parametrize("industry,months,eligible", [
        ("general", 6, False), ("general", 10, True), ("general", 11, True), ("general", 12, True), ("agriculture", 5, False),
        ("agriculture", 6, True), ("construction", 1, True),
    ])
    def test_minimum_seniority(self, industry, months, eligible):
        from calendar import monthrange
        s = run(date(2024, 1, 1), date(2024, months, monthrange(2024, months)[1]), amount=10000,
                stype="monthly", filing=date(2025, 1, 1), term="fired", industry=industry, insured=False)
        sev = s.rights_results.severance
        assert sev.eligible is eligible
        # general, 7-10 months: the order's contributions only, from the 7th month (user, 20.12.2026)
        assert sev.contributions_only is (industry == "general" and 6 < months < 11)


# =============================================================================
# 6. Pension and training fund (§11, §12)
# =============================================================================

def test_construction_pension_rate_change_2018():
    # May–Jun 2018 at 6.5%, Jul–Aug at 7.1% (order Y.P. 7834 from 1.7.2018, user decision
    # 11.12.2026) → 650 × 2 + 710 × 2 = 2,720
    s = run(date(2018, 5, 1), date(2018, 8, 31), amount=10000, stype="monthly", filing=date(2019, 1, 1),
            industry="construction")
    assert near(amounts(s)["pension"][0], 2720)


class TestTrainingFund:
    def test_construction_fixture_1(self):
        # training-fund fixture 1: 30 months on 01.01.2020 → 2.5% from July 2020: 36 × 250 = 9,000
        s = run(date(2020, 1, 1), date(2023, 6, 30), amount=10000, stype="monthly", filing=date(2024, 1, 1),
                industry="construction", prior=30)
        assert near(amounts(s)["training_fund"][0], 9000)

    @pytest.mark.parametrize("prior,expected", [
        (34, 500),    # 36 months at the start of March → Mar, Apr × 250
        (35, 750),    # from February
        (70, 1500),   # Jan, Feb 2.5%; 72 months at the start of March → 5%: 250 + 250 + 500 + 500
        (71, 1750),
    ])
    def test_construction_tier_from_month_after_threshold(self, prior, expected):
        s = run(date(2024, 1, 1), date(2024, 4, 30), amount=10000, stype="monthly", filing=date(2025, 1, 1),
                industry="construction", prior=prior)
        assert near(amounts(s)["training_fund"][0], expected)

    def test_foreman(self):
        s = run(date(2024, 1, 1), date(2024, 3, 31), amount=10000, stype="monthly", filing=date(2025, 1, 1),
                industry="construction", foreman=True)
        assert near(amounts(s)["training_fund"][0], 2250)   # 7.5% × 3

    def test_general_personal_contract(self):
        tiers = [TrainingFundTier(seniority_type="employer", from_months=0, to_months=None, employer_rate=D("0.075"))]
        s = run(date(2024, 1, 1), date(2024, 3, 31), amount=10000, stype="monthly", filing=date(2025, 1, 1), tf_tiers=tiers)
        assert near(amounts(s)["training_fund"][0], 2250)


class TestCleaningHalfYear:
    """Cleaning, 01.01–30.06.2024, full time, 50 ₪/h (monthly 9,100, daily 420)."""

    @pytest.fixture(scope="class")
    @classmethod
    def a(cls):
        return amounts(run(date(2024, 1, 1), date(2024, 6, 30), filing=date(2025, 6, 1), industry="cleaning"))

    def test_recreation_no_waiting_year(self, a):
        assert near(a["recreation"][0], D(7) * D("0.5") * D("469.19"))     # 1,580.25

    def test_vacation_partial_year(self, a):
        # law floor 12 (cleaning 10) × 130/200 (§3(ג), 5-day week) = 7.8 → 7 whole days × 420
        assert near(a["vacation"][0], D(7) * 420)

    def test_pension(self, a):
        # Order 2014 §9(b) (user decision 11.12.2026): 7.5% on salary (9,100 × 6) and on
        # recreation (7 × 469.19 / 12 a month), 7.5% on the full OT/rest pay (350 in Apr–Jun)
        # and 5% on the travel allowance (126 days × 22.60)
        assert near(a["pension"][0], D(9100) * D("0.075") * 6
                    + D(7) * D("469.19") / 12 * 6 * D("0.075")
                    + D(350) * D("0.075")
                    + D(126) * D("22.60") * D("0.05"))                     # 4,382.15

    def test_pension_on_seniority_bonus(self):
        """Cleaning §9(b)(1) (user decision 11.12.2026): 7.5% also on the seniority bonus."""
        s = run(date(2022, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="cleaning")
        bonus = {}
        for mb in s.rights_results.seniority_bonus.monthly_breakdown:
            bonus[mb.month] = bonus.get(mb.month, D(0)) + mb.claim_amount
        for m in s.rights_results.pension.months:
            assert m.seniority_bonus_addition == bonus.get(m.month, D(0)) * D("0.075")
        assert any(m.seniority_bonus_addition > 0 for m in s.rights_results.pension.months)

    def test_pension_salary_part_unchanged(self):
        s = run(date(2024, 1, 1), date(2024, 6, 30), filing=date(2025, 6, 1), industry="cleaning")
        assert all(near(m.base_value, D(9100) * D("0.075")) for m in s.rights_results.pension.months)
        gen = run(date(2024, 1, 1), date(2024, 6, 30), filing=date(2025, 6, 1), industry="general")
        assert all(m.month_value == m.base_value for m in gen.rights_results.pension.months)

    def test_training_fund_includes_recreation(self, a):
        # (9,100 + 7 × 469.19 / 12) × 7.5% × 6  (order §11(ב): 423 × April CPI, 469.19 from 07.2023, user 17.12.2026)
        assert near(a["training_fund"][0], (D(9100) + D(7) * D("469.19") / 12) * D("0.075") * 6)

    def test_holidays(self, a):
        assert near(a["holidays"][0], 4 * 420)   # 23.4, 29.4, 14.5, 12.6


# =============================================================================
# 7. Recreation and vacation by industry (§8, §9)
# =============================================================================

def _rec(s):
    return [y.entitled_value for y in s.rights_results.recreation.years]


def _vac(s):
    return [y.year_value for y in s.rights_results.vacation.years]


YEAR_2024 = dict(start=date(2024, 1, 1), end=date(2024, 12, 31), filing=date(2025, 6, 1))


class TestIndustryTables:
    def test_construction_prior_seniority(self):
        s = run(industry="construction", prior=120, **YEAR_2024)
        assert near(_rec(s)[0], 4180)        # row 11 → 10 days × 418
        assert near(_vac(s)[0], 23 * 420)    # industry seniority 11 → 23 days (5-day)

    def test_construction_55_plus(self):
        s = run(industry="construction", prior=120, birth=1965, **YEAR_2024)
        assert near(_vac(s)[0], 24 * 420)    # age 55+, seniority 11+ → 24 (5-day)

    def test_construction_law_floor(self):
        s = run(industry="construction", **YEAR_2024)
        assert near(_vac(s)[0], 12 * 420)    # industry 10 < law 12
        assert near(_rec(s)[0], 6 * 418)

    def test_general_waiting_year(self):
        s = run(date(2024, 1, 1), date(2024, 11, 30), filing=date(2025, 6, 1))
        assert "recreation" not in amounts(s) or near(amounts(s)["recreation"][0], 0)

    def test_general_partial_last_year(self):
        s = run(date(2023, 1, 1), date(2025, 6, 30), filing=date(2026, 6, 1))
        y1 = D(5) * (D(181) * 378 + D(184) * 418) / D(365)
        assert [round(v, 2) for v in _rec(s)] == [round(y1, 2), D("2508.00"), D("1254.00")]


# =============================================================================
# 8. Holidays: choice day and monthly salary (§7)
# =============================================================================

def test_construction_choice_day_highest_daily():
    sal = [(date(2024, 1, 1), date(2024, 6, 30), 40, "hourly"), (date(2024, 7, 1), date(2024, 12, 31), 60, "hourly")]
    s = run(date(2024, 1, 1), date(2024, 12, 31), salaries=sal, filing=date(2025, 6, 1), industry="construction")
    # 4 holidays × 336 + 3 × 504 + choice day 504 = 3,360
    assert near(amounts(s)["holidays"][0], 3360)


def test_monthly_salary_holidays_off_by_default_and_on_by_toggle():
    kw = dict(start=date(2024, 1, 1), end=date(2024, 12, 31), amount=10000, stype="monthly", filing=date(2025, 6, 1))
    assert near(amounts(run(**kw)).get("holidays", (0, 0))[0], 0)
    # 7 × 10,000 / 182 × 8.4
    on = run(toggles={"holidays": {"include_monthly": True}}, **kw)
    assert near(amounts(on)["holidays"][0], D(7) * D(10000) / D(182) * D("8.4"))


# =============================================================================
# 9. Used vacation days (§9) — same 8-year case
# =============================================================================

@pytest.mark.parametrize("order,used,full,claim", [
    ("claim_period_only", 20, 36050, 18900),          # 7 claimable days of 2020 + 13 of 2021, × 350
    ("oldest_first", 20, 36050, 25900),               # taken from 2017–2018, claim unchanged
    ("oldest_first", 100, 8050, 8050),                # 2017–2023 consumed except 4 days of 2023
])
def test_used_vacation_days(order, used, full, claim):
    s = run(date(2017, 1, 1), date(2024, 12, 31), days=[0, 1, 2, 3, 4, 5], shift=("07:00", "14:00"),
            filing=date(2026, 5, 10),
            rsi={"vacation": {"deduct_used_days": True, "used_days_total": used, "used_days_order": order}})
    f, c = amounts(s)["vacation"]
    assert near(f, full) and near(c, claim)


# =============================================================================
# 10. Travel and lodging (§13, §14) — construction, 02.06–29.06.2024 (4 whole weeks), 60 ₪/h
# =============================================================================

JUNE = dict(start=date(2024, 6, 2), end=date(2024, 6, 29), amount=60, filing=date(2025, 1, 1), industry="construction")


class TestTravelAndLodging:
    def test_weekly_lodging(self):
        lod = LodgingInput(periods=[LodgingPeriod(id="l", start=JUNE["start"], end=JUNE["end"], pattern_type="weekly",
                                                  visit_groups=[VisitGroup(id="g", nights_per_visit=4, count=1)])])
        s = run(km=50, lodging=lod, **JUNE)
        # max(2 × 1, 5 + 1 − 4) = 2 per week × 4 × 33.90; nights 4 × 4 × 142.80 (rate from 1.10.2022)
        assert near(s.rights_results.travel.grand_total_value, "271.20")
        assert near(s.rights_results.meal_allowance.grand_total_value, "2284.80")

    @pytest.mark.parametrize("km,rate", [(50, "33.90"), (30, "22.60")])
    def test_no_lodging_distance(self, km, rate):
        s = run(km=km, **JUNE)
        assert near(s.rights_results.travel.grand_total_value, D(19) * D(rate))   # 20 days − Shavuot

    def test_monthly_lodging(self):
        lod = LodgingInput(periods=[LodgingPeriod(id="l", start=date(2024, 6, 1), end=date(2024, 7, 31),
                                                  pattern_type="monthly",
                                                  visit_groups=[VisitGroup(id="g", nights_per_visit=4, count=2)])])
        s = run(date(2024, 6, 1), date(2024, 7, 31), amount=60, filing=date(2025, 1, 1), industry="construction",
                km=10, lodging=lod)
        months = {m.month: m.travel_days for m in s.rights_results.travel.monthly_breakdown}
        # June: max(4, 20 + 2 − 8) = 14; July: max(4, 23 + 2 − 8) = 17
        assert months == {(2024, 6): 14, (2024, 7): 17}
        assert near(s.rights_results.meal_allowance.grand_total_value, D(16) * D("142.80"))

    def test_monthly_lodging_no_empty_month(self):
        # July only; the week of Sun 30.06 must not create a June travel month
        lod = LodgingInput(periods=[LodgingPeriod(id="l", start=date(2024, 7, 1), end=date(2024, 7, 31),
                                                  pattern_type="monthly",
                                                  visit_groups=[VisitGroup(id="g", nights_per_visit=4, count=2)])])
        s = run(date(2024, 7, 1), date(2024, 7, 31), amount=60, filing=date(2025, 1, 1), industry="construction",
                km=10, lodging=lod)
        assert near(s.rights_results.travel.grand_total_value, D(17) * D("22.60"))


# =============================================================================
# 10b. Travel days are whole days on actual dates (user decision 09.12.2026)
#      travel/SKILL.md §Step 5b: never split a travel day between weeks or months
# =============================================================================

def _weekly(start, end, nights=4, count=1, cycle_weeks=1):
    return LodgingInput(periods=[LodgingPeriod(id="l", start=start, end=end, pattern_type="weekly",
                                               cycle_weeks=cycle_weeks,
                                               visit_groups=[VisitGroup(id="g", nights_per_visit=nights, count=count)])])


class TestTravelWholeDays:
    def test_month_straddling_week(self):
        # Sun 29.01.2023 – Thu 02.02.2023, 1 visit × 4 nights: departure Sun 29.01 (Jan),
        # return Thu 02.02 (Feb) → 1 day in January + 1 day in February (was 1.2 / 0.8)
        a, b = date(2023, 1, 29), date(2023, 2, 2)
        s = run(a, b, amount=60, filing=date(2025, 1, 1), industry="construction", km=10, lodging=_weekly(a, b))
        t = s.rights_results.travel
        months = {m.month: m.travel_days for m in t.monthly_breakdown}
        assert months == {(2023, 1): 1, (2023, 2): 1}
        assert all(type(m.travel_days) is int for m in t.monthly_breakdown)
        assert t.grand_total_travel_days == 2 and type(t.grand_total_travel_days) is int
        assert near(t.grand_total_value, 2 * D("22.60"))

    def test_grand_total_unchanged_across_months(self):
        # Sun 07.01.2024 – Thu 28.03.2024: 12 whole weeks, no holidays, no rate change.
        # max(2, 5 + 1 − 4) = 2 per week → 24 days × 22.60 = 542.40, same as before the change.
        # Each week: Sun = departure, Thu = return; the week 28.01–01.02 gives Jan and Feb one day each.
        a, b = date(2024, 1, 7), date(2024, 3, 28)
        s = run(a, b, amount=60, filing=date(2025, 1, 1), industry="construction", km=10, lodging=_weekly(a, b))
        t = s.rights_results.travel
        assert t.grand_total_travel_days == 24
        assert near(t.grand_total_value, "542.40")
        months = {m.month: m.travel_days for m in t.monthly_breakdown}
        # Sundays + Thursdays by month: Jan 7,14,21,28 + 11,18,25 = 7; Feb 4,11,18,25 + 1,8,15,22,29 = 9;
        # Mar 3,10,17,24 + 7,14,21,28 = 8
        assert months == {(2024, 1): 7, (2024, 2): 9, (2024, 3): 8}
        assert sum(months.values()) == t.grand_total_travel_days

    def test_cycle_block_across_months(self):
        # cycle_weeks=2, 10 nights per block, Sun 21.01.2024 – Thu 01.02.2024 (10 work days):
        # max(2, 10 + 1 − 10) = 2 → departure Sun 21.01, return = last work day Thu 01.02
        a, b = date(2024, 1, 21), date(2024, 2, 1)
        s = run(a, b, amount=60, filing=date(2025, 1, 1), industry="construction", km=10,
                lodging=_weekly(a, b, nights=10, cycle_weeks=2))
        t = s.rights_results.travel
        assert {m.month: m.travel_days for m in t.monthly_breakdown} == {(2024, 1): 1, (2024, 2): 1}
        assert [w.travel_days for w in t.weekly_detail] == [1, 1]
        assert near(t.grand_total_value, 2 * D("22.60"))

    def test_rate_by_travel_date(self):
        # Rate change Mon 01.02.2016 (26.40 → 22.60), week Sun 31.01 – Thu 04.02.2016.
        # No lodging: 26.40 + 4 × 22.60 = 116.80. Weekly lodging 1 × 4: Sun 26.40 + Thu 22.60 = 49.00
        a, b = date(2016, 1, 31), date(2016, 2, 4)
        s = run(a, b, amount=60, filing=date(2017, 1, 1), industry="construction", km=10)
        assert near(s.rights_results.travel.grand_total_value, "116.80")
        s = run(a, b, amount=60, filing=date(2017, 1, 1), industry="construction", km=10, lodging=_weekly(a, b))
        t = s.rights_results.travel
        assert near(t.grand_total_value, "49.00")
        assert {m.month: (m.travel_days, m.claim_amount) for m in t.monthly_breakdown} == {
            (2016, 1): (1, D("26.40")), (2016, 2): (1, D("22.60"))}


# =============================================================================
# 11. Limitation edge: freeze partly before the base window start (§4)
# =============================================================================

def test_freeze_partly_before_window():
    # filed 01.01.2031: base 01.01.2024, the whole freeze (183 days) ends up inside → 02.07.2023
    s = run(date(2015, 1, 1), date(2023, 9, 30), filing=date(2031, 1, 1))
    w = {x.type_id: x.effective_window_start for x in s.limitation_results.windows}
    assert w["general"] == date(2023, 7, 2)
    # vacation: employment ended 30.09.2023 and the claim was filed more than 3 years later
    # (Annual Leave Law §31) → nothing claimable: the window starts after the last day
    assert w["vacation"] == date(2023, 10, 1)
    assert amounts(s)["vacation"][1] == 0


def test_vacation_filed_within_three_years_of_termination():
    # ended 30.09.2023, filed 01.03.2027: 3 years back = 01.03.2024, minus the freeze (183 days)
    # → 01.09.2023 ≤ 30.09.2023 → claimable from 01.01.2020
    s = run(date(2015, 1, 1), date(2023, 9, 30), filing=date(2027, 3, 1))
    w = {x.type_id: x.effective_window_start for x in s.limitation_results.windows}
    assert w["vacation"] == date(2020, 1, 1)
    assert amounts(s)["vacation"][1] > 0


# =============================================================================
# 12. Display: employment duration in the summary
# =============================================================================

def test_employment_duration_display():
    s = run(date(2017, 1, 1), date(2024, 12, 31), filing=date(2026, 5, 10))
    assert s.claim_summary.employment_summary.total_duration_display == "8 שנים"
    s = run(date(2023, 3, 15), date(2024, 6, 20), filing=date(2026, 5, 10))
    assert s.total_employment.total_duration.display == "שנה, 3 חודשים ו-6 ימים"


# =============================================================================
# 13. Through the API, in the shape the form sends
# =============================================================================

def _api_case(**kw):
    d = dict(
        case_metadata={"case_name": "golden"}, personal_details={"birth_year": 1980, "first_name": "א", "last_name": "ב"},
        defendant_details={}, employment_periods=[{"id": "ep1", "start": "2024-01-01", "end": "2024-12-31"}],
        salary_tiers=[{"id": "st1", "start": "2024-01-01", "end": "2024-12-31", "amount": "50", "type": "hourly",
                       "net_or_gross": "gross"}],
        rest_day="saturday", district="tel_aviv", industry="general", filing_date="2025-06-01",
        termination_reason="fired", seniority_input={"method": "prior_plus_pattern", "prior_months": 0},
        right_toggles={}, deductions_input={}, right_specific_inputs={}, worked_on_holidays=False,
        holiday_eve_work="regular",
    )
    d.update(kw)
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).post("/calculate", json=d)
    assert r.status_code == 200, r.text[:500]
    return r.json()["ssot"]


def test_api_cyclic_pattern_with_breaks():
    """Cycle of 2 weeks (Sun–Thu, then Sun–Tue), 08:00–17:00 with a 60-minute break = 8 h.
    Daily salary 8 × 50 = 400 → vacation 12 × 400 = 4,800. Holidays: 7 fall on Sun–Thu, 3 of
    them on a Wed/Thu of the short week (not a work day by the pattern, not paid: user decision
    16.12.2026) → 4 × 400 = 1,600."""
    raw_day = {"shifts": [{"start_time": "08:00:00", "end_time": "17:00:00", "break_minutes": 60}]}
    day = {"shifts": [{"start_time": "08:00:00", "end_time": "17:00:00"}],
           "breaks": [{"start_time": "12:00:00", "end_time": "13:00:00"}]}
    wk = {"id": "wp1", "start": "2024-01-01", "end": "2024-12-31", "default_shifts": [], "default_breaks": []}
    wp = {"id": "wp1", "start": "2024-01-01", "end": "2024-12-31", "pattern_type": "cyclic", "work_days": SUN_THU,
          "default_shifts": [], "default_breaks": [],
          "level_b": {"cycle_length": 2, "cycle": [
              {"work_days": SUN_THU, "per_day": {str(i): raw_day for i in range(5)}, "repeats": 1},
              {"work_days": [0, 1, 2], "per_day": {str(i): raw_day for i in range(3)}, "repeats": 1}]}}
    ps = [{"id": "wp1", "type": "cyclic", "start": "2024-01-01", "end": "2024-12-31", "level_b_data": {
        "cycle_length": 2, "cycle": [
            dict(wk, work_days=SUN_THU, per_day={str(i): day for i in range(5)}),
            dict(wk, work_days=[0, 1, 2], per_day={str(i): day for i in range(3)})]}}]
    s = _api_case(work_patterns=[wp], pattern_sources=ps)
    assert all(sh["net_hours"] == 8 for sh in s["shifts"])
    assert s["period_month_records"][0]["salary_daily"] == 400
    a = {r["right_id"]: r["full_amount"] for r in s["claim_summary"]["per_right"]}
    assert near(a["holidays"], 1600) and near(a["vacation"], 4800)
    # overtime only on holiday eves (threshold 7, user 09.12.2026): 1 h × 25% × 50 per eve shift
    eves = {"2024-04-22", "2024-04-28", "2024-05-13", "2024-06-11", "2024-10-02", "2024-10-16", "2024-10-23"}
    eve_shifts = sum(1 for sh in s["shifts"] if sh["date"] in eves)
    assert eve_shifts == 5 and near(a["overtime"], eve_shifts * 12.5)
    # first cycle week is the calendar week of 01.01.2024 (Sun 31.12.2023): Mon 01.01 is week A
    assert s["shifts"][0]["date"] == "2024-01-01"
    assert {sh["date"] for sh in s["shifts"]} >= {"2024-01-03", "2024-01-04"}   # Wed, Thu of week A


def test_api_training_fund_personal_contract():
    """A personal-contract tier (7.5% from day one) reaches the calculation: 9,100 × 7.5% × 12."""
    wp = {"id": "wp1", "start": "2024-01-01", "end": "2024-12-31", "work_days": SUN_THU,
          "default_shifts": [{"start_time": "08:00:00", "end_time": "16:24:00"}], "default_breaks": []}
    s = _api_case(work_patterns=[wp], training_fund_tiers=[
        {"seniority_type": "employer", "from_months": 0, "to_months": None, "employer_rate": "0.075"}])
    a = {r["right_id"]: r["full_amount"] for r in s["claim_summary"]["per_right"]}
    assert near(a["training_fund"], D(9100) * D("0.075") * 12)


def test_overtime_week_type_by_shifts_actually_worked():
    """User decision 09.12.2026: overtime uses only the shifts actually worked. A 6-day worker
    (Sun–Fri 8.2 h) in the Rosh Hashana week of 2024 (Thu 3.10 + Fri 4.10 are holidays) works
    4 days → 5-day week, threshold 8.4 → no overtime (by the pattern it would be 8.0), except on
    Wed 2.10, the eve of Rosh Hashana = eve of rest (user 09.12.2026): threshold 7 → 1.2 h × 12.5 = 15."""
    s = run(date(2024, 9, 29), date(2024, 10, 5), days=[0, 1, 2, 3, 4, 5], shift=("08:00", "16:12"),
            filing=date(2025, 6, 1))
    assert len(s.shifts) == 4
    assert near(s.rights_results.overtime.total_claim, 15)


def test_break_in_employment_is_unpaid_leave():
    """Worked 01–06.2023, break, worked all 2024. The break counts nowhere (user 09.12.2026):
    seniority 18 months, severance 18 months. Recreation (user 10.12.2026: the break counts for
    nothing in recreation years either; a 6-month break does not reset): year 1 = 181 employed days
    of 2023 + 184 of 2024 (to 02.07.2024), value by employed days 5 × (181×378 + 184×418) ÷ 365;
    year 2 = 03.07–31.12.2024 = 6 whole months → 6 × 0.5 × 418 = 1,254."""
    s = run(eps=[(date(2023, 1, 1), date(2023, 6, 30)), (date(2024, 1, 1), date(2024, 12, 31))],
            patterns=[(date(2023, 1, 1), date(2024, 12, 31), SUN_THU, [FULL], [])],
            salaries=[(date(2023, 1, 1), date(2024, 12, 31), 50, "hourly")], filing=date(2025, 6, 1), term="fired")
    assert s.seniority_totals.at_defendant_months == 18
    assert near(amounts(s)["severance"][0], D(9100) * D("0.08333") * 18)
    year1 = D(5) * (D(181) * D(378) + D(184) * D(418)) / D(365)
    rec = _rec(s)
    assert len(rec) == 2 and near(rec[0], year1) and near(rec[1], D("1254"))


def test_choice_day_in_year_cut_by_limitation_is_whole():
    """Construction, 2017–2024, Sun–Thu 8.4 h × 50 (daily 420), filed 10.05.2026 → window from
    08.11.2018. 53 holidays + 8 choice days in full; claimable: 39 holidays + choice days of
    2018–2024: it could be taken until the end of 2018 (user decision 25.12.2026)."""
    s = run(date(2017, 1, 1), date(2024, 12, 31), filing=date(2026, 5, 10), industry="construction")
    f, c = amounts(s)["holidays"]
    assert near(f, (53 + 8) * 420)
    assert near(c, (39 + 7) * 420)


# =============================================================================
# User comments on the rules document (09.12.2026)
# =============================================================================

class TestCleaningRecreationFrom2024:
    """Cleaning, 01.07–31.12.2024, full time, 50 ₪/h. Recreation day value from 07.2024 = 481.06
    (user, per Nevo, 09.12.2026); recreation stays in the training-fund base (cleaning order §10)."""

    @pytest.fixture(scope="class")
    @classmethod
    def a(cls):
        return amounts(run(date(2024, 7, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="cleaning"))

    def test_recreation_day_value_481_06(self, a):
        assert near(a["recreation"][0], D(7) * D("0.5") * D("481.06"))     # 1,580.25

    def test_training_fund_includes_recreation(self, a):
        # (9,100 + 7 × 481.06 / 12) × 7.5% × 6
        assert near(a["training_fund"][0], (D(9100) + D(7) * D("481.06") / 12) * D("0.075") * 6)


class TestNoFilingDateUsesCalculationDate:
    """No filing date → limitation counts back from the calculation date (user, 09.12.2026).
    General, 01.01.2017–31.12.2019, calculated on 01.06.2025: same result as filing on 01.06.2025."""

    def test_same_as_filing_on_calculation_day(self):
        kw = dict(start=date(2017, 1, 1), end=date(2019, 12, 31))
        without = run(**kw, calc=date(2025, 6, 1))
        with_filing = run(**kw, filing=date(2025, 6, 1))
        assert without.limitation_results.filing_date_is_calculation_date is True
        assert with_filing.limitation_results.filing_date_is_calculation_date is False
        assert without.limitation_results.timeline_data.filing_date == date(2025, 6, 1)
        assert amounts(without) == amounts(with_filing)
        # part of the period is time-barred, so limitation really applied
        a = amounts(without)
        assert a["pension"][1] < a["pension"][0]
        assert "תאריך החישוב" in without.claim_summary.employment_summary.filing_date_display


class TestDailyWagePaysFullDayOnly:
    """User decision 09.12.2026: a GLOBAL daily / per-shift wage (marked is_global) pays for a legal full day at most
    (8.4 h in a 5-day week, 8 h in a 6-day week). Hourly = day pay ÷ those hours, and the
    hours beyond them were never paid, so they are claimed at the full rate (125%/150%).
    May 2025, Sun–Thu: 21 days − 01.05 (Independence Day) = 20 work days."""

    def test_daily_12h(self):
        # 420 ÷ 8.4 = 50/h. Each day 3.6 h over: 2 × 125% + 1.6 × 150% = 245 → 20 × 245 = 4,900
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1),
                amount=420, stype="daily", shift=("07:00", "19:00"), glob=True)
        pmr = s.period_month_records[0]
        assert near(pmr.salary_hourly, 50, "0.0001")
        assert near(pmr.salary_daily, 420, "0.0001")       # day value = the daily wage
        assert pmr.daily_pay_covers_hours == D("8.4")
        assert near(amounts(s)["overtime"][0], 20 * 245)

    def test_hourly_12h_claims_premium_only(self):
        # Same day at 50/h hourly: the hours were paid, only 25%/50%: 2 × 12.5 + 1.6 × 25 = 65 × 20
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1),
                amount=50, shift=("07:00", "19:00"))
        assert near(amounts(s)["overtime"][0], 20 * 65)

    def test_two_shifts_of_200_a_day(self):
        # 07–12 + 13–18 = 10 h, 2 × 200 = 400 a day → 400 ÷ 8.4 = 47.619/h.
        # 1.6 h over (in the second shift), unpaid → 1.6 × 125% × 47.619 = 95.238 → × 20 = 1,904.76
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1), amount=200, stype="per_shift", glob=True,
                patterns=[(date(2025, 5, 1), date(2025, 5, 31), SUN_THU,
                           [("07:00", "12:00"), ("13:00", "18:00")], [])])
        assert near(s.period_month_records[0].salary_hourly, D(400) / D("8.4"), "0.0001")
        # the hour between the shifts is a break of one shift, not work (overtime skill, stage 1)
        assert all(sh.net_hours == 10 for sh in s.shifts)
        assert near(amounts(s)["overtime"][0], D("1.6") * D("1.25") * D(400) / D("8.4") * 20)

    def test_six_day_week_full_day_is_8(self):
        # Sun–Fri 08:00–18:00, 400 a day → 400 ÷ 8 = 50/h
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1), amount=400, stype="daily", glob=True,
                days=[0, 1, 2, 3, 4, 5], shift=("08:00", "18:00"))
        assert near(s.period_month_records[0].salary_hourly, 50, "0.0001")
        assert s.period_month_records[0].daily_pay_covers_hours == D("8.0")

    def test_short_day_paid_for_its_own_hours(self):
        # Sun–Thu 08:00–14:00 (6 h), 240 a day → 40/h, nothing unpaid
        s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1), amount=240, stype="daily", glob=True,
                shift=("08:00", "14:00"))
        assert near(s.period_month_records[0].salary_hourly, 40, "0.0001")
        assert near(amounts(s).get("overtime", (0, 0))[0], 0)


def test_daily_not_global_claims_premium_only():
    """Daily pay not marked global (user 09.12.2026: every hour was paid → premium only).
    The hourly wage = daily ÷ a legal full day (user 20.12.2026): 600 ÷ 8.4 = 71.43 in a
    5-day week, whatever the day's 12 hours. Each day 2 h at 25% + 1.6 h at 50% = 1.3 h of
    premium × 71.43 = 92.86 a day × 20 days."""
    s = run(date(2025, 5, 1), date(2025, 5, 31), filing=date(2026, 1, 1),
            amount=600, stype="daily", shift=("07:00", "19:00"))
    hourly = D(600) / D("8.4")
    assert near(s.period_month_records[0].salary_hourly, hourly, "0.0001")
    assert s.period_month_records[0].daily_pay_covers_hours is None
    assert near(amounts(s)["overtime"][0], 20 * D("1.3") * hourly)


def test_user_case_20_12_2026_hourly_day_value_full_day():
    """User's case (20.12.2026): Sun/Thu 16 h, Mon–Wed 9 h, Fri 12.5 h (6-day week), hourly 42.813.
    The hourly wage is kept; a day is worth hourly × 8 (6-day week), not × the 11.92 h average."""
    per_day = {0: [("04:30", "12:00"), ("12:30", "21:00")], 1: [("07:00", "16:00")], 2: [("07:00", "16:00")],
               3: [("07:00", "16:00")], 4: [("04:30", "12:00"), ("12:30", "21:00")],
               5: [("03:00", "09:00"), ("09:30", "16:00")]}
    s0, e0 = date(2023, 1, 1), date(2023, 12, 31)
    pat = [(s0, e0, [0, 1, 2, 3, 4, 5], [("07:00", "16:00")], [], per_day)]
    s = run(s0, e0, patterns=pat, amount="42.813", filing=date(2024, 6, 1))
    r = s.period_month_records[0]
    assert r.salary_hourly == D("42.813") and r.salary_daily == D("42.813") * 8
    # daily 510.19: ÷ 8 = 63.774, also when marked global; global claims beyond 8 h in full
    s = run(s0, e0, patterns=pat, amount="510.19", stype="daily", filing=date(2024, 6, 1))
    assert near(s.period_month_records[0].salary_hourly, D("510.19") / 8, "0.0001")
    g = run(s0, e0, patterns=pat, amount="510.19", stype="daily", glob=True, filing=date(2024, 6, 1))
    assert g.period_month_records[0].daily_pay_covers_hours == D("8.0")
    assert amounts(g)["overtime"][0] > amounts(s)["overtime"][0]


def test_monthly_not_global_claims_premium_only():
    """Monthly with global turned off (global is the monthly default since 10.12.2026):
    9,100 → 50/h, 8 OT hours at 25% = 100."""
    s = run(date(2024, 1, 7), date(2024, 1, 13), shift=("08:00", "18:00"), amount=9100, stype="monthly",
            filing=date(2025, 1, 1), glob=False)
    assert near(amounts(s)["overtime"][0], 100)


def test_monthly_salary_overtime_claimed_in_full():
    """User decision 09.12.2026: a monthly salary marked global pays for 182 regular hours only.
    7–11.01.2024, Sun–Thu 08:00–18:00 (10 h), 9,100 ₪/month → 50/h (scope 1).
    Each day 1.6 h over 8.4 → 8 h at 125% (base + premium) × 50 = 500 (premium only would be 100)."""
    s = run(date(2024, 1, 7), date(2024, 1, 13), shift=("08:00", "18:00"), amount=9100, stype="monthly",
            filing=date(2025, 1, 1), glob=True)
    assert near(s.period_month_records[0].salary_hourly, 50, "0.0001")
    assert near(amounts(s)["overtime"][0], 500)


class TestWorkOnHolidays:
    """User decision 09.12.2026, when the worker worked on holidays. A holiday shift is
    priced like the rest day from the holiday's entry to its exit (Tel Aviv: Pesach 2024 from
    22.04 18:57 to 23.04 19:56), the holiday eve is an eve of rest (threshold 7), and holiday
    pay is due on top of the pay for the work.
    Week 21–27.04.2024, Sun–Thu 08:00–18:00 (10 h), 50 ₪/h."""

    WEEK = dict(start=date(2024, 4, 21), end=date(2024, 4, 27), shift=("08:00", "18:00"), filing=date(2025, 6, 1))

    def test_worked_holiday_priced_as_rest_day(self):
        # Sun 21, Wed 24, Thu 25: 1.6 h over 8.4 × 25% × 50 = 20 each → 60
        # Mon 22 (eve, threshold 7): 3 h over: 2 × 12.5 + 1 × 25 = 50
        # Tue 23 (holiday, all inside the window): 8.4 × 50% × 50 + 1.6 × 75% × 50 = 210 + 60 = 270
        s = run(**self.WEEK, holiday_work=True)
        assert len(s.shifts) == 5
        assert near(amounts(s)["overtime"][0], 380)

    def test_holiday_not_worked(self):
        # Same week, holidays not worked: Tue 23 has no shift → 60 + 50 = 110
        s = run(**self.WEEK, holiday_work=False)
        assert len(s.shifts) == 4
        assert near(amounts(s)["overtime"][0], 110)

    def test_holiday_pay_on_top_and_travel(self):
        # 01.01–30.04.2024, 8.4 h days: eligible from 01.04 → Pesach 23.4 (Tue) + 29.4 (Mon)
        # = 2 × 420 = 840 whether or not the holidays were worked; worked → 2 more travel days
        kw = dict(start=date(2024, 1, 1), end=date(2024, 4, 30), filing=date(2025, 6, 1))
        worked, off = run(**kw, holiday_work=True), run(**kw, holiday_work=False)
        assert near(amounts(worked)["holidays"][0], 840) and near(amounts(off)["holidays"][0], 840)
        assert near(amounts(worked)["travel"][0] - amounts(off)["travel"][0], 2 * D("22.60"))

    def test_worked_holiday_always_gets_holiday_pay(self):
        # User decision 10.12.2026: the option to drop holiday pay on a worked holiday was removed.
        # An old case file that still carries pay_when_worked=False gets the same result.
        kw = dict(start=date(2024, 1, 1), end=date(2024, 4, 30), filing=date(2025, 6, 1), holiday_work=True)
        on = run(**kw)
        old = run(**kw, toggles={"holidays": {"pay_when_worked": False}})
        assert near(amounts(on)["holidays"][0], 840)
        assert amounts(old) == amounts(on)

    def test_app_default_is_not_worked(self):
        # User decision 12.12.2026 (until then: worked)
        from app.ssot import SSOTInput as I
        assert I().worked_on_holidays is False
        assert I().holiday_eve_work == HolidayEveWork.AS_EVE_OF_REST


class TestHolidayEveWork:
    """User decision 12.12.2026: work on a holiday eve. Default: the hours of Friday (the
    eve-of-rest day) of the same week; no work on Friday → no work on the eve.
    Pesach 2024 = Tue 23.04, eve = Mon 22.04. 50 ₪/h, holidays not worked."""

    WEEK = dict(start=date(2024, 4, 21), end=date(2024, 4, 27), filing=date(2025, 6, 1))
    SIX_DAYS = [0, 1, 2, 3, 4, 5]

    def _shift(self, s, d):
        return [x for x in s.shifts if x.date == d]

    def test_default_as_friday(self):
        # Sun–Thu 08:00–18:00, Fri 07:00–13:00 → the eve (Mon) is 07:00–13:00 (6 h, no OT)
        # Sun, Wed, Thu: 1.6 h over 8.4 × 25% × 50 = 20 each → 60; Fri 6 h, under 7 → 0
        s = run(**self.WEEK, days=self.SIX_DAYS, shift=("08:00", "18:00"), eve="as_eve_of_rest",
                patterns=[(self.WEEK["start"], self.WEEK["end"], self.SIX_DAYS, [("08:00", "18:00")], [],
                           {5: [("07:00", "13:00")]})])
        eve = self._shift(s, date(2024, 4, 22))
        assert len(eve) == 1 and eve[0].start.time() == time(7, 0) and eve[0].end.time() == time(13, 0)
        assert near(amounts(s)["overtime"][0], 60)

    def test_default_no_friday_no_work(self):
        # Sun–Thu only: no Friday in the pattern → no work on the eve (Mon 22.04)
        s = run(**self.WEEK, shift=("08:00", "18:00"), eve="as_eve_of_rest")
        assert self._shift(s, date(2024, 4, 22)) == []
        assert near(amounts(s)["overtime"][0], 60)

    def test_eve_of_rest_follows_the_rest_day(self):
        # Rest day Friday: the eve of rest is Thursday. Sat–Thu 08:00–18:00, Thu 07:00–13:00
        # → the holiday eve (Mon 22.04) is 07:00–13:00 (user, 12.12.2026: by the form's rest day)
        days = [0, 1, 2, 3, 4, 6]
        s = run(**self.WEEK, days=days, shift=("08:00", "18:00"), eve="as_eve_of_rest", rest="friday",
                patterns=[(self.WEEK["start"], self.WEEK["end"], days, [("08:00", "18:00")], [],
                           {4: [("07:00", "13:00")]})])
        eve = self._shift(s, date(2024, 4, 22))
        assert len(eve) == 1 and eve[0].start.time() == time(7, 0) and eve[0].end.time() == time(13, 0)

    def test_regular(self):
        # Unchanged: Mon 10 h on an eve of rest (threshold 7): 2 × 12.5 + 1 × 25 = 50 → 110
        s = run(**self.WEEK, shift=("08:00", "18:00"), eve="regular")
        assert len(self._shift(s, date(2024, 4, 22))) == 1
        assert near(amounts(s)["overtime"][0], 110)

    def test_none(self):
        s = run(**self.WEEK, days=self.SIX_DAYS, shift=("08:00", "18:00"), eve="none")
        assert self._shift(s, date(2024, 4, 22)) == []

    def test_job_scope_and_holiday_week_type_unchanged(self):
        # The eve keeps its pattern hours (job scope) and stays a pattern work day, so holiday
        # pay (week type by the pattern) is the same in every mode
        kw = dict(start=date(2024, 1, 1), end=date(2024, 4, 30), filing=date(2025, 6, 1))
        reg, dflt = run(**kw, eve="regular"), run(**kw, eve="as_eve_of_rest")
        assert [m.job_scope for m in reg.month_aggregates] == [m.job_scope for m in dflt.month_aggregates]
        assert amounts(reg)["holidays"] == amounts(dflt)["holidays"]
        assert amounts(dflt)["travel"][0] < amounts(reg)["travel"][0]  # one travel day less (Mon 22.04)


def test_api_lodging_nights_are_per_cycle_block():
    """User decision 09.12.2026: lodging nights are entered per cycle block, and home weeks are
    not counted. Construction 2023, cycle of 4 weeks: 2 work weeks (Sun–Thu) + 2 home weeks.
    10 nights per block of 2 work weeks must equal 5 nights per work week (example "בנייה — מחזור"),
    i.e. half of what per-week counting gave (260 → 130 nights)."""
    week = {"work_days": SUN_THU, "per_day": {}, "repeats": 1}
    home = {"work_days": [], "per_day": {}, "repeats": 1}
    wp = {"id": "wp1", "start": "2023-01-01", "end": "2023-12-31", "pattern_type": "cyclic",
          "work_days": SUN_THU, "default_shifts": [{"start_time": "07:00:00", "end_time": "15:00:00"}],
          "default_breaks": [], "level_b": {"cycle_length": 4, "cycle": [week, week, home, home]}}

    def nights(cycle_weeks, n):
        s = _api_case(
            employment_periods=[{"id": "ep1", "start": "2023-01-01", "end": "2023-12-31"}],
            salary_tiers=[{"id": "st1", "start": "2023-01-01", "end": "2023-12-31", "amount": "55",
                           "type": "hourly", "net_or_gross": "gross"}],
            work_patterns=[wp], industry="construction", filing_date="2025-01-01", travel_distance_km=0,
            right_toggles={"meal_allowance": {"enabled": True}, "travel": {"enabled": True}},
            claim_document={"lodging_demand": "employer"},
            lodging_input={"periods": [{"id": "lp1", "start": "2023-01-01", "end": "2023-12-31",
                                        "snap_to": None, "snap_ref_id": None, "pattern_type": "weekly",
                                        "cycle_weeks": cycle_weeks,
                                        "visit_groups": [{"id": "vg1", "nights_per_visit": n, "count": 1}]}]},
        )
        return D(str(s["rights_results"]["meal_allowance"]["grand_total_nights"])), len({sh["date"] for sh in s["shifts"]})

    per_block, work_days = nights(2, 10)
    per_week, _ = nights(1, 5)
    assert near(per_block, per_week)
    assert work_days == 128 and per_block == D("130")  # 26 work weeks: a week cut between months is whole (user 25.12.2026)


# =============================================================================
# Fixes approved by the user 10.12.2026 (1,000-case verification, findings S1, S3, T1)
# =============================================================================

def test_section_14_holds_after_a_reduction():
    # The wage fell from 12,000 to 6,000 (reg 8, user 25.12.2026: 2023 by 12,000, 2024 by 6,000):
    # full (12,000 + 6,000) × 12 × 8.333% = 17,999.28, less the required contributions, 2023 up to the
    # average wage: (11,870 + 6,000) × 12 × 6% = 12,866.40 → 5,132.88
    sal = [(date(2023, 1, 1), date(2023, 12, 31), 12000, "monthly"),
           (date(2024, 1, 1), date(2024, 12, 31), 6000, "monthly")]
    s = run(date(2023, 1, 1), date(2024, 12, 31), salaries=sal, filing=date(2025, 1, 1), term="fired",
            ded={"severance": "12866.40"})
    assert s.rights_results.severance.path.value == "section_14_holds"
    assert near(amounts(s)["severance"][1], "5132.88")


def test_cleaning_resigned_limitation_keeps_additions():
    # Whole employment inside the window: limitation must not drop the OT / recreation additions
    s = run(date(2024, 1, 1), date(2024, 6, 30), shift=("08:00", "18:00"), filing=date(2025, 6, 1),
            industry="cleaning", term="resigned")
    sev = s.rights_results.severance
    assert sev.ot_addition.total > 0 and sev.recreation_addition.total > 0
    full, after = amounts(s)["severance"]
    assert near(after, full)
    assert near(sum(m.claim_amount for m in sev.monthly_breakdown), full)


def test_construction_far_rate_only_from_feb_2016():
    # ≥40 km: January 2016 at the general 26.40, February at 33.90
    s = run(date(2016, 1, 1), date(2016, 2, 29), amount=60, filing=date(2017, 1, 1), industry="construction", km=50)
    rates = {m.month: m.claim_amount / m.travel_days for m in s.rights_results.travel.monthly_breakdown}
    assert near(rates[(2016, 1)], "26.40") and near(rates[(2016, 2)], "33.90")


def test_the_month_at_the_window_start_is_claimed_whole_also_with_a_break():
    # User decision 25.12.2026 (by the payment date, ע"ע 49974-09-12): January 2026, worked 1–10 and
    # 25–31, was due at its end, inside the window that starts mid-January → claimed whole.
    eps = [(date(2026, 1, 1), date(2026, 1, 10)), (date(2026, 1, 25), date(2026, 3, 31))]
    pats = [(s, e, SUN_THU, [FULL], []) for s, e in eps]
    sal = [(s, e, 10000, "monthly") for s, e in eps]
    s = run(eps=eps, patterns=pats, salaries=sal, filing=date(2033, 1, 15), industry="general")
    ws = next(w.effective_window_start for w in s.limitation_results.windows if w.type_id == "general")
    assert date(2026, 1, 11) <= ws <= date(2026, 1, 24)
    jan = sum(m.month_value for m in s.rights_results.pension.months if m.month == (2026, 1))
    rest = sum(m.month_value for m in s.rights_results.pension.months if m.month != (2026, 1))
    assert near(amounts(s)["pension"][1], rest + jan) and jan > 0


def test_filter_period_by_window_employed_days():
    from app.modules.limitation import filter_period_by_window
    ranges = [(date(2022, 1, 1), date(2022, 3, 31)), (date(2022, 10, 1), date(2022, 12, 31))]
    r = filter_period_by_window(date(2022, 1, 1), date(2022, 12, 31), D(1000), date(2022, 7, 1),
                                date(2029, 7, 1), ranges)
    assert near(r.fraction, D(92) / D(182))           # Oct–Dec 92 of 90 + 92 employed days
    r = filter_period_by_window(date(2022, 1, 1), date(2022, 12, 31), D(1000), date(2022, 7, 1),
                                date(2029, 7, 1))
    assert near(r.fraction, D(184) / D(365))          # without ranges: calendar share (unchanged API)


# =============================================================================
# User decisions 10.12.2026 (second batch): recreation scope and waiting year,
# vacation year part shorter than a week, holiday in a month with no work day
# =============================================================================

def test_recreation_scope_ignores_partial_first_and_last_month():
    # Full time throughout; Jan 2023 and Jan 2025 are partial months with a diluted month scope
    s = run(date(2023, 1, 15), date(2025, 1, 14), filing=date(2025, 6, 1))
    assert all(y.avg_scope == 1 for y in s.rights_results.recreation.years)


def test_recreation_waiting_year_counts_employed_days_only():
    # 6 + 3 months of work over a 15-month span: less than a year of employment → no recreation
    eps = [(date(2023, 1, 1), date(2023, 6, 30)), (date(2024, 1, 1), date(2024, 3, 31))]
    pats = [(a, b, SUN_THU, [FULL], []) for a, b in eps]
    sal = [(a, b, 50, "hourly") for a, b in eps]
    s = run(eps=eps, patterns=pats, salaries=sal, filing=date(2025, 1, 1))
    assert s.rights_results.recreation.entitled is False


def test_vacation_year_part_shorter_than_a_week():
    # Employment ends Wed 03.01.2024: 2024 has no Sunday inside it, but 3 work days were worked.
    # 12 × 3/200 (5-day week) = 0.18 day: a part of a day is dropped by law (§3(ג)(2), 17.12.2026)
    s = run(date(2023, 1, 1), date(2024, 1, 3), filing=date(2024, 6, 1))
    y2024 = next(y for y in s.rights_results.vacation.years if y.year == 2024)
    assert y2024.partial_fraction == D(3) / D(200) and y2024.entitled_days == 0
    assert "3 ימי עבודה" in y2024.partial_description


def test_holiday_in_month_without_work_day_takes_previous_month_salary():
    # September 2023 has no work day (pattern with no work days); Yom Kippur Mon 25.09.2023
    # is valued at the previous month's daily salary (50 × 8.4 = 420)
    pats = [(date(2023, 1, 1), date(2023, 8, 31), SUN_THU, [FULL], []),
            (date(2023, 9, 1), date(2023, 9, 30), [], [], []),
            (date(2023, 10, 1), date(2023, 12, 31), SUN_THU, [FULL], [])]
    s = run(date(2023, 1, 1), date(2023, 12, 31), patterns=pats, filing=date(2024, 6, 1),
            industry="agriculture")  # pays a holiday on any day (a non-work day is excluded elsewhere, 16.12.2026)
    yk = [h for y in s.rights_results.holidays.per_year for h in y.holidays
          if h.gregorian_date == date(2023, 9, 25)]
    assert yk and yk[0].entitled and near(yk[0].day_value, 420)


@pytest.mark.parametrize("end,entitled", [(date(2024, 12, 30), False), (date(2024, 12, 31), True)])
def test_recreation_waiting_year_is_twelve_whole_months(end, entitled):
    # 2024 is a leap year: 01.01–30.12 is 365 days but not a full year
    s = run(date(2024, 1, 1), end, filing=date(2025, 6, 1))
    assert s.rights_results.recreation.entitled is entitled


def test_break_longer_than_six_months_resets_employer_seniority():
    """User decisions 10.12.2026: a break longer than 6 months (01.2023–08.2023) resets seniority
    at this employer, not industry seniority. Vacation row restarts (2022 = 6th year → 14 days;
    2023 → row 1, 2024 → row 2 by calendar years, 12 days); the 3-month holiday gate applies again (Sep–Nov 2023 →
    eligible from 01.12.2023); recreation restarts at year 1 on 01.09.2023."""
    s = run(eps=[(date(2017, 1, 1), date(2022, 12, 31)), (date(2023, 9, 1), date(2024, 12, 31))],
            patterns=[(date(2017, 1, 1), date(2024, 12, 31), SUN_THU, [FULL], [])],
            salaries=[(date(2017, 1, 1), date(2024, 12, 31), 50, "hourly")], filing=date(2025, 6, 1), term="fired")
    t = s.seniority_totals
    assert t.employer_seniority_resets == [date(2023, 9, 1)]
    assert t.at_defendant_months == 88 and t.employer_seniority_months == 16
    vac = {y.year: (y.seniority_years, y.weighted_base_days) for y in s.rights_results.vacation.years}
    assert vac[2022] == (6, 14) and vac[2023] == (1, 12) and vac[2024] == (2, 12)  # calendar years (11.12.2026)
    h2023 = next(y for y in s.rights_results.holidays.per_year if y.year == 2023)
    assert all(h.before_seniority for h in h2023.holidays if h.employed_on_date and h.gregorian_date >= date(2023, 9, 1))
    rec = s.rights_results.recreation.years
    assert [(y.year_start, y.seniority_years) for y in rec[-2:]] == [(date(2023, 9, 1), 1), (date(2024, 9, 1), 2)]


def test_six_month_break_keeps_employer_seniority():
    """A break of exactly 6 months (07–12.2022) does not reset."""
    s = run(eps=[(date(2020, 1, 1), date(2022, 6, 30)), (date(2023, 1, 1), date(2023, 12, 31))],
            patterns=[(date(2020, 1, 1), date(2023, 12, 31), SUN_THU, [FULL], [])],
            salaries=[(date(2020, 1, 1), date(2023, 12, 31), 50, "hourly")], filing=date(2025, 6, 1), term="fired")
    assert s.seniority_totals.employer_seniority_resets == []
    assert s.seniority_totals.employer_seniority_months == 42


def test_vacation_year_split_at_reset():
    """Worked to 28.02.2022, back 02.10.2022 (break > 6 months): 2022 is split by work days —
    Jan–Feb at the 6th year (14 days), Oct–Dec from employer seniority 1 (12 days); 2023 is the
    second calendar year after the reset (calendar years, 11.12.2026)."""
    s = run(eps=[(date(2017, 1, 1), date(2022, 2, 28)), (date(2022, 10, 2), date(2023, 12, 31))],
            patterns=[(date(2017, 1, 1), date(2023, 12, 31), SUN_THU, [FULL], [])],
            salaries=[(date(2017, 1, 1), date(2023, 12, 31), 50, "hourly")], filing=date(2025, 6, 1), term="fired")
    vac = {y.year: y for y in s.rights_results.vacation.years}
    a = 42  # Sun–Thu work days 01.01–28.02.2022
    b = 65  # Sun–Thu work days 02.10–31.12.2022
    assert near(vac[2022].weighted_base_days, (D(a) * 14 + D(b) * 12) / D(a + b))
    assert vac[2023].seniority_years == 2


def test_employed_month_without_work_day_still_counts():
    """Gap 2 (user 10.12.2026): employment ends Sat 01.07.2023, a day with no work. July still
    counts for pension and severance, at its job scope (1 employed day of 31)."""
    s = run(date(2022, 7, 1), date(2023, 7, 1), filing=date(2024, 6, 1), term="fired")
    july = [m for m in s.rights_results.pension.months if m.month == (2023, 7)]
    assert july and near(july[0].job_scope, D(1) / D(31))
    assert near(july[0].month_value, D(9100) * D("0.065") / D(31))


def test_cleaning_recreation_addition_covers_last_days():
    """Gap 3 (user 10.12.2026): cleaning, 01.01.2024–20.01.2025. January 2025 is after the last
    whole recreation month but still carries the annual value (7 days × the 2024 day value, split
    by days: 469.19 until 30.6, 481.06 from 1.7, order §11(ב) indexation, user 17.12.2026)."""
    s = run(date(2024, 1, 1), date(2025, 1, 20), filing=date(2025, 6, 1), term="fired", industry="cleaning")
    jan = [x for x in s.rights_results.severance.recreation_addition.monthly_detail if x.month == (2025, 1)]
    assert jan and near(jan[0].annual_recreation_value,
                       D(7) * (D("469.19") * 182 + D("481.06") * 184) / 366) and jan[0].amount > 0


def test_severance_after_reset_each_period_own_last_salary_and_minimum():
    """User 10.12.2026: after a break longer than 6 months each period is computed by ITS OWN
    last salary and its own 12-month minimum, and both are claimed together.
    Period 1: 2020–2021 at 40/h (7,280); break 01.2022–08.2022; period 2: 09.2022–08.2024 at
    60/h (10,920). Full severance = 24 × 7,280 × 8.333% + 24 × 10,920 × 8.333%."""
    s = run(eps=[(date(2020, 1, 1), date(2021, 12, 31)), (date(2022, 9, 1), date(2024, 8, 31))],
            patterns=[(date(2020, 1, 1), date(2024, 8, 31), SUN_THU, [FULL], [])],
            salaries=[(date(2020, 1, 1), date(2021, 12, 31), 40, "hourly"),
                      (date(2022, 9, 1), date(2024, 8, 31), 60, "hourly")],
            filing=date(2025, 6, 1), term="fired")
    sv = s.rights_results.severance
    assert near(sv.full_severance.base_total, (24 * D(7280) + 24 * D(10920)) * D("0.08333"))


def test_severance_after_reset_short_period_not_entitled():
    """Period 1 of 8 months, break of 7 months, period 2 of 24 months: general industry needs
    12 months per period, so only period 2 is claimed."""
    s = run(eps=[(date(2021, 1, 1), date(2021, 8, 31)), (date(2022, 4, 1), date(2024, 3, 31))],
            patterns=[(date(2021, 1, 1), date(2024, 3, 31), SUN_THU, [FULL], [])],
            salaries=[(date(2021, 1, 1), date(2024, 3, 31), 50, "hourly")],
            filing=date(2025, 6, 1), term="fired")
    sv = s.rights_results.severance
    assert sv.eligible and near(sv.full_severance.base_total, 24 * D(9100) * D("0.08333"))
