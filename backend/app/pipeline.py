"""Pipeline orchestrator for Claims Wizard.

This module orchestrates all calculation phases. Only this module
reads from and writes to the SSOT. All other modules are pure functions.

See docs/skills/claims-wizard-spec/PIPELINE.md for execution order.
"""

import logging
from dataclasses import replace as dataclass_replace
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from .ssot import (
    Duration,
    HolidayTempPayMonth,
    SSOT,
    SSOTInput,
    OvertimeResult,
    OvertimeMonthlyBreakdown,
    RightLimitationResult,
    PartialMonth,
    LimitationWindow as SSOTLimitationWindow,
    MonthFraction,
    WageDelay,
    FreezePeriodApplied,
    TimelineWorkPeriod,
    TimelineSummary,
    WeekType,
    SalaryType,
    SeveranceLimitationType,
    SeniorityMonthly,
    NetOrGross,
)
from .errors import PipelineError, PipelineResult, ValidationError

from .modules.pattern_translator import translate as translate_patterns
from .modules.weaver.orchestrator import run_weaver
from .modules.overtime.config import OTConfig
from .modules.overtime.orchestrator import run_overtime_stages_1_to_7
from .modules.overtime.holiday_times import get_holiday_windows
from .modules.overtime.day_names import name_rest_days
from .modules.overtime.stage8_pricing import (
    run_pricing,
    calculate_monthly_totals,
    calculate_grand_total,
)
from .modules.aggregator import run_aggregator
from .modules.salary_conversion import process_period_month_record
from .modules.net_to_gross import status_credit_points
from .modules.job_scope import run_job_scope, compute_pattern_scopes
from .utils.employment_breaks import reset_dates
from .modules.seniority import (
    apply_employer_seniority_resets,
    compute_seniority_method_a,
    compute_seniority_method_b,
    SeniorityMethod,
)
from .modules.holidays import calculate_all_years, get_industry_rules, add_temp_worker_pay
from .utils.pmr_weights import compute_pmr_weights
from .modules.limitation import (
    compute_limitation_window,
    compute_effective_window,
    filter_monthly_results,
    filter_period_by_window,
    employed_days_between,
    compute_duration,
    LimitationConfig,
    GENERAL_LIMITATION,
    VACATION_LIMITATION,
    DEFAULT_WAR_FREEZE,
    FreezePeriod as LimFreezePeriod,
    compute_month_fractions,
)
from .modules.wage_delay import compute_wage_delay, permit_deduction_months
from .modules.deductions import apply_all_deductions
from .modules.summary import compute_summary
from .modules.monthly_hours import compute_monthly_hours_average
from .modules.overtime.alternatives import apply_alternative_pricing
from .modules.severance import compute_severance
from .modules.recreation import compute_recreation
from .modules.vacation import compute_vacation, apply_used_days
from .modules.pension import compute_pension
from .utils.pension_eligibility import PensionEligibility, compute_pension_eligibility
from .modules.training_fund import compute_training_fund
from .modules.travel import compute_travel
from .modules.salary_completion import compute_salary_completion
from .modules.seniority_bonus import compute_seniority_bonus
from .modules.industry_allowances import compute_industry_allowance
from .modules.meal_allowance import compute_meal_allowance
from .utils.static_data import get_static_data

logger = logging.getLogger(__name__)

# Shown for a bug (not bad input); PIPELINE.md "תגובת ה-UI". The traceback goes to the log.
INTERNAL_ERROR_MESSAGE = "שגיאה בחישוב. פרטי השגיאה נרשמו ביומן התוכנה; יש לפנות לתמיכה."


def _credit_points_for(ssot: SSOT, year: int) -> Decimal:
    """Credit points for the gross-up of a tax year: by worker status when set (hidden feature,
    user 13.12.2026), else the points entered."""
    pd = ssot.input.personal_details
    if pd.worker_status:
        gender = getattr(ssot.input.claim_document, "plaintiff_gender", "male") if ssot.input.claim_document else "male"
        return status_credit_points(pd.worker_status, year, gender)
    return pd.tax_credit_points

def _monthly_wages(ssot: SSOT) -> dict[tuple[int, int], Decimal]:
    """Each month's regular wage: full-time monthly salary (weighted by the month's PMRs) ×
    job scope. The base of a temporary worker's share in agriculture/gardening."""
    weights = compute_pmr_weights(ssot.period_month_records, ssot.month_aggregates)
    ma_by_month = {ma.month: ma for ma in ssot.month_aggregates}
    wage: dict[tuple[int, int], Decimal] = {}
    for pmr in ssot.period_month_records:
        wage[pmr.month] = wage.get(pmr.month, Decimal("0")) + (
            (pmr.salary_monthly or Decimal("0")) * weights[(pmr.effective_period_id, pmr.month)])
    return {m: w * (ma_by_month[m].job_scope if m in ma_by_month else Decimal("1"))
            for m, w in wage.items()}


NEAR_YEAR_MONTHS = Decimal("11")


def _near_year_dismissal(ssot: SSOT) -> bool:
    """Fired after 11 months or more but less than a year in the last continuous employment:
    the §3 presumption (dismissed to avoid the rights of a full year; user, 17.12.2026)."""
    from .ssot import TerminationReason
    if ssot.input.termination_reason != TerminationReason.FIRED or not ssot.input.employment_periods:
        return False
    months = ssot.total_employment.worked_duration.months_decimal if ssot.total_employment else Decimal("0")
    return NEAR_YEAR_MONTHS <= Decimal(str(months)) < Decimal("12")


def _near_year_toggle(ssot: SSOT, right: str) -> bool:
    """Per-case toggle right_specific_inputs.near_year_dismissal.<right> (recreation: default on)."""
    cfg = (ssot.input.right_specific_inputs or {}).get("near_year_dismissal") or {}
    return cfg.get(right, True) is not False


def _pension_eligibility(ssot: SSOT) -> PensionEligibility:
    """pension/SKILL.md §Waiting Period, §Age: from the employment periods, the
    "insured at start" input, the birth year and the plaintiff's gender."""
    inp = ssot.input
    pin = (inp.right_specific_inputs or {}).get("pension") or {}
    gender = getattr(inp.claim_document, "plaintiff_gender", "male") if inp.claim_document else "male"
    return compute_pension_eligibility(
        industry=inp.industry,
        employment_periods=inp.employment_periods or [],
        insured_at_start=pin.get("insured_at_start") is True,
        birth_year=inp.personal_details.birth_year if inp.personal_details else None,
        gender=gender,
    )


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



def _ot_config_from_settings(industry: str | None = None) -> OTConfig:
    """Build the OT config from settings.json (ot_config section).

    An industry order can change a threshold (ot_config.industry_overrides,
    overtime/SKILL.md §Industry Overrides): halls night shift = 6 hours (halls order §16, §22).
    """
    settings = get_static_data().settings
    cfg = settings.ot_config
    values = dict(
        weekly_cap=cfg.weekly_cap,
        threshold_5day=cfg.threshold_5day,
        threshold_6day=cfg.threshold_6day,
        threshold_eve_rest=cfg.threshold_eve_rest,
        threshold_night=cfg.threshold_night,
        tier1_max_hours=cfg.tier1_max_hours,
    )
    if industry:
        values.update(settings.ot_industry_overrides.get(industry, {}))
    return OTConfig(**values)

FARE_INDUSTRIES = ("wood", "agriculture", "gardening")
# A split work day (two separate shifts on one date) gets travel twice (halls order §60)
SPLIT_DAY_TRAVEL_INDUSTRIES = ("halls",)
# "היכן לן העובד" answers where every work day is a travel day despite lodging periods
# (user, 12.12.2026: "כל עוד לא לן באתר העבודה - יש לשלם נסיעות"). "home" also drops the
# lodging periods from the calculation altogether (main._sleeps_at_home).
NO_TRAVEL_REDUCTION_PLACES = ("home", "employer_apartment", "own_apartment")
# ... and where lodging nights give no אש"ל (user, 12.12.2026: "בלינה בדירת הנתבעת כן, בשלו לא")
NO_MEAL_ALLOWANCE_PLACES = ("home", "own_apartment")


def _travel_rate_getter(ssot, static_data):
    """Daily travel rate: wood (up to 20 workers) and agriculture/gardening refund the actual
    public-transport fare (travel/SKILL.md §Actual Fare); with no fare entered, the general rate.
    A fare below the general rate on a date gives the general rate (user, 13.12.2026)."""
    fare = ssot.input.travel_daily_fare
    if ssot.input.industry in FARE_INDUSTRIES and fare is not None and fare > 0:
        general = static_data.get_travel_rate
        return lambda industry, distance_km, d: max(fare, general(industry, distance_km, d))
    return static_data.get_travel_rate


