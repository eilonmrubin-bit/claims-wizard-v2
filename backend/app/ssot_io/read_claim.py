"""The statement-of-claim part of the input: claim_document and the defendants."""

import re
from datetime import date
from decimal import Decimal
from typing import Any

from ..ssot import ClaimDocumentInput, DefendantDetails

LODGING_PLACES = ("home", "sites", "employer_apartment", "own_apartment")
LODGING_DEMANDS = ("employer", "no_way_home", "own_choice")


def _positive_decimal(v: Any) -> Decimal | None:
    try:
        x = Decimal(str(v))
    except Exception:
        return None
    return x if x > 0 else None


def parse_claim_document(raw: Any):
    """Statement-of-claim details (export only). Bad or empty amounts are ignored."""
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
        deponent_language=raw.get("deponent_language") if raw.get("deponent_language") in ("arabic", "hebrew") else None,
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
        permit_deduction=_parse_permit_deduction(raw.get("permit_deduction")),
        payslips=raw.get("payslips") if raw.get("payslips") in ("received", "none", "fictitious") else None,
        no_employment_notice=raw.get("no_employment_notice") is True,
        contract_hebrew_only=raw.get("contract_hebrew_only") is True,
        resignation_reason=raw.get("resignation_reason") if raw.get("resignation_reason") in (
            "wage_withholding", "pay_cut", "no_payslips", "humiliation") else None,
        no_prior_notice=raw.get("no_prior_notice") is not False,
        no_hearing=raw.get("no_hearing") is not False,
        lodging_place=raw.get("lodging_place") if raw.get("lodging_place") in LODGING_PLACES else None,
        lodging_demand=raw.get("lodging_demand") if raw.get("lodging_demand") in LODGING_DEMANDS else None,
        lodging_demand_details=text("lodging_demand_details"),
        employer_transport=raw.get("employer_transport") if isinstance(raw.get("employer_transport"), bool) else None,
        lodging_claim_anyway=raw.get("lodging_claim_anyway") is True,
        home_travel_cost=_positive_decimal(raw.get("home_travel_cost")),
        manual_items=items,
        defendant_periods=parse_defendant_periods(raw.get("defendant_periods")),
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


def parse_defendant_periods(raw: Any) -> list[dict]:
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


def parse_defendant(raw: Any, first: bool = False) -> DefendantDetails:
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
