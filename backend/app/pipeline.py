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
    HolidayTempPayMonth,
    MealAllowanceData,
    SSOT,
    SSOTInput,
    OvertimeResult,
    OvertimeMonthlyBreakdown,
    WeekType,
    SalaryType,
    SeniorityMonthly,
    SeniorityBonusResult,
    TravelData,
    NetOrGross,
    PatternType,
)
from .errors import PipelineError, PipelineResult, ValidationError

from .modules.input_normalization import normalize as normalize_input
from .modules.pattern_translator import translate as translate_patterns
from .modules.weaver.orchestrator import run_weaver
from .modules.presentation import compute_presentation
from .modules.unlawful_deductions import compute_unlawful_deductions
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
from .utils.age import date_of_age, worker_birthday
from .utils.employment_breaks import is_near_year, reset_dates
from .modules.seniority import (
    apply_employer_seniority_resets,
    compute_seniority_method_a,
    compute_seniority_method_b,
    SeniorityMethod,
)
from .modules.holidays import add_temp_worker_pay, calculate_all_years, get_industry_rules, is_worked_holiday
from .utils.pmr_weights import compute_pmr_weights
from .modules.limitation import (
    filter_period_by_window,
)
from .modules.limitation_apply import apply_limitation
from .modules.deductions import apply_all_deductions
from .modules.summary import compute_summary
from .modules.monthly_hours import compute_monthly_hours_average
from .modules.overtime.alternatives import ALTERNATIVE_DAILY_THRESHOLD, apply_alternative_pricing
from .modules.severance import compute_severance
from .modules.recreation import compute_recreation
from .modules.vacation import compute_vacation
from .modules.pension import compute_pension
from .utils.pension_eligibility import PensionEligibility, compute_pension_eligibility
from .modules.training_fund import compute_training_fund
from .modules.travel import compute_travel
from .modules.travel_time import compute_travel_time
from .modules.travel_cost import FARE_INDUSTRIES, capped, cost_below_cap, day_costs, missing_details
from .modules.salary_completion import compute_salary_completion, paid_holiday_hours
from .modules.seniority_bonus import compute_seniority_bonus
from .modules.wage_supplements import compute_wage_supplements
from .modules.industry_allowances import compute_industry_allowance
from .modules.daily_meals import compute_daily_meals
from .modules.shift_supplement import compute_shift_supplement
from .modules.lodging_demand import lodging_demand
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


def _near_year_dismissal(ssot: SSOT) -> bool:
    """Fired after 11 months or more but less than a year in the last continuous employment:
    the §3 presumption (dismissed to avoid the rights of a full year; user, 17.12.2026)."""
    from .ssot import TerminationReason
    if ssot.input.termination_reason != TerminationReason.FIRED or not ssot.input.employment_periods:
        return False
    return is_near_year(ssot.input.employment_periods)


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
        birth_date=inp.personal_details.birth_date if inp.personal_details else None,
        gender=gender,
    )


def _ot_config_from_settings(industry: str | None = None, birthday: date | None = None,
                             threshold_5day: Decimal | None = None) -> OTConfig:
    """Build the OT config from settings.json (ot_config section).

    An industry order can change a threshold (ot_config.industry_overrides,
    overtime/SKILL.md §Industry Overrides): halls night shift = 6 hours (halls order §16, §22),
    wood and metal (over 20 workers) day = 8 hours, metal rest day = 200%, agriculture and gardening rest day = 175% and Friday = 150%. No industry:
    the law's own values, which is what the daily wage conversion uses in every industry.
    threshold_5day: the alternative calculation's daily threshold instead of the law's. An
    order that sets its own day, and a worker under 18, keep theirs.
    """
    settings = get_static_data().settings
    cfg = settings.ot_config
    values = dict(
        weekly_cap=cfg.weekly_cap,
        threshold_5day=threshold_5day or cfg.threshold_5day,
        threshold_6day=cfg.threshold_6day,
        threshold_eve_rest=cfg.threshold_eve_rest,
        threshold_night=cfg.threshold_night,
        tier1_max_hours=cfg.tier1_max_hours,
    )
    order = settings.ot_industry_overrides.get(industry, {}) if industry else {}
    adult = OTConfig(**{**values, **order})
    if birthday is None or not settings.ot_youth_overrides:
        return adult
    # A worker under 18 (overtime/SKILL.md §Under 18); an order that shortens the day still applies
    youth = {**values, **settings.ot_youth_overrides}
    youth.update({k: min(v, youth[k]) if k in youth else v for k, v in order.items()})
    return dataclass_replace(adult, youth=OTConfig(**youth), adult_from=date_of_age(birthday, 18))

