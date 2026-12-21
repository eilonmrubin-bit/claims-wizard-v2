"""Limitation phase (פאזה 3 שלב ①): one main function, apply_limitation.

limitation/SKILL.md. Takes the rights' results, the filing date and the employment, and returns
limitation_results (ssot/SKILL.md layer 6): the windows per limitation type, each right's claimable
part (boundary months split by employed days, whole travel days / lodging nights), the timeline,
each month's share in the claim period and the wage-delay window. The rights' per-year display
fields (holidays/recreation/vacation claimed part) are filled on copies that it returns; only
pipeline.py writes them into the SSOT. Moved here from run_full_pipeline (user, 21.12.2026).
"""

from __future__ import annotations

import copy
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from ..ssot import (
    Duration,
    FreezePeriodApplied,
    LimitationResults,
    LimitationWindow as SSOTLimitationWindow,
    MonthFraction,
    PartialMonth,
    RightLimitationResult,
    SeveranceLimitationType,
    TimelineSummary,
    TimelineWorkPeriod,
    WageDelay,
)
from .limitation import (
    DEFAULT_WAR_FREEZE,
    GENERAL_LIMITATION,
    VACATION_LIMITATION,
    FreezePeriod as LimFreezePeriod,
    LimitationConfig,
    compute_duration,
    compute_effective_window,
    compute_limitation_window,
    compute_month_fractions,
    employed_days_between,
    filter_monthly_results,
    filter_period_by_window,
)
from .vacation import apply_used_days
from .wage_delay import compute_wage_delay, permit_deduction_months


@dataclass
class LimitationOutput:
    limitation_results: LimitationResults = field(default_factory=LimitationResults)
    holidays: object = None    # HolidaysResult with claimable_claim per year
    recreation: object = None  # RecreationResult with claimable_fraction/value per year
    vacation: object = None    # VacationResult with claimable_fraction and used days per year


def _partial_months(details, units: dict | None = None) -> list[PartialMonth] | None:
    """Months cut by the limitation window (0 < fraction < 1), for display (SSOT per_right.partial_months)."""
    months = [
        PartialMonth(
            month=month,
            full_amount=f.full_amount,
            fraction=f.fraction,
            claimable_amount=f.claimable_amount,
            claimable_units=(units or {}).get(month),
        )
        for month, f in details
        if Decimal("0") < f.fraction < Decimal("1")
    ]
    return months or None


def _whole_units(details, units_by_month: dict) -> tuple[Decimal, dict]:
    """Travel days / lodging nights in a month cut by the limitation window: the month's
    count × the fraction inside the window, rounded DOWN to whole days, × the month's rate
    (user decision 10.12.2026: no fractional days in the claim). Updates the details in
    place; returns the new claimable total and the claimed units of each cut month."""
    import math
    total = Decimal("0")
    claimed: dict = {}
    for month, f in details:
        n = Decimal(str(units_by_month.get(month) or 0))
        if Decimal("0") < f.fraction < Decimal("1") and n > 0:
            whole = Decimal(math.floor(n * f.fraction))
            f.claimable_amount = f.full_amount / n * whole
            f.excluded_amount = f.full_amount - f.claimable_amount
            claimed[month] = whole
        total += f.claimable_amount
    return total, claimed



