"""Endpoints of the "מסמכים" tab. They answer proposals only; nothing is saved or calculated."""
from __future__ import annotations

import base64
import binascii
from dataclasses import asdict
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .attendance import read_attendance
from .payslips import PayslipMonth, derive_salary_tiers
from .summarize import day_net_hours, propose_exact_patterns, summarize_attendance

router = APIRouter(prefix="/documents")

MAX_FILE_BYTES = 20 * 1024 * 1024


def _plain(v: Any) -> Any:
    """JSON-ready: dates ISO, times HH:MM, decimals as numbers (display only)."""
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, time):
        return v.strftime("%H:%M")
    if isinstance(v, Decimal):
        return float(v)
    return v


class AttendanceRequest(BaseModel):
    file_name: str
    content_base64: str
    rest_day: str = "saturday"


@router.post("/attendance")
def attendance_endpoint(req: AttendanceRequest) -> dict:
    try:
        content = base64.b64decode(req.content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="הקובץ לא התקבל כראוי. יש לבחור אותו שוב.")
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="הקובץ גדול מדי (מעל 20MB).")

    report = read_attendance(content, req.file_name)
    if report.error:
        return {"error": report.error, "file_name": req.file_name}
    if not report.days:
        return {"error": "לא נמצאו בקובץ ימי עבודה עם שעות.", "file_name": req.file_name,
                "issues": _plain([asdict(i) for i in report.issues])}

    summary = summarize_attendance(report.days, req.rest_day)
    days = []
    for d in report.days:
        row = asdict(d)
        row["net_hours"] = day_net_hours(d)
        days.append(row)
    return _plain({
        "error": None,
        "file_name": report.file_name,
        "sheet": report.sheet,
        "header_row": report.header_row,
        "columns": report.columns,
        "issues": [asdict(i) for i in report.issues],
        "days": days,
        "summary": asdict(summary),
        "proposal": {
            "employment_period": {"start": summary.first_day, "end": summary.last_day},
            "work_patterns": propose_exact_patterns(report.days, summary, report.file_name),
        },
    })


class PayslipRow(BaseModel):
    month: str
    rate_type: str
    rate: str
    gross_total: str | None = None
    hours_paid: str | None = None
    days_paid: str | None = None
    source: str = ""


class PayslipsRequest(BaseModel):
    months: list[PayslipRow]


def _dec(s: str | None) -> Decimal | None:
    if s in (None, ""):
        return None
    try:
        return Decimal(str(s).replace(",", ""))
    except InvalidOperation:
        return None


@router.post("/payslips")
def payslips_endpoint(req: PayslipsRequest) -> dict:
    months = []
    bad = []
    for r in req.months:
        rate = _dec(r.rate)
        if len(r.month) != 7 or r.month[4] != "-" or rate is None:
            bad.append(f"שורה {r.month or '(בלי חודש)'}: חודש או תעריף לא תקינים. השורה לא נכללה.")
            continue
        months.append(PayslipMonth(r.month, r.rate_type, rate, _dec(r.gross_total),
                                   _dec(r.hours_paid), _dec(r.days_paid), r.source))
    result = derive_salary_tiers(months)
    out = asdict(result)
    out["issues"] = bad + out["issues"]
    return _plain(out)
