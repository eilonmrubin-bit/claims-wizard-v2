"""FastAPI application for Claims Wizard backend.

Provides REST API endpoints for:
- Running the full calculation pipeline
- Getting day/week/month snapshots from a computed SSOT
"""

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Any

import json
import re
import logging
import os
import sys
from pathlib import Path

from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import __version__
from .ssot import SSOT, SSOTInput, DefendantDetails
from . import matters
from . import case_folder, case_folder_api
from .hub import api as hub_api
from .pipeline import run_full_pipeline
from .modules.net_to_gross import WORKER_STATUSES
from .errors import PipelineError
from .request_validation import humanize_pipeline_errors, validate_calculate_request
from .reference import build_reference
from .preferences import load_preferences, reset_preferences, save_preferences
from .utils.snapshots import (
    get_day_snapshot,
    get_week_snapshot,
    get_month_snapshot,
)
from .cases import (
    save_case,
    load_case,
    list_cases,
    delete_case,
    search_cases,
)


logger = logging.getLogger(__name__)

# A value in the request that cannot be read although it passed validation. The technical
# reason goes to the log and to the error details, not into the sentence the user reads.
INPUT_READ_ERROR_MESSAGE = (
    "לא ניתן לקרוא חלק מנתוני הלקוח, ולכן החישוב לא בוצע. "
    "פרטי השגיאה נרשמו ביומן התוכנה; יש לפנות לתמיכה."
)

app = FastAPI(
    title="Claims Wizard API",
    description="Israeli labor law claims calculation API",
    version=__version__,
)


# =============================================================================
# Local-only guard
# =============================================================================

# The server listens on 127.0.0.1 only, but a web page open in any browser on the same computer
# can still send requests to it. Two checks keep other sites out:
# - Host: a site that points its own domain at 127.0.0.1 ("DNS rebinding") sends its own domain
#   here, so it could otherwise read client files through the browser.
# - Origin: a page of another site that posts a form or a fetch carries its own origin.
# The program's window (and the Vite dev server) are on 127.0.0.1/localhost, so they pass.
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "testserver"})


def _host_name(value: str) -> str:
    """'127.0.0.1:8765' -> '127.0.0.1'; 'http://localhost:5173' -> 'localhost'."""
    from urllib.parse import urlsplit
    if "://" not in value:
        value = "//" + value
    try:
        return (urlsplit(value).hostname or "").lower()
    except ValueError:
        return ""


def is_local_request(host: str | None, origin: str | None) -> bool:
    if _host_name(host or "") not in LOCAL_HOSTS:
        return False
    if origin is not None and _host_name(origin) not in LOCAL_HOSTS:
        return False  # includes Origin: null (sandboxed pages, local files)
    return True


@app.middleware("http")
async def local_only(request, call_next):
    if not is_local_request(request.headers.get("host"), request.headers.get("origin")):
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse("Forbidden", status_code=403)
    return await call_next(request)


# =============================================================================
# Serialization helpers
# =============================================================================


def _serialize_value(val: Any) -> Any:
    """Recursively serialize values for JSON output."""
    if isinstance(val, Decimal):
        return float(val)
    elif isinstance(val, date):
        return val.isoformat()
    elif isinstance(val, tuple):
        return list(val)
    elif isinstance(val, dict):
        # Non-string keys (dates) as FastAPI's encoder writes them, so the result is plain JSON
        return {
            (k if isinstance(k, str) else jsonable_encoder(k)): _serialize_value(v)
            for k, v in val.items()
        }
    elif isinstance(val, list):
        return [_serialize_value(item) for item in val]
    elif hasattr(val, "__dataclass_fields__"):
        return _serialize_dataclass(val)
    elif hasattr(val, "value"):  # Enum
        return val.value
    else:
        return val


def _serialize_dataclass(obj: Any) -> dict[str, Any]:
    """Serialize a dataclass to a JSON-compatible dict."""
    if obj is None:
        return None
    result = {}
    for field_name in obj.__dataclass_fields__:
        val = getattr(obj, field_name)
        result[field_name] = _serialize_value(val)
    return result


# Internal to the calculation: the shifts are built from them, and nothing reads them
# afterwards (results, exports, saved cases). About a quarter of a long case's results.
INTERNAL_SSOT_FIELDS = frozenset({"daily_records"})


def _serialize_calculation_result(ssot: SSOT) -> dict[str, Any]:
    """The SSOT as /calculate answers it: everything except the internal fields."""
    return {
        name: _serialize_value(getattr(ssot, name))
        for name in ssot.__dataclass_fields__
        if name not in INTERNAL_SSOT_FIELDS
    }


# =============================================================================
# Request/Response models
# =============================================================================


class CalculateResponse(BaseModel):
    """Response for /calculate endpoint."""
    success: bool
    ssot: dict[str, Any] | None = None
    errors: list[dict[str, Any]] | None = None


class DaySnapshotRequest(BaseModel):
    """Request for /snapshot/day endpoint."""
    ssot: dict[str, Any]
    date: str = Field(..., description="Date in ISO format (YYYY-MM-DD)")


class WeekSnapshotRequest(BaseModel):
    """Request for /snapshot/week endpoint."""
    ssot: dict[str, Any]
    week_id: str = Field(..., description="Week ID (e.g., '2023-W20')")


class MonthSnapshotRequest(BaseModel):
    """Request for /snapshot/month endpoint."""
    ssot: dict[str, Any]
    year: int
    month: int = Field(..., ge=1, le=12)


class SnapshotResponse(BaseModel):
    """Response for snapshot endpoints."""
    success: bool
    snapshot: dict[str, Any] | None = None
    error: str | None = None


# =============================================================================
# Case management models
# =============================================================================


class CaseSaveRequest(BaseModel):
    """Request for /cases/save endpoint."""
    case_id: str = Field(..., description="Unique case identifier (UUID)")
    input: dict[str, Any] = Field(..., description="SSOT input data")
    cache: dict[str, Any] | None = Field(None, description="Optional cached computation results")
    matter_id: str | None = Field(None, description="New client created inside a matter: put it there")
    # last_modified of the file as the window loaded / last saved it (shared folder: no overwriting)
    base_modified: str | None = Field(None, description="Last save time the window knows of")


class MatterRequest(BaseModel):
    """Create / rename a matter (תיק)."""
    name: str = ""
    client_ids: list[str] = Field(default_factory=list)


class CaseSaveResponse(BaseModel):
    """Response for /cases/save endpoint."""
    success: bool
    saved_at: str | None = None
    error: str | None = None
    # Refused so as not to overwrite another computer's work (shared folder)
    conflict: bool = False


class CaseLoadRequest(BaseModel):
    """Request for /cases/load endpoint."""
    case_id: str = Field(..., description="Case identifier to load")


class CaseLoadResponse(BaseModel):
    """Response for /cases/load endpoint."""
    success: bool
    input: dict[str, Any] | None = None
    cache: dict[str, Any] | None = None
    needs_recalculation: bool = True
    error: str | None = None
    version_warning: str | None = None
    last_modified: str | None = None
    version_changed: bool = False
    results_outdated: bool = False
    # Another computer has the client open (shared folder): opened for viewing only
    read_only: bool = False
    read_only_message: str | None = None


class CaseListItem(BaseModel):
    """Single case item in list response."""
    case_id: str
    case_name: str
    worker_name: str | None = None
    defendant_name: str | None = None
    last_modified: str
    created_at: str
    has_results: bool


