"""The /calculate request (the form's JSON) → SSOTInput, as entered.

No legal rule here: those are the pipeline's first step (modules/input_normalization.py).
"""

from decimal import Decimal
from typing import Any

from ..modules.net_to_gross import WORKER_STATUSES
from ..ssot import (
    AlternativeInput,
    CaseMetadata,
    District,
    EmploymentPeriod,
    HolidayEveWork,
    HolidayWorkException,
    LodgingInput,
    LodgingPeriod,
    NetOrGross,
    PatternLevelB,
    PatternType,
    PersonalDetails,
    RestDay,
    SSOTInput,
    SalaryTier,
    SalaryType,
    SeniorityInput,
    SeniorityMethod,
    TerminationReason,
    TrainingFundTier,
    VisitGroup,
    WeekPatternB,
    WorkPattern,
    WORK_SITE_ORIGINS,
    WorkSite,
)
from .read_claim import parse_claim_document, parse_defendant
from .values import (
    parse_date,
    parse_datetime,
    parse_day_shifts,
    parse_duration,
    parse_time_range,
)


def _credit_points(raw: Any) -> Decimal:
    """Tax credit points for the net → gross gross-up: none by default (user 13.12.2026)."""
    try:
        value = Decimal(str(raw)) if raw not in (None, "") else Decimal("0")
    except Exception:
        return Decimal("0")
    return value if value > 0 else Decimal("0")


def _parse_alternative(raw: Any):
    """The alternative calculation chosen in the results side panel; None = the regular one."""
    if not isinstance(raw, dict):
        return None
    cap = raw.get("monthly_ot_cap")
    try:
        cap = Decimal(str(cap)) if cap not in (None, "") else None
    except Exception:
        cap = None
    if cap is not None and cap <= 0:
        cap = None
    return AlternativeInput(
        net_as_gross=raw.get("net_as_gross") is True,
        employee_pension=raw.get("employee_pension") if raw.get("employee_pension") in ("with", "without") else "auto",
        hourly_basis="actual_hours" if raw.get("hourly_basis") == "actual_hours" else "legal",
        claim_scope="premium_only" if raw.get("claim_scope") == "premium_only" else "legal",
        monthly_ot_cap=min(cap, Decimal("60")) if cap is not None else None,
        daily_threshold="nine" if raw.get("daily_threshold") == "nine" else "legal",
        gardening_general_law=raw.get("gardening_general_law") is True,
    )


def parse_employment_period(d: dict) -> EmploymentPeriod:
    return EmploymentPeriod(
        id=d.get("id", ""),
        start=parse_date(d.get("start")),
        end=parse_date(d.get("end")),
        duration=parse_duration(d.get("duration")),
    )


def parse_week_pattern_b(d: dict) -> WeekPatternB:
    """Parse a single week in a cyclic (Level B) pattern."""
    per_day = None
    if d.get("per_day"):
        per_day = {int(k): parse_day_shifts(v) for k, v in d["per_day"].items()}
    return WeekPatternB(
        work_days=d.get("work_days", []),
        per_day=per_day,
        repeats=d.get("repeats", 1),
    )


def parse_level_b(d: dict | None) -> PatternLevelB | None:
    """Parse Level B (cyclic) pattern configuration."""
    if d is None:
        return None
    return PatternLevelB(
        cycle_length=d.get("cycle_length", 1),
        cycle=[parse_week_pattern_b(w) for w in d.get("cycle", [])],
    )