# A split work day (two separate shifts on one date) gets travel twice (halls order §60)
SPLIT_DAY_TRAVEL_INDUSTRIES = ("halls",)
# "היכן לן העובד" answers where every work day is a travel day despite lodging periods
# (user, 12.12.2026: "כל עוד לא לן באתר העבודה - יש לשלם נסיעות"). "home" also drops the
# lodging periods from the calculation altogether (modules/input_normalization.py).
NO_TRAVEL_REDUCTION_PLACES = ("home", "employer_apartment", "own_apartment")
# ... and where lodging nights give no אש"ל (user, 12.12.2026: "בלינה בדירת הנתבעת כן, בשלו לא")
NO_MEAL_ALLOWANCE_PLACES = ("home", "own_apartment")


def _actual_fare_used(travel: TravelData, static_data) -> bool:
    """The entered fare is the rate of at least one travel day (above the general rate then)."""
    return travel.industry in FARE_INDUSTRIES and any(
        m.claim_amount > m.travel_days * static_data.get_travel_rate(travel.industry, travel.distance_km, date(*m.month, 1))
        for m in travel.monthly_breakdown)


def _remove_holidays_from_pattern(daily_records, is_worked=None, may_day: bool = False) -> list:
    """Holidays that fall on a pattern work day are not worked, except those that
    is_worked(holiday_id, year) names: a worked holiday keeps its shifts.

    The day keeps is_work_day (the weekly pattern, weaver/SKILL.md) but loses its shift
    templates, so no shift, overtime or travel day is created for it. Its net pattern hours
    are kept in holiday_pattern_hours (paid; counted in job scope). Returns the list shown
    to the user.
    """
    from .ssot import PatternHoliday
    from .modules.holidays import HOLIDAY_NAMES, MAY_DAY_NAME
    from .modules.salary_conversion import _time_diff_hours

    if not daily_records:
        return []
    static_data = get_static_data()
    years = {dr.date.year for dr in daily_records}
    holiday_by_date = {
        h.gregorian_date: HOLIDAY_NAMES.get(h.holiday_id, h.holiday_id)
        for y in years for h in static_data.get_holiday_dates(y)
        if is_worked is None or not is_worked(h.holiday_id, h.gregorian_date.year)
    }
    if may_day:  # wood up to 20 workers: a paid holiday like the others (holidays/SKILL.md)
        # Independence Day on 1 May: that day follows the mark of Independence Day
        listed = {h.gregorian_date for y in years for h in static_data.get_holiday_dates(y)}
        holiday_by_date |= {date(y, 5, 1): MAY_DAY_NAME for y in years
                            if date(y, 5, 1) not in listed and (is_worked is None or not is_worked("may_day", y))}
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
    renovation = bool(ssot.input.is_renovation_worker)

    def get(month):
        s = start_of.get(month)
        if s is None:
            return None
        since = (s.at_defendant_cumulative - first_2025.at_defendant_cumulative) if first_2025 else 0
        at_2025 = first_2025.total_industry_cumulative if first_2025 else None
        return construction_tariff(date(month[0], month[1], 1), s.total_industry_cumulative,
                                   at_2025, max(0, since), foreman, renovation)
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


def _spouse_status(ssot) -> str | None:
    return ((ssot.input.right_specific_inputs or {}).get("family_allowance") or {}).get("spouse_status")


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


def _hourly_at_end(ssot: SSOT):
    """Whether the worker was paid by the hour at the end of a work year (cleaning §11(ה): his recreation is
    paid with every wage, so its limitation goes month by month)."""
    def at_end(start: date, end: date) -> bool:
        rows = [r for r in ssot.period_month_records if (start.year, start.month) <= r.month <= (end.year, end.month)]
        return bool(rows) and max(rows, key=lambda r: r.month).salary_input_type == SalaryType.HOURLY

    return at_end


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
            first, last, Decimal("1"), window.claim_start, filing_date, employed_ranges,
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