def _actual_fare_used(ssot, static_data) -> bool:
    """The entered fare is the rate of at least one travel day (above the general rate then)."""
    fare = ssot.input.travel_daily_fare
    if ssot.input.industry not in FARE_INDUSTRIES or fare is None or fare <= 0:
        return False
    dates = {s.assigned_day for s in ssot.shifts or [] if getattr(s, "assigned_day", None)}
    return any(fare > static_data.get_travel_rate(ssot.input.industry, ssot.input.travel_distance_km, d)
               for d in dates)


def _remove_holidays_from_pattern(daily_records) -> list:
    """Holidays that fall on a pattern work day are not worked.

    The day keeps is_work_day (the weekly pattern, weaver/SKILL.md) but loses its shift
    templates, so no shift, overtime or travel day is created for it. Its net pattern hours
    are kept in holiday_pattern_hours (paid; counted in job scope). Returns the list shown
    to the user.
    """
    from .ssot import PatternHoliday
    from .modules.holidays import HOLIDAY_NAMES
    from .modules.salary_conversion import _time_diff_hours

    if not daily_records:
        return []
    static_data = get_static_data()
    years = {dr.date.year for dr in daily_records}
    holiday_by_date = {
        h.gregorian_date: HOLIDAY_NAMES.get(h.holiday_id, h.holiday_id)
        for y in years for h in static_data.get_holiday_dates(y)
    }
    removed = []
    for dr in daily_records:
        name = holiday_by_date.get(dr.date)
        if not name or not dr.shift_templates:
            continue
        hours = sum((_time_diff_hours(t.start_time, t.end_time) for t in dr.shift_templates), Decimal("0"))
        hours -= sum((_time_diff_hours(t.start_time, t.end_time) for t in dr.break_templates), Decimal("0"))
        dr.holiday_name = name
        dr.holiday_pattern_hours = max(hours, Decimal("0"))
        dr.shift_templates = []
        dr.break_templates = []
        removed.append(PatternHoliday(date=dr.date, name=name,
                                      effective_period_id=dr.effective_period_id,
                                      pattern_hours=dr.holiday_pattern_hours))
    return removed


def _apply_holiday_eve_work(daily_records, mode, rest_day) -> None:
    """Holiday eves on pattern work days (user decision 12.12.2026, holidays/SKILL.md).

    The eve = the calendar day before a holiday, unless it is itself a holiday.
    - as_eve_of_rest (default): the eve gets the shifts of the eve-of-rest day (Friday when
      the rest day is Saturday) of the same Sunday–Saturday week; when that day is outside the
      employment, of the nearest such day in the same effective period. No work on that day
      → no work on the eve. An eve that is itself the eve-of-rest day is unchanged.
    - regular: unchanged (the pattern of that weekday).
    - none: the eve is not worked.
    A changed eve keeps its original net pattern hours in holiday_eve_pattern_hours (job
    scope) and stays a pattern work day (holiday week type).
    """
    from .ssot import HolidayEveWork, TimeRange
    from .modules.holidays import HOLIDAY_NAMES
    from .modules.salary_conversion import _time_diff_hours

    if mode == HolidayEveWork.REGULAR or not daily_records:
        return
    static_data = get_static_data()
    years = {dr.date.year for dr in daily_records}
    years |= {y + 1 for y in years}  # an eve on 31.12 of a holiday on 1.1
    holiday_by_date = {
        h.gregorian_date: HOLIDAY_NAMES.get(h.holiday_id, h.holiday_id)
        for y in years for h in static_data.get_holiday_dates(y)
    }
    by_date = {dr.date: dr for dr in daily_records}
    rest_dow = {"saturday": 5, "friday": 4, "sunday": 6}[getattr(rest_day, "value", rest_day)]
    eve_dow = (rest_dow - 1) % 7  # Python weekday() of the eve-of-rest day

    def eve_of_rest_record(eve_dr):
        sunday = eve_dr.date - timedelta(days=(eve_dr.date.weekday() + 1) % 7)
        same_week = sunday + timedelta(days=(eve_dow + 1) % 7)
        dr = by_date.get(same_week)
        if dr is not None:
            return dr
        for k in range(1, 60):
            for d in (same_week - timedelta(weeks=k), same_week + timedelta(weeks=k)):
                dr = by_date.get(d)
                if dr is not None and dr.effective_period_id == eve_dr.effective_period_id:
                    return dr
        return None

    def net_hours(dr) -> Decimal:
        hours = sum((_time_diff_hours(t.start_time, t.end_time) for t in dr.shift_templates), Decimal("0"))
        hours -= sum((_time_diff_hours(t.start_time, t.end_time) for t in dr.break_templates), Decimal("0"))
        return max(hours, Decimal("0"))

    # The eve-of-rest day's shifts are read before any eve is changed
    changes = []
    for dr in daily_records:
        name = holiday_by_date.get(dr.date + timedelta(days=1))
        if not name or dr.date in holiday_by_date or not dr.shift_templates:
            continue
        if mode == HolidayEveWork.AS_EVE_OF_REST:
            if dr.date.weekday() == eve_dow:
                continue
            src = eve_of_rest_record(dr)
            shifts = [TimeRange(t.start_time, t.end_time) for t in src.shift_templates] if src else []
            breaks = [TimeRange(t.start_time, t.end_time) for t in src.break_templates] if src and shifts else []
        else:
            shifts, breaks = [], []
        changes.append((dr, name, shifts, breaks))
    for dr, name, shifts, breaks in changes:
        dr.holiday_eve_name = f"ערב {name}"
        dr.holiday_eve_pattern_hours = net_hours(dr)
        dr.shift_templates = shifts
        dr.break_templates = breaks


def _construction_tariff_getter(ssot):
    """Month → construction tariff (construction-tariff/SKILL.md), None outside construction.

    Industry seniority at the START of the month. The 2025 order places the worker by his
    grade on 1.4.2025 and counts promotion time (months worked at the defendant) from then.
    """
    if ssot.input.industry != "construction" or not ssot.seniority_monthly:
        return None
    from .modules.construction_tariff import ORDER_2025_START, construction_tariff
    start_of = {s.month: s for s in _seniority_at_month_start(ssot.seniority_monthly)}
    first_2025 = next((s for m, s in sorted(start_of.items())
                       if m >= (ORDER_2025_START.year, ORDER_2025_START.month)), None)
    foreman = bool(ssot.input.is_construction_foreman)

    def get(month):
        s = start_of.get(month)
        if s is None:
            return None
        since = (s.at_defendant_cumulative - first_2025.at_defendant_cumulative) if first_2025 else 0
        at_2025 = first_2025.total_industry_cumulative if first_2025 else None
        return construction_tariff(date(month[0], month[1], 1), s.total_industry_cumulative,
                                   at_2025, max(0, since), foreman)
    return get


def _cleaning_minimum_getter(ssot):
    """Month → cleaning industry minimum (cleaning-minimum-wage/SKILL.md), None outside cleaning."""
    if ssot.input.industry != "cleaning":
        return None
    from .modules.cleaning_minimum import cleaning_minimum
    from .modules.salary_conversion import DEFAULT_FULL_TIME_HOURS_BASE, get_minimum_wage
    supervisor = bool(ssot.input.is_cleaning_supervisor)

    def get(month):
        on = date(month[0], month[1], 1)
        return cleaning_minimum(on, supervisor, get_minimum_wage(on, "monthly"),
                                DEFAULT_FULL_TIME_HOURS_BASE)
    return get


def _seniority_bonus_by_month(sb) -> dict | None:
    """Seniority bonus due per month (cleaning pension base, pension/SKILL.md)."""
    if not sb or not sb.entitled:
        return None
    out: dict = {}
    for mb in sb.monthly_breakdown:
        out[mb.month] = out.get(mb.month, Decimal("0")) + mb.claim_amount
    return out


def _right_enabled(ssot, right_id: str) -> bool:
    """Whether the user claims this right (right_toggles.<right>.enabled, default on)."""
    return (ssot.input.right_toggles or {}).get(right_id, {}).get("enabled", True) is not False


