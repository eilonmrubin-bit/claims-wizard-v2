"""A computed SSOT's JSON → SSOT, for the day/week/month snapshots."""

from decimal import Decimal
from typing import Any

from ..ssot import (
    DailyRecord,
    DaySegment,
    DaySegmentType,
    EffectivePeriod,
    EmploymentGap,
    MonthAggregate,
    NetOrGross,
    PeriodMonthRecord,
    PricingBreakdown,
    SSOT,
    SalaryType,
    SeniorityMethod,
    SeniorityMonthly,
    SeniorityTotals,
    Shift,
    ShiftSegment,
    TotalEmployment,
    Week,
    WeekType,
)
from .read_input import read_ssot_input
from .values import (
    optional_decimal,
    parse_date,
    parse_datetime,
    parse_day_shifts,
    parse_duration,
    parse_time,
    parse_time_range,
)


def parse_month_tuple(val: Any) -> tuple[int, int]:
    if isinstance(val, (list, tuple)) and len(val) == 2:
        return (int(val[0]), int(val[1]))
    return (0, 0)


def parse_effective_period(d: dict) -> EffectivePeriod:
    per_day = None
    if d.get("pattern_per_day"):
        per_day = {int(k): parse_day_shifts(v) for k, v in d["pattern_per_day"].items()}

    daily_overrides = None
    if d.get("pattern_daily_overrides"):
        daily_overrides = {
            parse_date(k): parse_day_shifts(v)
            for k, v in d["pattern_daily_overrides"].items()
        }

    return EffectivePeriod(
        id=d.get("id", ""),
        start=parse_date(d.get("start")),
        end=parse_date(d.get("end")),
        duration=parse_duration(d.get("duration")),
        employment_period_id=d.get("employment_period_id", ""),
        work_pattern_id=d.get("work_pattern_id", ""),
        salary_tier_id=d.get("salary_tier_id", ""),
        pattern_work_days=d.get("pattern_work_days", []),
        pattern_default_shifts=[parse_time_range(s) for s in d.get("pattern_default_shifts", [])],
        pattern_default_breaks=[parse_time_range(b) for b in d.get("pattern_default_breaks", [])],
        pattern_per_day=per_day,
        pattern_daily_overrides=daily_overrides,
        pattern_cycle_six_day_week=d.get("pattern_cycle_six_day_week"),
        pattern_cycle_weekly_hours=(Decimal(str(d["pattern_cycle_weekly_hours"]))
                                    if d.get("pattern_cycle_weekly_hours") is not None else None),
        salary_amount=Decimal(str(d.get("salary_amount", 0))),
        salary_type=SalaryType(d.get("salary_type", "hourly")),
        salary_net_or_gross=NetOrGross(d.get("salary_net_or_gross", "gross")),
        salary_is_global=d.get("salary_is_global"),
        salary_day_hours_basis=d.get("salary_day_hours_basis"),
        salary_absence_deduction=bool(d.get("salary_absence_deduction")),
        salary_absence_divisor_days=(Decimal(str(d["salary_absence_divisor_days"]))
                                     if d.get("salary_absence_divisor_days") not in (None, "") else None),
    )


def parse_daily_record(d: dict) -> DailyRecord:
    day_segments = None
    if d.get("day_segments"):
        day_segments = [
            DaySegment(
                start=parse_time(seg.get("start")),
                end=parse_time(seg.get("end")),
                type=DaySegmentType(seg.get("type", "regular")),
            )
            for seg in d["day_segments"]
        ]

    return DailyRecord(
        date=parse_date(d.get("date")),
        effective_period_id=d.get("effective_period_id", ""),
        day_of_week=d.get("day_of_week", 0),
        is_work_day=d.get("is_work_day", False),
        is_rest_day=d.get("is_rest_day", False),
        shift_templates=[parse_time_range(s) for s in d.get("shift_templates", [])],
        break_templates=[parse_time_range(b) for b in d.get("break_templates", [])],
        day_segments=day_segments,
        holiday_name=d.get("holiday_name"),
        holiday_eve_name=d.get("holiday_eve_name"),
        holiday_eve_pattern_hours=(Decimal(str(d["holiday_eve_pattern_hours"]))
                                   if d.get("holiday_eve_pattern_hours") is not None else None),
        holiday_pattern_hours=Decimal(str(d.get("holiday_pattern_hours", 0))),
    )