class CaseListResponse(BaseModel):
    """Response for /cases/list endpoint."""
    cases: list[CaseListItem]


class CaseDeleteResponse(BaseModel):
    """Response for DELETE /cases/{case_id}."""
    success: bool
    error: str | None = None


# =============================================================================
# SSOT reconstruction helpers
# =============================================================================


LODGING_PLACES = ("home", "sites", "employer_apartment", "own_apartment")


def _sleeps_at_home(data: dict[str, Any]) -> bool:
    """The form says the worker slept at home (user, 12.12.2026): the lodging periods, kept
    on the form, are not part of the calculation, so travel is every work day and no אש"ל."""
    cd = data.get("claim_document")
    return isinstance(cd, dict) and cd.get("lodging_place") == "home"


def _positive_decimal(v: Any) -> Decimal | None:
    try:
        x = Decimal(str(v))
    except Exception:
        return None
    return x if x > 0 else None


def _credit_points(raw: Any) -> Decimal:
    """Tax credit points for the net → gross gross-up: none by default (user 13.12.2026)."""
    try:
        value = Decimal(str(raw)) if raw not in (None, "") else Decimal("0")
    except Exception:
        return Decimal("0")
    return value if value > 0 else Decimal("0")


def _opt_dec(raw: Any) -> Decimal | None:
    return None if raw is None else Decimal(str(raw))


def _parse_alternative(raw: Any):
    """The alternative calculation chosen in the results side panel; None = the regular one."""
    from .ssot import AlternativeInput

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
    )


def _parse_claim_document(raw: Any):
    """Statement-of-claim details (export only). Bad or empty amounts are ignored."""
    from .ssot import ClaimDocumentInput

    raw = raw if isinstance(raw, dict) else {}

    def text(key: str) -> str | None:
        v = raw.get(key)
        return str(v).strip() or None if v not in (None, "") else None

    items: dict[str, Decimal] = {}
    for key, value in (raw.get("manual_items") or {}).items():
        try:
            amount = Decimal(str(value))
        except Exception:
            continue
        if amount > 0:
            items[str(key)] = amount
    return ClaimDocumentInput(
        court_city=text("court_city"),
        case_number=text("case_number"),
        plaintiff_residence=text("plaintiff_residence"),
        job_title=text("job_title"),
        work_conditions=text("work_conditions"),
        additional_facts=text("additional_facts"),
        termination_details=text("termination_details"),
        hours_full_version=text("hours_full_version"),
        plaintiff_gender="female" if raw.get("plaintiff_gender") == "female" else "male",
        defendant_gender=raw.get("defendant_gender") if raw.get("defendant_gender") in ("male", "female") else None,
        work_permit=raw.get("work_permit") if raw.get("work_permit") in ("with", "without", "bought") else None,
        managers=[{"role": str(m.get("role") or "").strip(), "name": str(m.get("name") or "").strip()}
                  for m in (raw.get("managers") or []) if isinstance(m, dict)
                  and (str(m.get("role") or "").strip() or str(m.get("name") or "").strip())],
        # without a work permit there are by definition no payslips (user, 12.12.2026)
        permit_deduction=_parse_permit_deduction(raw.get("permit_deduction")),
        payslips="none" if raw.get("work_permit") == "without" else (
            raw.get("payslips") if raw.get("payslips") in ("received", "none", "fictitious") else None),
        no_employment_notice=raw.get("no_employment_notice") is True,
        contract_hebrew_only=raw.get("contract_hebrew_only") is True,
        resignation_reason=raw.get("resignation_reason") if raw.get("resignation_reason") in (
            "wage_withholding", "pay_cut", "no_payslips", "humiliation") else None,
        no_prior_notice=raw.get("no_prior_notice") is not False,
        no_hearing=raw.get("no_hearing") is not False,
        lodging_place=raw.get("lodging_place") if raw.get("lodging_place") in LODGING_PLACES else None,
        home_travel_cost=_positive_decimal(raw.get("home_travel_cost")),
        manual_items=items,
        defendant_periods=_parse_defendant_periods(raw.get("defendant_periods")),
    )


def _parse_permit_deduction(raw: Any) -> dict | None:
    """{monthly_amount > 0, start/end "YYYY-MM" or ""}; anything else = no deduction."""
    if not isinstance(raw, dict):
        return None
    try:
        amount = float(raw.get("monthly_amount") or 0)
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return None

    def ym(v: Any) -> str:
        t = str(v or "")[:7]
        return t if re.fullmatch(r"\d{4}-\d{2}", t) else ""
    return {"monthly_amount": amount, "start": ym(raw.get("start")), "end": ym(raw.get("end"))}


def _parse_defendant_periods(raw: Any) -> list[dict]:
    """[{start, end, defendants}] with valid ISO dates (start ≤ end) and at least one defendant."""
    out = []
    for r in raw if isinstance(raw, list) else []:
        if not isinstance(r, dict):
            continue
        try:
            a, b = date.fromisoformat(str(r.get("start"))[:10]), date.fromisoformat(str(r.get("end"))[:10])
        except ValueError:
            continue
        ds = sorted({int(x) for x in r.get("defendants") or [] if isinstance(x, int) and x >= 0})
        if a <= b and ds:
            out.append({"start": a.isoformat(), "end": b.isoformat(), "defendants": ds})
    return out


DEFENDANT_ROLES = ("employer", "owner", "manpower", "user_company")
DEFENDANT_KINDS = ("company", "male", "female")


def _parse_defendant(raw: Any, first: bool = False) -> DefendantDetails:
    """One defendant. kind = the user's choice (company / man / woman), None = detected from the
    name and id at export (export/defendant_type.py). gender = a choice made in an older version;
    the first one's is claim_document.defendant_gender (None here)."""
    raw = raw if isinstance(raw, dict) else {}
    role = raw.get("role") if raw.get("role") in DEFENDANT_ROLES else "employer"
    gender = raw.get("gender") if raw.get("gender") in ("male", "female") else None
    kind = raw.get("kind") if raw.get("kind") in DEFENDANT_KINDS else None

    def text(key: str) -> str | None:
        v = raw.get(key)
        return v if isinstance(v, str) else None

    return DefendantDetails(
        name=text("name"), id_number=text("id_number"), address=text("address"), notes=text("notes"),
        role=role, gender=None if first else gender, kind=kind,
    )


def _effective_industry(data: dict) -> str:
    """The metal order 2004 covers a plant of up to 20 workers only. With more, the metal order
    1979 and the industry pension order 2006 apply = "metal_large" (user, 20.12.2026; the form
    keeps "metal" with right_specific_inputs.industry.employer_size = "large")."""
    industry = data.get("industry", "general")
    size = ((data.get("right_specific_inputs") or {}).get("industry") or {}).get("employer_size")
    if industry == "metal" and size == "large":
        return "metal_large"
    return industry