def _recreation_annual_by_month(ssot, rec=None) -> dict | None:
    """Cleaning: full-time annual recreation value for each month (severance + training fund base).

    The annual value is base_days × day value (time-weighted over the year's segments),
    before partial-year and job-scope reductions: consumers apply the month's job_scope.
    None when not cleaning or recreation was not computed.
    """
    rec = rec if rec is not None else ssot.rights_results.recreation
    if ssot.input.industry != "cleaning" or not rec:
        return None
    result: dict = {}
    for year in rec.years:
        if not (year.year_start and year.year_end):
            continue
        total_w = sum((seg.weight for seg in year.segments), Decimal("0"))
        avg_day_value = (sum((seg.day_value * seg.weight for seg in year.segments), Decimal("0")) / total_w
                         if total_w else Decimal("0"))
        annual_full = Decimal(year.base_days) * avg_day_value
        cur = date(year.year_start.year, year.year_start.month, 1)
        while cur <= year.year_end:
            result[(cur.year, cur.month)] = annual_full
            cur = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
    # Months after the last whole month of recreation (a final part of a year with no whole
    # month, or a very short employment) still have the annual value of the year they fall in:
    # the latest earlier value, or else year 1 at that month's day value (gap 3, 10.12.2026).
    static = get_static_data()
    for ma in sorted(getattr(ssot, "month_aggregates", None) or [], key=lambda m: m.month):
        if ma.month in result:
            continue
        earlier = [k for k in result if k < ma.month]
        if earlier:
            result[ma.month] = result[max(earlier)]
        else:
            day_value, _ = static.get_recreation_day_value(date(*ma.month, 1), "cleaning")
            result[ma.month] = Decimal(static.get_recreation_days("cleaning", 1)) * day_value
    return result


def _join_duration_parts(years: int, months: int, days: int) -> str:
    """Hebrew "X שנים, Y חודשים ו-Z ימים" (hyphen after ו before a numeral)."""
    parts = []
    if years > 0:
        parts.append(f"{years} שנים" if years > 1 else "שנה")
    if months > 0:
        parts.append(f"{months} חודשים" if months > 1 else "חודש")
    if days > 0:
        parts.append(f"{days} ימים" if days > 1 else "יום")
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    last = parts[-1]
    conj = f"ו-{last}" if last[0].isdigit() else f"ו{last}"
    return ", ".join(parts[:-1]) + " " + conj