def parse_work_pattern(d: dict) -> WorkPattern:
    per_day = None
    if d.get("per_day"):
        per_day = {int(k): parse_day_shifts(v) for k, v in d["per_day"].items()}

    daily_overrides = None
    if d.get("daily_overrides"):
        daily_overrides = {
            parse_date(k): parse_day_shifts(v)
            for k, v in d["daily_overrides"].items()
        }

    # Parse pattern_type
    pattern_type_str = d.get("pattern_type")
    pattern_type = PatternType(pattern_type_str) if pattern_type_str else None

    return WorkPattern(
        id=d.get("id", ""),
        start=parse_date(d.get("start")),
        end=parse_date(d.get("end")),
        duration=parse_duration(d.get("duration")),
        work_days=d.get("work_days", []),
        default_shifts=[parse_time_range(s) for s in d.get("default_shifts", [])],
        default_breaks=[parse_time_range(b) for b in d.get("default_breaks", [])],
        per_day=per_day,
        daily_overrides=daily_overrides,
        pattern_type=pattern_type,
        level_b=parse_level_b(d.get("level_b")),
    )


def parse_salary_tier(d: dict) -> SalaryTier:
    return SalaryTier(
        id=d.get("id", ""),
        start=parse_date(d.get("start")),
        end=parse_date(d.get("end")),
        duration=parse_duration(d.get("duration")),
        amount=Decimal(str(d.get("amount", 0))),
        type=SalaryType(d.get("type", "hourly")),
        net_or_gross=NetOrGross(d.get("net_or_gross", "gross")),
        is_global=d.get("is_global"),
        day_hours_basis=d.get("day_hours_basis") or None,
        absence_deduction=bool(d.get("absence_deduction")) and d.get("type") == "monthly",
        absence_divisor_days=(Decimal(str(d["absence_divisor_days"]))
                              if d.get("absence_divisor_days") not in (None, "") else None),
    )


def parse_pattern_source(d: dict):
    """Parse pattern source for Level B/C patterns."""
    from app.modules.pattern_translator import (
        PatternSource, PatternType, PatternLevelC,
        DayTypeInput, DayType, CountPeriod,
        NightPlacement, LevelCMode
    )

    level_c_data = None
    lc = d.get("level_c_data") or d.get("level_c")
    if lc:
        day_types = []
        for dt in lc.get("day_types", []):
            day_types.append(DayTypeInput(
                type_id=DayType(dt["type_id"]),
                count=Decimal(str(dt.get("count", 0))),
                count_period=CountPeriod(dt.get("count_period", "weekly")),
                hours=Decimal(str(dt.get("hours", 0))) if dt.get("hours") is not None else None,
                break_minutes=int(dt.get("break_minutes", 0)),
                shifts=[parse_time_range(s) for s in dt.get("shifts", [])] if dt.get("shifts") else None,
                breaks=[parse_time_range(b) for b in dt.get("breaks", [])] if dt.get("breaks") else None,
            ))
        level_c_data = PatternLevelC(
            id=d.get("id", ""),
            start=parse_date(d.get("start")),
            end=parse_date(d.get("end")),
            day_types=day_types,
            # the form's "טווח (שעה-שעה)": each day type carries its own clock times, not a length
            mode=LevelCMode.DETAILED if lc.get("input_mode") == "time_range" else LevelCMode.STATISTICAL,
            night_placement=NightPlacement(lc.get("night_placement", "average")),
        )

    # Parse level_b_data (cyclic patterns)
    level_b_data = None
    lb = d.get("level_b_data")
    if lb:
        from app.modules.pattern_translator import PatternLevelB
        cycle_patterns = []
        for wp in lb.get("cycle", []):
            cycle_patterns.append(parse_work_pattern(wp))
        level_b_data = PatternLevelB(
            id=d.get("id", ""),
            start=parse_date(d.get("start")),
            end=parse_date(d.get("end")),
            cycle=cycle_patterns,
            cycle_length=int(lb.get("cycle_length", len(cycle_patterns))),
        )

    return PatternSource(
        id=d.get("id", ""),
        type=PatternType(d.get("type", d.get("pattern_type", "weekly_simple"))),
        start=parse_date(d.get("start")),
        end=parse_date(d.get("end")),
        level_c_data=level_c_data,
        level_b_data=level_b_data,
    )