def _reconstruct_ssot_input(data: dict[str, Any]) -> SSOTInput:
    """Reconstruct SSOTInput from dict.

    Note: This is a minimal reconstruction for snapshot queries.
    For full pipeline execution, the frontend should send properly typed data.
    """
    from datetime import time, datetime as dt
    from .ssot import (
        CaseMetadata,
        PersonalDetails,
        EmploymentPeriod,
        WorkPattern,
        SalaryTier,
        SeniorityInput,
        TimeRange,
        DayShifts,
        SalaryType,
        NetOrGross,
        RestDay,
        HolidayEveWork,
        District,
        SeniorityMethod,
        Duration,
        TerminationReason,
        PatternType,
        PatternLevelB,
        WeekPatternB,
        TrainingFundTier,
    )

    def parse_date(val: Any) -> date | None:
        if val is None:
            return None
        if isinstance(val, date):
            return val
        if isinstance(val, str):
            return date.fromisoformat(val)
        return None

    def parse_time(val: Any) -> time | None:
        if val is None:
            return None
        if isinstance(val, time):
            return val
        if isinstance(val, str):
            return time.fromisoformat(val)
        return None

    def parse_datetime(val: Any) -> dt | None:
        if val is None:
            return None
        if isinstance(val, dt):
            return val
        if isinstance(val, str):
            return dt.fromisoformat(val)
        return None

    def parse_time_range(d: dict) -> TimeRange:
        return TimeRange(
            start_time=parse_time(d.get("start_time")),
            end_time=parse_time(d.get("end_time")),
        )

    def parse_duration(d: dict | None) -> Duration:
        if d is None:
            return Duration()
        return Duration(
            days=d.get("days", 0),
            months_decimal=Decimal(str(d.get("months_decimal", 0))),
            years_decimal=Decimal(str(d.get("years_decimal", 0))),
            months_whole=d.get("months_whole", 0),
            days_remainder=d.get("days_remainder", 0),
            years_whole=d.get("years_whole", 0),
            months_remainder=d.get("months_remainder", 0),
            display=d.get("display", ""),
        )

    def parse_day_shifts(d: dict | None) -> DayShifts | None:
        if d is None:
            return None
        return DayShifts(
            shifts=[parse_time_range(s) for s in d.get("shifts", [])],
            breaks=[parse_time_range(b) for b in d.get("breaks", [])] if d.get("breaks") else None,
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
            NightPlacement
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
        from .ssot import LodgingInput, LodgingPeriod, VisitGroup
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

    # Parse main structure
    case_meta = data.get("case_metadata", {})
    personal = data.get("personal_details", {})
    defendant = data.get("defendant_details", {})
    seniority = data.get("seniority_input", {})

    return SSOTInput(
        case_metadata=CaseMetadata(
            case_name=case_meta.get("case_name", ""),
            created_at=parse_datetime(case_meta.get("created_at")),
            notes=case_meta.get("notes", ""),
        ),
        personal_details=PersonalDetails(
            id_number=personal.get("id_number"),
            first_name=personal.get("first_name"),
            last_name=personal.get("last_name"),
            birth_year=personal.get("birth_year", 0),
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
        defendant_details=_parse_defendant(defendant, first=True),
        additional_defendants=[
            _parse_defendant(x) for x in (data.get("additional_defendants") or []) if isinstance(x, dict)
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
        district=District(data.get("district", "tel_aviv")),
        industry=_effective_industry(data),
        filing_date=parse_date(data.get("filing_date") or None),
        worked_on_holidays=bool(data.get("worked_on_holidays", False)),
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
        lodging_input=None if _sleeps_at_home(data) else parse_lodging_input(data.get("lodging_input")),
        is_construction_foreman=bool(data.get("is_construction_foreman", False)),
        is_cleaning_supervisor=bool(data.get("is_cleaning_supervisor", False)),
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
        claim_document=_parse_claim_document(data.get("claim_document")),
    )


def _reconstruct_ssot(data: dict[str, Any]) -> SSOT:
    """Reconstruct SSOT from dict for snapshot queries.

    This reconstructs just enough for snapshot functions to work.
    """
    from datetime import time, datetime as dt
    from .ssot import (
        EffectivePeriod,
        EmploymentGap,
        TotalEmployment,
        DailyRecord,
        Shift,
        Week,
        PeriodMonthRecord,
        MonthAggregate,
        SeniorityMonthly,
        SeniorityTotals,
        TimeRange,
        DayShifts,
        DaySegment,
        ShiftSegment,
        PricingBreakdown,
        Duration,
        SalaryType,
        NetOrGross,
        DaySegmentType,
        WeekType,
        SeniorityMethod,
    )

    def parse_date(val: Any) -> date | None:
        if val is None:
            return None
        if isinstance(val, date):
            return val
        if isinstance(val, str):
            return date.fromisoformat(val)
        return None

    def parse_time(val: Any) -> time | None:
        if val is None:
            return None
        if isinstance(val, time):
            return val
        if isinstance(val, str):
            return time.fromisoformat(val)
        return None

    def parse_datetime(val: Any) -> dt | None:
        if val is None:
            return None
        if isinstance(val, dt):
            return val
        if isinstance(val, str):
            return dt.fromisoformat(val)
        return None

    def parse_duration(d: dict | None) -> Duration:
        if d is None:
            return Duration()
        return Duration(
            days=d.get("days", 0),
            months_decimal=Decimal(str(d.get("months_decimal", 0))),
            years_decimal=Decimal(str(d.get("years_decimal", 0))),
            months_whole=d.get("months_whole", 0),
            days_remainder=d.get("days_remainder", 0),
            years_whole=d.get("years_whole", 0),
            months_remainder=d.get("months_remainder", 0),
            display=d.get("display", ""),
        )

    def parse_time_range(d: dict) -> TimeRange:
        return TimeRange(
            start_time=parse_time(d.get("start_time")),
            end_time=parse_time(d.get("end_time")),
        )

    def parse_day_shifts(d: dict | None) -> DayShifts | None:
        if d is None:
            return None
        return DayShifts(
            shifts=[parse_time_range(s) for s in d.get("shifts", [])],
            breaks=[parse_time_range(b) for b in d.get("breaks", [])] if d.get("breaks") else None,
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
            net_monthly_basis=_opt_dec(d.get("net_monthly_basis")),
            gross_monthly_basis=_opt_dec(d.get("gross_monthly_basis")),
            net_to_gross_ratio=_opt_dec(d.get("net_to_gross_ratio")),
            net_to_gross=d.get("net_to_gross"),
            net_to_gross_method=d.get("net_to_gross_method"),
            minimum_wage_value=Decimal(str(d.get("minimum_wage_value", 0))),
            minimum_wage_type=d.get("minimum_wage_type", ""),
            minimum_applied=d.get("minimum_applied", False),
            minimum_gap=Decimal(str(d.get("minimum_gap", 0))),
            effective_amount=Decimal(str(d.get("effective_amount", 0))),
            salary_hourly=Decimal(str(d.get("salary_hourly", 0))),
            salary_daily=Decimal(str(d.get("salary_daily", 0))),
            salary_monthly=Decimal(str(d.get("salary_monthly", 0))),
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

    # Build the SSOT
    ssot = SSOT()

    # Layer 0 - Input
    if data.get("input"):
        ssot.input = _reconstruct_ssot_input(data["input"])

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


# =============================================================================
# Endpoints
# =============================================================================


@app.post("/calculate", response_model=CalculateResponse)
async def calculate(input_data: dict[str, Any]) -> CalculateResponse:
    """Run the full calculation pipeline.

    Receives SSOT.input as JSON, runs run_full_pipeline, returns full SSOT.

    PipelineError is returned as 400 with Hebrew error messages.
    """
    # Validate the raw request first: clear Hebrew messages instead of parse/internal errors
    request_errors = validate_calculate_request(input_data)
    if request_errors:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "input_validation",
                "module": "request_validation.py",
                "errors": request_errors,
            },
        )

    try:
        # Reconstruct SSOTInput from dict
        ssot_input = _reconstruct_ssot_input(input_data)

        # Run the pipeline
        result = run_full_pipeline(ssot_input)

        if result.success:
            # Encoded directly: the SSOT is already JSON-native, and FastAPI's generic
            # encoder walked all of it again (~0.4s on a 15-year case)
            return Response(
                content=json.dumps(
                    {"success": True, "ssot": _serialize_calculation_result(result.ssot) | {"calc_stamp": _calc_stamp()},
                     "errors": None},
                    ensure_ascii=False, separators=(",", ":"),
                    default=jsonable_encoder,  # the rare leftovers (time values) as FastAPI encodes them
                ).encode("utf-8"),
                media_type="application/json",
            )
        else:
            # Pipeline returned an error
            error = result.error
            errors = [
                {
                    "type": ve.type,
                    "message": ve.message,
                    "details": ve.details,
                }
                for ve in error.errors
            ]
            errors = humanize_pipeline_errors(errors, input_data)
            raise HTTPException(
                status_code=400,
                detail={
                    "phase": error.phase,
                    "module": error.module,
                    "errors": errors,
                },
            )
    except HTTPException:
        raise
    except PipelineError as e:
        errors = [
            {
                "type": ve.type,
                "message": ve.message,
                "details": ve.details,
            }
            for ve in e.errors
        ]
        errors = humanize_pipeline_errors(errors, input_data)
        raise HTTPException(
            status_code=400,
            detail={
                "phase": e.phase,
                "module": e.module,
                "errors": errors,
            },
        )
    except Exception as e:
        # The pipeline catches its own errors, so this is reading the input: a value the
        # request validation does not know (a damaged case file, or a form/server mismatch)
        logger.exception("Could not read the /calculate input")
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "api",
                "module": "main.py",
                "errors": [
                    {
                        "type": "parse_error",
                        "message": INPUT_READ_ERROR_MESSAGE,
                        "details": {"exception": f"{type(e).__name__}: {e}"},
                    }
                ],
            },
        )


