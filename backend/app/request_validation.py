"""Request validation for POST /calculate (API layer only, no calculation logic).

Checks the raw JSON before it is parsed into SSOTInput, so the user gets a
clear Hebrew message (with DD.MM.YYYY dates and the item's number in its list)
instead of a Python parse error or an internal error.

Also rewrites pipeline validation messages that mention internal ids and ISO
dates (e.g. weaver overlap/coverage errors) into user-facing Hebrew.
"""

from __future__ import annotations

import math
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from .modules.holidays import HOLIDAY_NAMES
from .required_inputs import missing_required

# Earliest date the calculation accepts (earlier years fail in the static-data lookups)
MIN_SUPPORTED_DATE = date(1948, 1, 1)
MAX_SUPPORTED_YEAR = 2100

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

# axis key -> (singular label, label with "ל" prefix, label with "ב" prefix)
_AXES: dict[str, tuple[str, str, str]] = {
    "employment_periods": ("תקופת העסקה", "לתקופת העסקה", "בתקופת העסקה"),
    "work_patterns": ("דפוס עבודה", "לדפוס עבודה", "בדפוס עבודה"),
    "salary_tiers": ("מדרגת שכר", "למדרגת שכר", "במדרגת שכר"),
}


def fmt_date(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def _iso_to_display(text: str) -> str:
    return _ISO_DATE_RE.sub(lambda m: f"{m.group(3)}.{m.group(2)}.{m.group(1)}", text)


def _error(type_: str, message: str, **details: Any) -> dict[str, Any]:
    return {"type": type_, "message": message, "details": details}


def _parse_date_field(value: Any, label: str, field_name: str, errors: list[dict]) -> date | None:
    """Parse an ISO date; append a Hebrew error and return None when missing or invalid."""
    if value is None or (isinstance(value, str) and not value.strip()):
        errors.append(_error("missing_date", f"ב{label} יש להזין {field_name}."))
        return None
    if not isinstance(value, str):
        errors.append(_error("invalid_date", f"ב{label} {field_name} אינו תקין."))
        return None
    try:
        parsed = date.fromisoformat(value.strip()[:10])
    except ValueError:
        errors.append(_error("invalid_date", f"ב{label} {field_name} אינו תקין."))
        return None
    if parsed < MIN_SUPPORTED_DATE:
        errors.append(_error(
            "date_out_of_range",
            f"ב{label} {field_name} ({fmt_date(parsed)}) מוקדם מדי. "
            f"התוכנה מחשבת רק מ-{fmt_date(MIN_SUPPORTED_DATE)}.",
        ))
        return None
    if parsed.year > MAX_SUPPORTED_YEAR:
        errors.append(_error(
            "date_out_of_range",
            f"ב{label} {field_name} ({fmt_date(parsed)}) מאוחר מדי.",
        ))
        return None
    return parsed


def _parse_number(value: Any) -> Decimal | None:
    """Parse a finite number; None for missing, garbage, NaN or Infinity."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite():
        return None
    return number


def _validate_ranges(items: Any, axis: str, errors: list[dict]) -> None:
    if not isinstance(items, list):
        return
    singular = _AXES[axis][0]
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        label = f"{singular} {index}"
        start = _parse_date_field(item.get("start"), label, "תאריך התחלה", errors)
        end = _parse_date_field(item.get("end"), label, "תאריך סיום", errors)
        if start and end and start > end:
            errors.append(_error(
                "invalid_range",
                f"ב{label} תאריך הסיום ({fmt_date(end)}) מוקדם מתאריך ההתחלה ({fmt_date(start)}).",
                item_index=index,
            ))


def _validate_lodging_overlaps(periods: list[tuple[int, date, date, dict]], errors: list[dict]) -> None:
    """Lodging periods must not overlap (meal-allowance/SKILL.md §3 LodgingInput)."""
    for i, (idx_a, start_a, end_a, _) in enumerate(periods):
        for idx_b, start_b, end_b, _ in periods[i + 1:]:
            overlap_start = max(start_a, start_b)
            overlap_end = min(end_a, end_b)
            if overlap_start <= overlap_end:
                errors.append(_error(
                    "lodging_overlap",
                    f"יש חפיפה בין תקופת לינה {idx_a} לתקופת לינה {idx_b}, "
                    f"מ-{fmt_date(overlap_start)} עד {fmt_date(overlap_end)}.",
                    item_a_index=idx_a, item_b_index=idx_b,
                ))


def _lodging_nights_per_unit(period: dict) -> int | None:
    total = 0
    for group in period.get("visit_groups") or []:
        if not isinstance(group, dict):
            continue
        nights = _parse_number(group.get("nights_per_visit", 1))
        count = _parse_number(group.get("count", 1))
        if nights is None or count is None:
            return None
        total += int(nights) * int(count)
    return total


def _validate_lodging_nights(
    periods: list[tuple[int, date, date, dict]], work_patterns: Any, errors: list[dict],
) -> None:
    """Weekly lodging: nights per cycle cannot exceed the work days in that cycle.

    Checked against simple weekly work patterns that overlap the lodging period (their
    work_days are the actual days); cyclic and statistical patterns are not checked here.
    """
    if not isinstance(work_patterns, list):
        return
    for index, start, end, period in periods:
        if period.get("pattern_type") != "weekly":
            continue
        nights = _lodging_nights_per_unit(period)
        if not nights:
            continue
        cycle_weeks = _parse_number(period.get("cycle_weeks", 1)) or Decimal(1)
        cycle_weeks = max(1, int(cycle_weeks))
        for wp in work_patterns:
            if not isinstance(wp, dict) or wp.get("pattern_type") not in (None, "weekly_simple"):
                continue
            work_days = wp.get("work_days")
            if not isinstance(work_days, list) or not work_days:
                continue
            try:
                wp_start = date.fromisoformat(str(wp.get("start"))[:10])
                wp_end = date.fromisoformat(str(wp.get("end"))[:10])
            except ValueError:
                continue
            if wp_start > end or wp_end < start:
                continue
            max_nights = len(set(work_days)) * cycle_weeks
            if nights > max_nights:
                unit = "לשבוע" if cycle_weeks == 1 else f"ל-{cycle_weeks} שבועות"
                errors.append(_error(
                    "lodging_nights_exceed_work_days",
                    f"בתקופת לינה {index} יש {nights} לילות {unit}, יותר מימי העבודה "
                    f"לפי דפוס העבודה ({max_nights}).",
                    item_index=index,
                ))
                break


def _latest_employment_end(periods: Any) -> date | None:
    """Latest valid employment-period end, or None."""
    ends = []
    for period in periods if isinstance(periods, list) else []:
        if isinstance(period, dict) and isinstance(period.get("end"), str):
            try:
                ends.append(date.fromisoformat(period["end"].strip()[:10]))
            except ValueError:
                pass
    return max(ends) if ends else None


def _validate_worked_holidays(data: dict[str, Any], errors: list[dict]) -> None:
    """Which holidays were worked: known holidays only, each exception with its year and answer."""
    listed, exceptions = data.get("worked_holidays"), data.get("worked_holiday_exceptions")
    ok = listed in (None, "") or (isinstance(listed, list) and all(h in HOLIDAY_NAMES for h in listed))
    ok = ok and (exceptions in (None, "") or (isinstance(exceptions, list) and all(
        isinstance(x, dict) and type(x.get("year")) is int and isinstance(x.get("worked"), bool)
        and x.get("holiday_id") in HOLIDAY_NAMES for x in exceptions)))
    if not ok:
        errors.append(_error("invalid_worked_holidays", "סימון החגים שהעובד עבד בהם אינו תקין. יש לסמן אותם מחדש."))


def validate_calculate_request(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return a list of Hebrew validation errors for a /calculate request (empty = OK)."""
    errors: list[dict[str, Any]] = []

    # No filing date: limitation is measured from the calculation date (limitation/SKILL.md,
    # user decision 09.12.2026), so a missing date is not an error
    raw_filing = data.get("filing_date")
    if raw_filing is None or (isinstance(raw_filing, str) and not raw_filing.strip()):
        filing = None
    else:
        filing = _parse_date_field(raw_filing, "תאריך הגשת התביעה", "תאריך", errors)
    # Re-word the filing-date messages: "תאריך הגשת התביעה: יש להזין תאריך" -> clearer wording
    for e in errors:
        if e["type"] == "missing_date":
            e["message"] = "יש להזין את תאריך הגשת התביעה."
        else:
            e["message"] = e["message"].replace("בתאריך הגשת התביעה תאריך", "תאריך הגשת התביעה")
    # The claim is filed after the work ended, never before (user decision 10.12.2026)
    work_end = _latest_employment_end(data.get("employment_periods"))
    if filing and work_end and filing < work_end:
        errors.append(_error(
            "filing_before_end",
            f"תאריך הגשת התביעה ({fmt_date(filing)}) הוא לפני סיום העבודה ({fmt_date(work_end)}).",
        ))

    errors.extend(missing_required(data))
    _validate_worked_holidays(data, errors)

    for axis in _AXES:
        _validate_ranges(data.get(axis), axis, errors)

    tiers = data.get("salary_tiers")
    if isinstance(tiers, list):
        for index, tier in enumerate(tiers, start=1):
            if not isinstance(tier, dict):
                continue
            amount = _parse_number(tier.get("amount", 0))
            if amount is None:
                errors.append(_error("invalid_amount", f"במדרגת שכר {index} הסכום אינו תקין."))
            elif amount < 0:
                errors.append(_error("negative_amount", f"במדרגת שכר {index} הסכום שלילי."))
            if tier.get("type") == "monthly" and tier.get("absence_deduction"):
                days = _parse_number(tier.get("absence_divisor_days"))
                if days is None or days <= 0:
                    errors.append(_error(
                        "missing_absence_divisor",
                        f"במדרגת שכר {index} סומן ניכוי על ימי היעדרות, אבל לא הוזן מספר הימים שהשכר החודשי מחולק בהם.",
                    ))

    lodging = data.get("lodging_input")
    cd = data.get("claim_document")
    if isinstance(cd, dict) and cd.get("lodging_place") == "home":
        lodging = None  # slept at home: the lodging periods are kept on the form but not used
    if isinstance(lodging, dict) and isinstance(lodging.get("periods"), list):
        valid_periods: list[tuple[int, date, date, dict]] = []
        for index, period in enumerate(lodging["periods"], start=1):
            if not isinstance(period, dict):
                continue
            label = f"תקופת לינה {index}"
            start = _parse_date_field(period.get("start"), label, "תאריך התחלה", errors)
            end = _parse_date_field(period.get("end"), label, "תאריך סיום", errors)
            if start and end and start > end:
                errors.append(_error(
                    "invalid_range",
                    f"ב{label} תאריך הסיום ({fmt_date(end)}) מוקדם מתאריך ההתחלה ({fmt_date(start)}).",
                ))
            elif start and end:
                valid_periods.append((index, start, end, period))
        _validate_lodging_overlaps(valid_periods, errors)
        _validate_lodging_nights(valid_periods, data.get("work_patterns"), errors)

    deductions = data.get("deductions_input")
    if isinstance(deductions, dict):
        for key, value in deductions.items():
            number = _parse_number(value)
            if number is None:
                errors.append(_error("invalid_amount", "באחת מהפרשות המעסיק הסכום אינו תקין.", field=key))
            elif number < 0:
                errors.append(_error("negative_amount", "באחת מהפרשות המעסיק הסכום שלילי.", field=key))

    rsi = data.get("right_specific_inputs")
    severance = rsi.get("severance") if isinstance(rsi, dict) else None
    rows = severance.get("deposit_periods") if isinstance(severance, dict) else None
    for index, row in enumerate(rows if isinstance(rows, list) else [], start=1):
        raw = (row.get("start"), row.get("end")) if isinstance(row, dict) else (None, None)
        if not any(raw):
            continue  # an empty row
        label = f"תקופת הפקדה לפיצויים {index}"
        start = _parse_date_field(raw[0], label, "תאריך ההתחלה", errors)
        end = _parse_date_field(raw[1], label, "תאריך הסיום", errors)
        if start and end and start > end:
            errors.append(_error("invalid_date", f"בתקופת הפקדה לפיצויים {index} תאריך הסיום קודם לתאריך ההתחלה."))
    vacation = rsi.get("vacation") if isinstance(rsi, dict) else None
    if isinstance(vacation, dict) and vacation.get("deduct_used_days"):
        raw = vacation.get("used_days_total")
        if raw not in (None, ""):
            number = _parse_number(raw)
            if number is None:
                errors.append(_error("invalid_number", "מספר ימי החופשה שנוצלו אינו תקין."))
            elif number < 0:
                errors.append(_error("invalid_number", "מספר ימי החופשה שנוצלו שלילי."))

    return errors


def _item_labels(data: dict[str, Any]) -> dict[str, tuple[str, str]]:
    """Map item id -> (axis, 'תקופת העסקה 2')."""
    labels: dict[str, tuple[str, str]] = {}
    for axis, (singular, _, _) in _AXES.items():
        items = data.get(axis)
        if not isinstance(items, list):
            continue
        for index, item in enumerate(items, start=1):
            if isinstance(item, dict) and item.get("id"):
                labels.setdefault(str(item["id"]), (axis, f"{singular} {index}"))
    return labels


def _display_iso(value: Any) -> str:
    return _iso_to_display(str(value)) if value else ""


def humanize_pipeline_errors(errors: list[dict[str, Any]], data: dict[str, Any]) -> list[dict[str, Any]]:
    """Rewrite pipeline error messages for the user: item numbers instead of ids, DD.MM.YYYY dates.

    Only the message text changes; type and details stay as the pipeline produced them.
    """
    labels = _item_labels(data)

    def label_of(item_id: Any) -> str | None:
        found = labels.get(str(item_id)) if item_id is not None else None
        return found[1] if found else None

    def prefixed(item_id: Any, prefix_index: int) -> str | None:
        found = labels.get(str(item_id)) if item_id is not None else None
        if not found:
            return None
        axis, label = found
        number = label.rsplit(" ", 1)[1]
        return f"{_AXES[axis][prefix_index]} {number}"

    out = []
    for err in errors:
        message = err.get("message", "")
        details = err.get("details") or {}
        etype = err.get("type")
        new_message: str | None = None

        if etype == "overlap_within_axis":
            a = label_of(details.get("item_a_id"))
            b = prefixed(details.get("item_b_id"), 1)
            if a and b:
                new_message = (
                    f"יש חפיפה בין {a} {b}, "
                    f"מ-{_display_iso(details.get('overlap_start'))} עד {_display_iso(details.get('overlap_end'))}."
                )
        elif etype == "uncovered_range":
            ep = label_of(details.get("employment_period_id"))
            axis = err.get("axis") or ("salary_tiers" if "שכר" in message else "work_patterns")
            if ep and axis in _AXES:
                new_message = (
                    f"{ep} לא מכוסה {_AXES[axis][2]} "
                    f"מ-{_display_iso(details.get('gap_start'))} עד {_display_iso(details.get('gap_end'))}."
                )
        elif etype == "invalid_range":
            item = label_of(details.get("item_id"))
            if item:
                new_message = (
                    f"ב{item} תאריך הסיום ({_display_iso(details.get('end'))}) "
                    f"מוקדם מתאריך ההתחלה ({_display_iso(details.get('start'))})."
                )

        if new_message is None:
            # Generic: replace any known id with its label and ISO dates with DD.MM.YYYY
            new_message = message
            for item_id, (_, label) in labels.items():
                if item_id and item_id in new_message:
                    new_message = new_message.replace(item_id, label)
            new_message = _iso_to_display(new_message)

        out.append({**err, "message": new_message})
    return out
