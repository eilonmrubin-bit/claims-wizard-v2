"""Running the calculation, and the day / week / month views of its results."""

import json
import logging
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..calc_fingerprint import calc_stamp, input_key
from ..errors import PipelineError
from ..pipeline import run_full_pipeline
from ..request_validation import humanize_pipeline_errors, validate_calculate_request
from ..ssot_io.read_input import read_ssot_input
from ..ssot_io.read_ssot import read_ssot
from ..ssot_io.serialize import serialize_calculation_result, serialize_dataclass
from ..utils.snapshots import get_day_snapshot, get_month_snapshot, get_week_snapshot

router = APIRouter()
logger = logging.getLogger(__name__)

# A value in the request that cannot be read although it passed validation. The technical
# reason goes to the log and to the error details, not into the sentence the user reads.
INPUT_READ_ERROR_MESSAGE = (
    "לא ניתן לקרוא חלק מנתוני הלקוח, ולכן החישוב לא בוצע. "
    "פרטי השגיאה נרשמו ביומן התוכנה; יש לפנות לתמיכה."
)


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


def _stamped(ssot: dict) -> dict:
    """The calculation's stamp and the key of the input it was calculated from (exports.py)."""
    return ssot | {"calc_stamp": calc_stamp(), "input_key": input_key(ssot.get("input") or {})}


@router.post("/calculate", response_model=CalculateResponse)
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
        ssot_input = read_ssot_input(input_data)

        # Run the pipeline
        result = run_full_pipeline(ssot_input)

        if result.success:
            # Encoded directly: the SSOT is already JSON-native, and FastAPI's generic
            # encoder walked all of it again (~0.4s on a 15-year case)
            return Response(
                content=json.dumps(
                    {"success": True, "ssot": _stamped(serialize_calculation_result(result.ssot)),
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
                "module": "calculate.py",
                "errors": [
                    {
                        "type": "parse_error",
                        "message": INPUT_READ_ERROR_MESSAGE,
                        "details": {"exception": f"{type(e).__name__}: {e}"},
                    }
                ],
            },
        )


@router.post("/snapshot/day", response_model=SnapshotResponse)
async def snapshot_day(request: DaySnapshotRequest) -> SnapshotResponse:
    """Get a day snapshot from a computed SSOT.

    Args:
        request: Contains the SSOT and target date

    Returns:
        SnapshotResponse with the day snapshot
    """
    try:
        ssot = read_ssot(request.ssot)
        target_date = date.fromisoformat(request.date)

        snapshot = get_day_snapshot(ssot, target_date)

        return SnapshotResponse(
            success=True,
            snapshot=serialize_dataclass(snapshot),
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "calculate.py",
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
                "module": "calculate.py",
                "errors": [
                    {
                        "type": "snapshot_error",
                        "message": f"שגיאה ביצירת snapshot: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )


@router.post("/snapshot/week", response_model=SnapshotResponse)
async def snapshot_week(request: WeekSnapshotRequest) -> SnapshotResponse:
    """Get a week snapshot from a computed SSOT.

    Args:
        request: Contains the SSOT and week ID

    Returns:
        SnapshotResponse with the week snapshot
    """
    try:
        ssot = read_ssot(request.ssot)

        snapshot = get_week_snapshot(ssot, request.week_id)

        return SnapshotResponse(
            success=True,
            snapshot=serialize_dataclass(snapshot),
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "calculate.py",
                "errors": [
                    {
                        "type": "snapshot_error",
                        "message": f"שגיאה ביצירת snapshot: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )


@router.post("/snapshot/month", response_model=SnapshotResponse)
async def snapshot_month(request: MonthSnapshotRequest) -> SnapshotResponse:
    """Get a month snapshot from a computed SSOT.

    Args:
        request: Contains the SSOT, year and month

    Returns:
        SnapshotResponse with the month snapshot
    """
    try:
        ssot = read_ssot(request.ssot)

        snapshot = get_month_snapshot(ssot, request.year, request.month)

        return SnapshotResponse(
            success=True,
            snapshot=serialize_dataclass(snapshot),
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={
                "phase": "snapshot",
                "module": "calculate.py",
                "errors": [
                    {
                        "type": "snapshot_error",
                        "message": f"שגיאה ביצירת snapshot: {str(e)}",
                        "details": {},
                    }
                ],
            },
        )