def parse_lodging_input(d: dict | None):
    """Parse LodgingInput with period-based structure and visit groups."""
    if d is None:
        return None

    periods = []
    for p in d.get("periods", []):
        # Parse visit_groups
        visit_groups = []
        for vg in p.get("visit_groups", []):
            visit_groups.append(VisitGroup(
                id=vg.get("id", ""),
                nights_per_visit=int(vg.get("nights_per_visit", 1)),
                count=int(vg.get("count", 1)),
            ))

        periods.append(LodgingPeriod(
            id=p.get("id", ""),
            start=parse_date(p.get("start")),
            end=parse_date(p.get("end")),
            snap_to=p.get("snap_to"),
            snap_ref_id=p.get("snap_ref_id"),
            pattern_type=p.get("pattern_type", "none"),
            cycle_weeks=int(p.get("cycle_weeks", 1)),
            visit_groups=visit_groups,
        ))

    return LodgingInput(periods=periods)


def read_lodging(data: dict[str, Any]) -> LodgingInput | None:
    """The lodging periods as entered. Half-filled periods may stay on the form when the worker
    slept at home (request_validation.py lets them pass, and input normalization drops them):
    those are kept without their details. Anywhere else an unreadable period is an error."""
    raw = data.get("lodging_input")
    try:
        return parse_lodging_input(raw)
    except (TypeError, ValueError, AttributeError):
        claim = data.get("claim_document")
        if not (isinstance(claim, dict) and claim.get("lodging_place") == "home"):
            raise
        periods = raw.get("periods") if isinstance(raw, dict) else None
        return LodgingInput(periods=[LodgingPeriod() for _ in (periods if isinstance(periods, list) else [])])


def _week_days(raw: Any) -> int | None:
    """Days a week, 0-7. Anything else = not stated."""
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 7 else None


def _positive(raw: Any) -> Decimal | None:
    """A number above zero, else not stated."""
    try:
        n = Decimal(str(raw))
    except ArithmeticError:
        return None
    return n if n.is_finite() and n > 0 else None


def parse_work_sites(raw: Any) -> list[WorkSite]:
    """The sites of the travel time (travel/SKILL.md §Travel Time). A row with nothing in it is
    dropped; a detail that is missing or unreadable stays "not stated"."""
    out = []
    for s in raw if isinstance(raw, list) else []:
        if not isinstance(s, dict):
            continue
        days = _positive(s.get("days"))
        site = WorkSite(place=str(s.get("place") or "").strip(), start=parse_date(s.get("start") or None), end=parse_date(s.get("end") or None),
                        days=int(days) if days else None, days_unit="month" if s.get("days_unit") == "month" else "week",
                        origin=s["origin"] if s.get("origin") in WORK_SITE_ORIGINS else "home",
                        distance_km=_positive(s.get("distance_km")), travel_minutes=_positive(s.get("travel_minutes")),
                        estimated=bool(s.get("estimated")))
        if site.place or site.distance_km or site.travel_minutes or site.days or site.start or site.end:
            out.append(site)
    return out


def _section_notes(raw: Any) -> dict[str, str]:
    """The written notes of the form sections; anything else in their place is ignored."""
    if not isinstance(raw, dict):
        return {}
    return {key: text for key, text in raw.items() if isinstance(text, str) and text.strip()}


