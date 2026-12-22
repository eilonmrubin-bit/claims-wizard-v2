"""Intake questionnaire (שאלון קליטה) → a new client.

The questionnaire page (questionnaire/index.html) saves a text file in the client's folder in
the office Drive (or, as a fallback, a WhatsApp message / copied text) whose last line is
"#שאלון:<base64url JSON>". This module reads that line (or the raw JSON) and builds
a client file in the same shape as a shared .ashaf file, so case_transfer.import_case can
save it. The question ids are those of questionnaire/questions.json; the rules are in
docs/skills/intake-questionnaire/SKILL.md.

Nothing here guesses: an answer that does not fit a form field goes to the client's notes,
and what the office still has to check is listed as yellow flags in the "קליטה" tab.
"""

import base64
import calendar
import json
import re
from datetime import date, datetime
from typing import Any

from . import __version__

MARKER = "#שאלון:"
SOURCE = "questionnaire"

INDUSTRIES = {"general", "construction", "cleaning", "agriculture", "gardening", "metal", "wood", "garages", "halls"}
SALARY_TYPES = {"hourly", "daily", "monthly"}
LODGING_PLACES = {"sites", "employer_apartment", "own_apartment"}
END_REASONS = {"fired": "fired", "resigned": "resigned", "other_stop": "other_stop"}
RESIGN_REASONS = {"wage_withholding", "pay_cut", "no_payslips", "humiliation"}
PAYSLIPS = {"received", "fictitious", "none"}
PERMITS = {"with", "bought", "without"}

FREQUENCY_HE = {"weekly": "כל שבוע", "biweekly": "כל שבועיים", "monthly": "כל חודש", "other": "אחר"}
RESIGN_REASON_HE = {"wage_withholding": "השכר לא שולם בזמן", "pay_cut": "הורדת שכר", "no_payslips": "לא ניתנו תלושים", "humiliation": "יחס משפיל"}
PAYMENT_HE = {"cash": "מזומן", "check": "צ'ק", "transfer": "העברה לבנק"}

# Text answers kept as notes, in this order, with their Hebrew title
NOTE_FIELDS = [
    ("phone", "טלפון"),
    ("work_phone", "הטלפון שממנו דיבר עם המעסיק וחברת הסלולר"),
    ("employer_phone", "טלפון המעסיק"),
    ("employer_proof", "מסמכים עם שם העסק"),
    ("employer_owner", "בעל העסק או המנהל"),
    ("owner_father", "שם האב של בעל העסק"),
    ("work_place", "מקום העבודה בפועל"),
    ("long_break_details", "הפסקה של יותר מחודש"),
    ("hours_changed_details", "שינוי בימים או בשעות"),
    ("salary_changes", "שינויים בשכר"),
    ("payer_details", "מי שילם את השכר"),
    ("intermediary_details", "גורם נוסף (קבלן או חברת כוח אדם)"),
    ("permit_cost", "תשלום על ההיתר"),
    ("friday_pay", "שכר ביום שישי"),
    ("ot_premium_details", "תוספת ששולמה על שעות נוספות"),
    ("home_days", "ימי היציאה הביתה"),
    ("driver", "הנהג שהסיע לעבודה"),
    ("notes", "הערות הלקוח"),
]


# yes/no answers kept as note lines (title, text when yes, text when no)
YESNO_NOTES = [
    ("speaks_hebrew", "דובר עברית", "לא דובר עברית (לבדוק צורך במתורגמן)"),
    ("ot_premium_paid", "קיבל תוספת על שעות נוספות", "לא קיבל תוספת על שעות נוספות"),
    ("slept_with_unpermitted", "ישנו איתו עובדים מהשטחים בלי היתר", None),
    ("friday_pay_different", None, "ביום שישי קיבל את השכר הרגיל"),  # yes: the friday_pay line
]


# =============================================================================
# Reading the message
# =============================================================================