def parse_shift(d: dict) -> Shift:
    segments = [
        ShiftSegment(
            start=parse_datetime(seg.get("start")),
            end=parse_datetime(seg.get("end")),
        )
        for seg in d.get("segments", [])
    ]

    breaks = [
        ShiftSegment(
            start=parse_datetime(b.get("start")),
            end=parse_datetime(b.get("end")),
        )
        for b in d.get("breaks", [])
    ]

    pricing_breakdown = None
    if d.get("pricing_breakdown"):
        pricing_breakdown = [
            PricingBreakdown(
                hours=Decimal(str(pb.get("hours", 0))),
                tier=pb.get("tier", 0),
                in_rest=pb.get("in_rest", False),
                rate_multiplier=Decimal(str(pb.get("rate_multiplier", 1))),
                claim_multiplier=Decimal(str(pb.get("claim_multiplier", 0))),
                hourly_wage=Decimal(str(pb.get("hourly_wage", 0))),
                claim_amount=Decimal(str(pb.get("claim_amount", 0))),
            )
            for pb in d["pricing_breakdown"]
        ]

    return Shift(
        id=d.get("id", ""),
        date=parse_date(d.get("date")),
        shift_index=d.get("shift_index", 0),
        effective_period_id=d.get("effective_period_id", ""),
        start=parse_datetime(d.get("start")),
        end=parse_datetime(d.get("end")),
        segments=segments,
        breaks=breaks,
        net_hours=Decimal(str(d.get("net_hours", 0))),
        assigned_day=parse_date(d.get("assigned_day")),
        assigned_week=d.get("assigned_week", ""),
        assigned_month=tuple(d["assigned_month"]) if d.get("assigned_month") else None,
        threshold=Decimal(str(d.get("threshold", 0))),
        threshold_reason=d.get("threshold_reason", ""),
        regular_hours=Decimal(str(d.get("regular_hours", 0))),
        ot_tier1_hours=Decimal(str(d.get("ot_tier1_hours", 0))),
        ot_tier2_hours=Decimal(str(d.get("ot_tier2_hours", 0))),
        daily_ot_hours=Decimal(str(d.get("daily_ot_hours", 0))),
        weekly_ot_hours=Decimal(str(d.get("weekly_ot_hours", 0))),
        rest_window_regular_hours=Decimal(str(d.get("rest_window_regular_hours", 0))),
        rest_window_ot_tier1_hours=Decimal(str(d.get("rest_window_ot_tier1_hours", 0))),
        rest_window_ot_tier2_hours=Decimal(str(d.get("rest_window_ot_tier2_hours", 0))),
        non_rest_regular_hours=Decimal(str(d.get("non_rest_regular_hours", 0))),
        non_rest_ot_tier1_hours=Decimal(str(d.get("non_rest_ot_tier1_hours", 0))),
        non_rest_ot_tier2_hours=Decimal(str(d.get("non_rest_ot_tier2_hours", 0))),
        claim_amount=Decimal(str(d.get("claim_amount", 0))) if d.get("claim_amount") is not None else None,
        pricing_breakdown=pricing_breakdown,
    )