def _months_between(first: date, last: date) -> list[tuple[int, int]]:
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _wage_delay_months(rr, te, inp) -> dict[str, list[tuple[int, int]]]:
    """Per component that may carry wage-delay compensation: the months with a claimed amount."""
    out: dict[str, list[tuple[int, int]]] = {}
    for rid in ("overtime", "salary_completion", "seniority_bonus", "family_allowance"):
        res = getattr(rr, rid, None)
        out[rid] = [tuple(m.month) for m in (getattr(res, "monthly_breakdown", None) or [])
                    if m.month and (m.claim_amount or 0) > 0]
    hol = []
    for y in (rr.holidays.per_year if rr.holidays else []):
        for h in y.holidays:
            g = h.gregorian_date
            if g and h.entitled and not h.excluded and (h.claim_amount or 0) > 0:
                hol.append((g.year, g.month))
    out["holidays"] = hol
    last = te.last_day
    out["unpaid_wages"] = [(last.year, last.month)] if last else []
    cd = inp.claim_document
    pd = (cd.permit_deduction if cd else None) or {}
    def ym(v):
        try:
            y, m = str(v)[:7].split("-")
            return int(y), int(m)
        except (ValueError, AttributeError):
            return None
    try:
        amount = max(0.0, float(pd.get("monthly_amount") or 0))
    except (TypeError, ValueError):
        amount = 0.0
    out["unlawful_deductions"] = permit_deduction_months(
        [(ep.start, ep.end) for ep in inp.employment_periods if ep.start and ep.end],
        amount, ym(pd.get("start")), ym(pd.get("end")))
    return out