def _decode(token: str) -> dict[str, Any] | None:
    token = re.sub(r"\s+", "", token)
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def read_questionnaire(content: str) -> dict[str, Any] | None:
    """The questionnaire payload {q, lang, staff, at, a} in a pasted message or file, or None."""
    if not isinstance(content, str):
        return None
    data = None
    if MARKER in content:
        data = _decode(content.rsplit(MARKER, 1)[1].strip().split("\n")[0])
    else:
        try:
            parsed = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            parsed = None
        if isinstance(parsed, dict) and "q" in parsed and "a" in parsed:
            data = parsed
    if not data or not isinstance(data.get("a"), dict):
        return None
    return data


# =============================================================================
# Answers → form fields
# =============================================================================


def _text(a: dict, key: str) -> str | None:
    v = a.get(key)
    return v.strip() if isinstance(v, str) and v.strip() else None


def _number(a: dict, key: str) -> float | None:
    v = a.get(key)
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            return float(v.replace(",", "").strip())
        except ValueError:
            return None
    return None


def _amount(v: float) -> str:
    """Decimal as text, like the form saves it ("300", "52.5")."""
    return str(int(v)) if float(v).is_integer() else str(v)


def _month(a: dict, key: str, last_day: bool) -> date | None:
    v = _text(a, key)
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", v or "")
    if not m:
        return None
    year, month = int(m.group(1)), int(m.group(2))
    if not 1 <= month <= 12:
        return None
    day = calendar.monthrange(year, month)[1] if last_day else 1
    return date(year, month, day)


DAY_HE = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]


def _range(low: str, high: str | None) -> str:
    return f"{low}-{high}" if high and high != low else low


def _long_days(a: dict, per_day: dict, end_t: str, shift, start_t: str) -> tuple[str, list[int]] | None:
    """Long days (user, 21.12.2026): the claim states the plaintiff's range, the form gets the LOW side.

    The lowest number of days gets the earliest end time, on the first regular days of the week
    (Friday and Saturday are not chosen). Returns the claim sentence (it completes "לגרסת התובע,"
    with no subject and no final period) and the chosen days.
    """
    if a.get("long_days") is not True:
        return None
    low, high = _number(a, "long_days_min"), _number(a, "long_days_max")
    end_from, end_to = _time(a, "long_end_from"), _time(a, "long_end_to")
    if not low or low < 1 or not end_from or end_from <= end_t:
        return None
    low_n = int(low)
    high_n = int(high) if high and high >= low else None
    regular = [int(d) for d in sorted(per_day, key=int) if int(d) not in (5, 6)]
    chosen = regular[:low_n]
    if not chosen:
        return None
    for d in chosen:
        per_day[str(d)] = {"shifts": [shift(start_t, end_from)]}
    days = _range(str(low_n), str(high_n) if high_n else None)
    hours = _range(end_from[:5], end_to[:5] if end_to and end_to > end_from else None)
    word = "יום אחד" if days == "1" else f"{days} ימים"
    worked = "עבדה" if a.get("gender") == "female" else "עבד"
    return f"לכל הפחות {word} בשבוע {worked} עד השעה {hours}", chosen


def _time(a: dict, key: str) -> str | None:
    v = _text(a, key)
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", v or "")
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return f"{int(m.group(1)):02d}:{m.group(2)}:00"


def _collected_on(data: dict) -> date:
    try:
        return datetime.fromisoformat(str(data.get("at", "")).replace("Z", "+00:00")).date()
    except ValueError:
        return date.today()