def _format_duration_display(days: int) -> str:
    """Approximate display from a day count only (365-day years, 30-day months)."""
    if days <= 0:
        return ""
    return _join_duration_parts(days // 365, (days % 365) // 30, (days % 365) % 30)


def _calendar_duration_display(start: date | None, end: date | None) -> str:
    """Calendar display of an inclusive date range: 01.01.2017–31.12.2024 = "8 שנים"."""
    if not start or not end or end < start:
        return ""
    stop = end + timedelta(days=1)  # exclusive end
    months = (stop.year - start.year) * 12 + (stop.month - start.month)
    if stop.day < start.day:
        months -= 1
    anchor_year = start.year + (start.month - 1 + months) // 12
    anchor_month = (start.month - 1 + months) % 12 + 1
    anchor_day = min(start.day, monthrange(anchor_year, anchor_month)[1])
    days = (stop - date(anchor_year, anchor_month, anchor_day)).days
    return _join_duration_parts(months // 12, months % 12, days)


def _months_between(first: date, last: date) -> list[tuple[int, int]]:
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _wage_delay_months(ssot: SSOT) -> dict[str, list[tuple[int, int]]]:
    """Per component that may carry wage-delay compensation: the months with a claimed amount."""
    rr = ssot.rights_results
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
    last = ssot.total_employment.last_day
    out["unpaid_wages"] = [(last.year, last.month)] if last else []
    cd = ssot.input.claim_document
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
        [(ep.start, ep.end) for ep in ssot.input.employment_periods if ep.start and ep.end],
        amount, ym(pd.get("start")), ym(pd.get("end")))
    return out


def _month_claim_share(ssot: SSOT, filing_date):
    """A month's share inside the general claim period, by employed days (as every right)."""
    window = next((w for w in ssot.limitation_results.windows if w.type_id == "general"), None)
    if window is None or filing_date is None:
        return lambda month: Decimal("1")
    employed_ranges = [(ep.start, ep.end) for ep in ssot.input.employment_periods]

    def share(month: tuple[int, int]) -> Decimal:
        first = date(month[0], month[1], 1)
        last = date(month[0], month[1], monthrange(month[0], month[1])[1])
        return filter_period_by_window(
            first, last, Decimal("1"), window.effective_window_start, filing_date, employed_ranges,
        ).fraction

    return share


def _fill_duration_displays(ssot: SSOT) -> None:
    """Fill display field in all Duration objects (Phase 4)."""
    # Effective periods
    for ep in ssot.effective_periods:
        ep.duration.display = _calendar_duration_display(ep.start, ep.end)

    # Employment gaps
    for gap in ssot.employment_gaps:
        gap.duration.display = _calendar_duration_display(gap.start, gap.end)

    # Total employment
    ssot.total_employment.total_duration.display = _calendar_duration_display(
        ssot.total_employment.first_day, ssot.total_employment.last_day
    )
    if ssot.total_employment.gaps_count == 0:
        ssot.total_employment.worked_duration.display = ssot.total_employment.total_duration.display
    else:
        ssot.total_employment.worked_duration.display = _format_duration_display(
            ssot.total_employment.worked_duration.days
        )
    ssot.total_employment.gap_duration.display = _format_duration_display(
        ssot.total_employment.gap_duration.days
    )

    # Limitation results - windows freeze periods
    for window in ssot.limitation_results.windows:
        for fp in window.freeze_periods_applied:
            fp.duration.display = _format_duration_display(fp.duration.days)

    # Limitation results - per_right durations
    for right_result in ssot.limitation_results.per_right.values():
        if right_result.claimable_duration:
            right_result.claimable_duration.display = _format_duration_display(
                right_result.claimable_duration.days
            )
        if right_result.excluded_duration:
            right_result.excluded_duration.display = _format_duration_display(
                right_result.excluded_duration.days
            )

    # Limitation results - timeline_data
    for window in ssot.limitation_results.timeline_data.limitation_windows:
        window.claimable_duration.display = _format_duration_display(
            window.claimable_duration.days
        )

    for fp in ssot.limitation_results.timeline_data.freeze_periods:
        fp.duration.display = _format_duration_display(fp.duration.days)

    for wp in ssot.limitation_results.timeline_data.work_periods:
        wp.duration.display = _calendar_duration_display(wp.start_date, wp.end_date)

    # Limitation windows (claimable period: window start → filing date)
    filing = ssot.limitation_results.timeline_data.filing_date
    for window in ssot.limitation_results.windows:
        if window.effective_window_start and filing:
            window.claimable_duration.display = _calendar_duration_display(
                window.effective_window_start, filing - timedelta(days=1)
            )
        else:
            window.claimable_duration.display = _format_duration_display(window.claimable_duration.days)


def _parse_vacation_used_days(right_specific_inputs: dict | None) -> tuple[Decimal | None, str]:
    """Read the optional used-vacation-days input (vacation/SKILL.md §Used Days).

    right_specific_inputs["vacation"] = {
        "deduct_used_days": bool,          # off by default
        "used_days_total": number,         # total days used during employment
        "used_days_order": "claim_period_only" (default) | "oldest_first",
    }
    Returns (None, order) when the deduction is off.
    """
    vac_input = (right_specific_inputs or {}).get("vacation") or {}
    order = vac_input.get("used_days_order") or "claim_period_only"
    if not vac_input.get("deduct_used_days"):
        return None, order
    raw = vac_input.get("used_days_total")
    try:
        total = Decimal(str(raw)) if raw not in (None, "") else Decimal("0")
    except ArithmeticError:
        total = Decimal("0")
    return max(Decimal("0"), total), order


def _seniority_at_month_start(seniority_monthly: list[SeniorityMonthly]) -> list[SeniorityMonthly]:
    """Seniority series as of the FIRST day of each month, for training fund.

    The SSOT series is cumulative including the month itself (seniority/SKILL.md), i.e. the
    seniority at the END of the month. The training fund reads each entry as the seniority at
    the start of the month (training-fund/SKILL.md: seniority_years "at start of month";
    Fixture 1: 30 months on 1.1.2020 → eligible from July 2020, not June).
    """
    result = []
    for sm in seniority_monthly:
        this_month = 1 if sm.worked else 0
        result.append(SeniorityMonthly(
            month=sm.month,
            worked=sm.worked,
            at_defendant_cumulative=sm.at_defendant_cumulative - this_month,
            at_defendant_years_cumulative=Decimal(sm.at_defendant_cumulative - this_month) / Decimal("12"),
            employer_seniority_cumulative=max(0, sm.employer_seniority_cumulative - this_month),
            employer_seniority_years_cumulative=Decimal(max(0, sm.employer_seniority_cumulative - this_month)) / Decimal("12"),
            total_industry_cumulative=sm.total_industry_cumulative - this_month,
            total_industry_years_cumulative=Decimal(sm.total_industry_cumulative - this_month) / Decimal("12"),
        ))
    return result


def _overtime_result(shifts) -> OvertimeResult:
    """The overtime right from the priced shifts: per month, the claim and the hours."""
    monthly_totals = calculate_monthly_totals(shifts)
    grand_total = calculate_grand_total(shifts)
    # Hours and shift counts per month, keyed like the claim totals (assigned day)
    month_hours: dict[tuple[int, int], list] = {}
    for sh in shifts:
        if sh.assigned_day is None or sh.claim_amount is None:
            continue
        key = (sh.assigned_day.year, sh.assigned_day.month)
        acc = month_hours.setdefault(key, [Decimal("0"), Decimal("0"), 0])
        acc[0] += sh.regular_hours or Decimal("0")
        acc[1] += (sh.ot_tier1_hours or Decimal("0")) + (sh.ot_tier2_hours or Decimal("0"))
        acc[2] += 1
    monthly_breakdown = []
    for month, claim_amount in sorted(monthly_totals.items()):
        reg, ot, count = month_hours.get(month, [Decimal("0"), Decimal("0"), 0])
        monthly_breakdown.append(OvertimeMonthlyBreakdown(
            month=month, claim_amount=claim_amount, regular_hours=reg, ot_hours=ot, shifts_count=count,
        ))
    return OvertimeResult(total_claim=grand_total, monthly_breakdown=monthly_breakdown)


def run_full_pipeline(ssot_input: SSOTInput, calculation_date: date | None = None) -> PipelineResult:
    """Run the complete calculation pipeline.

    Args:
        ssot_input: User input (Layer 0)
        calculation_date: Date the calculation is performed (default: today).
            Used as the filing date when none was entered (limitation/SKILL.md,
            user decision 09.12.2026).

    Returns:
        PipelineResult with success status and full SSOT or error
    """
    ssot = SSOT(input=ssot_input)

    try:
        # =====================================================================
        # Phase 1 - Initial Processing
        # =====================================================================

        # Step 0: Pattern Translator
        if ssot.input.work_patterns:
            translation_result = translate_patterns(
                work_patterns=ssot.input.work_patterns,
                rest_day=ssot.input.rest_day,
                pattern_sources=ssot.input.pattern_sources,
            )
            if translation_result.errors:
                raise PipelineError(
                    phase="pattern_translator",
                    module="pattern_translator.py",
                    errors=translation_result.errors,
                )
            work_patterns_resolved = translation_result.work_patterns
        else:
            work_patterns_resolved = []

        # Step 1: Weaver — all three input axes are required (PIPELINE.md: weaver validation failure = stop)
        missing_axes = [
            ValidationError(type="missing_axis", message=message, details={"axis": axis})
            for axis, message, present in (
                ("employment_periods", "לא הוזנה תקופת העסקה", bool(ssot.input.employment_periods)),
                ("work_patterns", "לא הוזן דפוס עבודה", bool(work_patterns_resolved)),
                ("salary_tiers", "לא הוזנה מדרגת שכר", bool(ssot.input.salary_tiers)),
            )
            if not present
        ]
        if missing_axes:
            raise PipelineError(phase="weaver", module="pipeline.py", errors=missing_axes)

        if ssot.input.employment_periods and work_patterns_resolved and ssot.input.salary_tiers:
            weaver_result = run_weaver(
                employment_periods=ssot.input.employment_periods,
                work_patterns=work_patterns_resolved,
                salary_tiers=ssot.input.salary_tiers,
                rest_day=ssot.input.rest_day.value,
            )

            if not weaver_result.success:
                raise PipelineError(
                    phase="weaver",
                    module="weaver/orchestrator.py",
                    errors=weaver_result.errors,
                )

            ssot.effective_periods = weaver_result.effective_periods
            ssot.daily_records = weaver_result.daily_records
            ssot.employment_gaps = weaver_result.employment_gaps
            ssot.total_employment = weaver_result.total_employment

            # Step 1c (before 1b, so the eve-of-rest day still has its shifts): work on a
            # holiday eve (default: as on the eve of the rest day, user decision 12.12.2026)
            _apply_holiday_eve_work(ssot.daily_records, ssot.input.holiday_eve_work, ssot.input.rest_day)

            # Step 1b: a holiday on a pattern work day is not worked, unless the worker worked
            # on holidays (default no, user decision 12.12.2026)
            if not ssot.input.worked_on_holidays:
                ssot.pattern_holidays = _remove_holidays_from_pattern(ssot.daily_records)

        # Step 2: OT stages 1-7
        if ssot.daily_records:
            ot_result = run_overtime_stages_1_to_7(
                daily_records=ssot.daily_records,
                rest_day=ssot.input.rest_day,
                district=ssot.input.district,
                config=_ot_config_from_settings(ssot.input.industry),
                holiday_windows=get_holiday_windows(
                    min(dr.date for dr in ssot.daily_records),
                    max(dr.date for dr in ssot.daily_records),
                    ssot.input.district,
                    ssot.input.rest_day,
                ),
            )

            if not ot_result.success:
                raise PipelineError(
                    phase="overtime",
                    module="overtime/orchestrator.py",
                    errors=[
                        ValidationError(
                            type="ot_error",
                            message=e,
                            details={},
                        )
                        for e in (ot_result.errors or [])
                    ],
                )

            ssot.shifts = ot_result.shifts
            ssot.weeks = ot_result.weeks
            name_rest_days(ssot.shifts, ssot.input.rest_day, ssot.input.district)
            # Update daily_records with day_segments from stage 3.5
            if ot_result.daily_records:
                ssot.daily_records = ot_result.daily_records

        # Mark partial weeks (employment boundaries + gaps)
        if ssot.weeks and ssot.input.employment_periods:
            sorted_periods = sorted(ssot.input.employment_periods, key=lambda ep: ep.start)
            emp_start = sorted_periods[0].start
            emp_end = sorted_periods[-1].end
            heb_days = ['ב׳', 'ג׳', 'ד׳', 'ה׳', 'ו׳', 'ש׳', 'א׳']  # Mon=0..Sun=6
            sorted_weeks = sorted(ssot.weeks, key=lambda w: w.start_date)

            # Employment start: first week where emp_start > week.start_date
            for week in sorted_weeks:
                if week.start_date and emp_start > week.start_date:
                    week.is_partial = True
                    week.partial_reason = "employment_start"
                    week.partial_detail = f"תחילת העסקה {emp_start.strftime('%d.%m.%Y')} (יום {heb_days[emp_start.weekday()]})"
                    break

            # Employment end: last week where emp_end < week.end_date
            for week in reversed(sorted_weeks):
                if week.end_date and emp_end < week.end_date:
                    week.is_partial = True
                    week.partial_reason = "employment_end"
                    week.partial_detail = f"סיום העסקה {emp_end.strftime('%d.%m.%Y')} (יום {heb_days[emp_end.weekday()]})"
                    break

            # Gaps between employment periods
            if len(sorted_periods) > 1:
                for i in range(len(sorted_periods) - 1):
                    gap_start_date = sorted_periods[i].end  # last day of period i
                    gap_end_date = sorted_periods[i + 1].start  # first day of period i+1
                    for week in sorted_weeks:
                        # Week containing end of period i
                        if week.start_date and week.end_date and week.start_date <= gap_start_date <= week.end_date:
                            if gap_start_date > week.start_date:  # gap starts mid-week
                                if not week.is_partial:  # don't overwrite employment_start/end
                                    week.is_partial = True
                                    week.partial_reason = "gap_start"
                                    week.partial_detail = f"פער החל מ-{gap_start_date.strftime('%d.%m.%Y')}"
                        # Week containing start of next period
                        if week.start_date and week.end_date and week.start_date <= gap_end_date <= week.end_date:
                            if gap_end_date > week.start_date:  # period resumes mid-week
                                if not week.is_partial:
                                    week.is_partial = True
                                    week.partial_reason = "gap_end"
                                    week.partial_detail = f"חזרה לעבודה {gap_end_date.strftime('%d.%m.%Y')}"

        # Step 5a: Seniority (parallel to Step 2)
        if ssot.input.employment_periods:
            first_day = min(ep.start for ep in ssot.input.employment_periods)
            last_day = max(ep.end for ep in ssot.input.employment_periods)

            # Build lookup for work months from daily records
            work_months = set()
            for dr in ssot.daily_records:
                if dr.is_work_day:
                    work_months.add((dr.date.year, dr.date.month))

            def did_work_in_month(year: int, month: int) -> bool:
                return (year, month) in work_months

            seniority_method = ssot.input.seniority_input.method
            if seniority_method == SeniorityMethod.PRIOR_PLUS_PATTERN:
                prior_months = ssot.input.seniority_input.prior_months or 0
                seniority_result = compute_seniority_method_a(
                    prior_months=prior_months,
                    employment_start=first_day,
                    employment_end=last_day,
                    did_work_in_month=did_work_in_month,
                )
            elif seniority_method == SeniorityMethod.TOTAL_PLUS_PATTERN:
                # total < at-defendant months is a validation error (seniority/SKILL.md),
                # reported to the user like any other input error
                try:
                    seniority_result = compute_seniority_method_b(
                        total_industry_months=ssot.input.seniority_input.total_industry_months or 0,
                        employment_start=first_day,
                        employment_end=last_day,
                        did_work_in_month=did_work_in_month,
                    )
                except ValueError as e:
                    raise PipelineError(
                        phase="seniority",
                        module="seniority.py",
                        errors=[ValidationError(
                            type="invalid_seniority",
                            message=f"{e} (בחודשים)",
                            details={"field": "total_industry_months"},
                        )],
                    ) from e
            else:
                # Default to method A with 0 prior
                seniority_result = compute_seniority_method_a(
                    prior_months=0,
                    employment_start=first_day,
                    employment_end=last_day,
                    did_work_in_month=did_work_in_month,
                )

            # Seniority at this employer restarts after a break longer than 6 months
            # (user decision 10.12.2026, seniority/SKILL.md)
            apply_employer_seniority_resets(
                seniority_result.monthly, seniority_result.totals,
                reset_dates(ssot.input.employment_periods),
            )
            ssot.seniority_monthly = seniority_result.monthly
            ssot.seniority_totals = seniority_result.totals

        # Step 3: Aggregator
        if ssot.shifts:
            aggregator_result = run_aggregator(
                ssot.shifts,
                {(dr.effective_period_id, (dr.date.year, dr.date.month)) for dr in ssot.daily_records},
            )
            ssot.period_month_records = aggregator_result.period_month_records
            ssot.month_aggregates = aggregator_result.month_aggregates

        # Job scope is contractual: from the work pattern (job-scope/SKILL.md)
        full_week = get_static_data().settings.full_time_weekly_hours
        pattern_scopes = compute_pattern_scopes(ssot.daily_records, ssot.effective_periods, full_week)

        # Step 4: Salary Conversion
        alt = ssot.input.alternative
        net_as_gross = bool(alt and alt.net_as_gross)
        with_pension = include_employee_pension_for(ssot.input)
        if ssot.period_month_records and ssot.effective_periods:
            # Build lookup for effective_period by id
            ep_lookup = {ep.id: ep for ep in ssot.effective_periods}
            ot_cfg = _ot_config_from_settings(ssot.input.industry)

            tariff_of = _construction_tariff_getter(ssot)
            cleaning_of = _cleaning_minimum_getter(ssot)
            for pmr in ssot.period_month_records:
                ep = ep_lookup.get(pmr.effective_period_id)
                if ep:
                    tariff = tariff_of(pmr.month) if tariff_of else None
                    pmr.tariff_grade = tariff.grade if tariff else None
                    pmr.tariff_monthly = tariff.monthly if tariff else None
                    cleaning = cleaning_of(pmr.month) if cleaning_of else None
                    pmr.industry_min_monthly = cleaning.monthly if cleaning else None
                    pmr.industry_min_hourly = cleaning.hourly if cleaning else None
                    process_period_month_record(
                        pmr=pmr,
                        ep=ep,
                        input_amount=ep.salary_amount,
                        input_type=ep.salary_type,
                        # the alternative calculation: a net salary taken as gross, no gross-up
                        input_net_or_gross=(NetOrGross.GROSS if net_as_gross else ep.salary_net_or_gross),
                        monthly_scope=pattern_scopes.get(ep.work_pattern_id, (None, Decimal("1")))[1],
                        full_day_5=ot_cfg.threshold_5day,
                        full_day_6=ot_cfg.threshold_6day,
                        is_global=ep.salary_is_global,
                        day_hours_basis=ep.salary_day_hours_basis,
                        industry_min_monthly=(tariff.monthly if tariff
                                              else cleaning.monthly if cleaning else None),
                        industry_min_hourly=cleaning.hourly if cleaning else None,
                        industry_min_source="cleaning" if cleaning else "tariff",
                        pattern_weekly_hours=pattern_scopes.get(ep.work_pattern_id, (Decimal("0"), None))[0],
                        residency=ssot.input.personal_details.residency,
                        include_employee_pension=with_pension,
                        credit_points=_credit_points_for(ssot, pmr.month[0]),
                        net_to_gross_method=ssot.input.personal_details.net_to_gross_method,
                        birth_year=ssot.input.personal_details.birth_year or None,
                    )
                    pmr.salary_input_net_or_gross = ep.salary_net_or_gross  # as entered

        # Step 5b: Job Scope
        if ssot.month_aggregates:
            run_job_scope(ssot.month_aggregates, ssot.daily_records, ssot.effective_periods,
                          pattern_scopes, full_week)

        # =====================================================================
        # Phase 2 - Rights Calculation
        # =====================================================================

        # OT Stage 8 - Pricing
        if ssot.shifts and ssot.period_month_records:
            # Build lookup for period_month_records
            pmr_lookup = {
                (pmr.effective_period_id, pmr.month): pmr
                for pmr in ssot.period_month_records
            }

            ssot.shifts = run_pricing(
                shifts=ssot.shifts,
                period_month_records=pmr_lookup,
                week_full_day={w.id: (ot_cfg.threshold_6day if w.week_type == WeekType.SIX_DAY
                                      else ot_cfg.threshold_5day) for w in ssot.weeks},
            )

            # Claim switched off: the shifts stay priced (cleaning severance reads the
            # pricing), but the right itself is not claimed (like travel / meal allowance).
            if _right_enabled(ssot, "overtime"):
                ssot.rights_results.overtime = _overtime_result(ssot.shifts)

        # Holidays (nothing else reads them: skipped when the claim is switched off)
        if ssot.daily_records and ssot.period_month_records and _right_enabled(ssot, "holidays"):
            first_day = min(dr.date for dr in ssot.daily_records)
            last_day = max(dr.date for dr in ssot.daily_records)

            # Build lookups
            daily_lookup = {dr.date: dr for dr in ssot.daily_records}
            pmr_lookup = {
                (pmr.effective_period_id, pmr.month): pmr
                for pmr in ssot.period_month_records
            }

            # Seniority gate (3 months at this employer). A break longer than 6 months resets
            # employer seniority, so each continuous employment passes the gate on its own
            # (user decision 10.12.2026, holidays/SKILL.md). [(employment start, eligibility)]
            # The gate depends on the industry's order (holidays/SKILL.md §Industry Rules):
            # N months (default 3, agriculture/gardening 6), N actual work days then
            # retroactive (wood up to 20 workers: 75), or none (wood over 20 workers).
            hol_rules = get_industry_rules(ssot.input.industry)
            gates: list[tuple[date, date | None]] = []
            reset_months = {(d.year, d.month) for d in ssot.seniority_totals.employer_seniority_resets}
            by_industry = hol_rules.seniority_basis == "industry"
            for entry in ssot.seniority_monthly or []:
                y, m = entry.month
                # Industry seniority never resets (construction §41(b)): one gate only
                if not gates or (entry.month in reset_months and not by_industry):
                    gates.append((date(y, m, 1), None))
                if hol_rules.gate != "months" or gates[-1][1] is not None:
                    continue
                if by_industry:
                    before = entry.total_industry_cumulative - (1 if entry.worked else 0)
                    if before >= hol_rules.gate_count:
                        # Seniority already completed before this month (prior industry work)
                        gates[-1] = (gates[-1][0], date(y, m, 1))
                        continue
                    cumulative = entry.total_industry_cumulative
                else:
                    cumulative = entry.employer_seniority_cumulative
                if cumulative >= hol_rules.gate_count:
                    # Eligibility = first day of NEXT month
                    gates[-1] = (gates[-1][0], date(y + (m == 12), m % 12 + 1, 1))
            if hol_rules.gate == "none":
                gates = [(start, start) for start, _ in gates]
            elif hol_rules.gate == "work_days":
                # Retroactive: once the continuous employment reaches N actual work days,
                # its holidays count from its first day
                worked = sorted(dr.date for dr in ssot.daily_records
                                if dr.shift_templates or dr.holiday_name or dr.holiday_eve_name)
                for i, (start, _) in enumerate(gates):
                    end = gates[i + 1][0] if i + 1 < len(gates) else date.max
                    if sum(1 for d in worked if start <= d < end) >= hol_rules.gate_count:
                        gates[i] = (start, start)
            gate_reason = {
                "months": f"טרם השלמת {hol_rules.gate_count} חודשי ותק",
                "work_days": f"לא השלים {hol_rules.gate_count} ימי עבודה בפועל",
                "none": "",
            }[hol_rules.gate]
            passed = [g for _, g in gates if g is not None]
            seniority_eligibility_date = min(passed) if passed else None

            def is_before_seniority(d: date) -> bool:
                gate = None
                for start, eligibility in gates:
                    if start <= d:
                        gate = eligibility
                return gate is None or d < gate

            def is_employed_on_date(d: date) -> bool:
                return d in daily_lookup

            # Holidays: the week type comes from the work PATTERN, not from the shifts actually
            # worked (user decision 09.12.2026). A holiday removes its shift, but a 6-day worker
            # stays in a 6-day week, so a Friday holiday is not "eve of rest". Overtime keeps the
            # week type of the shifts actually worked (ssot.weeks).
            def is_pattern_work_day(dr) -> bool:
                return bool(dr.shift_templates) or bool(dr.holiday_name) or bool(dr.holiday_eve_name)

            def get_week_type(d: date) -> WeekType:
                sunday = d - timedelta(days=(d.weekday() + 1) % 7)
                days = sum(
                    1 for i in range(7)
                    if (dr := daily_lookup.get(sunday + timedelta(days=i))) and is_pattern_work_day(dr)
                )
                return WeekType.SIX_DAY if days > 5 else WeekType.FIVE_DAY

            # Monthly-salaried worker: holiday pay is included in the salary unless the
            # user turns on right_toggles.holidays.include_monthly (default off)
            include_monthly = ssot.input.right_toggles.get("holidays", {}).get("include_monthly", False)
            ep_salary_type = {ep.id: ep.salary_type for ep in ssot.effective_periods}

            # A monthly wage cut for every day not worked (user decision 10.12.2026): a holiday
            # was cut too, so holiday pay is due, valued at what the employer cut a day.
            absence_divisor = {
                ep.id: ep.salary_absence_divisor_days for ep in ssot.effective_periods
                if ep.salary_type == SalaryType.MONTHLY and ep.salary_absence_deduction
                and ep.salary_absence_divisor_days and ep.salary_absence_divisor_days > 0
            }

            def is_monthly_excluded(d: date) -> bool:
                if include_monthly:
                    return False
                dr = daily_lookup.get(d)
                return (bool(dr) and ep_salary_type.get(dr.effective_period_id) == SalaryType.MONTHLY
                        and dr.effective_period_id not in absence_divisor)

            # Holiday pay on a holiday actually worked is always due on top of the work pay
            # (Ilan ruling). The former option to drop it was removed (user, 10.12.2026).

            pmrs_by_month = sorted(ssot.period_month_records, key=lambda r: r.month)

            def previous_pmr(ep_id: str, month: tuple[int, int]):
                """The holiday's month has no work day (so no PMR): use the latest earlier
                month, same period first (user decision 10.12.2026: the previous salary)."""
                earlier = [r for r in pmrs_by_month if r.month < month and r.salary_daily]
                same = [r for r in earlier if r.effective_period_id == ep_id]
                return (same or earlier or [None])[-1]

            def get_daily_salary(d: date) -> Decimal:
                dr = daily_lookup.get(d)
                if dr:
                    key = (dr.effective_period_id, (d.year, d.month))
                    pmr = pmr_lookup.get(key)
                    # No daily salary in the holiday's month (no work day in it, or a pattern
                    # without work days): the previous salary (user decision 10.12.2026)
                    if not pmr or (not pmr.salary_daily and pmr.effective_period_id not in absence_divisor):
                        pmr = previous_pmr(dr.effective_period_id, key[1]) or pmr
                    if pmr:
                        n = absence_divisor.get(pmr.effective_period_id)
                        if n:
                            return pmr.effective_amount / n
                        return pmr.salary_daily
                return Decimal("0")

            def get_max_daily_salary_in_year(year: int) -> Decimal:
                max_salary = Decimal("0")
                for pmr in ssot.period_month_records:
                    if pmr.month[0] == year and pmr.salary_daily > max_salary:
                        max_salary = pmr.salary_daily
                return max_salary

            def is_employed_in_year(year: int) -> bool:
                # Election day: employed in the year after passing the seniority gate
                return any(dr.date.year == year and not is_before_seniority(dr.date)
                           for dr in ssot.daily_records)

            holidays_result = calculate_all_years(
                start_year=first_day.year,
                end_year=last_day.year,
                rest_day=ssot.input.rest_day,
                is_employed_on_date=is_employed_on_date,
                get_week_type=get_week_type,
                get_daily_salary=get_daily_salary,
                get_max_daily_salary_in_year=get_max_daily_salary_in_year,
                seniority_eligibility_date=seniority_eligibility_date,
                is_employed_in_year=is_employed_in_year,
                election_day_eligible=hol_rules.extra_day,
                is_monthly_excluded=is_monthly_excluded,
                is_before_seniority=is_before_seniority,
                pay_on_rest_day=hol_rules.pay_on_rest_day,
                may_day=hol_rules.may_day,
                gate_reason=gate_reason,
                is_pattern_work_date=lambda d: bool((dr := daily_lookup.get(d)) and is_pattern_work_day(dr)),
            )
            holidays_result.industry = ssot.input.industry
            holidays_result.extra_day_kind = (
                "" if not hol_rules.extra_day
                else "election" if ssot.input.industry == "construction" else "choice"
            )
            holidays_result.pay_on_rest_day = hol_rules.pay_on_rest_day
            holidays_result.gate_kind = hol_rules.gate
            holidays_result.gate_count = hol_rules.gate_count

            # Agriculture / gardening: a temporary worker (before the gate) gets a share of
            # the regular monthly wage instead of holidays (agriculture order 2001 §28(c))
            if hol_rules.temp_pay_rate:
                monthly_wages = _monthly_wages(ssot)
                add_temp_worker_pay(holidays_result, monthly_wages, is_before_seniority,
                                    hol_rules.temp_pay_rate)

            removed_dates = {ph.date for ph in ssot.pattern_holidays}
            for yr in holidays_result.per_year:
                for h in yr.holidays:
                    h.removed_from_pattern = h.gregorian_date in removed_dates
            ssot.rights_results.holidays = holidays_result

        # Recreation (must run before severance for cleaning industry recreation addition)
        recreation_for_other_rights = None  # set only when the recreation claim is switched off
        if ssot.input.employment_periods and ssot.month_aggregates:
            static_data = get_static_data()

            # Get prior seniority at employment start (not total which includes defendant period)
            prior_seniority_years = Decimal(ssot.seniority_totals.prior_seniority_months) / Decimal("12")
            rec_cfg = static_data.settings.get_recreation_config(ssot.input.industry)

            recreation_result = compute_recreation(
                employment_periods=ssot.input.employment_periods,
                total_seniority_years=prior_seniority_years,
                month_aggregates=ssot.month_aggregates,
                industry=ssot.input.industry,
                get_recreation_days=static_data.get_recreation_days,
                get_recreation_day_value=static_data.get_recreation_day_value,
                get_all_effective_dates=static_data.get_all_recreation_day_value_dates,
                waiting_period=rec_cfg.waiting_period,
                seniority_basis=rec_cfg.seniority_basis,
                waive_last_waiting=_near_year_dismissal(ssot) and _near_year_toggle(ssot, "recreation"),
                temp_months=rec_cfg.temp_months,
            )
            if rec_cfg.temp_months and rec_cfg.temp_pay_rate and recreation_result.temp_months_end:
                # Agriculture/gardening §32(ד): a share of the wage for the temporary months
                end = recreation_result.temp_months_end
                for m, wage in sorted(_monthly_wages(ssot).items()):
                    if date(*m, 1) >= end:
                        continue
                    amount = wage * rec_cfg.temp_pay_rate
                    recreation_result.temp_pay_months.append(HolidayTempPayMonth(
                        month=m, monthly_wage=wage, rate=rec_cfg.temp_pay_rate, amount=amount))
                    recreation_result.temp_pay_total += amount
                if recreation_result.temp_pay_months:
                    recreation_result.entitled = True
                    recreation_result.not_entitled_reason = None
                    recreation_result.grand_total_value += recreation_result.temp_pay_total

            # Claim switched off: still computed, because cleaning severance and training
            # fund include the annual recreation value; the right itself is not claimed.
            if _right_enabled(ssot, "recreation"):
                ssot.rights_results.recreation = recreation_result
            else:
                recreation_for_other_rights = recreation_result
                # Keep the computed years for display/audit; entitled=False keeps the
                # right out of limitation, deductions and the claim summary.
                ssot.rights_results.recreation = dataclass_replace(
                    recreation_result, entitled=False, not_entitled_reason="disabled",
                )

        # Who is entitled to pension / severance contributions and from when (waiting period,
        # age, the industry order's first months): shared by severance and pension
        pension_eligibility = _pension_eligibility(ssot)

        # Severance (nothing else reads it: skipped when the claim is switched off)
        if (ssot.input.termination_reason and ssot.period_month_records and ssot.effective_periods
                and _right_enabled(ssot, "severance")):
            # Compute total employment months
            total_employment_months = ssot.total_employment.worked_duration.months_decimal

            # Get actual deposits from deductions_input
            actual_deposits = ssot.input.deductions_input.get("severance", Decimal("0"))

            # Build recreation_annual_by_month for cleaning industry
            recreation_annual_by_month = _recreation_annual_by_month(ssot, recreation_for_other_rights)

            severance_result = compute_severance(
                eligibility=pension_eligibility,
                termination_reason=ssot.input.termination_reason,
                industry=ssot.input.industry,
                period_month_records=ssot.period_month_records,
                month_aggregates=ssot.month_aggregates,
                effective_periods=ssot.effective_periods,
                total_employment_months=total_employment_months,
                actual_deposits=actual_deposits,
                shifts=ssot.shifts,
                recreation_annual_by_month=recreation_annual_by_month,
                employer_resets=ssot.seniority_totals.employer_seniority_resets if ssot.seniority_totals else None,
            )

            ssot.rights_results.severance = severance_result

        # Vacation
        if ssot.input.employment_periods and ssot.period_month_records:
            vacation_result = compute_vacation(
                employment_periods=ssot.input.employment_periods,
                work_patterns=work_patterns_resolved,
                period_month_records=ssot.period_month_records,
                industry=ssot.input.industry,
                seniority_totals=ssot.seniority_totals,
                birth_year=ssot.input.personal_details.birth_year if ssot.input.personal_details else None,
                right_toggles=ssot.input.right_toggles,
                employer_resets=ssot.seniority_totals.employer_seniority_resets if ssot.seniority_totals else None,
            )
            ssot.rights_results.vacation = vacation_result

        # Training Fund
        if ssot.period_month_records and ssot.month_aggregates:
            training_fund_result = compute_training_fund(
                period_month_records=ssot.period_month_records,
                month_aggregates=ssot.month_aggregates,
                seniority_monthly=_seniority_at_month_start(ssot.seniority_monthly),
                industry=ssot.input.industry,
                is_construction_foreman=ssot.input.is_construction_foreman,
                training_fund_tiers=ssot.input.training_fund_tiers,
                actual_deposits=ssot.input.deductions_input.get("training_fund", Decimal("0")),
                right_toggles=ssot.input.right_toggles,
                recreation_annual_by_month=_recreation_annual_by_month(ssot, recreation_for_other_rights),
            )
            ssot.rights_results.training_fund = training_fund_result

        # Salary completion (minimum-wage gap) — salary-completion/SKILL.md
        if ssot.period_month_records:
            ssot.rights_results.salary_completion = compute_salary_completion(
                period_month_records=ssot.period_month_records,
                right_enabled=ssot.input.right_toggles.get("salary_completion", {}).get("enabled", True),
            )

        # Seniority bonus by the industry order (seniority-bonus/SKILL.md)
        if ssot.period_month_records and ssot.month_aggregates:
            ssot.rights_results.seniority_bonus = compute_seniority_bonus(
                industry=ssot.input.industry,
                config=get_static_data().settings.seniority_bonus_config.get(ssot.input.industry),
                period_month_records=ssot.period_month_records,
                month_aggregates=ssot.month_aggregates,
                seniority_at_month_start=_seniority_at_month_start(ssot.seniority_monthly or []),
                right_enabled=_right_enabled(ssot, "seniority_bonus"),
                minimum_wage_monthly=lambda m: get_static_data().get_minimum_wage(m).monthly,
            )
            # Industry allowances: annual grant, meal money, family allowance (industry-bonuses/SKILL.md)
            allow_cfg = get_static_data().settings.industry_allowances_config
            spouse = ((ssot.input.right_specific_inputs or {}).get("family_allowance") or {}).get("spouse_status")
            for right_id in ("annual_grant", "meal_money", "family_allowance"):
                setattr(ssot.rights_results, right_id, compute_industry_allowance(
                    right_id=right_id,
                    industry=ssot.input.industry,
                    config=(allow_cfg.get(right_id) or {}).get(ssot.input.industry),
                    period_month_records=ssot.period_month_records,
                    month_aggregates=ssot.month_aggregates,
                    spouse_status=spouse,
                    right_enabled=_right_enabled(ssot, right_id),
                ))

        # Travel
        if ssot.weeks and ssot.shifts:
            static_data = get_static_data()
            travel_enabled = ssot.input.right_toggles.get("travel", {}).get("enabled", True)

            # Travel is reduced by lodging only when the worker slept at the work site; at home
            # or in an apartment every work day is a travel day (user, 12.12.2026). Not stated
            # (saved clients) = as before, the lodging periods reduce travel.
            lodging_place = ssot.input.claim_document.lodging_place
            travel_result = compute_travel(
                industry=ssot.input.industry,
                travel_distance_km=ssot.input.travel_distance_km,
                lodging_input=(None if lodging_place in NO_TRAVEL_REDUCTION_PLACES
                               else ssot.input.lodging_input),
                weeks=ssot.weeks,
                shifts=ssot.shifts,
                get_travel_rate=_travel_rate_getter(ssot, static_data),
                right_enabled=travel_enabled,
                split_day_double=ssot.input.industry in SPLIT_DAY_TRAVEL_INDUSTRIES,
            )
            travel_result.actual_fare = _actual_fare_used(ssot, static_data)
            ssot.rights_results.travel = travel_result

        # Pension (after travel: cleaning §9(b) adds 5% on the travel allowance)
        if ssot.period_month_records and ssot.month_aggregates:
            travel_res = ssot.rights_results.travel
            pension_result = compute_pension(
                period_month_records=ssot.period_month_records,
                month_aggregates=ssot.month_aggregates,
                industry=ssot.input.industry,
                right_toggles=ssot.input.right_toggles or {},
                shifts=ssot.shifts,
                recreation_annual_by_month=_recreation_annual_by_month(ssot, recreation_for_other_rights),
                travel_by_month=({mb.month: mb.claim_amount for mb in travel_res.monthly_breakdown}
                                 if travel_res else None),
                seniority_bonus_by_month=_seniority_bonus_by_month(ssot.rights_results.seniority_bonus),
                eligibility=pension_eligibility,
            )
            ssot.rights_results.pension = pension_result

        # Meal Allowance (אש"ל)
        # No אש"ל when the worker slept in an apartment he rented himself (user, 12.12.2026);
        # at home there are no lodging periods at all.
        if (ssot.input.industry == "construction" and ssot.input.lodging_input
                and ssot.input.claim_document.lodging_place not in NO_MEAL_ALLOWANCE_PLACES):
            static_data = get_static_data()
            meal_enabled = ssot.input.right_toggles.get("meal_allowance", {}).get("enabled", True)

            meal_result = compute_meal_allowance(
                industry=ssot.input.industry,
                lodging_input=ssot.input.lodging_input,
                employment_periods=ssot.input.employment_periods,
                daily_records=ssot.daily_records or [],
                get_rate=lambda d: static_data.get_meal_allowance_rate(d, ssot.input.industry),
                right_enabled=meal_enabled,
            )
            ssot.rights_results.meal_allowance = meal_result

        # The alternative calculation: overtime re-priced by the chosen options, after every
        # other right read the legal pricing (cleaning severance), so only overtime changes
        if alt and ssot.rights_results.overtime and (
                alt.hourly_basis != "legal" or alt.claim_scope != "legal" or alt.monthly_ot_cap is not None):
            apply_alternative_pricing(alt, ssot.shifts)
            ssot.rights_results.overtime = _overtime_result(ssot.shifts)

        # =====================================================================
        # Phase 3 - Post-processing
        # =====================================================================

        # Step 1: Limitation
        # No filing date entered → the calculation date stands in for it
        # (limitation/SKILL.md, user decision 09.12.2026).
        filing_date = ssot.input.filing_date or calculation_date or date.today()
        ssot.limitation_results.filing_date_is_calculation_date = ssot.input.filing_date is None
        if filing_date:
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
            vacation_anchor = min(filter(None, [ssot.total_employment.last_day, filing_date]))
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

            ssot.limitation_results.windows = [ssot_window, ssot_vacation_window]

            # Get employment dates
            employment_start = ssot.total_employment.first_day
            employment_end = ssot.total_employment.last_day
            # A year/month split by the window is divided by employed days only
            # (user decision 10.12.2026: a break between periods counts nowhere)
            employed_ranges = [(ep.start, ep.end) for ep in ssot.input.employment_periods]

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
            if ssot.rights_results.overtime:
                ot_monthly: dict[tuple[int, int], Decimal] = {}
                for mb in ssot.rights_results.overtime.monthly_breakdown:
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
                    full_amount=ssot.rights_results.overtime.total_claim,
                    claimable_amount=total_claimable,
                    excluded_amount=total_excluded,
                    claimable_duration=claimable_dur,
                    excluded_duration=excluded_dur,
                    partial_months=_partial_months(month_details),
                )

            # Holidays - filter by checking each holiday's gregorian_date
            if ssot.rights_results.holidays:
                claimable_dur, excluded_dur = compute_right_durations("general")

                # full_amount is ALWAYS grand_total_claim (before limitation)
                full_amount = ssot.rights_results.holidays.grand_total_claim

                # Filter holidays by date - each holiday is either in or out of the window
                claimable_amount = Decimal("0")

                for year_result in ssot.rights_results.holidays.per_year:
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
                            for ep in ssot.input.employment_periods:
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
                                    pmr.salary_daily for pmr in ssot.period_month_records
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
            if ssot.rights_results.severance and ssot.rights_results.severance.eligible:
                severance = ssot.rights_results.severance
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
            if ssot.rights_results.recreation and ssot.rights_results.recreation.entitled:
                recreation = ssot.rights_results.recreation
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
            if ssot.rights_results.vacation and ssot.rights_results.vacation.entitled:
                vac = ssot.rights_results.vacation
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
                used_total, used_order = _parse_vacation_used_days(ssot.input.right_specific_inputs)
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
            if ssot.rights_results.pension and ssot.rights_results.pension.entitled:
                pension = ssot.rights_results.pension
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
            if ssot.rights_results.training_fund and ssot.rights_results.training_fund.eligible:
                tf = ssot.rights_results.training_fund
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
            if ssot.rights_results.salary_completion and ssot.rights_results.salary_completion.entitled:
                sc = ssot.rights_results.salary_completion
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
            if ssot.rights_results.seniority_bonus and ssot.rights_results.seniority_bonus.entitled:
                sb = ssot.rights_results.seniority_bonus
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
                ar = getattr(ssot.rights_results, right_id)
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
            if ssot.rights_results.travel and ssot.rights_results.travel.grand_total_value > Decimal("0"):
                travel = ssot.rights_results.travel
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
            if ssot.rights_results.meal_allowance and ssot.rights_results.meal_allowance.entitled:
                meal = ssot.rights_results.meal_allowance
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

            ssot.limitation_results.per_right = per_right_results

            # Fill timeline_data
            ssot.limitation_results.timeline_data.employment_start = employment_start
            ssot.limitation_results.timeline_data.employment_end = employment_end
            ssot.limitation_results.timeline_data.filing_date = filing_date

            # Limitation windows for timeline, one per limitation type (limitation/SKILL.md §Display Data Structure)
            ssot.limitation_results.timeline_data.limitation_windows = [ssot_window, ssot_vacation_window]

            # Freeze periods for timeline
            ssot.limitation_results.timeline_data.freeze_periods = [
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
            for ep in ssot.effective_periods:
                work_periods.append(TimelineWorkPeriod(
                    start_date=ep.start,
                    end_date=ep.end,
                    duration=compute_duration(ep.start, ep.end),
                ))
            ssot.limitation_results.timeline_data.work_periods = work_periods

            # Summary
            total_employment_days = ssot.total_employment.worked_duration.days if ssot.total_employment.worked_duration else 0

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

            ssot.limitation_results.timeline_data.summary = TimelineSummary(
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
                ssot.limitation_results.month_fractions = {
                    w.type_id: [MonthFraction(month=m, fraction=f) for m, f in compute_month_fractions(
                        months, w.effective_window_start, filing_date, employed_ranges)]
                    for w in ssot.limitation_results.windows if w.effective_window_start
                }
            delay = compute_wage_delay(
                filing_date,
                [LimFreezePeriod(id=f"f{i}", name=fp.name or "", start_date=fp.start_date, end_date=fp.end_date)
                 for i, fp in enumerate(ssot.limitation_results.timeline_data.freeze_periods)
                 if fp.start_date and fp.end_date],
                ssot.total_employment.last_day,
                _wage_delay_months(ssot),
            )
            ssot.limitation_results.wage_delay = WageDelay(window_start=delay.window_start,
                                                           per_right=delay.per_right)

        # Step 2: Deductions
        rights_amounts = {}
        for right_id, limitation_result in ssot.limitation_results.per_right.items():
            rights_amounts[right_id] = limitation_result.claimable_amount

        # Build deduction overrides from rights that specify them
        deduction_overrides = {}
        if ssot.rights_results.severance and ssot.rights_results.severance.eligible:
            # Severance may have deduction_override (e.g., 0 for PATH A)
            if ssot.rights_results.severance.deduction_override is not None:
                deduction_overrides["severance"] = ssot.rights_results.severance.deduction_override

        deduction_results = apply_all_deductions(
            rights_amounts=rights_amounts,
            deductions=ssot.input.deductions_input,
            deduction_overrides=deduction_overrides if deduction_overrides else None,
        )
        ssot.deduction_results = deduction_results

        # Phase 4 display strings are filled before the summary, which copies the
        # employment durations (otherwise the summary showed empty durations).
        _fill_duration_displays(ssot)

        # Step 3: Claim Summary
        if ssot.limitation_results.per_right or ssot.deduction_results:
            ssot.claim_summary = compute_summary(
                limitation_results=ssot.limitation_results,
                deduction_results=ssot.deduction_results,
                total_employment=ssot.total_employment,
                personal_details=ssot.input.personal_details,
                defendant_details=ssot.input.defendant_details,
                filing_date=filing_date,
            )

        # Monthly hours average stated in the claim (partial month in proportion, 16.12.2026)
        ssot.claim_summary.monthly_hours = compute_monthly_hours_average(
            ssot.month_aggregates, _month_claim_share(ssot, filing_date),
        )

        # =====================================================================
        # Phase 4 - Display formatting
        # =====================================================================
        # (durations were filled before the claim summary above)

        return PipelineResult(success=True, ssot=ssot)

    except PipelineError as e:
        return PipelineResult(success=False, error=e)
    except Exception as e:
        # Wrap unexpected errors (log the traceback: this is a bug, not bad input)
        logger.exception("Unexpected error in pipeline")
        error = PipelineError(
            phase="unknown",
            module="pipeline",
            errors=[
                ValidationError(
                    type="internal_error",
                    message=INTERNAL_ERROR_MESSAGE,
                    details={"exception": str(e)},
                )
            ],
        )
        return PipelineResult(success=False, error=error)


def include_employee_pension_for(inp) -> bool:
    """Whether a net wage's gross-up includes the employee pension share (net-to-gross SKILL,
    user 20.12.2026): only when the payslips were fictitious, unless the alternative
    calculation says "with" / "without"."""
    alt = inp.alternative
    choice = alt.employee_pension if alt else "auto"
    if choice in ("with", "without"):
        return choice == "with"
    cd = inp.claim_document
    payslips = "none" if cd.work_permit == "without" else cd.payslips
    return payslips == "fictitious"
