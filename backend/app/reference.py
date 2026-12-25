"""Reference page data: the fixed values the calculator uses.

Builds a plain list of sections and rows for the in-app "values" page.
Every number is read from settings.json, the static data tables or the
module constants that the calculation itself uses, so the page cannot drift
from the code. Only the Hebrew wording lives here.

Read-only: this module never feeds the pipeline.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from .modules.limitation import DEFAULT_WAR_FREEZE
from .modules.overtime.config import DEFAULT_CONFIG as OT_DEFAULTS
from .modules.overtime.stage1_assembly import MAX_GAP_HOURS
from .modules.overtime.stage7_rest_window import REST_WINDOW_HOURS
from .modules.overtime.stage8_pricing import RATE_MULTIPLIERS
from .modules.pattern_translator import (
    DEFAULT_DAY_START,
    DEFAULT_NIGHT_START,
    MAX_CYCLE_LENGTH,
    WEEKS_PER_MONTH,
)
from .modules.pension import CLEANING_PENSION_ADDITIONS, PENSION_RATES
from .modules.salary_conversion import DEFAULT_FULL_TIME_HOURS_BASE
from .utils.static_data import get_static_data

SETTINGS_PATH = Path(__file__).parent.parent / "settings.json"


def _num(value: Any) -> str:
    """Decimal/number → short Hebrew-friendly string (no trailing zeros)."""
    d = Decimal(str(value))
    text = format(d.normalize(), "f")
    return text


def _pct(rate: Any) -> str:
    return f"{_num(Decimal(str(rate)) * 100)}%"


def _d(day: date) -> str:
    return day.strftime("%d.%m.%Y")


def _money(value: Any) -> str:
    return f"{Decimal(str(value)):,.2f} ₪"


def _row(value: str, meaning: str, source: str) -> dict[str, str]:
    return {"value": value, "meaning": meaning, "source": source}


def _load_settings() -> dict[str, Any]:
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        return json.load(f)


def holiday_dates(from_year: int, to_year: int) -> list[dict[str, Any]]:
    """The 9 paid holidays of each year: id and ISO date."""
    data = get_static_data()
    return [{"holiday_id": h.holiday_id, "date": h.gregorian_date.isoformat()}
            for y in range(from_year, to_year + 1) for h in data.get_holiday_dates(y)]


def _overtime_orders(orders: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """What the industry orders change in overtime (settings ot_config.industry_overrides)."""
    rows = []
    for names, ind in (("אולמות וגני אירועים", "halls"), ("עץ", "wood"), ("חקלאות וגננות", "agriculture"),
                       ("מתכת (מעל 20 עובדים)", "metal_large")):
        v = orders.get(ind, {})
        if "threshold_night" in v:
            rows.append(_row(f"{_num(v['threshold_night'])} שעות", f"{names}: הסף היומי במשמרת לילה.", "הגדרות"))
        if "threshold_5day" in v:
            rows.append(_row(f"{_num(v['threshold_5day'])} שעות", f"{names}: הסף היומי לשעות נוספות, גם בשבוע עבודה של 5 ימים.", "הגדרות"))
        if "rest_regular_rate" in v:
            rows.append(_row(_pct(v["rest_regular_rate"]), f"{names}: שעה רגילה ביום המנוחה או בחג.", "הגדרות"))
        if "friday_5day_rate" in v:
            rows.append(_row(_pct(v["friday_5day_rate"]), f"{names}: כל שעה ביום שישי, במקום עבודה של 5 ימים בשבוע.", "הגדרות"))
    return rows


def build_reference() -> dict[str, Any]:
    raw = _load_settings()
    static = get_static_data()
    settings = static.settings
    ot = settings.ot_config
    youth = settings.ot_youth_overrides
    monthly_base = settings.full_time_hours_base or DEFAULT_FULL_TIME_HOURS_BASE

    # --- Hours and job scope ---------------------------------------------
    hours: list[dict[str, str]] = []
    weekly_full = settings.full_time_weekly_hours
    hours.append(_row(
        f"{_num(weekly_full)} שעות בשבוע",
        f"משרה מלאה. היקף המשרה = השעות השבועיות לפי דפוס העבודה ÷ {_num(weekly_full)}, ולכל היותר 100%.",
        "הגדרות",
    ))
    hours.append(_row(
        f"{_num(monthly_base)} שעות בחודש",
        f"המרה בין שכר חודשי לשכר שעתי: שעתי = חודשי ÷ {_num(monthly_base)}. בשכר חודשי במשרה חלקית מחלקים גם בהיקף המשרה.",
        "הגדרות",
    ))
    hours.append(_row(
        "בדיקת שכר מינימום",
        "שכר חודשי מושווה לשכר המינימום החודשי × היקף המשרה. שכר שעתי, יומי ולמשמרת מושווה לשכר המינימום לשעה: "
        "יומי ולמשמרת: שכר היום (כל המשמרות שבו) ÷ השעות שהוא משלם, כלומר שעות היום לפי הדפוס ועד יום מלא "
        "(8.4 שעות בשבוע של 5 ימים, 8 בשבוע של 6 ולעובד מתחת לגיל 18). השעות שמעבר ליום המלא נתבעות במלואן בשעות הנוספות.",
        "קוד",
    ))
    hours.append(_row(
        f"{_num(ot.weekly_cap)} שעות בשבוע",
        "תקרת השעות הרגילות בשבוע. שעות מעבר לה הן שעות נוספות שבועיות.",
        "הגדרות",
    ))
    hours.append(_row(
        f"{_num(WEEKS_PER_MONTH)} שבועות בחודש",
        f"בדפוס סטטיסטי: מספר הימים בחודש ÷ {_num(WEEKS_PER_MONTH)} = מספר הימים בשבוע.",
        "קוד",
    ))
    hours.append(_row(
        "גילום נטו לברוטו",
        "שכר שהוזן כנטו מגולם לברוטו לפי ניכויי שנת המס של כל חודש: מס הכנסה לפי מדרגות השנה, "
        "בניכוי נקודות הזיכוי שהוזנו ו-35% זיכוי על הפרשת העובד לפנסיה, ביטוח לאומי ומס בריאות "
        "(תושב ישראל או תושב חוץ) והפרשת העובד לפנסיה. הברוטו הוא השכר שהניכויים האלה משאירים ממנו "
        "בדיוק את הנטו ששולם.",
        "טבלה",
    ))

    # --- Overtime ----------------------------------------------------------
    tier1 = RATE_MULTIPLIERS[(1, False)]
    tier2 = RATE_MULTIPLIERS[(2, False)]
    rest0 = RATE_MULTIPLIERS[(0, True)]
    rest1 = RATE_MULTIPLIERS[(1, True)]
    rest2 = RATE_MULTIPLIERS[(2, True)]
    overtime = [
        _row(f"{_num(ot.threshold_5day)} שעות", "הסף היומי לשעות נוספות בשבוע עבודה של 5 ימים.", "הגדרות"),
        _row(f"{_num(ot.threshold_6day)} שעות", "הסף היומי לשעות נוספות בשבוע עבודה של 6 ימים.", "הגדרות"),
        _row(f"{_num(ot.threshold_eve_rest)} שעות", "הסף היומי במשמרת של ערב יום מנוחה.", "הגדרות"),
        _row(f"{_num(ot.threshold_night)} שעות", "הסף היומי במשמרת לילה.", "הגדרות"),
        *([_row(
            f"{_num(youth['threshold_6day'])} / {_num(youth['threshold_eve_rest'])} / {_num(youth['weekly_cap'])} שעות",
            "עובד מתחת לגיל 18: הסף ליום / לערב יום מנוחה או חג / לשבוע, עד יום ההולדת ה-18. אין סף מקוצר במשמרת לילה.",
            "הגדרות",
        )] if youth else []),
        _row(
            f"{OT_DEFAULTS.night_start_hour:02d}:00–{OT_DEFAULTS.night_end_hour:02d}:00",
            f"משמרת לילה: משמרת שלפחות {_num(OT_DEFAULTS.night_min_hours)} שעות ממנה בטווח הזה.",
            "קוד",
        ),
        _row(
            f"{_num(ot.tier1_max_hours)} שעות",
            f"השעות הנוספות הראשונות במשמרת משולמות ב-{_pct(tier1)}, והשאר ב-{_pct(tier2)}.",
            "הגדרות",
        ),
        _row(
            f"{_pct(rest0)} / {_pct(rest1)} / {_pct(rest2)}",
            "שעות ביום המנוחה: שעה רגילה / שעה נוספת ראשונה / שעה נוספת נוספת.",
            "קוד",
        ),
        *_overtime_orders(settings.ot_industry_overrides),
        _row(
            f"{REST_WINDOW_HOURS} שעות",
            "חלון המנוחה השבועי הרצוף, שכולל את יום המנוחה: בשבת מכניסת השבת לפי המחוז ועד חצות (או עד צאתה, כשהמעסיק הודיע בבירור על שעות המנוחה), בשישי או ראשון לפי היום הקלנדרי. "
            "חג שעבדו בו הוא חלון מנוחה נוסף, מכניסת החג ועד צאתו, וערב חג הוא ערב מנוחה.",
            "קוד",
        ),
        _row(
            f"{MAX_GAP_HOURS} שעות",
            f"שתי משמרות עם הפסקה של עד {MAX_GAP_HOURS} שעות ביניהן נחשבות למשמרת אחת, גם סביב חצות (עד 24 שעות מתחילתה ועד סופה).",
            "קוד",
        ),
        _row(
            f"{DEFAULT_DAY_START.strftime('%H:%M')} / {DEFAULT_NIGHT_START.strftime('%H:%M')}",
            "בדפוס סטטיסטי: שעת ההתחלה של משמרת יום / משמרת לילה.",
            "קוד",
        ),
        _row(f"{MAX_CYCLE_LENGTH} שבועות", "האורך המרבי של מחזור בדפוס מחזורי.", "קוד"),
    ]

    # --- Rights ------------------------------------------------------------
    sev = raw.get("severance_config", {}).get("industries", {})
    rights: list[dict[str, str]] = []
    if sev:
        rate = next(iter(sev.values())).get("severance_rate")
        rights.append(_row(_pct(rate), "פיצויי פיטורים לכל חודש עבודה, מהשכר הקובע.", "הגדרות"))
        rights.append(_row(
            " / ".join(f"{v['name']} {_pct(v['contribution_rate'])}" for v in sev.values()),
            "ההפרשה הנדרשת לפיצויים לפי ענף.",
            "הגדרות",
        ))
        rights.append(_row(
            " / ".join(f"{v['name']} {v['min_months']}" for v in sev.values()),
            "ותק מינימלי בחודשים לפיצויי פיטורים לפי ענף.",
            "הגדרות",
        ))
        for v in sev.values():
            if v.get("ot_addition") or v.get("recreation_addition"):
                parts = []
                if v.get("ot_addition"):
                    parts.append(f"על שעות נוספות {_pct(v['ot_addition_rate'])}")
                if v.get("recreation_addition"):
                    parts.append(f"על הבראה {_pct(v['recreation_addition_rate'])}")
                rights.append(_row(" / ".join(parts), f"{v['name']}: תוספת לפיצויים.", "הגדרות"))

    industry_names = {"general": "כללי", "agriculture": "חקלאות", "cleaning": "ניקיון", "construction": "בנייה", "metal": "מתכת, חשמל ואלקטרוניקה", "wood": "עץ (עד 20 עובדים)", "wood_large": "עץ (מעל 20 עובדים)", "garages": "מוסכים", "gardening": "גננות ונוי", "halls": "אולמות וגני אירועים", "metal_large": "מתכת (מעל 20 עובדים)"}
    pension_parts = []
    for key, steps in PENSION_RATES.items():
        text = " → ".join(
            _pct(r) if d.year <= 1900 else f"{_pct(r)} (מ-{d.strftime('%m.%Y')})" for d, r in steps
        )
        pension_parts.append(f"{industry_names.get(key, key)} {text}")
    rights.append(_row(" / ".join(pension_parts), "הפרשת המעסיק לפנסיה לפי ענף.", "קוד"))
    rights.append(_row(
        " / ".join(f"{label} {_pct(r)}" for label, r in (
            ("על הבראה", CLEANING_PENSION_ADDITIONS["recreation"]),
            ("על שעות נוספות ועבודה ביום המנוחה", CLEANING_PENSION_ADDITIONS["ot"]),
            ("על נסיעות", CLEANING_PENSION_ADDITIONS["travel"]))),
        "ניקיון: הפרשה לפנסיה גם על רכיבים אלה (סעיף 9 לצו ההרחבה).", "קוד"))

    tf = raw.get("training_fund_config", {}).get("industries", {})
    for key, v in tf.items():
        if "tiers_by_seniority" in v:
            for t in v["tiers_by_seniority"]:
                role = "מנהל עבודה" if t["role"] == "foreman" else "פועל"
                lo, hi = t.get("min_seniority_years", 0), t.get("max_seniority_years")
                span = "כל ותק" if role == "מנהל עבודה" else (f"ותק {lo}–{hi} שנים" if hi is not None else f"ותק {lo}+ שנים")
                rights.append(_row(
                    _pct(t['employer_rate']),
                    f"קרן השתלמות ({v['name']}, {role}, {span}): הפרשת המעסיק.",
                    "הגדרות",
                ))
        elif v.get("employer_rate") is not None:
            rights.append(_row(
                _pct(v['employer_rate']),
                f"קרן השתלמות ({v['name']}): הפרשת המעסיק.",
                "הגדרות",
            ))

    travel = raw.get("travel_config", {}).get("industries", {})
    for v in travel.values():
        if v.get("requires_distance_input") and v.get("distance_threshold_km"):
            rights.append(_row(
                f"{v['distance_threshold_km']} ק\"מ",
                f"{v['name']}: מרחק שממנו משתלם תעריף הנסיעות המוגדל.",
                "הגדרות",
            ))

    rec = raw.get("recreation_config", {}).get("industries", {})
    for v in rec.values():
        wait = "יש שנת המתנה" if v.get("waiting_period") else "אין שנת המתנה"
        basis = "ותק ענפי" if v.get("seniority_basis") == "industry" else "ותק אצל המעסיק"
        rights.append(_row(v["name"], f"הבראה: {wait}; מספר הימים לפי {basis}.", "הגדרות"))

    # --- Limitation --------------------------------------------------------
    lim = raw.get("limitation_config", {})
    limitation: list[dict[str, str]] = []
    for t in lim.get("limitation_types", []):
        if "window_years" in t:
            limitation.append(_row(f"{t['window_years']} שנים", f"{t['name']}: אחורה מיום הגשת התביעה.", "הגדרות"))
        elif t.get("window_calc") == "3_plus_current":
            limitation.append(_row("3 שנים + השנה השוטפת", f"{t['name']}: שלוש השנים הקלנדריות שלפני שנת סיום העבודה, ושנת הסיום.", "הגדרות"))
    for fp in lim.get("freeze_periods", []):
        start = date.fromisoformat(fp["start_date"])
        end = date.fromisoformat(fp["end_date"])
        limitation.append(_row(
            f"{_d(start)}–{_d(end)}",
            f"{fp['name']}: {fp.get('days', (end - start).days + 1)} ימים שלא נספרים בהתיישנות.",
            "הגדרות",
        ))
    if not lim.get("freeze_periods"):
        limitation.append(_row(
            f"{_d(DEFAULT_WAR_FREEZE.start_date)}–{_d(DEFAULT_WAR_FREEZE.end_date)}",
            f"{DEFAULT_WAR_FREEZE.name}.",
            "קוד",
        ))
    limitation.append(_row("30 ימים = חודש, 365 ימים = שנה", "להצגת משכים ולספירת ותק מינימלי לפיצויים.", "קוד"))

    # --- Current table values ---------------------------------------------
    today = date.today()
    current: list[dict[str, str]] = []
    try:
        mw = static.get_minimum_wage((today.year, today.month))
        current.append(_row(
            f"{_money(mw.hourly)} לשעה · {_money(mw.monthly)} לחודש",
            f"שכר מינימום בתוקף מ-{_d(mw.effective_date)}. יומי: {_money(mw.daily_5day)} (5 ימים), {_money(mw.daily_6day)} (6 ימים).",
            "טבלה",
        ))
    except ValueError:
        pass
    try:
        from .modules.cleaning_minimum import cleaning_minimum
        from .modules.salary_conversion import DEFAULT_FULL_TIME_HOURS_BASE
        for supervisor, who in ((False, "עובד ניקיון"), (True, "אחראי ניקיון")):
            cm = cleaning_minimum(today, supervisor, mw.monthly, DEFAULT_FULL_TIME_HOURS_BASE)
            if cm is not None and cm.monthly > mw.monthly:
                current.append(_row(
                    f"{_money(cm.hourly)} לשעה · {_money(cm.monthly)} לחודש",
                    f"שכר מינימום ענפי בענף הניקיון ({who}).",
                    "טבלה",
                ))
    except (ValueError, NameError):
        pass
    for key, name in industry_names.items():
        try:
            value, eff = static.get_recreation_day_value(today, key)
        except ValueError:
            continue
        current.append(_row(_money(value), f"ערך יום הבראה ({name}), בתוקף מ-{_d(eff)}.", "טבלה"))
    try:
        current.append(_row(_money(static.get_travel_allowance(today, "general")), "דמי נסיעות ליום (כללי).", "טבלה"))
    except ValueError:
        pass

    return {
        "as_of": today.isoformat(),
        "sections": [
            {"key": "hours", "title": "שעות, משרה ושכר", "rows": hours},
            {"key": "overtime", "title": "שעות נוספות ומנוחה", "rows": overtime},
            {"key": "rights", "title": "זכויות לפי ענף", "rows": rights},
            {"key": "limitation", "title": "התיישנות ומשכים", "rows": limitation},
            {"key": "current", "title": "ערכים בתוקף היום (מטבלאות הנתונים)", "rows": current},
        ],
        "tables_note": "ערכים שמשתנים לפי תאריך נלקחים מטבלאות הנתונים לפי החודש הרלוונטי: שכר מינימום, ערך יום הבראה, ימי הבראה, ימי חופשה, דמי נסיעות, אש\"ל, תאריכי חגים וזמני שבת לפי מחוז.",
    }