def apply_limitation(inp, te, eps, pmrs, rights_results, filing_date: date,
                     used_total: Decimal | None, used_order: str) -> LimitationOutput:
    """The limitation phase. inp = SSOT.input, te = total_employment, eps = effective_periods,
    pmrs = period_month_records, rights_results = layer 5 (not changed: the years that get
    display fields are copies, returned in the output)."""
    lr = LimitationResults()
    rr = copy.copy(rights_results)
    rr.holidays = copy.deepcopy(rights_results.holidays)
    rr.recreation = copy.deepcopy(rights_results.recreation)
    rr.vacation = copy.deepcopy(rights_results.vacation)

    # Build limitation config
    freeze_periods = [DEFAULT_WAR_FREEZE]
    limitation_config = LimitationConfig(
        filing_date=filing_date,
        freeze_periods=freeze_periods,
    )

    # Compute general limitation window
    general_window = compute_limitation_window(
        GENERAL_LIMITATION,
        limitation_config,
    )

    # Convert to SSOT LimitationWindow format with Duration
    # Compute claimable_duration: effective_window_start → filing_date
    window_claimable_duration = compute_duration(
        general_window.effective_window_start,
        filing_date,
    )

    ssot_window = SSOTLimitationWindow(
        type_id=general_window.type_id,
        type_name=general_window.type_name,
        base_window_start=general_window.base_window_start,
        effective_window_start=general_window.effective_window_start,
        freeze_periods_applied=[
            FreezePeriodApplied(
                name=fp.name,
                start_date=fp.start_date,
                end_date=fp.end_date,
                days=fp.days,
                duration=compute_duration(fp.start_date, fp.end_date),
            )
            for fp in general_window.freeze_periods_applied
        ],
        claimable_duration=window_claimable_duration,
    )

    # Vacation window: the three calendar years before the year employment ended,
    # plus that year (Annual Leave Law §§7, 31; ע"ע 547/06; user decision 11.12.2026).
    # Anchored at the end of employment, not the filing date. Freezes apply as before.
    vacation_anchor = min(filter(None, [te.last_day, filing_date]))
    vacation_window = compute_limitation_window(
        VACATION_LIMITATION,
        LimitationConfig(filing_date=vacation_anchor, freeze_periods=freeze_periods),
    )
    # Annual Leave Law §31: a vacation claim lapses 3 years after its cause (the end of
    # employment), freezes not counted. Filed later → nothing is claimable.
    try:
        three_years_back = filing_date.replace(year=filing_date.year - 3)
    except ValueError:  # 29.02
        three_years_back = date(filing_date.year - 3, 2, 28)
    vacation_cutoff, _ = compute_effective_window(filing_date, three_years_back, freeze_periods)
    if vacation_anchor < vacation_cutoff:
        vacation_window.effective_window_start = vacation_anchor + timedelta(days=1)
    vac_claimable_duration = compute_duration(
        vacation_window.effective_window_start,
        vacation_anchor,
    )
    ssot_vacation_window = SSOTLimitationWindow(
        type_id=vacation_window.type_id,
        type_name=vacation_window.type_name,
        base_window_start=vacation_window.base_window_start,
        effective_window_start=vacation_window.effective_window_start,
        freeze_periods_applied=[
            FreezePeriodApplied(
                name=fp.name,
                start_date=fp.start_date,
                end_date=fp.end_date,
                days=fp.days,
                duration=compute_duration(fp.start_date, fp.end_date),
            )
            for fp in vacation_window.freeze_periods_applied
        ],
        claimable_duration=vac_claimable_duration,
    )

    lr.windows = [ssot_window, ssot_vacation_window]

    # Get employment dates
    employment_start = te.first_day
    employment_end = te.last_day
    # A year/month split by the window is divided by employed days only
    # (user decision 10.12.2026: a break between periods counts nowhere)
    employed_ranges = [(ep.start, ep.end) for ep in inp.employment_periods]

    # Compute claimable period boundaries
    effective_window_start = general_window.effective_window_start

    # Filter each right by limitation
    per_right_results = {}

    # Helper to compute durations for a right
    def compute_right_durations(
        limitation_type_id: str,
    ) -> tuple:
        """Compute claimable and excluded durations for a right."""
        # Get the window for this limitation type
        window_start = effective_window_start

        # Claimable period: intersection of [effective_window_start, filing_date]
        # with [employment_start, employment_end]
        if employment_start and employment_end:
            claimable_start = max(window_start, employment_start)
            claimable_end = min(filing_date, employment_end)

            if claimable_start <= claimable_end:
                claimable_dur = compute_duration(claimable_start, claimable_end)
            else:
                claimable_dur = Duration()  # nothing claimable

            # Excluded period: employment before effective_window_start
            if employment_start < window_start:
                excluded_end = min(window_start - timedelta(days=1), employment_end)
                if employment_start <= excluded_end:
                    excluded_dur = compute_duration(employment_start, excluded_end)
                else:
                    excluded_dur = None
            else:
                excluded_dur = None
        else:
            claimable_dur = Duration()  # nothing claimable
            excluded_dur = None

        return claimable_dur, excluded_dur

    # Overtime
    if rr.overtime:
        ot_monthly: dict[tuple[int, int], Decimal] = {}
        for mb in rr.overtime.monthly_breakdown:
            ot_monthly[mb.month] = ot_monthly.get(mb.month, Decimal("0")) + mb.claim_amount
        total_claimable, total_excluded, month_details = filter_monthly_results(
            ot_monthly,
            general_window.effective_window_start,
            filing_date,
            employed_ranges=employed_ranges,
        )
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["overtime"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=rr.overtime.total_claim,
            claimable_amount=total_claimable,
            excluded_amount=total_excluded,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details),
        )

    # Holidays - filter by checking each holiday's gregorian_date
    if rr.holidays:
        claimable_dur, excluded_dur = compute_right_durations("general")

        # full_amount is ALWAYS grand_total_claim (before limitation)
        full_amount = rr.holidays.grand_total_claim

        # Filter holidays by date - each holiday is either in or out of the window
        claimable_amount = Decimal("0")

        for year_result in rr.holidays.per_year:
            year_claimable_before = claimable_amount
            # Check individual holidays
            for holiday in year_result.holidays:
                if holiday.claim_amount and holiday.gregorian_date:
                    # Holiday is claimable if its date is within the limitation window
                    if effective_window_start <= holiday.gregorian_date <= filing_date:
                        claimable_amount += holiday.claim_amount

            # "Election day" (יום בחירה) has no specific date.
            # Claimable if any part of the year overlaps with the limitation window.
            if year_result.election_day_entitled and year_result.election_day_value:
                # Check if any part of this year is within the limitation window
                year_start = date(year_result.year, 1, 1)
                year_end = date(year_result.year, 12, 31)
                if year_start <= filing_date and year_end >= effective_window_start:
                    # A year cut by limitation: the choice day is claimed in proportion to
                    # the employed days of that year inside the window (user decision
                    # 09.12.2026), at its full value (highest daily salary of the year).
                    employed_in_year = 0
                    employed_in_window = 0
                    for ep in inp.employment_periods:
                        a_ = max(year_start, ep.start)
                        b_ = min(year_end, ep.end)
                        if b_ < a_:
                            continue
                        employed_in_year += (b_ - a_).days + 1
                        w_a = max(a_, effective_window_start)
                        w_b = min(b_, filing_date)
                        if w_b >= w_a:
                            employed_in_window += (w_b - w_a).days + 1
                    # Value: the highest daily salary among the months of the year that
                    # are inside the window (limitation/SKILL.md edge case 10).
                    day_value = year_result.election_day_value
                    if employed_in_window < employed_in_year:
                        in_window = [
                            pmr.salary_daily for pmr in pmrs
                            if pmr.month[0] == year_result.year
                            and date(pmr.month[0], pmr.month[1], monthrange(*pmr.month)[1]) >= effective_window_start
                        ]
                        if in_window:
                            day_value = max(in_window)
                    if employed_in_year > 0:
                        claimable_amount += (day_value
                                             * Decimal(employed_in_window) / Decimal(employed_in_year))
            # Temporary worker's monthly pay instead of holidays (agriculture /
            # gardening): monthly, boundary month split like pension
            if year_result.temp_pay_months:
                temp_claimable, _, _ = filter_monthly_results(
                    {t.month: t.amount for t in year_result.temp_pay_months},
                    effective_window_start, filing_date,
                    employed_ranges=employed_ranges,
                )
                claimable_amount += temp_claimable
            # Display only: the year's claimed part (the same sum, per year)
            year_result.claimable_claim = claimable_amount - year_claimable_before

        excluded_amount = full_amount - claimable_amount

        per_right_results["holidays"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
        )

    # Severance - limitation type depends on the path
    if rr.severance and rr.severance.eligible:
        severance = rr.severance
        full_amount = severance.total_claim

        if severance.limitation_type == SeveranceLimitationType.NONE:
            # PATH A/B: No limitation - everything is claimable
            claimable_amount = full_amount
            excluded_amount = Decimal("0")
            limitation_type_id = "none"
        else:
            # PATH C (resigned): General limitation
            # A month split into several PMRs has several entries: sum them
            sev_monthly: dict[tuple[int, int], Decimal] = {}
            for mb in severance.monthly_breakdown:
                sev_monthly[mb.month] = sev_monthly.get(mb.month, Decimal("0")) + mb.claim_amount
            claimable_amount, excluded_amount, _ = filter_monthly_results(
                sev_monthly,
                general_window.effective_window_start,
                filing_date,
                employed_ranges=employed_ranges,
            )
            limitation_type_id = "general"

        claimable_dur, excluded_dur = compute_right_durations(limitation_type_id)
        per_right_results["severance"] = RightLimitationResult(
            limitation_type_id=limitation_type_id,
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
        )

    # Recreation - uses general limitation
    if rr.recreation and rr.recreation.entitled:
        recreation = rr.recreation
        full_amount = recreation.grand_total_value

        # Recreation uses general limitation, per employment year
        # A year split by the window boundary is included proportionally
        # (limitation/SKILL.md §Filtering Results)
        claimable_amount = Decimal("0")
        for year_data in recreation.years:
            if not year_data.year_end:
                continue
            year_start = year_data.year_start or year_data.year_end
            filtered = filter_period_by_window(
                year_start, year_data.year_end, year_data.entitled_value,
                effective_window_start, filing_date, employed_ranges,
            )
            claimable_amount += filtered.claimable_amount
            # Display only: the year's claimed part
            year_data.claimable_fraction = filtered.fraction
            year_data.claimable_value = filtered.claimable_amount
        # Agriculture/gardening temporary months: monthly, like holidays' temp pay
        if recreation.temp_pay_months:
            temp_claimable, _, _ = filter_monthly_results(
                {t.month: t.amount for t in recreation.temp_pay_months},
                effective_window_start, filing_date,
                employed_ranges=employed_ranges,
            )
            claimable_amount += temp_claimable

        excluded_amount = full_amount - claimable_amount

        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["recreation"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
        )

    # Vacation limitation: the window computed above (3 years + the year employment ended)
    if rr.vacation and rr.vacation.entitled:
        vac = rr.vacation
        effective_vac_window_start = vacation_window.effective_window_start

        for year_data in vac.years:
            if not year_data.year_end or not year_data.year_start:
                year_data.claimable_fraction = None
                continue
            year_start_d = year_data.year_start if isinstance(year_data.year_start, date) else date.fromisoformat(str(year_data.year_start))
            year_end_d = year_data.year_end if isinstance(year_data.year_end, date) else date.fromisoformat(str(year_data.year_end))

            # Year is completely outside the window (excluded)
            if year_end_d < effective_vac_window_start:
                year_data.claimable_fraction = Decimal("0")
            # Year is completely inside the window
            elif year_start_d >= effective_vac_window_start:
                year_data.claimable_fraction = Decimal("1")
            # Year is split by the limitation boundary - proportional fraction
            else:
                total_days = employed_days_between(year_start_d, year_end_d, employed_ranges)
                claimable_days = employed_days_between(effective_vac_window_start, year_end_d, employed_ranges)
                if total_days == 0:
                    total_days = (year_end_d - year_start_d).days + 1
                    claimable_days = (year_end_d - effective_vac_window_start).days + 1
                year_data.claimable_fraction = Decimal(claimable_days) / Decimal(total_days)

        # Optional used-days deduction (vacation/SKILL.md §Used Days) — also fills
        # per-year net/claimable values and claimable_total_days
        apply_used_days(vac, used_total, used_order)

        # Amount claimed before limitation = net of used days (gross when off)
        full_amount = vac.grand_total_net_value
        claimable_amount = sum((y.claimable_value for y in vac.years), Decimal("0"))
        excluded_amount = full_amount - claimable_amount

        # vacation claimable duration: effective_vac_window_start → min(filing_date, employment_end)
        if employment_start and employment_end:
            vac_claimable_start = max(effective_vac_window_start, employment_start)
            vac_claimable_end = min(filing_date, employment_end)
            if vac_claimable_start <= vac_claimable_end:
                claimable_dur = compute_duration(vac_claimable_start, vac_claimable_end)
            else:
                # Employment ended before the vacation window: nothing claimable
                claimable_dur = Duration()  # nothing claimable

            if employment_start < effective_vac_window_start:
                excl_end = min(effective_vac_window_start - timedelta(days=1), employment_end)
                excluded_dur = compute_duration(employment_start, excl_end) if employment_start <= excl_end else None
            else:
                excluded_dur = None
        else:
            claimable_dur = Duration()  # nothing claimable
            excluded_dur = None

        per_right_results["vacation"] = RightLimitationResult(
            limitation_type_id="vacation",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
        )

    # Pension — general limitation, filter monthly
    if rr.pension and rr.pension.entitled:
        pension = rr.pension
        full_amount = pension.grand_total_value

        # Boundary month is split proportionally (limitation/SKILL.md §Filtering Results)
        monthly_amounts: dict[tuple[int, int], Decimal] = {}
        for m in pension.months:
            monthly_amounts[m.month] = monthly_amounts.get(m.month, Decimal("0")) + m.month_value
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )

        excluded_amount = full_amount - claimable_amount
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["pension"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details),
        )

    # Training Fund — general limitation, filter monthly
    if rr.training_fund and rr.training_fund.eligible:
        tf = rr.training_fund
        full_amount = tf.claim_before_deductions

        # Boundary month is split proportionally (limitation/SKILL.md §Filtering Results)
        monthly_amounts: dict[tuple[int, int], Decimal] = {}
        for mb in tf.monthly_breakdown:
            monthly_amounts[mb.month] = monthly_amounts.get(mb.month, Decimal("0")) + mb.claim_amount
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )

        excluded_amount = full_amount - claimable_amount
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["training_fund"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details),
        )

    # Salary completion — general limitation, filter monthly
    if rr.salary_completion and rr.salary_completion.entitled:
        sc = rr.salary_completion
        full_amount = sc.grand_total
        monthly_amounts: dict[tuple[int, int], Decimal] = {}
        for mb in sc.monthly_breakdown:
            monthly_amounts[mb.month] = monthly_amounts.get(mb.month, Decimal("0")) + mb.claim_amount
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["salary_completion"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=full_amount - claimable_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details),
        )

    # Seniority bonus — general limitation, filter monthly
    if rr.seniority_bonus and rr.seniority_bonus.entitled:
        sb = rr.seniority_bonus
        monthly_amounts = {}
        for mb in sb.monthly_breakdown:
            monthly_amounts[mb.month] = monthly_amounts.get(mb.month, Decimal("0")) + mb.claim_amount
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["seniority_bonus"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=sb.grand_total,
            claimable_amount=claimable_amount,
            excluded_amount=sb.grand_total - claimable_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details),
        )

    # Industry allowances — general limitation, filter monthly
    for right_id in ("annual_grant", "meal_money", "family_allowance"):
        ar = getattr(rr, right_id)
        if not ar or not ar.entitled:
            continue
        monthly_amounts = {}
        for mb in ar.monthly_breakdown:
            monthly_amounts[mb.month] = monthly_amounts.get(mb.month, Decimal("0")) + mb.claim_amount
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results[right_id] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=ar.grand_total,
            claimable_amount=claimable_amount,
            excluded_amount=ar.grand_total - claimable_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details),
        )

    # Travel — general limitation, filter monthly
    if rr.travel and rr.travel.grand_total_value > Decimal("0"):
        travel = rr.travel
        full_amount = travel.claim_before_deductions

        # Boundary month is split proportionally (limitation/SKILL.md §Filtering Results)
        monthly_amounts: dict[tuple[int, int], Decimal] = {}
        travel_days: dict[tuple[int, int], Decimal] = {}
        for mb in travel.monthly_breakdown:
            monthly_amounts[mb.month] = monthly_amounts.get(mb.month, Decimal("0")) + mb.claim_amount
            travel_days[mb.month] = travel_days.get(mb.month, Decimal("0")) + Decimal(mb.travel_days)
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )
        claimable_amount, travel_units = _whole_units(month_details, travel_days)

        excluded_amount = full_amount - claimable_amount
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["travel"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details, travel_units),
        )

    # Meal Allowance (אש"ל) — general limitation, filter monthly
    if rr.meal_allowance and rr.meal_allowance.entitled:
        meal = rr.meal_allowance
        full_amount = meal.claim_before_deductions

        # Boundary month is split proportionally (limitation/SKILL.md §Filtering Results)
        monthly_amounts: dict[tuple[int, int], Decimal] = {}
        meal_nights: dict[tuple[int, int], Decimal] = {}
        for mb in meal.monthly_breakdown:
            monthly_amounts[mb.month] = monthly_amounts.get(mb.month, Decimal("0")) + mb.claim_amount
            meal_nights[mb.month] = meal_nights.get(mb.month, Decimal("0")) + mb.nights
        claimable_amount, _, month_details = filter_monthly_results(
            monthly_amounts, effective_window_start, filing_date,
            employed_ranges=employed_ranges,
        )
        claimable_amount, meal_units = _whole_units(month_details, meal_nights)

        excluded_amount = full_amount - claimable_amount
        claimable_dur, excluded_dur = compute_right_durations("general")
        per_right_results["meal_allowance"] = RightLimitationResult(
            limitation_type_id="general",
            full_amount=full_amount,
            claimable_amount=claimable_amount,
            excluded_amount=excluded_amount,
            claimable_duration=claimable_dur,
            excluded_duration=excluded_dur,
            partial_months=_partial_months(month_details, meal_units),
        )

    lr.per_right = per_right_results

    # Fill timeline_data
    lr.timeline_data.employment_start = employment_start
    lr.timeline_data.employment_end = employment_end
    lr.timeline_data.filing_date = filing_date

    # Limitation windows for timeline, one per limitation type (limitation/SKILL.md §Display Data Structure)
    lr.timeline_data.limitation_windows = [ssot_window, ssot_vacation_window]

    # Freeze periods for timeline
    lr.timeline_data.freeze_periods = [
        FreezePeriodApplied(
            name=fp.name,
            start_date=fp.start_date,
            end_date=fp.end_date,
            days=fp.days,
            duration=compute_duration(fp.start_date, fp.end_date),
        )
        for fp in general_window.freeze_periods_applied
    ]

    # Work periods for timeline (from effective_periods)
    work_periods = []
    for ep in eps:
        work_periods.append(TimelineWorkPeriod(
            start_date=ep.start,
            end_date=ep.end,
            duration=compute_duration(ep.start, ep.end),
        ))
    lr.timeline_data.work_periods = work_periods

    # Summary
    total_employment_days = te.worked_duration.days if te.worked_duration else 0

    def _worked_days_in_window(window_start: date) -> int:
        """Employment days between window_start and filing_date, skipping gaps."""
        days = 0
        for wp in work_periods:
            overlap_start = max(window_start, wp.start_date)
            overlap_end = min(filing_date, wp.end_date)
            if overlap_start <= overlap_end:
                days += (overlap_end - overlap_start).days + 1
        return days

    # Claimable days for general limitation
    if employment_start and employment_end and effective_window_start and filing_date:
        claimable_days_general = _worked_days_in_window(effective_window_start)
        excluded_days_general = max(0, total_employment_days - claimable_days_general)
    else:
        claimable_days_general = 0
        excluded_days_general = 0

    # Total freeze days that affected the window
    total_freeze_days = sum(fp.days for fp in general_window.freeze_periods_applied)

    # Claimable days for vacation limitation
    vac_eff_start = vacation_window.effective_window_start
    if employment_start and employment_end:
        claimable_days_vacation = _worked_days_in_window(vac_eff_start)
        excluded_days_vacation = max(0, total_employment_days - claimable_days_vacation)
    else:
        claimable_days_vacation = 0
        excluded_days_vacation = 0

    lr.timeline_data.summary = TimelineSummary(
        total_employment_days=total_employment_days,
        claimable_days_general=claimable_days_general,
        excluded_days_general=excluded_days_general,
        claimable_days_vacation=claimable_days_vacation,
        excluded_days_vacation=excluded_days_vacation,
        total_freeze_days=total_freeze_days,
    )

    # Each month's share in the claim period, per limitation type, and the wage-delay
    # window (ssot/SKILL.md layer 6, user 21.12.2026: exports only read them)
    if employment_start and employment_end:
        months = _months_between(employment_start, employment_end)
        lr.month_fractions = {
            w.type_id: [MonthFraction(month=m, fraction=f) for m, f in compute_month_fractions(
                months, w.effective_window_start, filing_date, employed_ranges)]
            for w in lr.windows if w.effective_window_start
        }
    delay = compute_wage_delay(
        filing_date,
        [LimFreezePeriod(id=f"f{i}", name=fp.name or "", start_date=fp.start_date, end_date=fp.end_date)
         for i, fp in enumerate(lr.timeline_data.freeze_periods)
         if fp.start_date and fp.end_date],
        te.last_day,
        _wage_delay_months(rr, te, inp),
    )
    lr.wage_delay = WageDelay(window_start=delay.window_start,
                                                   per_right=delay.per_right)

    return LimitationOutput(limitation_results=lr, holidays=rr.holidays, recreation=rr.recreation,
                            vacation=rr.vacation)