@app.post("/snapshot/day", response_model=SnapshotResponse)
async def snapshot_day(request: DaySnapshotRequest) -> SnapshotResponse:
    """Get a day snapshot from a computed SSOT.

    Args:
        request: Contains the SSOT and target date

    Returns:
        SnapshotResponse with the day snapshot
    """
    try:
        ssot = _reconstruct_ssot(request.ssot)
        target_date = date.fromisoformat(request.date)

        snapshot = get_day_snapshot(ssot, target_date)

        return SnapshotResponse(
            success=True,
            snapshot=_serialize_dataclass(snapshot),
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "main.py",
                "errors": [
                    {
                        "type": "invalid_date",
                        "message": f"תאריך לא תקין: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "main.py",
                "errors": [
                    {
                        "type": "snapshot_error",
                        "message": f"שגיאה ביצירת snapshot: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )


@app.post("/snapshot/week", response_model=SnapshotResponse)
async def snapshot_week(request: WeekSnapshotRequest) -> SnapshotResponse:
    """Get a week snapshot from a computed SSOT.

    Args:
        request: Contains the SSOT and week ID

    Returns:
        SnapshotResponse with the week snapshot
    """
    try:
        ssot = _reconstruct_ssot(request.ssot)

        snapshot = get_week_snapshot(ssot, request.week_id)

        return SnapshotResponse(
            success=True,
            snapshot=_serialize_dataclass(snapshot),
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "main.py",
                "errors": [
                    {
                        "type": "snapshot_error",
                        "message": f"שגיאה ביצירת snapshot: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )


@app.post("/snapshot/month", response_model=SnapshotResponse)
async def snapshot_month(request: MonthSnapshotRequest) -> SnapshotResponse:
    """Get a month snapshot from a computed SSOT.

    Args:
        request: Contains the SSOT, year and month

    Returns:
        SnapshotResponse with the month snapshot
    """
    try:
        ssot = _reconstruct_ssot(request.ssot)

        snapshot = get_month_snapshot(ssot, request.year, request.month)

        return SnapshotResponse(
            success=True,
            snapshot=_serialize_dataclass(snapshot),
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "main.py",
                "errors": [
                    {
                        "type": "snapshot_error",
                        "message": f"שגיאה ביצירת snapshot: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )


@app.get("/preferences")
def get_preferences() -> dict:
    """Program preferences (look, behaviour, window)."""
    return load_preferences()


@app.put("/preferences")
def put_preferences(changes: dict[str, Any] = Body(...)) -> dict:
    try:
        return save_preferences(changes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/preferences/reset")
def post_preferences_reset() -> dict:
    return reset_preferences()


@app.get("/preferences/info")
def get_preferences_info() -> dict:
    """Read-only facts shown in the settings dialog."""
    from . import cases as cases_module
    return {
        "app_version": app.version,
        "cases_dir": str(cases_module.CASES_DIR),
        "cases_dir_shared": case_folder.is_shared(),
        "can_open_folder": sys.platform == "win32",
    }


@app.post("/preferences/open-cases-folder")
def post_open_cases_folder() -> dict:
    """Open the case folder in Windows Explorer (local desktop app only)."""
    from . import cases as cases_module
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="האפשרות זמינה רק בתוכנה המותקנת ב-Windows.")
    cases_module.ensure_cases_dir()
    os.startfile(cases_module.CASES_DIR)  # type: ignore[attr-defined]
    return {"opened": True}


# ---------------------------------------------------------------------------
# Weekly backup of the program's code and skills (see source_backup.py)
# ---------------------------------------------------------------------------

@app.get("/source-backup")
def get_source_backup() -> dict:
    from . import source_backup
    return source_backup.status()


@app.post("/source-backup/run")
def post_source_backup_run() -> dict:
    from . import source_backup
    try:
        return source_backup.run_backup()
    except source_backup.BackupError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.put("/source-backup/folder")
def put_source_backup_folder(body: dict = Body(...)) -> dict:
    from . import source_backup
    try:
        return source_backup.set_folder(body.get("path"))
    except source_backup.BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


_PICK_BACKUP_FOLDER = (
    "[Console]::OutputEncoding = [Text.Encoding]::UTF8;"
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$d = New-Object System.Windows.Forms.FolderBrowserDialog;"
    "$d.Description = 'בחירת תיקייה לגיבוי קוד התוכנה';"
    "$d.ShowNewFolderButton = $true;"
    "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
    "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }"
)


@app.post("/source-backup/pick-folder")
def post_source_backup_pick_folder() -> dict:
    """Show the Windows folder dialog; save and return the chosen folder (unchanged when cancelled)."""
    from . import source_backup
    import subprocess
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="בחירה מתיבת דו-שיח זמינה רק ב-Windows.")
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PICK_BACKUP_FOLDER],
            capture_output=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(status_code=500, detail="פתיחת תיבת הבחירה נכשלה.")
    path = out.stdout.decode("utf-8", errors="replace").strip()
    if not path:
        return source_backup.status()
    try:
        return source_backup.set_folder(path)
    except source_backup.BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/source-backup/open-folder")
def post_source_backup_open_folder() -> dict:
    from . import source_backup
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="האפשרות זמינה רק בתוכנה המותקנת ב-Windows.")
    folder = source_backup.backup_folder()
    if folder == source_backup.default_folder():
        folder.mkdir(parents=True, exist_ok=True)
    if not folder.is_dir():
        raise HTTPException(status_code=404, detail="תיקיית הגיבוי לא נמצאה.")
    os.startfile(str(folder))  # type: ignore[attr-defined]
    return {"opened": True}


@app.get("/reference")
async def reference() -> dict[str, Any]:
    """Fixed values the calculator uses, for the in-app reference page."""
    return build_reference()


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint (the window also reads the version after an update)."""
    return {"status": "ok", "version": __version__}


# The hub: shared settings, the local library + search, and the tool shelf (app/hub)
app.include_router(hub_api.router)

# Where clients are saved (this computer / shared network folder) and edit locks
app.include_router(case_folder_api.router)
app.add_exception_handler(case_folder.FolderUnavailable, case_folder_api.folder_unavailable_handler)


# =============================================================================
# Case management endpoints
# =============================================================================


@app.post("/cases/save", response_model=CaseSaveResponse)
async def save_case_endpoint(request: CaseSaveRequest) -> CaseSaveResponse:
    """Save a case to disk.

    Saves the input data and optional cache (computed results).
    If cache is provided with valid input_hash, loading will skip recalculation.
    """
    result = save_case(
        case_id=request.case_id,
        input_data=request.input,
        cache=request.cache,
        base_modified=request.base_modified,
        guard=True,
    )
    if result.success and request.matter_id:
        try:
            matters.add_client(request.matter_id, request.case_id)
        except KeyError:
            pass  # the matter was removed meanwhile: the client stays on its own
    return CaseSaveResponse(
        success=result.success,
        saved_at=result.saved_at if result.success else None,
        error=result.error,
        conflict=result.conflict,
    )


@app.post("/cases/load", response_model=CaseLoadResponse)
async def load_case_endpoint(request: CaseLoadRequest) -> CaseLoadResponse:
    """Load a case from disk.

    Returns input data and optionally cached results.
    If needs_recalculation is True, the frontend should trigger /calculate.
    """
    result = load_case(request.case_id)
    lock = case_folder_api.lock_state(request.case_id) if result.success else {}
    return CaseLoadResponse(
        read_only=bool(lock.get("read_only")),
        read_only_message=lock.get("message"),
        success=result.success,
        input=result.input,
        cache=result.cache,
        needs_recalculation=result.needs_recalculation,
        error=result.error,
        version_warning=result.version_warning,
        last_modified=result.last_modified,
        version_changed=result.version_changed,
        results_outdated=result.results_outdated,
    )


@app.get("/cases/list", response_model=CaseListResponse)
async def list_cases_endpoint() -> CaseListResponse:
    """List all cases with metadata.

    Returns cases sorted by last_modified (newest first).
    """
    cases = list_cases()
    return CaseListResponse(
        cases=[
            CaseListItem(
                case_id=c.case_id,
                case_name=c.case_name,
                worker_name=c.worker_name,
                defendant_name=c.defendant_name,
                last_modified=c.last_modified,
                created_at=c.created_at,
                has_results=c.has_results,
            )
            for c in cases
        ]
    )


@app.delete("/cases/{case_id}", response_model=CaseDeleteResponse)
async def delete_case_endpoint(case_id: str) -> CaseDeleteResponse:
    """Delete a case.

    Permanently removes the case file from disk.
    """
    success = delete_case(case_id)
    if success:
        matters.remove_client(case_id)
        return CaseDeleteResponse(success=True)
    else:
        return CaseDeleteResponse(success=False, error=f"Case not found: {case_id}")


# =============================================================================
# Matters (תיקים): groups of clients
# =============================================================================


def _matter_or_404(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(status_code=404, detail="התיק לא נמצא.")


@app.get("/matters")
async def list_matters_endpoint() -> dict[str, Any]:
    return {"matters": matters.list_matters()}


@app.post("/matters")
async def create_matter_endpoint(request: MatterRequest) -> dict[str, Any]:
    return matters.create_matter(request.name, request.client_ids)


@app.put("/matters/{matter_id}")
async def rename_matter_endpoint(matter_id: str, request: MatterRequest) -> dict[str, Any]:
    _matter_or_404(matters.rename_matter, matter_id, request.name)
    return {"success": True}


@app.delete("/matters/{matter_id}")
async def delete_matter_endpoint(matter_id: str) -> dict[str, Any]:
    _matter_or_404(matters.delete_matter, matter_id)
    return {"success": True}


@app.post("/matters/{matter_id}/clients/{case_id}")
async def add_matter_client_endpoint(matter_id: str, case_id: str) -> dict[str, Any]:
    _matter_or_404(matters.add_client, matter_id, case_id)
    return {"success": True}


@app.delete("/matters/clients/{case_id}")
async def remove_matter_client_endpoint(case_id: str) -> dict[str, Any]:
    matters.remove_client(case_id)
    return {"success": True}


@app.get("/matters/{matter_id}/new-client")
async def new_client_endpoint(matter_id: str) -> dict[str, Any]:
    """Starting data for a new client in the matter (its defendants, industry, district)."""
    return {"input": _matter_or_404(matters.new_client_input, matter_id)}


@app.get("/cases/search", response_model=CaseListResponse)
async def search_cases_endpoint(
    q: str = Query(..., min_length=1, description="Search query")
) -> CaseListResponse:
    """Search cases by name, worker name, or defendant name.

    Returns matching cases sorted by last_modified.
    """
    cases = search_cases(q)
    return CaseListResponse(
        cases=[
            CaseListItem(
                case_id=c.case_id,
                case_name=c.case_name,
                worker_name=c.worker_name,
                defendant_name=c.defendant_name,
                last_modified=c.last_modified,
                created_at=c.created_at,
                has_results=c.has_results,
            )
            for c in cases
        ]
    )


# =============================================================================
# Sharing and importing cases (see case_transfer.py)
# =============================================================================


class CaseImportRequest(BaseModel):
    """A received case: its file content, or the token of a file opened by double-click."""
    content: str | None = None
    token: str | None = None
    mode: str = Field(default="ask", pattern="^(ask|replace|copy)$")
    # a questionnaire continued in the wizard: its file in the questionnaires folder
    questionnaire_file: str | None = None
    # client details the user confirmed (questionnaire only): first_name, last_name, id_number,
    # defendant_name, defendant_id
    details: dict[str, str] | None = None


class CaseStageRequest(BaseModel):
    content: str
    # True: the open window should open it (second launch of the program on a case file)
    open_in_window: bool = False


@app.post("/cases/{case_id}/share")
def share_case_endpoint(case_id: str) -> dict:
    """Save the case as one file on the desktop and show it in Explorer."""
    from . import case_transfer, winpaths
    try:
        path = case_transfer.export_case(case_id, winpaths.desktop_dir())
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="הלקוח לא נמצא. יש לשמור אותו ולנסות שוב.")
    except OSError:
        raise HTTPException(status_code=500, detail="לא ניתן היה לשמור את הקובץ על שולחן העבודה.")
    shown = winpaths.show_in_explorer(path)
    return {"success": True, "path": str(path), "file_name": path.name, "shown": shown}


@app.post("/cases/import")
def import_case_endpoint(request: CaseImportRequest) -> dict:
    """Add a received case. Answers with a status (see case_transfer.ImportResult)."""
    from . import case_transfer
    content = request.content
    if request.token:
        content = case_transfer.staged_content(request.token)
    if content is None:
        return asdict(case_transfer.ImportResult("invalid", message="הקובץ לא נמצא. יש לפתוח אותו שוב."))
    try:
        result = case_transfer.import_case(content, request.mode, request.questionnaire_file, request.details)
        _questionnaire_status(result)
    except OSError:
        return asdict(case_transfer.ImportResult("invalid", message="לא ניתן היה לשמור את התיק בתיקיית התיקים."))
    if request.token and result.status != "conflict":
        case_transfer.drop_staged(request.token)
    return asdict(result)


# ---- שאלונים חדשים (the office Drive folder, synced to this computer) ----------


@app.get("/questionnaires/inbox")
def questionnaire_inbox_endpoint() -> dict:
    """Questionnaires in the synced Drive folder, each marked new or already a client."""
    from . import questionnaire_inbox
    return questionnaire_inbox.scan()


@app.put("/questionnaires/inbox")
def questionnaire_inbox_path_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    from . import questionnaire_inbox
    try:
        questionnaire_inbox.set_path(body.get("path"))
    except questionnaire_inbox.InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return questionnaire_inbox.scan()


@app.get("/questionnaires/inbox/summary")
def questionnaire_inbox_summary_endpoint(file: str) -> dict:
    """The answers of one questionnaire in the folder, in Hebrew (for whoever prepares the claim)."""
    from . import questionnaire_inbox, questionnaire_summary
    from .questionnaire_import import read_questionnaire
    try:
        data = read_questionnaire(questionnaire_inbox.read_file(file))
    except questionnaire_inbox.InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if data is None:
        raise HTTPException(status_code=400, detail="הקובץ אינו שאלון.")
    return questionnaire_summary.summary(data)


@app.get("/questionnaires/inbox/file")
def questionnaire_inbox_file_endpoint(file: str) -> dict:
    """Text of one questionnaire in the folder, to continue it in the wizard's questionnaire."""
    from . import questionnaire_inbox
    try:
        return {"text": questionnaire_inbox.read_file(file)}
    except questionnaire_inbox.InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _synced_client(file: str) -> str:
    """The saved client a questionnaire file belongs to (by ID number, else name)."""
    from . import questionnaire_inbox
    from .questionnaire_import import read_questionnaire
    data = read_questionnaire(questionnaire_inbox.read_file(file)) or {}
    answers = data.get("a") or {}
    found = questionnaire_inbox._match(questionnaire_inbox._digits(answers.get("id_number")),
                                       questionnaire_inbox._name_key(answers.get("full_name")),
                                       questionnaire_inbox._saved())
    if not found:
        raise questionnaire_inbox.InboxError("לא נמצא לקוח שנקלט מהשאלון הזה.")
    return found[0]


@app.get("/questionnaires/inbox/changes")
def questionnaire_changes_endpoint(file: str) -> dict:
    """What changed in the questionnaire since its client last saw it (update from the staffer)."""
    from . import questionnaire_sync
    from .questionnaire_inbox import InboxError
    try:
        case_id = _synced_client(file)
        return {"case_id": case_id, "changes": questionnaire_sync.changes(case_id, file)}
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/questionnaires/inbox/update")
def questionnaire_update_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Apply the approved answers of a newer questionnaire to its client."""
    from . import questionnaire_sync
    from .questionnaire_inbox import InboxError
    accept = body.get("accept") if isinstance(body.get("accept"), list) else []
    try:
        case_id = _synced_client(str(body.get("file") or ""))
        return questionnaire_sync.apply(case_id, str(body.get("file")), [str(a) for a in accept])
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/questionnaires/inbox/sleep")
def questionnaire_sleep_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Put a questionnaire (and the client taken in from it) to sleep until new answers arrive,
    or wake it ({"file", "reason"} / {"file", "wake": true})."""
    from . import questionnaire_inbox, questionnaire_sync, questionnaire_waiting
    file = str(body.get("file") or "")
    try:
        data = questionnaire_inbox.read_data(file)
        if body.get("wake"):
            questionnaire_waiting.wake(file)
            entry = None
        else:
            entry = questionnaire_waiting.sleep(file, data, body.get("reason"))
        answers = data.get("a") or {}
        found = questionnaire_inbox._match(questionnaire_inbox._digits(answers.get("id_number")),
                                           questionnaire_inbox._name_key(answers.get("full_name")),
                                           questionnaire_inbox._saved())
        if found and isinstance((found[1].get("intake") or {}).get("questionnaire"), dict):
            questionnaire_sync.write_status(found[1])
        else:
            questionnaire_sync.write_folder_status(file, questionnaire_inbox._name_key(answers.get("full_name")))
        return {"asleep": entry}
    except questionnaire_inbox.InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/questionnaires/ask-info")
def questionnaire_ask_info_endpoint(case_id: str) -> dict:
    from . import questionnaire_sync
    from .questionnaire_inbox import InboxError
    try:
        return questionnaire_sync.ask_info(case_id)
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/questionnaires/ask")
def questionnaire_ask_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Ask the staffer to complete answers: kept on the client, in the status file, and a
    WhatsApp message to her (the user sends it)."""
    import webbrowser
    from . import questionnaire_send, questionnaire_sync
    from .questionnaire_inbox import InboxError
    ids = body.get("ids") if isinstance(body.get("ids"), list) else []
    try:
        out = questionnaire_sync.ask(str(body.get("case_id") or ""), [str(i) for i in ids],
                                     str(body.get("note") or ""),
                                     questionnaire_send.international(str(body.get("to") or "")))
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if out["chat"]:
        webbrowser.open(out["chat"])
    return out


@app.get("/questionnaires/send-settings")
def questionnaire_send_settings_endpoint() -> dict:
    """The office WhatsApp numbers (and web address) used when sending the questionnaire."""
    from . import questionnaire_send
    return questionnaire_send.get()


@app.put("/questionnaires/send-settings")
def questionnaire_send_settings_put_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    from . import questionnaire_send
    from .questionnaire_inbox import InboxError
    try:
        return questionnaire_send.put(body)
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/questionnaires/send")
def questionnaire_send_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Open WhatsApp with the client and the questionnaire (link, or the file shown in its folder)."""
    from . import questionnaire_send
    from .questionnaire_inbox import InboxError
    try:
        return questionnaire_send.send(body.get("phone"))
    except InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except OSError:
        raise HTTPException(status_code=400, detail="לא ניתן היה לשמור את קובץ השאלון.")


@app.get("/questionnaires/page")
def questionnaire_page_endpoint() -> dict:
    """The office questionnaire as one HTML page, shown inside the wizard (שאלונים חדשים)."""
    from . import questionnaire_summary
    html = questionnaire_summary.page()
    if html is None:
        raise HTTPException(status_code=404, detail="דף השאלון לא נמצא בהתקנה.")
    return {"html": html}


@app.post("/questionnaires/preview")
def questionnaire_preview_endpoint(body: dict[str, Any] = Body(...)) -> dict:
    """Before opening a client from a questionnaire: the proposed name, ID and defendant, and the
    saved client with the same ID number (if any). {content} or {file} (in the folder)."""
    from . import questionnaire_inbox
    from .questionnaire_import import proposed_details
    try:
        content = questionnaire_inbox.read_file(str(body["file"])) if body.get("file") else str(body.get("content") or "")
    except questionnaire_inbox.InboxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    details = proposed_details(content)
    if details is None:
        raise HTTPException(status_code=400, detail="הטקסט אינו שאלון קליטה.")
    found = questionnaire_inbox._match(questionnaire_inbox._digits(details["id_number"]),
                                       details["full_name"], questionnaire_inbox._saved())
    return {"details": details, "content": content, "existing_case_id": found[0] if found else None}


@app.get("/questionnaires/case-summary")
def questionnaire_case_summary_endpoint(case_id: str) -> dict:
    """The questionnaire a client was made from, in Hebrew (the panel beside the form)."""
    from . import cases
    from .questionnaire_summary import summary
    loaded = cases.load_case(case_id)
    if not loaded.success:
        raise HTTPException(status_code=404, detail="הלקוח לא נמצא.")
    snap = ((loaded.input or {}).get("intake") or {}).get("questionnaire")
    if not isinstance(snap, dict) or not isinstance(snap.get("data"), dict):
        raise HTTPException(status_code=404, detail="הלקוח לא נפתח משאלון.")
    return summary(snap["data"])


class QuestionnaireImportRequest(BaseModel):
    file: str


@app.post("/questionnaires/inbox/import")
def questionnaire_inbox_import_endpoint(request: QuestionnaireImportRequest) -> dict:
    """Make a new client from one questionnaire in the folder (same answer as /cases/import)."""
    from . import case_transfer, questionnaire_inbox
    try:
        content = questionnaire_inbox.read_file(request.file)
    except questionnaire_inbox.InboxError as exc:
        return asdict(case_transfer.ImportResult("invalid", message=str(exc)))
    try:
        result = case_transfer.import_case(content, questionnaire_file=request.file)
    except OSError:
        return asdict(case_transfer.ImportResult("invalid", message="לא ניתן היה לשמור את הלקוח בתיקיית הלקוחות."))
    _questionnaire_status(result)
    return asdict(result)


def _questionnaire_status(result) -> None:
    """A client just made from a questionnaire: the status file in its Drive folder."""
    if getattr(result, "status", None) not in ("imported", "copied") or not result.case_id:
        return
    from . import cases as cases_module, questionnaire_sync
    loaded = cases_module.load_case(result.case_id)
    if loaded.success and isinstance(loaded.input, dict):
        questionnaire_sync.write_status(loaded.input)


@app.post("/cases/stage-import")
def stage_import_endpoint(request: CaseStageRequest) -> dict:
    """Used by the launcher when a case file is double-clicked while the program runs."""
    from . import case_transfer
    token = case_transfer.stage_import(request.content)
    if request.open_in_window:
        case_transfer.request_open(token)
    return {"token": token}


@app.get("/cases/pending-open")
def pending_open_endpoint() -> dict:
    """Case files the launcher handed to the open window (each token is returned once)."""
    from . import case_transfer
    return {"tokens": case_transfer.take_pending_open()}


# =============================================================================
# Program updates (see updates.py)
# =============================================================================


@app.get("/update/check")
def update_check_endpoint() -> dict:
    from . import updates
    return asdict(updates.check_for_update())


@app.post("/update/apply")
def update_apply_endpoint(background: BackgroundTasks) -> dict:
    """Download the new version, then swap and restart once this answer was sent."""
    from . import updates
    if updates.restart_hook is None:
        raise HTTPException(status_code=501, detail="העדכון האוטומטי זמין רק בתוכנה המותקנת.")
    info = updates.check_for_update()
    if not info.available:
        raise HTTPException(status_code=409, detail="אין גרסה חדשה להתקנה.")
    try:
        downloaded = updates.download_update(info)
    except ValueError as e:
        raise HTTPException(status_code=502, detail=f"העדכון נכשל ({e}). אפשר לנסות שוב מאוחר יותר.")
    except OSError:
        raise HTTPException(
            status_code=502,
            detail="העדכון נכשל, כי אין חיבור לאינטרנט או שאין הרשאה לכתוב בתיקייה של התוכנה.",
        )
    background.add_task(updates.restart_hook, downloaded)
    return {"started": True, "version": info.latest}


# =============================================================================
# Export: Excel calculation appendix (נספח חישובים)
# =============================================================================


def _export_fingerprint(payload: dict, file_name: str) -> str:
    """What an export is made from: the request data, the file type and the program version.

    The same case data gives the same fingerprint, so the file made earlier can be reopened as is.
    """
    import hashlib
    # case_id is part of it: a file made for one client is never reused for another
    data = {k: v for k, v in payload.items() if k not in ("open", "file_name")}
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(f"{__version__}|{Path(file_name).suffix.lower()}|{text}".encode("utf-8")).hexdigest()


def _deliver_export(content: bytes, media_type: str, payload: Any, headers: dict[str, str] | None = None,
                    kind: str = "file"):
    """Answer an exported file.

    With {"open": true, "file_name": ...} on the Windows program: the file goes to
    Documents\\אשף התביעות and opens in Word/Excel, answering {"opened": true, "path", "file_name",
    "status"}. status "existing": the file made earlier from the same data is opened as is (edits
    made in it stay); "replaced": the data changed and the old file was
    replaced; "created": a new file. When it must be replaced but is open in Word/Excel: 409.
    Otherwise (or off Windows) the file itself is answered, and the browser downloads it.
    """
    from fastapi.responses import JSONResponse, Response
    from . import winpaths

    if isinstance(payload, dict) and payload.get("open"):
        raw = str(payload.get("file_name") or "").strip()
        name = "".join(c for c in raw if c >= " " and c not in '\\/:*?"<>|').strip()[:150]
        # Only Word/Excel files: the file is opened with its program, so the name must not make
        # it something Windows would run (.bat, .exe ...)
        if name and Path(name).suffix.lower() in (".docx", ".xlsx"):
            fingerprint = _export_fingerprint(payload, name)
            program = "Excel" if name.lower().endswith(".xlsx") else "Word"
            # One file of each kind per client: a new one deletes the previous (winpaths.save_export)
            case_id = "".join(c for c in str(payload.get("case_id") or "") if c.isalnum() or c == "-")
            owner = f"{case_id}|{kind}" if case_id else None
            try:
                saved = winpaths.save_and_open(content, name, fingerprint, owner)
            except winpaths.FileInUse:
                raise HTTPException(
                    status_code=409,
                    detail=f"הנתונים השתנו מאז שהקובץ נוצר, אבל הוא פתוח ב-{program} ולכן אי אפשר להחליף אותו. "
                    f"יש לסגור אותו ב-{program} וללחוץ שוב על הכפתור.",
                )
            except OSError:
                saved = None
            if saved is not None:
                path, status = saved
                return JSONResponse(
                    {"opened": True, "path": str(path), "file_name": path.name, "status": status},
                    headers=headers,
                )
    return Response(content=content, media_type=media_type, headers=headers)


def _saved_export(name: str) -> Path | None:
    """A file in Documents\\אשף התביעות saved by an export, by its bare name."""
    from . import winpaths
    if sys.platform != "win32" or not name or Path(name).name != name:
        return None
    path = winpaths.exports_dir() / name
    return path if path.is_file() else None


@app.get("/export/saved")
def export_saved_endpoint(name: str) -> dict:
    """Whether an exported file of this name is in the exports folder (the "הצג בתיקייה" button)."""
    return {"exists": _saved_export(name) is not None}


@app.post("/export/show")
def export_show_endpoint(payload: dict[str, Any] = Body(...)) -> dict:
    """Open the exports folder in Explorer with the file selected."""
    from . import winpaths
    path = _saved_export(str(payload.get("file_name") or ""))
    if path is None:
        raise HTTPException(status_code=404, detail="הקובץ לא נמצא בתיקייה.")
    return {"shown": winpaths.show_in_explorer(path)}


def _calc_stamp() -> str:
    """The calculation that produced an SSOT: its fingerprint, or the program version when the
    fingerprint cannot be known (calc_fingerprint.py)."""
    from .calc_fingerprint import calc_fingerprint
    return calc_fingerprint() or f"version:{__version__}"


def _export_ssot(payload: dict[str, Any], alternative: bool = False) -> dict[str, Any]:
    """The SSOT an export is built from. The screen sends the results it shows; when they were
    calculated by another version of the calculation (a case saved before an update, a window
    left open), they are calculated again here from their own input, so a court document never
    holds numbers the current calculation would not give (architecture review, 21.12.2026)."""
    ssot = payload.get("ssot") if isinstance(payload, dict) else None
    if not isinstance(ssot, dict) or not ssot.get("claim_summary") or not ssot.get("input"):
        raise HTTPException(status_code=400, detail="אין תוצאות חישוב לייצוא. יש לחשב קודם.")
    if bool(ssot["input"].get("alternative")) != alternative:
        raise HTTPException(status_code=400, detail="התחשיב החלופי מיוצא לאקסל בלבד." if not alternative
                            else "לא נבחר תחשיב חלופי.")
    if ssot.get("calc_stamp") == _calc_stamp():
        return ssot
    try:
        result = run_full_pipeline(_reconstruct_ssot_input(ssot["input"]))
    except Exception:
        result = None
    if result is None or not result.success:
        raise HTTPException(status_code=400, detail="התוצאות שעל המסך חושבו בגרסה קודמת של התוכנה. "
                                                    "יש ללחוץ \"חשב\" ולהפיק שוב.")
    fresh = json.loads(json.dumps(_serialize_calculation_result(result.ssot), ensure_ascii=False,
                                  default=jsonable_encoder)) | {"calc_stamp": _calc_stamp()}
    payload["ssot"] = fresh
    return fresh


@app.post("/export/excel")
def export_excel_endpoint(payload: dict[str, Any] = Body(...)):
    """Build the Excel appendix from a computed SSOT (as returned by /calculate).

    Body: {"ssot": {...}}. Answers the xlsx file; header X-Appendix-Mismatch counts
    sheets whose totals did not match claim_summary (0 = all match).
    """
    from .export.excel_appendix import build_appendix

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        content, problems = build_appendix(ssot)
    except Exception as e:  # malformed SSOT: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את הנספח: {e}")
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload,
        {"X-Appendix-Mismatch": str(len(problems))},
        kind="appendix",
    )


@app.post("/export/excel/detailed")
def export_detailed_endpoint(payload: dict[str, Any] = Body(...)):
    """The detailed Excel for the affidavits stage (פירוט חישובים): as the appendix, with
    overtime shift by shift. Same totals; a separate file per client (kind "detailed")."""
    from .export.excel_appendix import build_appendix

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        content, problems = build_appendix(ssot, kind="detailed")
    except Exception as e:  # malformed SSOT: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את הקובץ: {e}")
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload,
        {"X-Appendix-Mismatch": str(len(problems))},
        kind="detailed",
    )


@app.post("/export/excel/alternatives")
def export_alternatives_endpoint(payload: dict[str, Any] = Body(...)):
    """Excel of the alternative calculation (results side panel, user 13.12.2026): the same
    sheets as the appendix, built from the SSOT computed with SSOTInput.alternative."""
    from .export.excel_appendix import build_appendix

    ssot = _export_ssot(payload, alternative=True)
    try:
        content, problems = build_appendix(ssot, kind="alternative")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את הקובץ: {e}")
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload,
        {"X-Appendix-Mismatch": str(len(problems))},
        kind="alternatives",
    )


@app.post("/defendant/detect")
def detect_defendant_endpoint(payload: dict[str, Any] = Body(...)):
    """What the claim will call a defendant whose type was not chosen by hand: a company, a man,
    a woman, a person of unknown gender ("person") or unknown (None). Body: {name, id_number}."""
    from .export.defendant_type import detect

    name, id_number = payload.get("name"), payload.get("id_number")
    found = detect(name if isinstance(name, str) else None, id_number if isinstance(id_number, str) else None)
    return {"kind": found.kind, "basis": found.basis}


# =============================================================================
# Export: statement of claim (כתב תביעה) in Word
# =============================================================================


@app.post("/export/claim")
def export_claim_endpoint(payload: dict[str, Any] = Body(...)):
    """Fill the office's statement-of-claim template from a computed SSOT.

    Body: {"ssot": {...}} as returned by /calculate. Answers the docx file.
    """
    from .export.claim_docx import build_claim_docx_checked

    ssot = _export_ssot(payload)  # the court documents: the regular calculation only
    try:
        content, problems = build_claim_docx_checked(ssot)
    except Exception as e:  # malformed SSOT: answer in Hebrew instead of a 500
        raise HTTPException(status_code=400, detail=f"לא ניתן להפיק את כתב התביעה: {e}")
    # Hidden marker: the home screen's affidavit card takes only claims made here
    from .export.claim_marker import add_marker
    case_id = payload.get("case_id") if isinstance(payload.get("case_id"), str) else None
    content = add_marker(content, __version__, case_id)
    try:  # the staffer sees in the client's Drive folder that the claim was prepared
        from . import questionnaire_sync
        questionnaire_sync.claim_prepared(ssot["input"])
    except Exception:
        pass
    # The self-check (user, 21.12.2026): how many problems, and what they are (a header must be
    # ASCII: the Hebrew text percent-encoded, at most 12 problems); the program shows them
    from urllib.parse import quote
    import json as _json
    return _deliver_export(
        content,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        payload,
        {"X-Claim-Check": str(len(problems)),
         "X-Claim-Check-Details": quote(_json.dumps([m[:300] for m in problems[:12]], ensure_ascii=False))},
        kind="claim",
    )


# =============================================================================
# Home screen: "הכנה לתצהיר" (affidavit preparation) takes claims made by the wizard only
# =============================================================================

_AFFIDAVIT_MAX_BYTES = 25 * 1024 * 1024


@app.post("/affidavit/check")
async def affidavit_check_endpoint(request: Request, name: str = Query("", max_length=260)) -> dict:
    """Whether a Word file dropped on the affidavit card is a claim made by the wizard, and whose.

    Body: the file's bytes. Read here only, never kept or sent anywhere. Answers {"wizard": bool,
    "case_id", "client_name", "worker_name"}. Claims made before the hidden marker (0.20.9) are
    recognized by their name in the exports list.
    """
    from . import winpaths
    from .cases import case_display_names, load_case
    from .export.claim_marker import read_marker

    data = await request.body()
    if len(data) > _AFFIDAVIT_MAX_BYTES:
        raise HTTPException(status_code=413, detail="הקובץ גדול מדי.")
    marker = read_marker(data)
    case_id = marker["case_id"] if marker else None
    if marker is None:
        if not data.startswith(b"PK"):
            return {"wizard": False}
        case_id = winpaths.export_owner(Path(name).name, "claim")
        if not case_id:
            return {"wizard": False}
    client_name = worker_name = None
    if case_id:
        loaded = load_case(case_id)
        if loaded.success and loaded.input:
            case_name, worker_name, _ = case_display_names(loaded.input)
            client_name = case_name or worker_name
        else:
            case_id = None  # the client was deleted meanwhile: still a wizard claim
    return {"wizard": True, "case_id": case_id, "client_name": client_name, "worker_name": worker_name}