def _parse_deposit_periods(right_specific_inputs: dict | None) -> list[tuple[date, date]]:
    """right_specific_inputs["severance"]["deposit_periods"]: the periods in which the employer deposited
    severance contributions (severance/SKILL.md §Section 14 by Deposit Periods). [] = not entered."""
    rows = ((right_specific_inputs or {}).get("severance") or {}).get("deposit_periods") or []
    dated = [(date.fromisoformat(str(r["start"])[:10]), date.fromisoformat(str(r["end"])[:10]))
             for r in rows if r.get("start") and r.get("end")]
    return [(start, end) for start, end in dated if start <= end]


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
    # Hours and shift counts per month, keyed like the claim totals (the shift's month)
    month_hours: dict[tuple[int, int], list] = {}
    for sh in shifts:
        if sh.assigned_day is None or sh.claim_amount is None:
            continue
        key = sh.month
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

        # Step 0a: Input normalization
        ssot.input, ssot.input_normalizations = normalize_input(ssot.input, calculation_date or date.today())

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
            # on it (default no, user decision 12.12.2026; by holiday and year, 24.12.2026)
            inp = ssot.input
            ssot.pattern_holidays = _remove_holidays_from_pattern(
                ssot.daily_records,
                lambda holiday_id, year: is_worked_holiday(
                    holiday_id, year, inp.worked_on_holidays, inp.worked_holidays, inp.worked_holiday_exceptions),
                may_day=get_industry_rules(inp.industry).may_day,
            )

        # Step 2: OT stages 1-7
        alt = ssot.input.alternative
        if ssot.daily_records:
            assumed = {s.id for s in ssot.input.pattern_sources or [] if s.type == PatternType.STATISTICAL}
            ot_result = run_overtime_stages_1_to_7(
                daily_records=ssot.daily_records,
                rest_day=ssot.input.rest_day,
                district=ssot.input.district,
                config=_ot_config_from_settings(ssot.input.industry, worker_birthday(
                    ssot.input.personal_details.birth_year, ssot.input.personal_details.birth_date)
                    if ssot.input.personal_details else None,
                    # detection only: the hours a daily wage pays for (steps 4, 8) stay the law's
                    threshold_5day=ALTERNATIVE_DAILY_THRESHOLD if alt and alt.daily_threshold == "nine" else None),
                holiday_windows=get_holiday_windows(
                    min(dr.date for dr in ssot.daily_records),
                    max(dr.date for dr in ssot.daily_records),
                    ssot.input.district,
                    ssot.input.rest_day,
                ),
                same_work={ep.id: None if ep.work_pattern_id in assumed else (
                    ep.salary_amount, ep.salary_type, ep.salary_net_or_gross, ep.salary_is_global,
                    ep.salary_day_hours_basis) for ep in ssot.effective_periods},
                rest_hours_notice=ssot.input.rest_hours_notice,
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
        net_as_gross = bool(alt and alt.net_as_gross)
        with_pension = include_employee_pension_for(ssot.input)
        if ssot.period_month_records and ssot.effective_periods:
            # Build lookup for effective_period by id
            ep_lookup = {ep.id: ep for ep in ssot.effective_periods}
            birthday = worker_birthday(ssot.input.personal_details.birth_year, ssot.input.personal_details.birth_date)
            # the full day a daily wage pays for is the law's in every industry (overtime SKILL)
            ot_cfg = _ot_config_from_settings(None, birthday)
            youth_full_day = ot_cfg.youth.threshold_5day if ot_cfg.youth else None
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
                        birthday=birthday,
                        youth_full_day=youth_full_day,
                    )
                    pmr.salary_input_net_or_gross = ep.salary_net_or_gross  # as entered

        # Step 5b: Job Scope
        if ssot.month_aggregates:
            run_job_scope(ssot.month_aggregates, ssot.daily_records, ssot.effective_periods,
                          pattern_scopes, full_week)

        # =====================================================================
        # Phase 2 - Rights Calculation
        # =====================================================================

        # The order's seniority bonus and family allowance: part of the regular wage of overtime,
        # severance and pension, so they come before the pricing (seniority-bonus/SKILL.md §In the base of other
        # rights). Computed also when the claim is switched off: due and paid, it is still in the base
        seniority_bonus_due = None
        if ssot.period_month_records and ssot.month_aggregates:
            bonus_args = dict(
                industry=ssot.input.industry,
                config=get_static_data().settings.seniority_bonus_config.get(ssot.input.industry),
                period_month_records=ssot.period_month_records,
                month_aggregates=ssot.month_aggregates,
                seniority_at_month_start=_seniority_at_month_start(ssot.seniority_monthly or []),
                minimum_wage_monthly=lambda m: get_static_data().get_minimum_wage(m).monthly,
            )
            seniority_bonus_due = compute_seniority_bonus(**bonus_args)
            family_config = (get_static_data().settings.industry_allowances_config.get("family_allowance") or {}).get(ssot.input.industry)
            spouse = _spouse_status(ssot)
            supplements = compute_wage_supplements(
                seniority_bonus=compute_seniority_bonus(**bonus_args, keep_idle_months=True),
                family_allowance=compute_industry_allowance(
                    right_id="family_allowance", industry=ssot.input.industry, config=family_config,
                    period_month_records=ssot.period_month_records, month_aggregates=ssot.month_aggregates,
                    spouse_status=spouse, keep_idle_months=True),
                family_amounts=(family_config or {}).get(spouse or "") or {},
                period_month_records=ssot.period_month_records,
            )
            for pmr in ssot.period_month_records:
                if found := supplements.get((pmr.effective_period_id, pmr.month)):
                    pmr.seniority_supplement, pmr.family_supplement = found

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
                youth_full_day=youth_full_day,
                adult_from=ot_cfg.adult_from,
                config=_ot_config_from_settings(ssot.input.industry),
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
                """A week cut by the start or the end of the employment (or by a break) goes by the
                nearest whole week, up to four weeks away (user, 25.12.2026)."""
                sunday = d - timedelta(days=(d.weekday() + 1) % 7)
                week = own = [daily_lookup.get(sunday + timedelta(days=i)) for i in range(7)]
                if not all(own):
                    near = ([daily_lookup.get(sunday + timedelta(days=7 * k * side + i)) for i in range(7)]
                            for k in range(1, 5) for side in (1, -1))
                    week = next((w for w in near if all(w)), own)
                days = max(sum(1 for dr in w if dr and is_pattern_work_day(dr)) for w in (own, week))
                return WeekType.SIX_DAY if days > 5 else WeekType.FIVE_DAY

            def is_seven_day_week(d: date) -> bool:
                """All seven days of the holiday's week are work days by the pattern. A week cut by
                the start or the end of the employment: the nearest whole week, next first."""
                sunday = d - timedelta(days=(d.weekday() + 1) % 7)
                for shift in (0, 7, -7):
                    week = [daily_lookup.get(sunday + timedelta(days=shift + i)) for i in range(7)]
                    if all(week):
                        return all(is_pattern_work_day(dr) for dr in week)
                return False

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

            # The periods on a monthly wage, where the order gives the day of choice to a worker
            # paid by the day only (user decision 26.12.2026)
            no_extra_day = {ep.id for ep in ssot.effective_periods
                            if hol_rules.extra_day_daily_only and ep.salary_type == SalaryType.MONTHLY}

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
                    if pmr.effective_period_id in no_extra_day:
                        continue
                    if pmr.month[0] == year and pmr.salary_daily > max_salary:
                        max_salary = pmr.salary_daily
                return max_salary

            def is_employed_in_year(year: int) -> bool:
                # Election day: employed in the year after passing the seniority gate
                return any(dr.date.year == year and not is_before_seniority(dr.date)
                           and dr.effective_period_id not in no_extra_day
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
                is_seven_day_week=is_seven_day_week,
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
                    h.in_monthly_wage = is_monthly_excluded(h.gregorian_date)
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
                full_waived_year=ssot.input.claim_document.no_prior_notice is not False,
                temp_months=rec_cfg.temp_months,
                payment_months=rec_cfg.payment_months,
                paid_monthly=_hourly_at_end(ssot) if rec_cfg.hourly_paid_monthly else None,
            )
            if rec_cfg.temp_months and rec_cfg.temp_pay_rate:
                # Agriculture/gardening §32(ד): a share of the wage for the temporary months
                for m, wage in sorted(_monthly_wages(ssot).items()):
                    if not any((start.year, start.month) <= m and date(*m, 1) < permanent
                               for start, permanent in recreation_result.temp_periods):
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
                deposit_periods=_parse_deposit_periods(ssot.input.right_specific_inputs),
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
                birthday=worker_birthday(ssot.input.personal_details.birth_year, ssot.input.personal_details.birth_date)
                if ssot.input.personal_details else None,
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
                shifts=ssot.shifts or [],
                right_enabled=ssot.input.right_toggles.get("salary_completion", {}).get("enabled", True),
                base_treated_as_paid=bool(alt and alt.claim_scope == "premium_only"),
                holiday_hours=paid_holiday_hours(
                    ssot.pattern_holidays, ssot.effective_periods, ot_cfg.threshold_5day, ot_cfg.threshold_6day,
                    youth_full_day, ot_cfg.adult_from) if ssot.effective_periods else None,
            )

        # Seniority bonus by the industry order (seniority-bonus/SKILL.md)
        if ssot.period_month_records and ssot.month_aggregates:
            ssot.rights_results.seniority_bonus = (
                seniority_bonus_due if _right_enabled(ssot, "seniority_bonus")
                else SeniorityBonusResult(industry=ssot.input.industry))
            # Industry allowances: annual grant, meal money, family allowance (industry-bonuses/SKILL.md)
            allow_cfg = get_static_data().settings.industry_allowances_config
            spouse = _spouse_status(ssot)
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

        # Unlawful deductions: the permit cost deducted from the wage (unlawful-deductions/SKILL.md)
        ssot.rights_results.unlawful_deductions = compute_unlawful_deductions(
            ssot.input.claim_document.permit_deduction if ssot.input.claim_document else None,
            [(ep.start, ep.end) for ep in ssot.input.employment_periods if ep.start and ep.end])

        # Travel
        travel_due_by_month = None  # what is due, claimed or not
        if ssot.weeks and ssot.shifts:
            static_data = get_static_data()
            travel_enabled = ssot.input.right_toggles.get("travel", {}).get("enabled", True)

            # Travel is reduced by lodging only when the worker slept at the work site; at home
            # or in an apartment every work day is a travel day (user, 12.12.2026). Not stated
            # (saved clients) = as before, the lodging periods reduce travel. Every industry: only
            # trips actually made are due (user, 24.12.2026).
            lodging_place = ssot.input.claim_document.lodging_place
            travel_lodging = None if lodging_place in NO_TRAVEL_REDUCTION_PLACES else ssot.input.lodging_input
            costs = day_costs(ssot.input.travel_daily_fare, ssot.input.claim_document.home_travel_cost,
                              on_site=bool(travel_lodging and travel_lodging.periods))
            trips: dict[date, int] = {}  # the one-way trips of each date, for the travel time
            travel_result = compute_travel(
                industry=ssot.input.industry,
                travel_distance_km=ssot.input.travel_distance_km,
                lodging_input=travel_lodging,
                weeks=ssot.weeks,
                shifts=ssot.shifts,
                get_travel_rate=capped(static_data.get_travel_rate, costs[0]),
                get_trip_rate=capped(static_data.get_travel_rate, costs[1]),
                right_enabled=True,
                split_day_double=ssot.input.industry in SPLIT_DAY_TRAVEL_INDUSTRIES,
                is_employed=lambda d: any(p.start <= d <= p.end for p in ssot.input.employment_periods if p.start and p.end),
                trips=trips,
            )
            travel_due_by_month = {mb.month: mb.claim_amount for mb in travel_result.monthly_breakdown}
            if not travel_enabled:  # due and paid: only the cleaning pension base needs it
                travel_result = TravelData(industry=ssot.input.industry)
            travel_result.actual_fare = _actual_fare_used(travel_result, static_data)
            if travel_enabled:
                travel_result.cost_day, travel_result.cost_one_way = costs
                travel_result.missing_details = missing_details(
                    travel_result, *costs, ssot.input.travel_route,
                    lodging_missing=lodging_place == "sites" and not (travel_lodging and travel_lodging.periods))
                travel_result.cost_below_cap = cost_below_cap(travel_result, static_data.get_travel_rate)
            ssot.rights_results.travel = travel_result

            # A renovation worker's travel time beyond 50 km each way (travel/SKILL.md §Travel Time)
            if ssot.input.industry == "construction":
                ssot.rights_results.travel_time = compute_travel_time(
                    config=get_static_data().settings.travel_time_config.get("construction"),
                    renovation_worker=ssot.input.is_renovation_worker,
                    sites=ssot.input.work_sites,
                    trips=trips,
                    shifts=ssot.shifts,
                    hourly={(p.month, p.effective_period_id): p.salary_hourly for p in ssot.period_month_records or []},
                    right_enabled=_right_enabled(ssot, "travel_time"),
                )

        # Pension (after travel: cleaning §9(b) adds 5% on the travel allowance)
        if ssot.period_month_records and ssot.month_aggregates:
            pension_result = compute_pension(
                period_month_records=ssot.period_month_records,
                month_aggregates=ssot.month_aggregates,
                industry=ssot.input.industry,
                right_toggles=ssot.input.right_toggles or {},
                shifts=ssot.shifts,
                recreation_annual_by_month=_recreation_annual_by_month(ssot, recreation_for_other_rights),
                travel_by_month=travel_due_by_month,
                seniority_bonus_by_month=_seniority_bonus_by_month(seniority_bonus_due),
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
            if meal_result.entitled:
                # the employer's demand to sleep there, or the circumstances that stand for it (§3.2)
                demand = lodging_demand(ssot.input.claim_document, ssot.input.travel_distance_km,
                                        ssot.shifts or [], ssot.input.lodging_input)
                if demand.basis is None:
                    meal_result = MealAllowanceData(industry=ssot.input.industry, not_entitled_reason=demand.reason)
                meal_result.demand_basis = demand.basis
                meal_result.no_transport = demand.no_transport
                meal_result.late_finish = demand.late_finish
                meal_result.far_from_home = demand.far_from_home
            ssot.rights_results.meal_allowance = meal_result

        # A renovation worker's meals for each work day (meal-allowance/SKILL.md §14), after the
        # lodging nights: a day whose night is claimed is not counted again
        if ssot.input.industry == "construction" and ssot.period_month_records:
            lodged = ssot.rights_results.meal_allowance
            ssot.rights_results.daily_meals = compute_daily_meals(
                config=(get_static_data().settings.industry_allowances_config.get("daily_meals") or {}).get("construction"),
                renovation_worker=ssot.input.is_renovation_worker,
                employer_meal_days=ssot.input.employer_meal_days or 0,
                shifts=ssot.shifts or [],
                nights={mb.month: mb.nights for mb in lodged.monthly_breakdown} if lodged and lodged.entitled else {},
                right_enabled=_right_enabled(ssot, "daily_meals"),
            )

        # The shifts of a metal plant with more than 20 workers (industry-bonuses/SKILL.md §5)
        if ssot.period_month_records:
            ssot.rights_results.shift_supplement = compute_shift_supplement(
                industry=ssot.input.industry,
                config=(get_static_data().settings.industry_allowances_config.get("shift_supplement") or {}).get(ssot.input.industry),
                shift_work=((ssot.input.right_specific_inputs or {}).get("industry") or {}).get("shift_work") is True,
                shifts=ssot.shifts or [],
                period_month_records=ssot.period_month_records,
                right_enabled=_right_enabled(ssot, "shift_supplement"),
            )

        # The alternative calculation: overtime re-priced by the chosen options, after every
        # other right read the legal pricing (cleaning severance, salary completion)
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
            used_total, used_order = _parse_vacation_used_days(ssot.input.right_specific_inputs)
            lim = apply_limitation(
                ssot.input, ssot.total_employment, ssot.effective_periods, ssot.period_month_records,
                ssot.rights_results, filing_date, used_total, used_order,
                [tuple(m.month) for m in ssot.month_aggregates or []],
            )
            ssot.limitation_results.windows = lim.limitation_results.windows
            ssot.limitation_results.per_right = lim.limitation_results.per_right
            ssot.limitation_results.timeline_data = lim.limitation_results.timeline_data
            ssot.limitation_results.month_fractions = lim.limitation_results.month_fractions
            ssot.limitation_results.wage_delay = lim.limitation_results.wage_delay
            # Display fields the limitation fills on the rights' years (claimed part per year)
            ssot.rights_results.holidays = lim.holidays
            ssot.rights_results.recreation = lim.recreation
            ssot.rights_results.vacation = lim.vacation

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

        # Step 4: Presentation (layer 8): the lines and facts the claim, the appendix and the
        # results show (docs/skills/presentation/SKILL.md)
        ssot.presentation = compute_presentation(
            ssot.input, ssot.period_month_records, ssot.month_aggregates, ssot.rights_results,
            ssot.limitation_results, ssot.deduction_results, ssot.claim_summary,
            shifts=ssot.shifts, effective_periods=ssot.effective_periods,
            total_employment=ssot.total_employment,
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
    return inp.claim_document.payslips == "fictitious"
