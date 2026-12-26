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
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from ..ssot import (
    FreezePeriodApplied,
    LimitationResults,
    LimitationWindow as SSOTLimitationWindow,
    MonthFraction,
    RightLimitationResult,
    SalaryType,
    SeveranceLimitationType,
    SeverancePath,
    TimelineSummary,
    TimelineWorkPeriod,
    WageDelay,
)
from .holidays import get_industry_rules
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
    wage_claim_start,
)
from .limitation_scope import Scope, filter_monthly_right
from .limitation_yearly import limit_holidays, limit_recreation, limit_vacation
from .wage_delay import compute_wage_delay


@dataclass
class LimitationOutput:
    limitation_results: LimitationResults = field(default_factory=LimitationResults)
    holidays: object = None    # HolidaysResult with claimable_claim per year
    recreation: object = None  # RecreationResult with claimable_fraction/value per year
    vacation: object = None    # VacationResult with claimable_fraction and used days per year


def _months_between(first: date, last: date) -> list[tuple[int, int]]:
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _wage_delay_months(rr, te, inp) -> dict[str, list[tuple[int, int]]]:
    """Per component that may carry wage-delay compensation: the months with a claimed amount."""
    out: dict[str, list[tuple[int, int]]] = {}
    for rid in ("overtime", "salary_completion", "shift_supplement", "seniority_bonus", "family_allowance",
                "unlawful_deductions"):
        res = getattr(rr, rid, None)
        out[rid] = [tuple(m.month) for m in (getattr(res, "monthly_breakdown", None) or [])
                    if m.month and (m.claim_amount or 0) > 0]
    hol = []
    for y in (rr.holidays.per_year if rr.holidays else []):
        for h in y.holidays:
            g = h.gregorian_date
            if g and h.entitled and not h.excluded and (h.claim_amount or 0) > 0:
                hol.append((g.year, g.month))
        hol += [tuple(t.month) for t in y.temp_pay_months if t.amount > 0]  # paid by a share of the wage
    out["holidays"] = hol
    last = te.last_day
    out["unpaid_wages"] = [(last.year, last.month)] if last else []
    return out


def _extra_day_time(inp, eps, pmrs):
    """The time and the wages that count for the day of choice: all of them, or without the periods on
    a monthly wage where the order gives it to a worker paid by the day (holidays/SKILL.md)."""
    if not get_industry_rules(inp.industry).extra_day_daily_only:
        return inp.employment_periods, pmrs
    daily = [ep for ep in eps if ep.salary_type != SalaryType.MONTHLY]
    ids = {ep.id for ep in daily}
    return daily, [p for p in pmrs if p.effective_period_id in ids]


def apply_limitation(inp, te, eps, pmrs, rights_results, filing_date: date,
                     used_total: Decimal | None, used_order: str,
                     data_months: list[tuple[int, int]] | None = None) -> LimitationOutput:
    """The limitation phase. inp = SSOT.input, te = total_employment, eps = effective_periods,
    pmrs = period_month_records, rights_results = layer 5 (not changed: the years that get
    display fields are copies, returned in the output). data_months = the months of
    month_aggregates: a shift past the last day of work falls in a month after it, and that month
    too gets its fraction (ssot/SKILL.md layer 6: the exports never filter by the window)."""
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
        claim_start=wage_claim_start(general_window.effective_window_start),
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
        claim_start=vacation_window.effective_window_start,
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

    scope = Scope(effective_window_start, filing_date, employment_start, employment_end, employed_ranges)

    if rr.overtime:
        per_right_results["overtime"] = filter_monthly_right(
            scope, rr.overtime.total_claim, rr.overtime.monthly_breakdown, excluded_by_month=True)

    if rr.holidays:
        per_right_results["holidays"] = limit_holidays(
            rr.holidays, scope, *_extra_day_time(inp, eps, pmrs))

    # Severance - limitation type depends on the path
    severance = rr.severance
    if severance and severance.eligible:
        if severance.limitation_type == SeveranceLimitationType.NONE:
            # PATH A/B: no monthly limitation of statutory severance; the order's contributions for
            # an employment short of a year (after a long break) lapse month by month
            claimable_dur, excluded_dur = scope.durations()
            short = severance.short_period_contributions
            lapsed = filter_monthly_right(scope, short.grand_total, short.base_monthly_detail,
                                          "amount").excluded_amount if short else Decimal("0")
            per_right_results["severance"] = RightLimitationResult(
                limitation_type_id="none",
                full_amount=severance.total_claim,
                claimable_amount=severance.total_claim - lapsed,
                excluded_amount=lapsed,
                claimable_duration=claimable_dur,
                excluded_duration=excluded_dur,
            )
        else:
            # PATH C (resigned): General limitation
            result = filter_monthly_right(
                scope, severance.total_claim, severance.monthly_breakdown, excluded_by_month=True)
            result.partial_months = None
            per_right_results["severance"] = result

    if rr.recreation and rr.recreation.entitled:
        per_right_results["recreation"] = limit_recreation(rr.recreation, scope)

    if rr.vacation and rr.vacation.entitled:
        per_right_results["vacation"] = limit_vacation(
            rr.vacation, scope, vacation_window.effective_window_start, used_total, used_order)

    if rr.pension and rr.pension.entitled:
        per_right_results["pension"] = filter_monthly_right(
            scope, rr.pension.grand_total_value, rr.pension.months, "month_value")

    if rr.training_fund and rr.training_fund.eligible:
        per_right_results["training_fund"] = filter_monthly_right(
            scope, rr.training_fund.claim_before_deductions, rr.training_fund.monthly_breakdown)

    for right_id in ("salary_completion", "seniority_bonus", "annual_grant", "meal_money", "family_allowance",
                     "daily_meals", "travel_time", "shift_supplement", "unlawful_deductions"):
        right = getattr(rr, right_id)
        if right and right.entitled:
            per_right_results[right_id] = filter_monthly_right(scope, right.grand_total, right.monthly_breakdown)

    if rr.travel and rr.travel.grand_total_value > Decimal("0"):
        per_right_results["travel"] = filter_monthly_right(
            scope, rr.travel.claim_before_deductions, rr.travel.monthly_breakdown, units="travel_days")

    if rr.meal_allowance and rr.meal_allowance.entitled:
        per_right_results["meal_allowance"] = filter_monthly_right(
            scope, rr.meal_allowance.claim_before_deductions, rr.meal_allowance.monthly_breakdown, units="nights")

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
        months = sorted(set(_months_between(employment_start, employment_end))
                        | {(int(m[0]), int(m[1])) for m in data_months or []})
        lr.month_fractions = {
            w.type_id: [MonthFraction(month=m, fraction=f) for m, f in compute_month_fractions(
                months, w.claim_start, filing_date, employed_ranges)]
            for w in lr.windows if w.claim_start
        }
    delay = compute_wage_delay(
        filing_date,
        [LimFreezePeriod(id=f"f{i}", name=fp.name or "", start_date=fp.start_date, end_date=fp.end_date)
         for i, fp in enumerate(lr.timeline_data.freeze_periods)
         if fp.start_date and fp.end_date],
        te.last_day,
        _wage_delay_months(rr, te, inp),
        # the order's contributions alone carry no severance delay (user, 24.12.2026)
        severance_by_law=bool(severance and severance.eligible
                              and severance.path not in (None, SeverancePath.CONTRIBUTIONS)),
    )
    lr.wage_delay = WageDelay(window_start=delay.window_start,
                                                   per_right=delay.per_right)

    return LimitationOutput(limitation_results=lr, holidays=rr.holidays, recreation=rr.recreation,
                            vacation=rr.vacation)