def build_input(data: dict[str, Any]) -> dict[str, Any]:
    """Questionnaire payload → client input (SSOT layer 0) with its intake flags."""
    a = data["a"]
    flags: list[dict[str, str]] = []

    def flag(text: str, severity: str = "yellow", kind: str = "questionnaire") -> None:
        flags.append({"severity": severity, "type": kind, "text": text})

    if data.get("handover"):
        flag("הועבר מנסרין להמשך הקליטה אצל חנוך: לקוח דובר עברית.")
    if data.get("missing"):
        flag(f"השאלון נשמר חלקי: {len(data['missing'])} שאלות חובה לא נענו. לראות ב\"סיכום בעברית\" ולהשלים.")

    # --- personal ---
    name = " ".join((_text(a, "full_name") or "").split())
    words = name.split(" ") if name else []
    if len(words) >= 4:
        # first name + family name (user, 21.12.2026): a Palestinian full name is "first, father,
        # grandfather, family", and the claim names the first and the fourth (from the 4th on, so
        # "אבו X" stays whole)
        first, last = words[0], " ".join(words[3:])
        flag(f"השם המלא בשאלון: {name}. נרשמו השם הפרטי והשם הרביעי (שם המשפחה): {first} {last}. "
             "אם שם המשפחה בן שתי מילים, לבדוק.")
    else:
        first, _, last = name.partition(" ")
    personal: dict[str, Any] = {"first_name": first or None, "last_name": last.strip() or None}
    if _text(a, "id_number"):
        personal["id_number"] = re.sub(r"\D", "", a["id_number"]) or a["id_number"]
    birth_year = _number(a, "birth_year")
    if birth_year and 1900 < birth_year < 2100:
        personal["birth_year"] = int(birth_year)
    else:
        flag("חסרה שנת לידה.")
    if a.get("settlement") is True:
        personal["residency"] = "area"

    # --- employer ---
    defendant: dict[str, Any] = {"name": _text(a, "employer_name")}
    if _text(a, "employer_id"):
        defendant["id_number"] = re.sub(r"\D", "", a["employer_id"]) or a["employer_id"]
    else:
        flag("חסר מספר החברה (ח\"פ) או ת\"ז של המעסיק.", "red", "employer_id")
    if _text(a, "employer_address"):
        defendant["address"] = a["employer_address"].strip()
    if a.get("same_payer") is False:
        flag("מי ששילם את השכר אינו מי שאצלו עבד. לבדוק חברת כוח אדם ונתבעים נוספים.")
    if a.get("ot_premium_paid") is True:
        flag("הלקוח אומר שקיבל תוספת על שעות נוספות. לבדוק כמה שולם ולנכות זאת מהתביעה.")
    if a.get("permit_deducted") is True:
        amount = _number(a, "permit_deduction_amount")
        def shown(key: str) -> str | None:
            m = _month(a, key, last_day=False)
            return m.strftime("%m.%Y") if m else None
        frm = shown("permit_deduction_from") or "תחילת העבודה (לא צוין)"
        to = shown("permit_deduction_to") or "סוף העבודה"
        amount_txt = f"{amount:,.2f} ₪ לחודש" if amount else "סכום לא צוין"
        flag(f"המעסיק ניכה משכר העובד את עלות היתר העבודה: {amount_txt}, מ-{frm} עד {to}. "
             "זה ניכוי שלא כדין: להוסיף עילה \"השלמת שכר - ניכויים שלא כדין\".")
    if a.get("intermediary") is True:
        flag("בין העובד למעסיק בפועל עמד קבלן או חברת כוח אדם. לבדוק נתבעים נוספים (חברת כוח אדם, חברת משתמש).")

    industry = a.get("industry") if a.get("industry") in INDUSTRIES else "general"
    specific: dict[str, Any] = {}
    if industry == "wood" and a.get("employer_over_20") is True:
        industry = "wood_large"
    if industry == "metal" and a.get("employer_over_20") is True:
        specific["industry"] = {"employer_size": "large"}

    # --- period ---
    start = _month(a, "start_month", last_day=False)
    collected_on = _collected_on(data)
    end = _month(a, "end_month", last_day=True)
    if a.get("still_working") is True:
        end = collected_on
    if a.get("long_break") is True:
        flag("הייתה הפסקה של יותר מחודש. לפצל את תקופת העבודה לפי הפרטים בהערות.")

    hours_full_version: str | None = None
    periods: list[dict] = []
    patterns: list[dict] = []
    tiers: list[dict] = []
    if start and end and start <= end:
        s, e = start.isoformat(), end.isoformat()
        periods.append({"id": "ep1", "start": s, "end": e})

        # --- hours: one weekly pattern for the whole period ---
        days = [d for d in a.get("work_days") or [] if isinstance(d, int) and 0 <= d <= 6]
        start_t, end_t = _time(a, "start_time"), _time(a, "end_time")
        brk = _number(a, "break_minutes")
        fri_brk = _number(a, "friday_break_minutes")
        if days and start_t and end_t:
            def shift(st: str, en: str, minutes: float | None = brk) -> dict:
                sh: dict[str, Any] = {"start_time": st, "end_time": en}
                if minutes:
                    sh["break_minutes"] = int(minutes)
                return sh

            fri_start, fri_end = _time(a, "friday_start"), _time(a, "friday_end")
            per_day = {}
            for d in sorted(set(days)):
                if d == 5 and a.get("friday_different") is True and fri_start and fri_end:
                    per_day[str(d)] = {"shifts": [shift(fri_start, fri_end, fri_brk if fri_brk is not None else brk)]}
                else:
                    per_day[str(d)] = {"shifts": [shift(start_t, end_t)]}
            long_days = _long_days(a, per_day, end_t, shift, start_t)
            if long_days:
                hours_full_version, chosen = long_days
                flag("לגרסת הלקוח, " + hours_full_version + ". הוזן הצד הנמוך: "
                     f"{len(chosen)} ימים בשבוע ({', '.join(DAY_HE[d] for d in chosen)}) עד השעה "
                     f"{_time(a, 'long_end_from')[:5]}. לבדוק ולשנות לפי שיקול דעתך.")
            patterns.append({
                "id": "wp1", "start": s, "end": e, "pattern_type": "weekly_simple",
                "work_days": sorted(set(days)),
                "default_shifts": [{"start_time": start_t, "end_time": end_t}],
                "default_breaks": [], "per_day": per_day, "input_mode": "time_range",
            })
        else:
            flag("חסרים ימי העבודה או שעות היום הרגיל.")
        if a.get("hours_changed") is True:
            flag("הימים או השעות השתנו במהלך התקופה. לפצל את דפוס העבודה לפי הפרטים בהערות.")
        if a.get("nights") is True:
            n = _number(a, "nights_per_month")
            flag(f"עבד גם בלילות ({_amount(n)} לילות בחודש בערך). להוסיף משמרות לילה לדפוס." if n
                 else "עבד גם בלילות. להוסיף משמרות לילה לדפוס.")

        # --- salary: one tier; changes are in the notes ---
        amount = _number(a, "salary_amount")
        stype = a.get("salary_type")
        if amount and amount > 0 and stype in SALARY_TYPES:
            tier: dict[str, Any] = {
                "id": "st1", "start": s, "end": e, "amount": _amount(amount),
                "type": stype, "net_or_gross": "net",
            }
            if stype in ("daily", "monthly") and a.get("long_day_paid") in ("same", "extra"):
                tier["is_global"] = a["long_day_paid"] == "same"
            tiers.append(tier)
        else:
            flag("חסרים סוג השכר או הסכום.")
        if a.get("salary_changed") is True:
            flag("השכר השתנה במהלך התקופה. להוסיף מדרגות שכר לפי הפרטים בהערות.")
    else:
        flag("חסרים תאריך התחלה או תאריך סיום, או שהם לא תקינים.", "red", "employment_period")

    # --- termination ---
    termination = None if a.get("still_working") is True else END_REASONS.get(a.get("end_reason"))
    if a.get("still_working") is not True and not termination:
        flag("לא ידוע איך הסתיימה העבודה.")
    claim: dict[str, Any] = {
        **({"hours_full_version": hours_full_version} if hours_full_version else {}),
        "plaintiff_gender": "female" if a.get("gender") == "female" else "male",
    }
    if termination == "resigned" and a.get("resign_reason") in RESIGN_REASONS:
        # Whether this is a resignation that counts as dismissal is the lawyer's decision
        flag(f"התפטר בגלל: {RESIGN_REASON_HE[a['resign_reason']]}. לשקול התפטרות בדין מפוטר.")
    if termination == "fired":
        if a.get("notice_given") is True:
            claim["no_prior_notice"] = False
        if a.get("hearing") is True:
            claim["no_hearing"] = False

    # --- documents, lodging, money ---
    if _text(a, "residence"):
        claim["plaintiff_residence"] = a["residence"].strip()
    # the affidavit's opening (affidavit skill §2): the deponent's language
    if isinstance(a.get("speaks_hebrew"), bool):
        claim["deponent_language"] = "hebrew" if a["speaks_hebrew"] else "arabic"
    if _text(a, "job_title"):
        claim["job_title"] = a["job_title"].strip()
    if a.get("work_permit") in PERMITS:
        claim["work_permit"] = a["work_permit"]
    # Permit cost deducted from wages: the "השלמת שכר - ניכויים שלא כדין" cause (user, 21.12.2026).
    # Shape agreed with the claim-wording thread: {monthly_amount, start "YYYY-MM", end "YYYY-MM"},
    # period inclusive; an empty bound = the employment's first / last month.
    if a.get("permit_deducted") is True and claim.get("work_permit") != "without":
        amount = _number(a, "permit_deduction_amount")
        d_from = _month(a, "permit_deduction_from", last_day=False) or start
        d_to = _month(a, "permit_deduction_to", last_day=False) or end
        if amount and amount > 0 and d_from and d_to and d_from <= d_to:
            claim["permit_deduction"] = {"monthly_amount": amount, "start": d_from.strftime("%Y-%m"),
                                         "end": d_to.strftime("%Y-%m")}
        else:
            flag("חסר סכום או תקופה לניכוי עלות ההיתר. להשלים בטופס.")
    # No answer = no payslips (user, 21.12.2026); without a permit there are never payslips
    if claim.get("work_permit") != "without" and a.get("payslips") in PAYSLIPS:
        claim["payslips"] = a["payslips"]
    else:
        claim["payslips"] = "none"
    if a.get("contract") == "none":
        claim["no_employment_notice"] = True
    elif a.get("contract") == "hebrew_only":
        claim["contract_hebrew_only"] = True
    if _text(a, "managers"):
        claim["managers"] = [{"role": "", "name": line.strip()} for line in a["managers"].splitlines() if line.strip()]

    if a.get("home_daily") is True:
        claim["lodging_place"] = "home"
    elif a.get("home_daily") is False:
        if a.get("lodging_place") in LODGING_PLACES:
            claim["lodging_place"] = a["lodging_place"]
        freq = FREQUENCY_HE.get(a.get("return_frequency"), "")
        flag(f"לן מחוץ לביתו{f' וחזר הביתה {freq}' if freq else ''}. להזין את תקופות הלינה בסעיף הלינה.")
    cost = _number(a, "travel_cost")
    if cost:
        claim["home_travel_cost"] = _amount(cost)

    unpaid = _number(a, "unpaid_amount")
    if a.get("unpaid") is True:
        if unpaid:
            claim["manual_items"] = {"unpaid_wages": _amount(unpaid)}
        else:
            flag("המעסיק נשאר חייב שכר, הסכום לא ידוע.")

    deductions: dict[str, str] = {}
    end_pay = _number(a, "end_payment_amount")
    if a.get("end_payment") is True and end_pay:
        deductions["severance"] = _amount(end_pay)

    if a.get("pension_before") is True:
        specific["pension"] = {"insured_at_start": True}
    if not personal.get("residency") and data.get("lang") == "he":
        flag("השאלון מולא בעברית. לבדוק אם הלקוח תושב ישראל (סעיף פרטים אישיים).")

    # --- notes ---
    note_lines = [f"{title}: {a[key].strip()}" for key, title in NOTE_FIELDS if _text(a, key)]
    for key, yes, no in YESNO_NOTES:
        line = yes if a.get(key) is True else no if a.get(key) is False else None
        if line:
            note_lines.append(line)
    if _number(a, "lodging_paid"):
        note_lines.append(f"שילם על הלינה: {_number(a, 'lodging_paid'):g} ₪ לחודש")
    if a.get("payment_method") in PAYMENT_HE:
        note_lines.insert(0, f"אופן תשלום השכר: {PAYMENT_HE[a['payment_method']]}")

    result: dict[str, Any] = {
        "case_metadata": {
            "case_name": name or "לקוח מהשאלון",
            "notes": "\n".join(["נקלט משאלון הקליטה.", *note_lines]),
        },
        "personal_details": {k: v for k, v in personal.items() if v is not None},
        "defendant_details": {k: v for k, v in defendant.items() if v is not None},
        "employment_periods": periods,
        "work_patterns": patterns,
        "salary_tiers": tiers,
        "rest_day": "saturday",
        "industry": industry,
        "worked_on_holidays": a.get("holidays_worked") is True,
        "termination_reason": termination,
        "is_cleaning_supervisor": industry == "cleaning" and a.get("cleaning_supervisor") is True,
        "seniority_input": {"method": "prior_plus_pattern", "prior_months": 0},
        "deductions_input": deductions,
        "right_specific_inputs": specific,
        "claim_document": claim,
        "intake": {"source": SOURCE, "collected_at": data.get("at"), "evidence": [], "unproven_claims": [], "flags": flags},
    }
    return result


