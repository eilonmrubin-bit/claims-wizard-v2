"""Where the form of a client differs from the questionnaire it was opened from (user, 24.12.2026).

A detail changed by mistake after the import is seen on the page "שאלון קליטה". Display only: a
difference may be the user's own correction, so nothing is changed and nothing is blocked. The
questionnaire's side is what the import (questionnaire_import.build_input) puts in the form.
"""

from __future__ import annotations

from typing import Any, Callable

from .questionnaire_format import by_id

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]
RIGHTS = {"overtime": "שעות נוספות", "holidays": "דמי חגים", "severance": "פיצויי פיטורים", "travel": "דמי נסיעות",
          "training_fund": "קרן השתלמות"}
_UNIT = {"hourly": "לשעה", "daily": "ליום", "monthly": "לחודש", "per_shift": "למשמרת"}
_TERMINATION = {"fired": "פוטר", "resigned_as_fired": "התפטר בדין מפוטר", "resigned": "התפטר", "other_stop": "הפסקת עבודה אחרת"}
_INDUSTRY = {"wood_large": "נגרות ועץ (מעל 20 עובדים)"}


def _text(v: Any) -> str:
    return " ".join(str(v).split())


def _yes(v: Any) -> str:
    return "כן" if v is True else "לא"


def _amount(v: Any) -> str:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return _text(v)
    return f"{n:,.2f}".removesuffix(".00")


def _option(question: str) -> Callable[[Any], str]:
    def shown(v: Any) -> str:
        options = {o["v"]: o["he"] for o in by_id()[question]["options"]}
        return options.get(v) or _INDUSTRY.get(v) or _text(v)
    return shown


def _date(v: Any) -> str:
    y, _, rest = str(v or "").partition("-")
    m, _, d = rest.partition("-")
    return f"{d[:2]}.{m}.{y}" if d else "לא הוזן"


def _span(row: dict[str, Any]) -> str:
    return f"{_date(row.get('start'))} עד {_date(row.get('end'))}"


def _employment(rows: Any) -> str:
    return "; ".join(_span(r) for r in rows)


def _salary(rows: Any) -> str:
    kind = {"net": "נטו", "gross": "ברוטו"}
    return "; ".join(f"{_span(r)}: {_amount(r.get('amount'))} ₪ {_UNIT.get(r.get('type'), '')} "
                     f"{kind.get(r.get('net_or_gross'), '')}".strip() for r in rows)


def _day_hours(pattern: dict[str, Any], day: int) -> str:
    per_day = pattern.get("per_day") or {}
    own = per_day.get(str(day)) or per_day.get(day)
    shifts = (own or {}).get("shifts") if own else pattern.get("default_shifts")
    out = []
    for s in shifts or []:
        brk = s.get("break_minutes")
        out.append(f"{str(s.get('start_time'))[:5]} עד {str(s.get('end_time'))[:5]}" + (f" (הפסקה {brk} דק')" if brk else ""))
    return " ועוד ".join(out) or "בלי שעות"


def _pattern(p: dict[str, Any]) -> str:
    kind = p.get("pattern_type")
    if kind == "cyclic":
        return f"{_span(p)}: דפוס מחזורי"
    if kind == "statistical":
        return f"{_span(p)}: דפוס סטטיסטי"
    groups: dict[str, list[str]] = {}
    for d in sorted(p.get("work_days") or []):
        groups.setdefault(_day_hours(p, d), []).append(DAYS[d])
    return f"{_span(p)}: " + (", ".join(f"{' '.join(days)} {hours}" for hours, days in groups.items()) or "בלי שעות")


def _patterns(rows: Any) -> str:
    return "; ".join(_pattern(p) for p in rows)


def _lodging(v: Any) -> str:
    out = []
    for p in v.get("periods") or []:
        unit = "לחודש" if p.get("pattern_type") == "monthly" else (
            f"ל-{p['cycle_weeks']} שבועות" if (p.get("cycle_weeks") or 1) > 1 else "לשבוע")
        nights = sum((g.get("nights_per_visit") or 0) * (g.get("count") or 0) for g in p.get("visit_groups") or [])
        out.append(f"{_span(p)}: {nights} לילות {unit}")
    return "; ".join(out)