def read_ssot_input(data: dict[str, Any]) -> SSOTInput:
    """SSOTInput from the request. Values are already validated (request_validation.py)."""
    # Parse main structure
    case_meta = data.get("case_metadata", {})
    personal = data.get("personal_details", {})
    defendant = data.get("defendant_details", {})
    seniority = data.get("seniority_input", {})
    birth_date = parse_date(personal.get("birth_date") or None)

    return SSOTInput(
        case_metadata=CaseMetadata(
            case_name=case_meta.get("case_name", ""),
            created_at=parse_datetime(case_meta.get("created_at")),
            notes=case_meta.get("notes", ""),
            section_notes=_section_notes(case_meta.get("section_notes")),
        ),
        personal_details=PersonalDetails(
            id_number=personal.get("id_number"),
            first_name=personal.get("first_name"),
            last_name=personal.get("last_name"),
            birth_year=birth_date.year if birth_date else personal.get("birth_year", 0),
            birth_date=birth_date,
            residency=(personal.get("residency") if personal.get("residency") in ("resident", "area")
                       else "non_resident"),
            tax_credit_points=_credit_points(personal.get("tax_credit_points")),
            worker_status=(personal.get("worker_status")
                           if personal.get("worker_status") in WORKER_STATUSES else None),
            net_to_gross_method=("fixed_12" if personal.get("net_to_gross_method") == "fixed_12" else "brackets"),
            marital_status=(personal.get("marital_status")
                            if personal.get("marital_status") in ("single", "married", "divorced", "widowed")
                            else None),
        ),
        defendant_details=parse_defendant(defendant, first=True),
        additional_defendants=[
            parse_defendant(x) for x in (data.get("additional_defendants") or []) if isinstance(x, dict)
        ],
        employment_periods=[
            parse_employment_period(ep)
            for ep in data.get("employment_periods", [])
        ],
        work_patterns=[
            parse_work_pattern(wp)
            for wp in data.get("work_patterns", [])
        ],
        salary_tiers=[
            parse_salary_tier(st)
            for st in data.get("salary_tiers", [])
        ],
        rest_day=RestDay(data.get("rest_day", "saturday")),
        rest_hours_notice=bool(data.get("rest_hours_notice", False)),
        district=District(data.get("district", "tel_aviv")),
        industry=data.get("industry", "general"),
        filing_date=parse_date(data.get("filing_date") or None),
        worked_on_holidays=bool(data.get("worked_on_holidays", False)),
        worked_holidays=(data["worked_holidays"] if isinstance(data.get("worked_holidays"), list) else None),
        worked_holiday_exceptions=[
            HolidayWorkException(year=int(x["year"]), holiday_id=x["holiday_id"], worked=bool(x["worked"]))
            for x in (data.get("worked_holiday_exceptions") or [])
        ],
        holiday_eve_work=HolidayEveWork(data.get("holiday_eve_work") or "as_eve_of_rest"),
        termination_reason=TerminationReason(data["termination_reason"]) if data.get("termination_reason") else None,
        seniority_input=SeniorityInput(
            method=SeniorityMethod(seniority.get("method", "prior_plus_pattern")),
            prior_months=seniority.get("prior_months"),
            total_industry_months=seniority.get("total_industry_months"),
        ),
        right_toggles=data.get("right_toggles", {}),
        deductions_input={
            k: Decimal(str(v)) for k, v in data.get("deductions_input", {}).items()
        },
        right_specific_inputs=data.get("right_specific_inputs", {}),
        pattern_sources=[
            parse_pattern_source(ps)
            for ps in data.get("pattern_sources", [])
        ] if data.get("pattern_sources") else None,
        travel_distance_km=Decimal(str(data["travel_distance_km"])) if data.get("travel_distance_km") is not None else None,
        travel_daily_fare=Decimal(str(data["travel_daily_fare"])) if data.get("travel_daily_fare") not in (None, "") else None,
        travel_route=str(data.get("travel_route") or "").strip(),
        lodging_input=read_lodging(data),
        is_construction_foreman=bool(data.get("is_construction_foreman", False)),
        is_cleaning_supervisor=bool(data.get("is_cleaning_supervisor", False)),
        is_renovation_worker=bool(data.get("is_renovation_worker", False)),
        employer_meal_days=_week_days(data.get("employer_meal_days")),
        work_sites=parse_work_sites(data.get("work_sites")),
        alternative=_parse_alternative(data.get("alternative")),
        training_fund_tiers=[
            TrainingFundTier(
                seniority_type=t.get("seniority_type", "employer"),
                from_months=int(t.get("from_months") or 0),
                to_months=int(t["to_months"]) if t.get("to_months") not in (None, "") else None,
                employer_rate=Decimal(str(t.get("employer_rate") or 0)),
            )
            for t in (data.get("training_fund_tiers") or [])
        ],
        claim_document=parse_claim_document(data.get("claim_document")),
    )