def parse_week(d: dict) -> Week:
    return Week(
        id=d.get("id", ""),
        year=d.get("year", 0),
        week_number=d.get("week_number", 0),
        start_date=parse_date(d.get("start_date")),
        end_date=parse_date(d.get("end_date")),
        distinct_work_days=d.get("distinct_work_days", 0),
        week_type=WeekType(d.get("week_type", 5)),
        total_regular_hours=Decimal(str(d.get("total_regular_hours", 0))),
        weekly_ot_hours=Decimal(str(d.get("weekly_ot_hours", 0))),
        weekly_threshold=Decimal(str(d.get("weekly_threshold", 42))),
        rest_window_start=parse_datetime(d.get("rest_window_start")),
        rest_window_end=parse_datetime(d.get("rest_window_end")),
        rest_window_work_hours=Decimal(str(d.get("rest_window_work_hours", 0))),
        saturday_night_hours=Decimal(str(d.get("saturday_night_hours", 0))),
        is_partial=d.get("is_partial", False),
        partial_reason=d.get("partial_reason"),
        partial_detail=d.get("partial_detail"),
    )


def parse_period_month_record(d: dict) -> PeriodMonthRecord:
    return PeriodMonthRecord(
        effective_period_id=d.get("effective_period_id", ""),
        month=parse_month_tuple(d.get("month", [0, 0])),
        work_days_count=d.get("work_days_count", 0),
        shifts_count=d.get("shifts_count", 0),
        total_regular_hours=Decimal(str(d.get("total_regular_hours", 0))),
        total_ot_hours=Decimal(str(d.get("total_ot_hours", 0))),
        avg_regular_hours_per_day=Decimal(str(d.get("avg_regular_hours_per_day", 0))),
        avg_regular_hours_per_shift=Decimal(str(d.get("avg_regular_hours_per_shift", 0))),
        salary_input_amount=Decimal(str(d.get("salary_input_amount", 0))),
        salary_input_type=SalaryType(d.get("salary_input_type", "hourly")),
        salary_input_net_or_gross=NetOrGross(d.get("salary_input_net_or_gross", "gross")),
        salary_gross_amount=Decimal(str(d.get("salary_gross_amount", 0))),
        net_monthly_basis=optional_decimal(d.get("net_monthly_basis")),
        gross_monthly_basis=optional_decimal(d.get("gross_monthly_basis")),
        net_to_gross_ratio=optional_decimal(d.get("net_to_gross_ratio")),
        net_to_gross=d.get("net_to_gross"),
        net_to_gross_method=d.get("net_to_gross_method"),
        minimum_wage_value=Decimal(str(d.get("minimum_wage_value", 0))),
        minimum_wage_type=d.get("minimum_wage_type", ""),
        minimum_applied=d.get("minimum_applied", False),
        minimum_gap=Decimal(str(d.get("minimum_gap", 0))),
        minimum_source=d.get("minimum_source") or "national",
        minimum_youth_factor=optional_decimal(d.get("minimum_youth_factor")),
        minimum_youth_parts=d.get("minimum_youth_parts"),
        effective_amount=Decimal(str(d.get("effective_amount", 0))),
        salary_hourly=Decimal(str(d.get("salary_hourly", 0))),
        salary_daily=Decimal(str(d.get("salary_daily", 0))),
        salary_monthly=Decimal(str(d.get("salary_monthly", 0))),
        seniority_supplement=Decimal(str(d.get("seniority_supplement") or 0)),
        family_supplement=Decimal(str(d.get("family_supplement") or 0)),
    )


def parse_month_aggregate(d: dict) -> MonthAggregate:
    return MonthAggregate(
        month=parse_month_tuple(d.get("month", [0, 0])),
        total_regular_hours=Decimal(str(d.get("total_regular_hours", 0))),
        total_ot_hours=Decimal(str(d.get("total_ot_hours", 0))),
        total_work_days=d.get("total_work_days", 0),
        total_shifts=d.get("total_shifts", 0),
        full_time_weekly_hours=Decimal(str(d.get("full_time_weekly_hours", 42))),
        pattern_weekly_hours=Decimal(str(d.get("pattern_weekly_hours", 0))),
        employed_days=d.get("employed_days", 0),
        days_in_month=d.get("days_in_month", 0),
        raw_scope=Decimal(str(d.get("raw_scope", 0))),
        job_scope=Decimal(str(d.get("job_scope", 0))),
    )