# (path in the form, title, form section, how it is shown)
_FIELDS: list[tuple[tuple[str, ...], str, str, Callable[[Any], str]]] = [
    (("personal_details", "first_name"), "שם פרטי", "personal", _text),
    (("personal_details", "last_name"), "שם משפחה", "personal", _text),
    (("personal_details", "id_number"), "תעודת זהות", "personal", _text),
    (("personal_details", "birth_year"), "שנת לידה", "personal", _text),
    (("claim_document", "plaintiff_gender"), "מין", "personal", _option("gender")),
    (("defendant_details", "name"), "שם המעסיק", "defendant", _text),
    (("defendant_details", "id_number"), "מספר חברה", "defendant", _text),
    (("defendant_details", "address"), "כתובת המעסיק", "defendant", _text),
    (("employment_periods",), "תקופת העבודה", "employment", _employment),
    (("work_patterns",), "ימים ושעות", "patterns", _patterns),
    (("salary_tiers",), "שכר", "salary", _salary),
    (("industry",), "ענף", "settings", _option("industry")),
    (("termination_reason",), "סיבת סיום העסקה", "settings", lambda v: _TERMINATION.get(v, _text(v))),
    (("worked_on_holidays",), "עבודה בחגים", "settings", _yes),
    (("lodging_input",), "תקופות לינה", "toggles", _lodging),
    (("claim_document", "lodging_place"), "מקום הלינה", "claim_document",
     lambda v: "בביתו" if v == "home" else _option("lodging_place")(v)),
    (("claim_document", "lodging_demand"), "מי דרש ללון", "toggles", _option("lodging_demand")),
    (("claim_document", "employer_transport"), "הסעה הביתה מטעם המעסיק", "toggles", _yes),
    (("claim_document", "lodging_demand_details"), "נסיבות הדרישה ללון", "toggles", _text),
    (("is_renovation_worker",), "עובד שיפוצים", "settings", _yes),
    (("employer_meal_days",), "ימים בשבוע עם ארוחה מהמעסיק", "settings", _text),
    (("claim_document", "home_travel_cost"), "עלות נסיעה הביתה", "claim_document", _amount),
    (("claim_document", "plaintiff_residence"), "יישוב מגורים", "claim_document", _text),
    (("claim_document", "job_title"), "תפקיד", "claim_document", _text),
    (("claim_document", "work_permit"), "היתר עבודה", "claim_document", _option("work_permit")),
    (("claim_document", "payslips"), "תלושי שכר", "claim_document", _option("payslips")),
    (("claim_document", "manual_items", "unpaid_wages"), "חוב שכר", "claim_document", _amount),
    (("deductions_input", "severance"), "תשלום בסיום העבודה", "deductions", _amount),
]


def _get(target: Any, path: tuple[str, ...]) -> Any:
    for k in path:
        target = target.get(k) if isinstance(target, dict) else None
    return target


def _has_hours(patterns: Any) -> bool:
    return any(p.get("work_days") for p in patterns)


def differences(client: dict[str, Any], built: dict[str, Any]) -> list[dict[str, str]]:
    """[{label, questionnaire, form, section}]: only what the questionnaire did fill in the form."""
    out = []
    for path, label, section, show in _FIELDS:
        asked, now = _get(built, path), _get(client, path)
        if asked is None or asked in ("", [], {}) or (path == ("work_patterns",) and not _has_hours(asked)):
            continue
        before = show(asked)
        after = show(now) if now not in (None, "", [], {}) else "לא הוזן"
        if path == ("worked_on_holidays",) and isinstance(client.get("worked_holidays"), list):
            after = "בחלק מהחגים"                # chosen one by one: the flag itself is then false
        if before != after:
            out.append({"label": label, "questionnaire": before, "form": after, "section": section})
    for right, toggle in (built.get("right_toggles") or {}).items():
        mine = _get(client, ("right_toggles", right, "enabled"))
        if toggle.get("enabled") is True and mine is False:
            out.append({"label": RIGHTS.get(right, right), "questionnaire": "מסומן", "form": "לא מסומן", "section": "toggles"})
    return out