def questionnaire_case(content: str, file: str | None = None) -> dict[str, Any] | None:
    """A client file (same shape as a shared .ashaf) built from a questionnaire, or None.
    The client keeps the questionnaire it came from (intake.questionnaire), so a later version
    of the same questionnaire can be shown as an update (app/questionnaire_sync.py)."""
    data = read_questionnaire(content)
    if data is None:
        return None
    from datetime import date
    from .questionnaire_sync import snapshot
    built = build_input(data)
    snap = snapshot(data, file)
    snap["imported_at"] = date.today().isoformat()
    built["intake"]["questionnaire"] = snap
    return {"version": __version__, "input": built}


# the client details the user approved before opening (user 21.12.2026: the wizard proposes the
# name, ID and defendant from the questionnaire; the user confirms or corrects them)
_DETAIL_FIELDS = {"first_name": ("personal_details", "first_name"), "last_name": ("personal_details", "last_name"),
                  "id_number": ("personal_details", "id_number"),
                  "defendant_name": ("defendant_details", "name"), "defendant_id": ("defendant_details", "id_number")}


def proposed_details(content: str) -> dict[str, Any] | None:
    """What the questionnaire says about who the client and the defendant are, as a proposal."""
    data = read_questionnaire(content)
    if data is None:
        return None
    built = build_input(data)
    out: dict[str, Any] = {k: (built.get(section) or {}).get(key) or "" for k, (section, key) in _DETAIL_FIELDS.items()}
    full = (data.get("a") or {}).get("full_name")
    out["full_name"] = " ".join(full.split()) if isinstance(full, str) else ""
    return out


def apply_details(input_data: dict[str, Any], details: dict[str, Any]) -> None:
    for k, (section, key) in _DETAIL_FIELDS.items():
        v = details.get(k)
        if isinstance(v, str):
            v = " ".join(v.split())[:120]
            target = input_data.setdefault(section, {})
            if v:
                target[key] = v
            else:
                target.pop(key, None)