def parse_seniority_monthly(d: dict) -> SeniorityMonthly:
    return SeniorityMonthly(
        month=parse_month_tuple(d.get("month", [0, 0])),
        worked=d.get("worked", False),
        at_defendant_cumulative=d.get("at_defendant_cumulative", 0),
        at_defendant_years_cumulative=Decimal(str(d.get("at_defendant_years_cumulative", 0))),
        total_industry_cumulative=d.get("total_industry_cumulative", 0),
        total_industry_years_cumulative=Decimal(str(d.get("total_industry_years_cumulative", 0))),
    )


def parse_employment_gap(d: dict) -> EmploymentGap:
    return EmploymentGap(
        start=parse_date(d.get("start")),
        end=parse_date(d.get("end")),
        duration=parse_duration(d.get("duration")),
        before_period_id=d.get("before_period_id", ""),
        after_period_id=d.get("after_period_id", ""),
    )


def parse_total_employment(d: dict | None) -> TotalEmployment:
    if d is None:
        return TotalEmployment()
    return TotalEmployment(
        first_day=parse_date(d.get("first_day")),
        last_day=parse_date(d.get("last_day")),
        total_duration=parse_duration(d.get("total_duration")),
        worked_duration=parse_duration(d.get("worked_duration")),
        gap_duration=parse_duration(d.get("gap_duration")),
        periods_count=d.get("periods_count", 0),
        gaps_count=d.get("gaps_count", 0),
    )


def parse_seniority_totals(d: dict | None) -> SeniorityTotals:
    if d is None:
        return SeniorityTotals()
    return SeniorityTotals(
        input_method=SeniorityMethod(d.get("input_method", "prior_plus_pattern")),
        prior_seniority_months=d.get("prior_seniority_months", 0),
        at_defendant_months=d.get("at_defendant_months", 0),
        at_defendant_years=Decimal(str(d.get("at_defendant_years", 0))),
        total_industry_months=d.get("total_industry_months", 0),
        total_industry_years=Decimal(str(d.get("total_industry_years", 0))),
    )


def read_ssot(data: dict[str, Any]) -> SSOT:
    """SSOT from a dict: only the layers the snapshot functions use."""
    # Build the SSOT
    ssot = SSOT()

    # Layer 0 - Input
    if data.get("input"):
        ssot.input = read_ssot_input(data["input"])

    # Layer 1 - Weaver output
    ssot.effective_periods = [
        parse_effective_period(ep) for ep in data.get("effective_periods", [])
    ]
    ssot.employment_gaps = [
        parse_employment_gap(g) for g in data.get("employment_gaps", [])
    ]
    ssot.total_employment = parse_total_employment(data.get("total_employment"))

    # Layer 2 - Daily records and shifts
    ssot.daily_records = [
        parse_daily_record(dr) for dr in data.get("daily_records", [])
    ]
    ssot.shifts = [
        parse_shift(s) for s in data.get("shifts", [])
    ]
    ssot.weeks = [
        parse_week(w) for w in data.get("weeks", [])
    ]

    # Layer 3 - Period×Month records
    ssot.period_month_records = [
        parse_period_month_record(pmr) for pmr in data.get("period_month_records", [])
    ]

    # Layer 4 - Monthly aggregates and seniority
    ssot.month_aggregates = [
        parse_month_aggregate(ma) for ma in data.get("month_aggregates", [])
    ]
    ssot.seniority_monthly = [
        parse_seniority_monthly(sm) for sm in data.get("seniority_monthly", [])
    ]
    ssot.seniority_totals = parse_seniority_totals(data.get("seniority_totals"))

    return ssot
